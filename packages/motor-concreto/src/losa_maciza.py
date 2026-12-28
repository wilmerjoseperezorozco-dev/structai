"""Losa maciza en una dirección (#445 F3a). Métodos fijados en el preregistro del issue antes de escribir el código.

Valores verificados en el PDF oficial de la NSR-10:
- Espesor mínimo: tabla C.9.5(a), ℓ/20, ℓ/24, ℓ/28, ℓ/10 × (0,4 + fy/700).
- Momentos y cortantes aproximados: C.13.5.5.3 (en la NSR-10 están en C.13, no en C.8.3.3).
- Refuerzo de retracción y temperatura: C.7.12.2.1 y C.7.12.2.2. Mínimo y separación principal: C.10.5.4.
- Fisuración: C.10.6.4 con fs = 2/3·fy. Cortante: C.11-3, Vc = 0,17·√f'c·b·d, φ = 0,75.

Un optimizador propone; el ingeniero firma.
"""
from __future__ import annotations

import math
from typing import Annotated, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field

from . import schemas_salida as sal
from .viga import AREA_MM2, DIAMETRO_MM, GAMMA_CONCRETO_REFORZADO_KN_M3, cuantia_minima_retraccion

GAMMA_CONCRETO_KN_M3 = GAMMA_CONCRETO_REFORZADO_KN_M3   # B.3.2, una sola constante (#463)
PHI_FLEXION = 0.90                  # C.9.3.2.1
PHI_CORTANTE = 0.75                 # C.9.3.2.3
EPS_T_MIN = 0.005                   # sección controlada por tracción
RAZON_VANOS_MAX = 1.2               # C.13.5.5.3 (b)
VOLADIZO_MAX = 0.4                  # del vano extremo; más largo exige análisis
L_SOBRE_D_MAX = 3.0                 # C.13.5.5.3 (d)
BARRAS_LOSA = ["3", "4", "5", "6"]
SEPARACION_PREFERIDA_MM = 100
SEPARACION_MINIMA_MM = 50
B_MM = 1000.0

Apoyo = Literal["simple", "viga_borde", "columna"]
# Tabla C.9.5(a), losas macizas en una dirección: denominador de ℓ
_H_MIN = {"simple": 20.0, "un_extremo": 24.0, "ambos": 28.0, "voladizo": 10.0}


class _Entrada(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class SolicitudLosaUnaDireccion(_Entrada):
    luces_libres_m: List[Annotated[float, Field(ge=0.5, le=12, allow_inf_nan=False)]] = Field(..., min_length=1, max_length=20,
                                        description="Luz libre ℓn de cada vano, de izquierda a derecha (m)")
    apoyo_extremo: Apoyo = Field(..., description="simple: extremo no restringido (p. ej. sobre muro de mampostería); "
                                                  "viga_borde o columna: monolítico con el apoyo")
    voladizo_m: float = Field(0.0, ge=0, le=4, description="Voladizo libre en un extremo; 0 si no hay")
    ancho_apoyos_mm: float = Field(300, ge=100, le=1500, allow_inf_nan=False,
                                   description="Para la luz centro a centro de la tabla C.9.5(a)")
    espesor_mm: Optional[float] = Field(None, ge=60, le=500, allow_inf_nan=False,
                                        description="Si se omite, se usa el mínimo de la tabla C.9.5(a) redondeado a 10 mm")
    carga_muerta_adicional_kn_m2: float = Field(..., ge=0, le=50, allow_inf_nan=False,
                                                description="Sin el peso propio, que lo calcula el motor")
    carga_viva_kn_m2: float = Field(..., gt=0, le=50, allow_inf_nan=False)
    fc_mpa: float = Field(..., ge=17, le=56, allow_inf_nan=False)
    fy_mpa: float = Field(..., ge=240, le=550, allow_inf_nan=False)
    recubrimiento_mm: float = Field(20, ge=15, le=75, allow_inf_nan=False,
                                    description="Libre hasta la barra; 20 mm es el de losas no expuestas")
    barra: Optional[Literal["3", "4", "5", "6"]] = Field(None, description="Si se omite, la menor con s ≥ 100 mm")
    soporta_particiones_fragiles: bool = Field(False, description="Si es True la tabla C.9.5(a) no aplica (C.9.5.2.1)")
    fraccion_viva_permanente: Optional[float] = Field(None, ge=0, le=1, description="Si la da y la tabla C.9.5(a) no basta, se "
                                                      "calcula la flecha (C.9.5.2)")


def beta1(fc: float) -> float:
    return min(0.85, max(0.65, 0.85 - 0.05 * (fc - 28) / 7))


cuantia_retraccion = cuantia_minima_retraccion   # C.7.12.2.1, una sola función (#467)


def separacion_fisuracion_mm(fy: float, cc_mm: float) -> float:
    """C.10.6.4 con fs = 2/3·fy."""
    fs = 2 / 3 * fy
    return min(380 * 280 / fs - 2.5 * cc_mm, 300 * 280 / fs)


def _piso10(x: float) -> float:
    return math.floor(x / 10 + 1e-9) * 10


def momentos_coeficientes(ln: List[float], apoyo: str) -> Tuple[List[Tuple[str, float, float]], List[Tuple[str, float, float]]]:
    """Secciones de C.13.5.5.3: (ubicación, 1/coeficiente, ℓn) para momentos y (ubicación, factor, ℓn) para cortante.

    El momento es wu·ℓn²/denominador; el cortante es factor·wu·ℓn/2.
    """
    n = len(ln)
    mom: List[Tuple[str, float, float]] = []
    pos_ext = {"simple": 11.0, "viga_borde": 14.0, "columna": 14.0}[apoyo]
    neg_ext = {"simple": None, "viga_borde": 24.0, "columna": 16.0}[apoyo]
    for k in range(n + 1):  # apoyos 0..n
        if k in (0, n):
            if neg_ext is not None:
                mom.append((f"apoyo {k + 1} (exterior), negativo", neg_ext, ln[0] if k == 0 else ln[-1]))
            continue
        prom = (ln[k - 1] + ln[k]) / 2
        primer_interior = k in (1, n - 1)
        if n == 2:
            den = 9.0
        elif primer_interior:
            den = 10.0  # cara exterior; la interior es "demás caras" (11) pero se toma la envolvente de ambas
        else:
            den = 11.0
        mom.append((f"apoyo {k + 1} (interior), negativo", den, prom))
    for i in range(n):
        den = pos_ext if i in (0, n - 1) else 16.0
        mom.append((f"vano {i + 1}, positivo", den, ln[i]))
    cort: List[Tuple[str, float, float]] = []
    for i in range(n):
        for lado, k in (("izquierda", i), ("derecha", i + 1)):
            extremo_primer_interior = (i == 0 and lado == "derecha") or (i == n - 1 and lado == "izquierda")
            cort.append((f"vano {i + 1}, cara {lado}", 1.15 if extremo_primer_interior else 1.0, ln[i]))
    return mom, cort


def _diseno_seccion(mu: float, h: float, s, as_min: float, s_max: float, capa_interior: bool = False,
                    db_exterior: Optional[float] = None):
    """Devuelve (barra, d, as_req, separación, as_prov, φMn, motivo_no_factible).

    `s` aporta barra, recubrimiento, f'c y fy. En losas en dos direcciones la capa interior queda debajo de la barra de
    la capa exterior: d = h − cc − db_exterior − db/2. Si no se da db_exterior se supone la misma barra (h − cc − 1,5·db).
    #559 lote 2b (L-02): con #5 exterior y #3 interior se descontaba 1,5·db de la barra interior y d quedaba
    sobrestimado (225,75 frente a 219,35 mm).
    """
    barras = [s.barra] if s.barra else BARRAS_LOSA
    elegido = None
    for b in barras:
        db = DIAMETRO_MM[b]
        if capa_interior:
            d = h - s.recubrimiento_mm - (db_exterior if db_exterior is not None else db) - 0.5 * db
        else:
            d = h - s.recubrimiento_mm - 0.5 * db
        if d <= 0:                                      # #559 lote 2b (L-05): antes ZeroDivisionError
            return b, d, None, None, None, None, "La sección no tiene peralte efectivo (d ≤ 0): aumente el espesor."
        rn = mu * 1e6 / (PHI_FLEXION * B_MM * d * d)
        disc = 1 - 2 * rn / (0.85 * s.fc_mpa)
        if disc < 0:
            return b, d, None, None, None, None, "El momento excede la capacidad de la sección: aumente el espesor."
        as_req = 0.85 * s.fc_mpa / s.fy_mpa * (1 - math.sqrt(disc)) * B_MM * d
        as_dis = max(as_req, as_min)
        sep = min(_piso10(AREA_MM2[b] * B_MM / as_dis), s_max)
        cand = (b, d, as_req, sep)
        if sep >= SEPARACION_PREFERIDA_MM or s.barra:
            elegido = cand
            break
        if sep >= SEPARACION_MINIMA_MM and elegido is None:
            elegido = cand
    if elegido is None:
        return b, d, as_req, None, None, None, "Ni con barra #6 la separación llega a 50 mm: aumente el espesor."
    b, d, as_req, sep = elegido
    if sep < SEPARACION_MINIMA_MM:
        return b, d, as_req, sep, None, None, f"Con barra #{b} la separación sería {sep:.0f} mm: use otra barra."
    as_prov = AREA_MM2[b] * B_MM / sep
    a = as_prov * s.fy_mpa / (0.85 * s.fc_mpa * B_MM)
    c = a / beta1(s.fc_mpa)
    eps_t = 0.003 * (d - c) / c
    if eps_t < EPS_T_MIN:
        return b, d, as_req, sep, as_prov, None, (f"La sección no queda controlada por tracción (εt = {eps_t:.4f} < "
                                                  "0,005): aumente el espesor.")
    phi_mn = PHI_FLEXION * as_prov * s.fy_mpa * (d - a / 2) / 1e6
    return b, d, as_req, sep, as_prov, phi_mn, None


def losa_una_direccion(s: SolicitudLosaUnaDireccion) -> sal.ResultadoLosaUnaDireccion:
    ln = s.luces_libres_m
    n = len(ln)
    fy_f = 0.4 + s.fy_mpa / 700
    avisos: List[str] = []
    # Espesor mínimo, tabla C.9.5(a), con ℓ centro a centro = ℓn + ancho de apoyo
    hmins = []
    for i, x in enumerate(ln):
        l_cc = x * 1000 + s.ancho_apoyos_mm
        if n == 1:
            caso = "simple" if s.apoyo_extremo == "simple" else "ambos"
        elif i in (0, n - 1):
            caso = "un_extremo"
        else:
            caso = "ambos"
        hmins.append(l_cc / _H_MIN[caso] * fy_f)
    if s.voladizo_m > 0:
        hmins.append(s.voladizo_m * 1000 / _H_MIN["voladizo"] * fy_f)
    h_min = max(hmins)
    h = s.espesor_mm if s.espesor_mm is not None else math.ceil(h_min / 10 - 1e-9) * 10
    deflexion = "cumple_por_espesor_minimo"
    if s.soporta_particiones_fragiles:
        deflexion = "pendiente"
        avisos.append("La losa soporta particiones frágiles: la tabla C.9.5(a) no aplica y hay que calcular las "
                      "deflexiones (C.9.5.2.1): dé fraccion_viva_permanente o use /concreto/losa-flecha.")
    elif h < h_min:
        deflexion = "pendiente"
        avisos.append(f"El espesor {h:.0f} mm es menor que el mínimo de la tabla C.9.5(a) ({h_min:.0f} mm): hay que "
                      "calcular las deflexiones: dé fraccion_viva_permanente o use /concreto/losa-flecha.")
    d_muerta = GAMMA_CONCRETO_KN_M3 * h / 1000 + s.carga_muerta_adicional_kn_m2
    wu = max(1.4 * d_muerta, 1.2 * d_muerta + 1.6 * s.carga_viva_kn_m2)
    base = dict(espesor_mm=h, espesor_minimo_tabla_mm=h_min, carga_muerta_kn_m2=d_muerta,
                carga_viva_kn_m2=s.carga_viva_kn_m2, wu_kn_m2=wu)

    def no_calcula(motivo: str):
        return sal.ResultadoLosaUnaDireccion(
            valor=sal.ValorLosaUnaDireccion(**base, metodo="no aplica", factible=False, motivo_no_factible=motivo,
                                            secciones=[], cortantes=[], refuerzo_retraccion=None),
            unidad_si="mm, mm²/m, kN·m/m, kN/m", ecuacion="—", referencia_normativa="NSR-10 C.13.5.5.3",
            supuestos=["Fuera del dominio del método aproximado no se calcula nada: se dice por qué.",
                       "Un optimizador propone; el ingeniero firma."],
            en_borde_dominio=True, advertencias=avisos + [motivo])

    # Dominio del método
    if s.voladizo_m > VOLADIZO_MAX * min(ln[0], ln[-1]) + 1e-12:
        return no_calcula(f"El voladizo pasa de {VOLADIZO_MAX:g} veces el vano extremo: puede levantarlo o invertir su momento. "
                          "Use un análisis elástico.")
    if n == 1:
        if s.apoyo_extremo != "simple":
            return no_calcula("Un solo vano monolítico con sus apoyos: los coeficientes de C.13.5.5.3 exigen dos o más "
                              "vanos. Use un análisis elástico.")
        metodo = "estática, vano simple: Mu = wu·ℓ²/8 con ℓ = ℓn + h (C.8.9.1)"
    else:
        razones = [max(a, b) / min(a, b) for a, b in zip(ln, ln[1:])]
        if max(razones) > RAZON_VANOS_MAX + 1e-12:
            return no_calcula(f"Vanos adyacentes con razón {max(razones):.2f} > 1,2: no se cumple C.13.5.5.3 (b). "
                              "Use un análisis elástico.")
        if s.carga_viva_kn_m2 > L_SOBRE_D_MAX * d_muerta + 1e-12:
            return no_calcula(f"L = {s.carga_viva_kn_m2:.2f} kN/m² > 3D = {3 * d_muerta:.2f} kN/m²: no se cumple "
                              "C.13.5.5.3 (d). Use un análisis elástico.")
        metodo = "coeficientes aproximados de C.13.5.5.3"
    as_min = cuantia_retraccion(s.fy_mpa) * B_MM * h
    s_max = _piso10(min(3 * h, 450, separacion_fisuracion_mm(s.fy_mpa, s.recubrimiento_mm)))
    if n == 1:
        # C.8.9.1: ℓn + h, sin exceder la distancia entre centros de apoyo (#559 lote 2b, L-07)
        l_ef = min(ln[0] + h / 1000, ln[0] + s.ancho_apoyos_mm / 1000)
        demandas = [("vano 1, positivo", 8.0, l_ef)]
        cortes = [("vano 1, cara izquierda", 1.0, ln[0]), ("vano 1, cara derecha", 1.0, ln[0])]
    else:
        demandas, cortes = momentos_coeficientes(ln, s.apoyo_extremo)
    if s.voladizo_m > 0:                                # wu·ℓ²/2 y wu·ℓ en la cara del apoyo
        demandas = demandas + [("voladizo, negativo", 2.0, s.voladizo_m)]
        cortes = cortes + [("voladizo, cara del apoyo", 2.0, s.voladizo_m)]
        avisos.append("Voladizo con carga uniforme: la baranda, los muros en la punta y las cargas concentradas no están incluidos. "
                      "Su acero superior debe anclarse dentro del vano vecino.")
    secciones, motivos = [], []
    for ubic, den, l_ in demandas:
        mu = wu * l_ * l_ / den
        b, d, as_req, sep, as_prov, phi_mn, motivo = _diseno_seccion(mu, h, s, as_min, s_max)
        if motivo:
            motivos.append(f"{ubic}: {motivo}")
        secciones.append(sal.SeccionLosa(ubicacion=ubic, denominador=den, luz_m=l_, mu_kn_m_por_m=mu, barra=b,
                                         d_mm=d, as_requerida_mm2_m=as_req, as_minima_mm2_m=as_min,
                                         separacion_mm=sep, as_provista_mm2_m=as_prov, phi_mn_kn_m_por_m=phi_mn))
    d_cort = min(x.d_mm for x in secciones)
    phi_vc = PHI_CORTANTE * 0.17 * math.sqrt(s.fc_mpa) * B_MM * d_cort / 1000
    cortantes = []
    for ubic, f, l_ in cortes:
        vu = f * wu * l_ / 2
        cortantes.append(sal.CortanteLosa(ubicacion=ubic, factor=f, vu_kn_por_m=vu, phi_vc_kn_por_m=phi_vc,
                                          cumple=vu <= phi_vc))
    if not all(c.cumple for c in cortantes):
        motivos.append("Cortante: Vu supera φVc en alguna cara de apoyo; las losas no llevan estribos: aumente el "
                       "espesor.")
    sep_t = _piso10(min(AREA_MM2["3"] * B_MM / as_min, 5 * h, 450))
    retr = sal.RefuerzoRetraccion(cuantia=cuantia_retraccion(s.fy_mpa), as_mm2_m=as_min, barra="3",
                                  separacion_mm=sep_t, as_provista_mm2_m=AREA_MM2["3"] * B_MM / sep_t)
    # #713: la resistencia sola no hace factible la losa si C.9.5 exige un cálculo de deflexiones que falta.
    detalle = None
    con_acero = {x.ubicacion: x for x in secciones if x.as_provista_mm2_m is not None}
    if deflexion == "pendiente" and s.fraccion_viva_permanente is not None and s.voladizo_m == 0 and len(con_acero) == len(secciones):
        from .flecha_losa import flecha_del_diseno
        d_ = min(x.d_mm for x in secciones)
        detalle = flecha_del_diseno({"tipo": "maciza", "espesor_mm": h}, [x + s.ancho_apoyos_mm / 1000 for x in ln],
                                    [x.as_provista_mm2_m for x in secciones if "positivo" in x.ubicacion],
                                    [x.as_provista_mm2_m for x in secciones if "interior), negativo" in x.ubicacion], h - d_, d_muerta,
                                    s.carga_viva_kn_m2, s.fraccion_viva_permanente, s.soporta_particiones_fragiles, s.fc_mpa).valor
        deflexion = "cumple_calculada" if detalle.cumple else "no_cumple_calculada"
        avisos = [a for a in avisos if "fraccion_viva_permanente" not in a]
    no_factible = motivos + (["Deflexión pendiente: C.9.5 exige calcularla (dé fraccion_viva_permanente; con voladizo, aparte)."]
                             if deflexion == "pendiente" else [f"Deflexión: no cumple la Tabla C.9.5(b) en el vano {detalle.vano_critico}."]
                             if deflexion == "no_cumple_calculada" else [])
    valor = sal.ValorLosaUnaDireccion(**base, metodo=metodo, factible=not no_factible,
                                      factible_resistencia=not motivos, estado_deflexion=deflexion, flecha=detalle,
                                      motivo_no_factible="; ".join(no_factible) or None, secciones=secciones,
                                      cortantes=cortantes, refuerzo_retraccion=retr)
    return sal.ResultadoLosaUnaDireccion(
        valor=valor, unidad_si="mm, mm²/m, kN·m/m, kN/m",
        ecuacion="Mu = wu·ℓn²/C (C.13.5.5.3); As de φ·As·fy·(d − a/2) = Mu; φVc = 0,75·0,17·√f'c·b·d (C.11-3)",
        referencia_normativa="NSR-10 C.7.12.2, C.9.5(a), C.10.5.4, C.10.6.4, C.11.2.1.1, C.13.5.5.3",
        supuestos=["Franja de 1 m, carga uniforme, espesor constante; peso propio con 23,52 kN/m³.",
                   "wu = máx(1,4D; 1,2D + 1,6L) (B.2.4); sin sismo ni cargas concentradas.",
                   "En el primer apoyo interior se toma el mayor coeficiente de sus dos caras; cortante en la cara del "
                   "apoyo (conservador frente a la sección a d).",
                   "Una capa de barras; separaciones redondeadas hacia abajo a 10 mm.",
                   "Un optimizador propone; el ingeniero firma."],
        en_borde_dominio=bool(motivos) or deflexion == "pendiente",
        advertencias=avisos + motivos)
