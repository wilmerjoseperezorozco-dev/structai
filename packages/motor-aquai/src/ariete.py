"""
AquaAI — Golpe de Ariete (Transitorio Hidráulico)
Referencia: RAS 2000 Título B Sección B.7

Teoría de Joukowski:
  ΔH = a · ΔV / g        — sobrepresión por cierre instantáneo
  a  = √(K/ρ) / √(1 + K·D/(E·e))   — celeridad de onda de presión

Clasificación del cierre:
  Tc = 2L/a   — tiempo crítico de reflexión
  Si T_cierre < Tc  → cierre rápido (SEVERO) → usar ΔH = a·V0/g
  Si T_cierre ≥ Tc  → cierre lento  → ΔH = 2L·V0 / (g·T_cierre)

Presiones resultantes:
  H_max = H_estatica + ΔH   — frente de onda positivo (cierre)
  H_min = H_estatica - ΔH   — frente de onda negativo (apertura o paro)

Cavitación / separación de columna (#755): la presión ABSOLUTA mínima llega a la presión de vapor,
  H_min ≤ (p_vapor(T) − p_atm(altitud)) / (ρ·g)   (carga manométrica). Sin altitud no se evalúa.
  Límite cotejado con USACE EM 1110-2-1602 §2-15(b): −33,4 ft al nivel del mar y −27,4 ft en Denver, a 60 °F.
  Al llegar al vapor la presión deja de bajar: H_min es teórica y se informa aparte la mínima física.
  No simula el cierre de la cavidad, cuyo pico puede superar H_max.
  No verifica el colapso de la tubería por vacío (exige material, geometría y apoyo).
"""

import math
from .schemas_hidraulica_avanzada import ArieteRequest, ArieteResponse, MaterialTuberia

# ─── Módulo de elasticidad de la tubería E (Pa) ──────────────────────────────
E_TUBERIA = {
    MaterialTuberia.PVC:                2.7e9,    # 2.7 GPa
    MaterialTuberia.HDPE:               0.8e9,    # 0.8 GPa — muy flexible, ariete bajo
    MaterialTuberia.GRP:               35.0e9,
    MaterialTuberia.GRES:              70.0e9,
    MaterialTuberia.CONCRETO:          20.0e9,
    MaterialTuberia.CONCRETO_REFORZADO:25.0e9,
    MaterialTuberia.ACERO:            210.0e9,   # 210 GPa
}

# Módulo de compresibilidad del agua K (Pa) a 20°C
K_AGUA = 2.07e9   # Pa

# Densidad del agua (kg/m³)
RHO_AGUA = 1000.0

# Gravedad
G = 9.81   # m/s²

# Presión de vapor del agua a distintas temperaturas (Pa) — para NPSH / cavitación
def presion_vapor_pa(T_c: float) -> float:
    """Presión de vapor del agua (Pa), fórmula de Tetens/Magnus; válida en 0–40 °C (el dominio del contrato)."""
    return 611.0 * math.exp(17.27 * T_c / (T_c + 237.3))

def presion_atmosferica_pa(altitud_msnm: float = 0.0) -> float:
    """Presión atmosférica vs altitud (modelo ISA)."""
    return 101325 * (1 - 2.2558e-5 * altitud_msnm)**5.2559


# ─── Clases de presión NTC / ISO ─────────────────────────────────────────────
# Devuelve la clase mínima que soporta la presión máxima calculada
def _clase_presion(material: MaterialTuberia, presion_max_m: float) -> str:
    presion_bar = presion_max_m * RHO_AGUA * G / 1e5   # m.c.a. → bar

    if material in (MaterialTuberia.PVC, MaterialTuberia.HDPE):
        clases = [
            (6, "PN-6"),  (8, "PN-8"), (10, "PN-10"),
            (12, "PN-12"),(16, "PN-16"),(20, "PN-20"),
            (25, "PN-25"),
        ]
    else:
        clases = []          # #755: K7/K9 son clases de espesor, no presiones nominales; el acero se especifica por espesor y grado

    for limite, nombre in clases:
        if presion_bar <= limite:
            return nombre
    return (f"Fuera de catálogo: exija al fabricante una presión admisible ≥ {math.ceil(presion_bar * 10) / 10:g} bar, "
            "con sobrepresión transitoria incluida")


def calcular_ariete(req: ArieteRequest) -> ArieteResponse:
    advertencias: list[str] = []

    D_m  = req.diametro_interno_mm / 1000.0
    e_m  = req.espesor_pared_mm    / 1000.0
    L    = req.longitud_m
    Q_m3s = req.caudal_ls / 1000.0
    A    = math.pi * D_m**2 / 4.0
    V0   = Q_m3s / A         # velocidad inicial del flujo (m/s)
    E    = E_TUBERIA[req.material]
    T_c  = req.velocidad_cierre_s

    # ── Celeridad de onda ────────────────────────────────────────────────────
    # a = sqrt(K/ρ) / sqrt(1 + K·D/(E·e))
    # Factor de anclaje ≈ 1 (tubo libre para expandirse — caso más común)
    factor_elasticidad = 1 + (K_AGUA * D_m) / (E * e_m)
    a = math.sqrt(K_AGUA / RHO_AGUA) / math.sqrt(factor_elasticidad)

    # ── Tiempo crítico de reflexión ──────────────────────────────────────────
    Tc_reflexion = 2 * L / a

    cierre_rapido = T_c < Tc_reflexion

    # ── Sobrepresión Joukowski ────────────────────────────────────────────────
    if cierre_rapido:
        # Cierre instantáneo: ΔH = a·V0/g
        delta_H = a * V0 / G
    else:
        # Cierre lento: ΔH = 2·L·V0 / (g·T_c)
        delta_H = 2 * L * V0 / (G * T_c)

    H_max = req.presion_estatica_m + delta_H
    H_min = req.presion_estatica_m - delta_H

    if req.altitud_msnm is None:
        h_vapor = None
        riesgo_cavitacion = None
        estado_cav = "no_evaluable_sin_altitud"
    else:
        h_vapor = (presion_vapor_pa(req.temperatura_agua_c) - presion_atmosferica_pa(req.altitud_msnm)) / (RHO_AGUA * G)
        riesgo_cavitacion = H_min <= h_vapor
        estado_cav = "presion_llega_a_vapor" if riesgo_cavitacion else "sobre_presion_de_vapor"

    # ── Clase de presión recomendada ─────────────────────────────────────────
    clase = _clase_presion(req.material, H_max)

    # ── Medidas de mitigación ─────────────────────────────────────────────────
    medidas: list[str] = []
    if cierre_rapido:
        medidas.append(
            f"Cierre rápido detectado (T_cierre={T_c:.1f}s < Tc={Tc_reflexion:.1f}s): "
            "instalar válvula de cierre lento (T_cierre > Tc) o válvula anticipadora de onda."
        )
    if delta_H > 0.3 * req.presion_estatica_m:
        medidas.append(
            f"Sobrepresión {delta_H:.1f} m.c.a. > 30% de la presión estática. "
            "Evaluar calderín antiariete (vessel), válvula alivio de presión o by-pass."
        )
    if riesgo_cavitacion is None:
        medidas.append("Cavitación NO evaluada: declare altitud_msnm del punto de presión mínima (el límite depende de "
                       "la presión atmosférica local y de la presión de vapor) (#755).")
    if riesgo_cavitacion:
        medidas.append(
            f"⚠ H_min = {H_min:.1f} m.c.a. ≤ {h_vapor:.2f} m.c.a. (presión de vapor a {req.temperatura_agua_c:g} °C y "
            f"{req.altitud_msnm:g} msnm): separación de columna potencial. Instalar válvula de admisión de aire (VAC) "
            "o aumentar la presión mínima de operación; el colapso por vacío de la tubería se verifica aparte."
        )
        advertencias.append(
            f"Con cavidad de vapor la presión no baja de {h_vapor:.2f} m.c.a.; H_min = {H_min:.1f} es teórica. Al cerrarse la "
            "cavidad puede haber un pico MAYOR que presion_maxima_total_m, que este cálculo no estima: la clase de tubería "
            "recomendada no lo cubre. Hace falta un análisis de transitorios con separación de columna."
        )
    if req.material == MaterialTuberia.HDPE:
        medidas.append(
            "HDPE: celeridad de onda baja (~200–400 m/s) — el ariete es menor que en PVC/acero. "
            "Ventaja para líneas largas."
        )

    if V0 > 2.5:
        advertencias.append(
            f"Velocidad de flujo {V0:.2f} m/s > 2.5 m/s: el golpe de ariete será elevado. "
            "Considerar reducir velocidad de operación."
        )

    return ArieteResponse(
        velocidad_flujo_ms=round(V0, 3),
        celeridad_onda_ms=round(a, 1),
        tiempo_critico_s=round(Tc_reflexion, 2),
        cierre_rapido=cierre_rapido,
        sobrepresion_maxima_m=round(delta_H, 2),
        presion_maxima_total_m=round(H_max, 2),
        presion_minima_m=round(H_min, 2),
        presion_minima_fisica_m=None if h_vapor is None else round(max(H_min, h_vapor), 2),
        carga_vapor_manometrica_m=None if h_vapor is None else round(h_vapor, 3),
        estado_cavitacion=estado_cav,
        riesgo_cavitacion=riesgo_cavitacion,
        clase_presion_recomendada=clase,
        medidas_mitigacion=medidas,
        advertencias=advertencias,
        normas_aplicadas=[
            "RAS 2000 Título B Sección B.7 — Transitorios hidráulicos (método histórico; Res. 1096/2000 derogada por Res. 0330/2017 Art. 258)",
            "Joukowski (1898) — Teoría del golpe de ariete",
            "NTC 1360 / ISO 1452 — Clases de presión tuberías PVC",
            "NTC 4285 / ISO 4427 — Clases de presión tuberías HDPE",
        ],
    )
