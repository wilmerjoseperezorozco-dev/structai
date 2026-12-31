"""
AquaAI — Módulo hidráulica de tuberías
Ecuación: Hazen-Williams con las constantes de EPANET 2.2 (USEPA). Marco vigente: Resolución 0330 de 2017 y sus modificaciones.
Antecedente histórico: RAS 2000 Título B, Sección B.6 (Res. 1096 de 2000, derogada). Este cálculo no verifica por sí solo la 0330.

Fórmula de Hazen-Williams:
    V  = 0.8492 · C · R^0.63 · S^0.54          (m/s)
    Q  = V · A                                    (m³/s)
    hf = 10.67 · L · Q^1.852 / (C^1.852 · D^4.871)  (m), en contrato_motor.hazen_williams

Donde:
    C  = coeficiente de rugosidad (adimensional)
    R  = radio hidráulico ≈ D/4 para tubería llena (m)
    S  = pendiente hidráulica (m/m)
    D  = diámetro interior (m)
    L  = longitud del tramo (m)

El motor calcula el diámetro mínimo que cumpla:
    - Autolimpieza: en aducción o conducción, V ≥ 0,5 m/s o τ ≥ 1,50 Pa en la pared (Res. 0330 Art. 56, mod. Res. 799/2021);
      en distribución se conserva 0,45 m/s del RAS 2000 derogado como referencia
    - Velocidad máxima (5.0 m/s)  — evitar erosión
    - Presión mínima en el punto de entrega
"""

import math
import sys
from pathlib import Path

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)
from contrato_motor import hazen_williams as _hw  # noqa: E402

from .schemas import HazenWilliamsRequest, HazenWilliamsResponse
from .ras2000_tablas import (
    COEF_HAZEN_WILLIAMS,
    DIAMETROS_NOMINALES_MM,
    VELOCIDAD_MIN_MS,
    VELOCIDAD_MAX_MS,
)


def _hazen_perdida_total(Q_m3s: float, C: int, D_m: float, L_m: float) -> float:
    """Pérdida de carga total por Hazen-Williams (m)."""
    return _hw.perdida_m(Q_m3s, L_m, C, D_m)


def _velocidad(Q_m3s: float, D_m: float) -> float:
    """Velocidad media en sección circular llena (m/s)."""
    A = math.pi * (D_m / 2) ** 2
    return Q_m3s / A


PRESION_MIN_DISTRIBUCION_MCA = {"hasta_12500": 10.0, "mas_de_12500": 15.0}   # Res. 0330/2017 Art. 61 (leído)
PRESION_MIN_ADUCCION_MCA = 5.0                                                # Art. 56 (mod. Res. 799/2021), cota clave
VELOCIDAD_MIN_ADUCCION_MS = 0.5                                               # Art. 56 (mod. Res. 799/2021 art. 15) ...
CORTANTE_MIN_ADUCCION_PA = 1.50                                               # ... o este esfuerzo en la pared
PESO_ESPECIFICO_AGUA_N_M3 = 9810.0
PRESION_ESTATICA_MAX_MCA = 50.0                                               # Art. 62 (mod. Res. 799/2021 art. 17)


def _minimo_presion(req: HazenWilliamsRequest) -> tuple[float | None, str]:
    """Mínimo de presión dinámica aplicado (#842): el normativo, subido al criterio del proyecto si este es mayor."""
    if req.componente == "aduccion_conduccion":
        norma, fuente = PRESION_MIN_ADUCCION_MCA, "Res. 0330/2017 Art. 56 (aducción/conducción, puntos más altos)"
    elif req.poblacion_diseno_hab is not None:
        clave = "hasta_12500" if req.poblacion_diseno_hab <= 12_500 else "mas_de_12500"
        norma, fuente = PRESION_MIN_DISTRIBUCION_MCA[clave], f"Res. 0330/2017 Art. 61 ({req.poblacion_diseno_hab} hab.)"
    else:
        norma, fuente = None, ""
    if req.presion_minima_mca is None:
        return norma, fuente
    if norma is None:
        return req.presion_minima_mca, "criterio del proyecto (sin población: el mínimo de Art. 61 no se determinó)"
    if req.presion_minima_mca > norma:
        return req.presion_minima_mca, f"criterio del proyecto, mayor que {fuente} ({norma:g} m.c.a.)"
    return norma, fuente


def _cortante_pared_pa(hf_m: float, D_m: float, L_m: float) -> float:
    """τ = γ·R·S con R = D/4 a tubo lleno."""
    return PESO_ESPECIFICO_AGUA_N_M3 * D_m / 4 * hf_m / L_m


def _autolimpia(componente: str, V: float, tau_pa: float) -> bool:
    if componente == "aduccion_conduccion":
        return V >= VELOCIDAD_MIN_ADUCCION_MS or tau_pa >= CORTANTE_MIN_ADUCCION_PA
    return V >= VELOCIDAD_MIN_MS


def calcular_hazen_williams(req: HazenWilliamsRequest) -> HazenWilliamsResponse:
    material = req.material.upper()
    if material not in COEF_HAZEN_WILLIAMS:
        raise ValueError(
            f"Material de tubería '{req.material}' no reconocido: no existe coeficiente C de Hazen-Williams "
            f"para él en las tablas del método histórico RAS 2000 Título B (redes de distribución). "
            f"Materiales válidos: {', '.join(sorted(COEF_HAZEN_WILLIAMS))}."
        )
    C = COEF_HAZEN_WILLIAMS[material]
    Q_ls  = req.caudal_ls
    Q_m3s = Q_ls / 1000.0
    L     = req.longitud_m
    advertencias: list[str] = []
    p_min, fuente_min = _minimo_presion(req)
    z_nodo = req.cota_nodo_salida_m
    z_ini = req.cota_inicio_m
    verifica_p = z_nodo is not None and p_min is not None and z_ini is not None

    # ── Si se especifica diámetro, solo verificar ──────────────────────────
    if req.diametro_mm is not None:
        D_calc_mm = req.diametro_mm
        if D_calc_mm > DIAMETROS_NOMINALES_MM[-1]:
            raise ValueError(
                f"Diámetro {D_calc_mm:g} mm mayor que el máximo del catálogo ({DIAMETROS_NOMINALES_MM[-1]} mm): no hay "
                "nominal que lo represente y no se sustituye por uno menor (#721)."
            )
        # Seleccionar el nominal inmediato superior
        D_nom_mm = next(d for d in DIAMETROS_NOMINALES_MM if d >= D_calc_mm)
        if req.diametro_interior_mm is not None and req.diametro_interior_mm > D_nom_mm:
            raise ValueError("diametro_interior_mm supera el nominal comercial seleccionado")
        D_m = (req.diametro_interior_mm or D_nom_mm) / 1000.0
        V   = _velocidad(Q_m3s, D_m)
        hf  = _hazen_perdida_total(Q_m3s, C, D_m, L)

    # ── Calcular diámetro mínimo que cumpla velocidad ─────────────────────
    else:
        D_nom_mm = None
        D_m      = None
        V        = None
        hf       = None

        for D_try_mm in DIAMETROS_NOMINALES_MM:
            D_try_m  = D_try_mm / 1000.0
            V_try    = _velocidad(Q_m3s, D_try_m)
            hf_try   = _hazen_perdida_total(Q_m3s, C, D_try_m, L)
            ok_p = (not verifica_p) or (z_ini - hf_try - z_nodo >= p_min)

            if _autolimpia(req.componente, V_try, _cortante_pared_pa(hf_try, D_try_m, L)) and V_try <= VELOCIDAD_MAX_MS and ok_p:
                D_nom_mm = D_try_mm
                D_m      = D_try_m
                V        = V_try
                hf       = hf_try
                break

        if D_nom_mm is None:
            # Usar el mayor disponible y avisar
            D_nom_mm = DIAMETROS_NOMINALES_MM[-1]
            D_m      = D_nom_mm / 1000.0
            V        = _velocidad(Q_m3s, D_m)
            hf       = _hazen_perdida_total(Q_m3s, C, D_m, L)
            advertencias.append(
                "⚠ Ningún diámetro de la lista comercial cumple todas las restricciones. "
                "Se usa el mayor disponible. Considere reducir la longitud del tramo, "
                "aumentar la presión aguas arriba, o revisar el caudal de diseño."
            )

        D_calc_mm = D_nom_mm

    # ── Verificaciones finales ─────────────────────────────────────────────
    hf_total  = _hazen_perdida_total(Q_m3s, C, D_m, L)
    V_final   = _velocidad(Q_m3s, D_m)
    carga_salida = z_ini - hf_total if z_ini is not None else None
    P_salida = carga_salida - z_nodo if (z_nodo is not None and carga_salida is not None) else None
    P_est = (req.cota_estatica_m - z_nodo) if (z_nodo is not None and req.cota_estatica_m is not None) else None

    tau = _cortante_pared_pa(hf_total, D_m, L)
    cumple_v = _autolimpia(req.componente, V_final, tau) and V_final <= VELOCIDAD_MAX_MS
    if carga_salida is None:
        estado_p, cumple_p = "sin_carga_inicial", None
        advertencias.append(
            "Sin cota_inicio_m (cota piezométrica aguas arriba) no hay carga ni presión de salida: la presión no se verifica"
            + ("" if req.diametro_mm is not None else " y el diámetro se eligió solo por velocidad") + " (#842).")
    elif P_salida is None:
        estado_p, cumple_p = "sin_cota_nodo", None
        advertencias.append(
            f"Carga piezométrica de salida {carga_salida:.2f} m: NO es una presión. Sin cota_nodo_salida_m la presión "
            "dinámica no se calcula ni se verifica (#842).")
    elif p_min is None:
        estado_p, cumple_p = "sin_minimo_normativo", None
        advertencias.append("Distribución sin poblacion_diseno_hab ni criterio: el mínimo de Res. 0330/2017 Art. 61 "
                            "(10 o 15 m.c.a.) no se pudo fijar; la presión no se verifica.")
    else:
        estado_p = "verificada"
        cumple_p = P_salida >= p_min
        if req.presion_maxima_mca is not None:
            cumple_p = cumple_p and P_salida <= req.presion_maxima_mca
        if P_est is not None and req.componente == "distribucion":
            cumple_p = cumple_p and P_est <= PRESION_ESTATICA_MAX_MCA
    if req.componente == "distribucion" and P_est is None and P_salida is not None:
        advertencias.append("Presión estática máxima (50 m.c.a., Res. 0330/2017 Art. 62 mod. Res. 799/2021) no verificada: "
                            "declare cota_estatica_m (nivel sin flujo).")

    if req.componente == "aduccion_conduccion" and not _autolimpia(req.componente, V_final, tau):
        advertencias.append(
            f"Velocidad {V_final:.2f} m/s < {VELOCIDAD_MIN_ADUCCION_MS:g} m/s y esfuerzo cortante {tau:.2f} Pa < {CORTANTE_MIN_ADUCCION_PA:g} Pa: "
            "la tubería no se autolimpia (Res. 0330/2017 Art. 56, mod. Res. 799/2021). Reduzca el diámetro."
        )
    elif V_final > VELOCIDAD_MAX_MS and req.componente == "aduccion_conduccion":
        advertencias.append(f"Velocidad {V_final:.2f} m/s > {VELOCIDAD_MAX_MS:g} m/s, tope de referencia del motor. El Art. 56 remite al límite "
                            "del fabricante para el material y los accesorios.")
    elif not cumple_v:
        advertencias.append(
            f"Velocidad {V_final:.2f} m/s fuera del rango RAS [{VELOCIDAD_MIN_MS}–{VELOCIDAD_MAX_MS}] m/s."
        )
    if P_salida is not None and p_min is not None and P_salida < p_min:
        advertencias.append(
            f"Presión dinámica de salida {P_salida:.2f} m.c.a. < mínimo {p_min:g} m.c.a. ({fuente_min}). "
            "Considere estación de bombeo o rediseño de trazado."
        )
    if P_salida is not None and req.presion_maxima_mca is not None and P_salida > req.presion_maxima_mca:
        advertencias.append(
            f"Presión dinámica de salida {P_salida:.2f} m.c.a. > criterio del proyecto ({req.presion_maxima_mca:g} m.c.a.). "
            "Instale válvula reductora de presión (VRP)."
        )
    if P_est is not None and req.componente == "distribucion" and P_est > PRESION_ESTATICA_MAX_MCA:
        advertencias.append(
            f"Presión estática {P_est:.2f} m.c.a. > {PRESION_ESTATICA_MAX_MCA:g} m.c.a. (Art. 62): subdivida la red en "
            "zonas de presión (las tolerancias de 55/60 m.c.a. dependen del área y no se evalúan).")

    perdida_unitaria_mm = (hf_total / L) * 1000  # mm/m
    interior = req.diametro_interior_mm is not None
    if not interior:
        advertencias.append(
            "PRELIMINAR: velocidad y pérdidas se calcularon con el diámetro NOMINAL como si fuera el interior. "
            "Hazen-Williams usa el diámetro interior real, que depende del material y de la clase/SDR del "
            "fabricante; con un interior menor la velocidad y las pérdidas son mayores. Declare "
            "diametro_interior_mm para verificar (#721)."
        )

    return HazenWilliamsResponse(
        diametro_calculado_mm=round(D_calc_mm, 1),
        diametro_nominal_mm=D_nom_mm,
        diametro_hidraulico_mm=round(D_m * 1000.0, 2),
        estado_diametro="interior_declarado" if interior else "preliminar_nominal_como_interior",
        velocidad_ms=round(V_final, 3),
        perdida_unitaria_mm=round(perdida_unitaria_mm, 2),
        perdida_total_mca=round(hf_total, 3),
        carga_piezometrica_salida_m=round(carga_salida, 3) if carga_salida is not None else None,
        presion_salida_mca=round(P_salida, 3) if P_salida is not None else None,
        presion_estatica_mca=round(P_est, 3) if P_est is not None else None,
        presion_minima_aplicada_mca=p_min,
        fuente_presion_minima=fuente_min,
        estado_presion=estado_p,
        coeficiente_C=C,
        esfuerzo_cortante_pa=round(tau, 3),
        cumple_velocidad=cumple_v,
        cumple_presion=cumple_p,
        advertencias=advertencias,
        norma_ref=(
            "Método histórico: RAS 2000 Título B Sección B.6 — Hazen-Williams; velocidades B.6.3"
            " (Res. 1096/2000 derogada por Res. 0330/2017 Art. 258). Presiones: Res. 0330/2017 Art. 56 (aducción),"
            " Art. 61 (mínimas en distribución) y Art. 62 mod. Res. 799/2021 (estática máxima)"
        ),
    )
