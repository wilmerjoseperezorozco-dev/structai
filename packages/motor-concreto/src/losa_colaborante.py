"""Losa con lámina colaborante (metaldeck, steel deck): NSR-10 F.4.7.

Dos etapas: la lámina sola como formaleta (DEA, F.4.7.3.1) y la sección compuesta (DCCR, F.4.7.5.6.2). Las propiedades de la lámina
salen del catálogo del fabricante: el motor no trae ninguna. Validado contra 28 filas de un catálogo público calculado con el
método SDI (momento resistente ≤ 1 %, inercia ≤ 5 %).
"""
from __future__ import annotations

import math
from typing import List, Literal, Optional

from pydantic import Field

from . import losas_comunes as lc
from . import schemas_salida as sal

ES_MPA = 200_000.0
PHI = 0.85                                  # F.4.7.5.6.2 y F.4.7.5.7
FY_MIN, ESPESOR_MIN = 230.0, 0.71           # F.4.7.2
ESPESOR_MAX_UTIL = 1.20                     # calibre 18: por encima la resistencia no puede crecer (F.4.7.5.6.2)
CRESTA_MIN_MM = 50.0                        # F.4.7.5.3.1
ESFUERZO_MAX_FORMALETA = 250.0              # F.4.7.3.1
W_CONSTR, P_CONSTR, W_MIN = 1.0, 2.2, 2.4   # kPa, kN en 1 m, kPa
AS_TEMP_MIN, CUANTIA_TEMP = 59.3, 0.00075   # F.4.7.5.5


class Lamina(lc.Entrada):
    altura_mm: float = Field(..., ge=20, le=120)
    paso_mm: float = Field(..., ge=80, le=500, description="Distancia entre valles")
    ancho_medio_valle_mm: float = Field(..., ge=30, le=400, description="Ancho medio del concreto dentro del valle")
    espesor_base_mm: float = Field(..., ge=ESPESOR_MIN, le=2.0, description="Acero sin galvanizado (F.4.7.2)")
    fy_mpa: float = Field(..., ge=FY_MIN, le=550)
    peso_kn_m2: float = Field(..., gt=0, le=0.5)
    as_mm2_m: float = Field(..., gt=100, le=4000)
    centroide_mm: float = Field(..., gt=0, le=120, description="Desde el fondo de la lámina")
    inercia_mm4_m: float = Field(..., gt=0, le=1e7)
    s_positivo_mm3_m: float = Field(..., gt=0, le=2e5)
    s_negativo_mm3_m: float = Field(..., gt=0, le=2e5)
    area_almas_mm2_m: float = Field(..., gt=0, le=4000)
    area_aleta_inferior_mm2_m: float = Field(..., gt=0, le=4000)
    fuente: str = Field(..., min_length=3, max_length=200, description="Catálogo o ensayo de donde salen las propiedades")


class SolicitudLosaColaborante(lc.Entrada):
    luz_m: float = Field(..., ge=0.5, le=8, description="Entre ejes de vigas de apoyo")
    vanos_formaleta: Literal[1, 2, 3] = Field(..., description="Vanos continuos de cada lámina durante el vaciado")
    apuntalada: bool = Field(..., description="Con un puntal en el centro de cada vano durante el vaciado")
    luz_sin_apuntalar_catalogo_m: Optional[float] = Field(None, gt=0, le=10, description="La del fabricante para esta lámina, espesor "
                                                                                           "y número de vanos; si se da, rige la menor")
    lamina: Lamina
    concreto_sobre_cresta_mm: float = Field(..., ge=30, le=250)
    fc_mpa: float = Field(..., ge=21, le=56)
    pernos_19mm_por_m: float = Field(..., ge=0, le=20, description="Conectores de cortante por metro de ancho; 0 si no hay")
    carga_muerta_adicional_kn_m2: float = Field(..., ge=0, le=30)
    carga_viva_kn_m2: float = Field(..., gt=0, le=20)


class ValorLosaColaborante(sal._Valor):
    factible: bool
    motivos_no_factible: List[str]
    altura_total_mm: float
    peso_propio_kn_m2: float
    luz_maxima_sin_apuntalar_m: float
    apuntalamiento: Literal["no_requerido", "requerido", "declarado"]
    formaleta: List[lc.Comprobacion]
    compuesta: List[lc.Comprobacion]
    phi_mn_sin_pernos_kn_m_por_m: float
    phi_mn_con_pernos_kn_m_por_m: float
    phi_mn_kn_m_por_m: float = Field(description="Interpolado según los pernos colocados frente a los requeridos")
    pernos_requeridos_por_m: float
    inercia_fisurada_mm4_m: float = Field(description="En acero equivalente")
    inercia_no_fisurada_mm4_m: float
    carga_sobreimpuesta_admisible_kn_m2: float = Field(description="Carga viva de servicio que agota la flexión, el cortante o la "
                                                                   "deflexión, con la muerta adicional declarada")
    as_retraccion_mm2_m: float
    conducto_maximo_mm: float


class ResultadoLosaColaborante(sal.ResultadoMotor):
    valor: ValorLosaColaborante


def _continua(n: int, L: float, w1: float, w2: float):
    """(M+ máx, M− máx) en kN·m/m: w1 en todos los vanos y w2 alternada (ecuación de los tres momentos)."""
    mp = mn = 0.0
    for pat in range(1, 2 ** n):
        w = [w1 + (w2 if pat >> i & 1 else 0.0) for i in range(n)]
        if n == 1:
            M = [0.0, 0.0]
        elif n == 2:
            M = [0.0, -(w[0] + w[1]) * L * L / 16, 0.0]
        else:                                                # 4·M1 + M2 = −(w0 + w1)L²/4 ; M1 + 4·M2 = −(w1 + w2)L²/4
            a, b = -(w[0] + w[1]) * L * L / 4, -(w[1] + w[2]) * L * L / 4
            M = [0.0, (4 * a - b) / 15, (4 * b - a) / 15, 0.0]
        for i in range(n):
            r = w[i] * L / 2 + (M[i + 1] - M[i]) / L
            if 0 < r < w[i] * L:                            # el máximo tiene que caer dentro del vano
                mp = max(mp, M[i] + r * r / (2 * w[i]))
        mn = max(mn, -min(M))
    return mp, mn


_P_POS = {1: 0.25, 2: 0.203, 3: 0.200}                      # P·L, carga puntual en el centro de un vano
_P_NEG = {1: 0.0, 2: 0.094, 3: 0.100}
_DEFL = {1: 5 / 384, 2: 0.00542, 3: 0.00688}                # w·L⁴/EI, todos los vanos cargados


def _formaleta(lam: Lamina, n: int, L: float, w_conc: float) -> List[lc.Comprobacion]:
    adm = min(0.6 * lam.fy_mpa, ESFUERZO_MAX_FORMALETA)
    # F.4.7.3.1: el concreto fresco se aumenta en el menor de 50 % o 1,5 kPa. La norma lo pide en luz simple; aquí se aplica
    # siempre, porque sin él las luces de 2 y 3 vanos salían hasta 33 % por encima de las de un catálogo real.
    extra = min(0.5 * w_conc, 1.5)
    w1 = w_conc + lam.peso_kn_m2 + extra
    casos = [_continua(n, L, w1, W_CONSTR)]
    p, q = _continua(n, L, w1, 0.0)
    casos.append((p + _P_POS[n] * P_CONSTR * L, q + _P_NEG[n] * P_CONSTR * L))
    casos.append(_continua(n, L, W_MIN, 0.0))
    f_pos = max(c[0] for c in casos) * 1e6 / lam.s_positivo_mm3_m
    f_neg = max(c[1] for c in casos) * 1e6 / lam.s_negativo_mm3_m
    flecha = _DEFL[n] * (w_conc + lam.peso_kn_m2) * (L * 1000) ** 4 / (ES_MPA * lam.inercia_mm4_m)
    return [lc.maximo("Lámina en el vaciado, esfuerzo positivo", f_pos, adm, "MPa", "F.4.7.3.1"),
            lc.maximo("Lámina en el vaciado, esfuerzo negativo", f_neg, adm, "MPa", "F.4.7.3.1"),
            lc.maximo("Lámina en el vaciado, flecha", flecha, min(L * 1000 / 180, 20.0), "mm", "F.4.7.3.3")]


def seccion_transformada(lam: Lamina, hc: float, fc: float, factor: float = 1.0):
    """(Sc, I fisurada, I no fisurada) por metro, en acero equivalente. `factor` recorta láminas más gruesas que 1,20 mm."""
    n = ES_MPA / (4700 * math.sqrt(fc))                     # C.8.5.1
    As, Is = lam.as_mm2_m * factor, lam.inercia_mm4_m * factor
    h, d = hc + lam.altura_mm, hc + lam.altura_mm - lam.centroide_mm
    rn = n * As / (1000 * d)
    y = min(d * (math.sqrt(2 * rn + rn * rn) - rn), hc)
    ic = 1000 * y ** 3 / (3 * n) + As * (d - y) ** 2 + Is
    wr = 1000 * lam.ancho_medio_valle_mm / lam.paso_mm
    av = wr * lam.altura_mm
    area = 1000 * hc + av + n * As
    yc = (1000 * hc * hc / 2 + av * (hc + lam.altura_mm / 2) + n * As * d) / area
    iu = ((1000 * hc ** 3 / 12 + 1000 * hc * (yc - hc / 2) ** 2 + wr * lam.altura_mm ** 3 / 12
           + av * (hc + lam.altura_mm / 2 - yc) ** 2) / n + As * (d - yc) ** 2 + Is)
    return ic / (h - y), ic, iu


def losa_colaborante(s: SolicitudLosaColaborante) -> ResultadoLosaColaborante:
    lam, hc, L = s.lamina, s.concreto_sobre_cresta_mm, s.luz_m
    if lam.centroide_mm >= lam.altura_mm:
        raise ValueError("El centroide debe quedar dentro de la altura de la lámina.")
    if lam.ancho_medio_valle_mm >= lam.paso_mm:
        raise ValueError("El ancho medio del valle debe ser menor que el paso.")
    if lam.area_almas_mm2_m + lam.area_aleta_inferior_mm2_m > lam.as_mm2_m * 1.02:
        raise ValueError("Almas y aleta inferior suman más que el área total de la lámina: revise el catálogo.")
    motivos: List[str] = []
    w_conc = lc.GAMMA * (hc + lam.altura_mm * lam.ancho_medio_valle_mm / lam.paso_mm) / 1000
    pp = w_conc + lam.peso_kn_m2
    # Etapa 1. Un puntal central parte cada vano en dos y la lámina pasa a tener el doble de vanos (se toman 3 como máximo)
    n_f, l_f = (min(3, 2 * s.vanos_formaleta), L / 2) if s.apuntalada else (s.vanos_formaleta, L)
    form = _formaleta(lam, n_f, l_f, w_conc)
    lo, hi = 0.1, 10.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if all(c.cumple for c in _formaleta(lam, s.vanos_formaleta, mid, w_conc)) else (lo, mid)
    if s.luz_sin_apuntalar_catalogo_m is not None:
        lo = min(lo, s.luz_sin_apuntalar_catalogo_m)
    apunt = "declarado" if s.apuntalada else ("no_requerido" if L <= lo else "requerido")
    if apunt == "requerido":
        motivos.append(f"Sin puntales la lámina llega a {lo:.2f} m en el vaciado y la luz es {L:.2f} m: apuntale o acorte la luz.")
    elif not all(c.cumple for c in form):
        motivos.append("Ni con un puntal en el centro la lámina resiste el vaciado: acorte la luz o use una lámina mayor.")
    # Etapa 2, por metro de ancho, luz simple
    factor = min(1.0, ESPESOR_MAX_UTIL / lam.espesor_base_mm)
    sc, ic, iu = seccion_transformada(lam, hc, s.fc_mpa, factor)
    As = lam.as_mm2_m * factor
    d = hc + lam.altura_mm - lam.centroide_mm
    phi_sin = PHI * sc * lam.fy_mpa / 1e6
    a = As * lam.fy_mpa / (0.85 * s.fc_mpa * 1000)
    if a > hc:
        raise ValueError("El bloque comprimido pasa del concreto sobre la cresta: aumente el concreto.")
    phi_con = max(phi_sin, PHI * As * lam.fy_mpa * (d - a / 2) / 1e6)
    ec = 4700 * math.sqrt(s.fc_mpa)
    ns = max(0.0, lam.fy_mpa * (lam.as_mm2_m - lam.area_almas_mm2_m / 2 - lam.area_aleta_inferior_mm2_m)
             / (142.58 * math.sqrt(s.fc_mpa * ec)))
    r = 1.0 if s.pernos_19mm_por_m > 0 and s.pernos_19mm_por_m >= ns else (s.pernos_19mm_por_m / ns if ns > 0 else 0.0)
    phi_mn = phi_sin + r * (phi_con - phi_sin)
    ac = 1000 * lam.ancho_medio_valle_mm / lam.paso_mm * (hc + lam.altura_mm)
    phi_v = PHI * math.sqrt(s.fc_mpa) / 6 * ac / 1000
    dm = pp + s.carga_muerta_adicional_kn_m2
    wu = max(1.4 * dm, 1.2 * dm + 1.6 * s.carga_viva_kn_m2)
    mu, vu = wu * L * L / 8, wu * L / 2
    i_med = (ic + iu) / 2
    flecha_u = 5 * (L * 1000) ** 4 / (384 * ES_MPA * i_med)              # mm por kN/m² (= N/mm por metro)
    # Interacción F.4.7.5-10 en la luz simple: el máximo de M y el de V no coinciden; se revisan por separado y en la envolvente
    inter = max((mu * (1 - (1 - 2 * k / 40) ** 2) / (0.95 * phi_mn / PHI)) ** 2 + (vu * (1 - 2 * k / 40) / (0.95 * phi_v / PHI)) ** 2
                for k in range(21))
    comp = [lc.minimo("Concreto sobre la cresta", hc, CRESTA_MIN_MM, "mm", "F.4.7.5.3.1"),
            lc.maximo("Flexión compuesta", mu, phi_mn, "kN·m/m", "F.4.7.5.6.2"),
            lc.maximo("Cortante", vu, phi_v, "kN/m", "F.4.7.5.7"),
            lc.maximo("Interacción de flexión y cortante", inter, 1.0, "adimensional", "F.4.7.5.8.2"),
            lc.maximo("Flecha por carga sobreimpuesta", flecha_u * (s.carga_muerta_adicional_kn_m2 + s.carga_viva_kn_m2), L * 1000 / 360, "mm",
                      "F.4.7.5.4")]
    motivos += [f"{c.nombre}: {c.valor:.2f} frente a {'mínimo' if c.sentido == 'min' else 'máximo'} {c.limite:.2f} {c.unidad} ({c.norma})."
                for c in comp if not c.cumple]
    wu_max = min(phi_mn * 8 / L ** 2, phi_v * 2 / L)
    viva = min((wu_max - 1.2 * dm) / 1.6, L * 1000 / 360 / flecha_u - s.carga_muerta_adicional_kn_m2)
    if 1.4 * dm > wu_max:
        viva = 0.0
    avisos = ["El arrugamiento del alma en los apoyos y el cortante de la lámina sola no se verifican: compruébelos con el catálogo "
              "(F.4.7.3.4) y dé al menos 40 mm de apoyo. La luz sin apuntalar calculada puede pasar hasta 16 % la del fabricante: declare la suya y regirá la menor."]
    if lam.espesor_base_mm > ESPESOR_MAX_UTIL:
        avisos.append("Lámina de más de 1,20 mm: la resistencia se limita a la de calibre 18 (F.4.7.5.6.2).")
    if s.pernos_19mm_por_m == 0:
        avisos.append("Sin pernos se usa la resistencia por fluencia de la sección fisurada; la lámina debe quedar anclada a las vigas "
                      "(F.4.7.4.4) y tener resaltes que la hagan trabajar con el concreto.")
    valor = ValorLosaColaborante(
        factible=not motivos, motivos_no_factible=motivos, altura_total_mm=hc + lam.altura_mm, peso_propio_kn_m2=pp,
        luz_maxima_sin_apuntalar_m=lo, apuntalamiento=apunt, formaleta=form, compuesta=comp, phi_mn_sin_pernos_kn_m_por_m=phi_sin,
        phi_mn_con_pernos_kn_m_por_m=phi_con, phi_mn_kn_m_por_m=phi_mn, pernos_requeridos_por_m=ns, inercia_fisurada_mm4_m=ic,
        inercia_no_fisurada_mm4_m=iu, carga_sobreimpuesta_admisible_kn_m2=max(0.0, viva),
        as_retraccion_mm2_m=max(AS_TEMP_MIN, CUANTIA_TEMP * 1000 * hc), conducto_maximo_mm=max(0.0, min(hc / 3, hc - 40.0)))
    return ResultadoLosaColaborante(
        valor=valor, unidad_si="mm, mm²/m, mm⁴/m, kN·m/m, kN/m, kN/m²",
        ecuacion="φMn = 0,85·Sc·Fy sin pernos; φMn = 0,85·As·Fy·(d − a/2) con pernos (F.4.7.5-2 a F.4.7.5-5)",
        referencia_normativa="NSR-10 F.4.7.2 a F.4.7.5 y F.4.7.6.1",
        supuestos=[f"Propiedades de la lámina declaradas: {lam.fuente}.",
                   "Losa compuesta como luz simple: sobre las vigas se fisura. Para continuidad diseñe refuerzo negativo aparte.",
                   "Cortante con el concreto sobre el ancho medio del valle y sin la lámina (conservador).",
                   "En el vaciado, el concreto fresco se aumenta en el menor de 50 % o 1,5 kPa también con 2 o 3 vanos, donde F.4.7.3.1 no "
                   "lo exige: HIPÓTESIS conservadora tomada al comparar con un catálogo.",
                   "La lámina es el único refuerzo positivo. Resistencia al fuego (J.3.5), cargas concentradas, voladizos y trabajo como "
                   "diafragma se revisan aparte.",
                   "Los puntales, si los hay, siguen hasta el 75 % de f'c y al menos 7 días (F.4.7.6.1). Al retirarlos el peso propio también flecha la "
                   "losa: esa parte no está en la comprobación de L/360.", lc.FIRMA],
        en_borde_dominio=bool(motivos), advertencias=avisos + motivos)
