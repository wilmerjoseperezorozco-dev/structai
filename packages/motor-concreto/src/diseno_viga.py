"""Diseño de una viga de pórtico a partir de DEMANDAS de un análisis (no de una fórmula de viga simple).

Entrada: envolvente de momentos y cortantes en la cara del apoyo y en el vano (motor-analisis) + nivel de disipación
de energía (DMI, DMO, DES). Salida: refuerzo superior e inferior independientes, estribos en dos zonas (confinamiento en
2h de cada extremo y zona central) y la lista de verificaciones con su numeral. Unidades: mm, MPa, kN, kN·m.

Verificado en el corpus nsr10_chunks: C.10.5.1; C.11.2.1.1; C.11.4.5.1; C.11.4.6.3; C.11.4.7.9; C.21.3.4.1/.3/.4/.6/.8;
C.21.5.1.2/.3/.4; C.21.5.2.1/.2; C.21.5.3.1/.2; C.21.5.4.1/.2; C.21.7.2.3 (PDF oficial, #471).
NO recuperado del corpus (declarado en cada verificación): C.21.3.3 (a)/(b) (cortante DMO; se aplica el equivalente del ACI 318-08
con Mn, conservador), φ de cortante 0,75, Mpr = 1,25·fy con φ = 1,0.
Supuestos: una capa de barras por cara, mismo diámetro arriba y abajo, barras continuas en toda la luz, estribos #3 o #4 de
2 ramas, sin axial, sin torsión, sin empalmes ni anclajes, sin deflexiones.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Optional

from .viga import (AREA_MM2, DIAMETRO_MM, PHI_CORTANTE, PHI_FLEXION, Materiales, Verificacion, beta1,
                   momento_nominal_doble, verificar_fc_capacidad)

NIVELES = ("DMI", "DMO", "DES")
RHO_MAX = 0.025                      # C.21.3.4.3 y C.21.5.2.1
FACTOR_MPR = 1.25
BARRAS = ("4", "5", "6", "7", "8")
BARRAS_N = range(2, 9)
ESTRIBOS = ("3", "4")
PASO_S = 25.0
S_MIN = 50.0
RATIO_POS_NEG = {"DMO": 1 / 3, "DES": 1 / 2}     # C.21.3.4.4 y C.21.5.2.2 (cara del nudo)
RATIO_VANO = {"DMO": 1 / 5, "DES": 1 / 4}        # idem, cualquier sección de la luz
NORMA_SOPORTE_LATERAL = {"DES": "C.21.5.3.3 / C.7.10.5.3", "DMO": "C.21.3.4.7 / C.7.10.5.3"}   # #476, #504
NUDO_DB_COLUMNA = 20.0                         # C.21.7.2.3 (DES, peso normal): c1 ≥ 20·db de la barra de viga (#471)
LIBRE_MAX_SOPORTE_MM = 150.0                   # C.7.10.5.3: ninguna barra a más de 150 mm libres de una barra apoyada (#476)


@dataclass(frozen=True)
class DemandaViga:
    luz_libre_m: float       # ln entre caras de columna
    M_neg_apoyo: float       # kN·m, |hogging| máximo en la cara de cualquier apoyo
    M_pos_apoyo: float       # kN·m, sagging máximo en la cara del apoyo (inversión por sismo)
    M_pos_vano: float        # kN·m, sagging máximo en la luz
    V_max: float             # kN, |V| máximo de las combinaciones del análisis en la cara del apoyo
    V_gravedad: float        # kN, |V| de 1.2D+1.0L en la cara; Ve usa máx(este, w_grav·ln/2) (#559 P-01)
    w_grav: float            # kN/m, 1.2D+1.0L sobre la viga (para Ve por capacidad)
    V_centro: float          # kN, |V| máximo del análisis a 2h de la cara (zona central)

    def __post_init__(self) -> None:
        """#559 lote 2b (D-03): con NaN la comparación devolvía armados que 'cumplían'."""
        if not (math.isfinite(self.luz_libre_m) and self.luz_libre_m > 0):
            raise ValueError("luz_libre_m debe ser finita y positiva")
        for n in ("M_neg_apoyo", "M_pos_apoyo", "M_pos_vano", "V_max", "V_gravedad", "w_grav", "V_centro"):
            x = getattr(self, n)
            if not (math.isfinite(x) and x >= 0):
                raise ValueError(f"{n} debe ser finito y no negativo (magnitud; recibido {x!r})")


@dataclass(frozen=True)
class DisenoViga:
    b: float
    h: float
    dia: str
    n_sup: int
    n_inf: int
    estribo_dia: str
    s_conf: float
    s_centro: float
    n_estribos: int
    nivel: str
    verificaciones: tuple[Verificacion, ...]
    ganchos_por_estribo: int = 0     # ganchos suplementarios por estribo de confinamiento (C.21.5.3.3 / C.21.3.4.7 → C.7.10.5.3, #476, #504)
    n_ganchos: int = 0               # total en las dos zonas de confinamiento de la luz libre

    @property
    def cumple(self) -> bool:
        return all(v.cumple for v in self.verificaciones)


def _d(h: float, dia: str, est: str, rec: float) -> float:
    return h - rec - DIAMETRO_MM[est] - DIAMETRO_MM[dia] / 2


def _mn_nominal(As: float, b: float, d: float, fc: float, fy: float) -> tuple[float, float]:
    """(Mn kN·m con la resistencia fy dada, εt)."""
    a = As * fy / (0.85 * fc * b)
    c = a / beta1(fc)
    eps = 0.003 * (d - c) / c
    return As * fy * (d - a / 2) / 1e6, eps


def _n_max(b: float, dia: str, est: str, rec: float) -> int:
    db = DIAMETRO_MM[dia]
    libre_ancho = b - 2 * (rec + DIAMETRO_MM[est])
    sep = max(db, 25.0)
    return int((libre_ancho + sep) // (db + sep))


def _n_min_para(M: float, b: float, d: float, dia: str, m: Materiales, n_hasta: int) -> Optional[int]:
    """Menor número de barras con φMn ≥ M, As ≥ As,mín (C.10.5.1) y εt ≥ 0,005; None si no cabe."""
    for n in BARRAS_N:
        if n > n_hasta:
            return None
        As = n * AREA_MM2[dia]
        mn, eps = _mn_nominal(As, b, d, m.fc, m.fy)
        as_min = max(math.sqrt(m.fc) / (4 * m.fy), 1.4 / m.fy) * b * d
        if PHI_FLEXION * mn >= M and As >= as_min and eps >= 0.005:
            return n
    return None


def cortante_por_capacidad(mpr_a_kn_m: float, mpr_b_kn_m: float, ln_m: float, w_grav_kn_m: float,
                           v_gravedad_kn: float = 0.0) -> tuple[float, float, float]:
    """Ve de C.21.5.4.1 (DES, con Mpr) o C.21.3.3 (DMO, con Mn): (Ve, V sísmico, V gravedad), en kN.

    V sísmico = (Mpr⁻ + Mpr⁺)/ln. V gravedad = máx(wu·ln/2; V_gravedad del análisis) (#559 P-01). Antes solo entraba
    wu·ln/2 y el campo V_gravedad no influía en nada; con cargas no uniformes la reacción del análisis puede ser mayor
    que wu·ln/2, y se toma la mayor (lado seguro). Ve crece linealmente con V gravedad, pendiente 1."""
    v_sismo = (mpr_a_kn_m + mpr_b_kn_m) / ln_m
    v_g = max(w_grav_kn_m * ln_m / 2, v_gravedad_kn)
    return v_sismo + v_g, v_sismo, v_g


def separacion_requerida_mm(v_kn: float, vc_kn: float, av_mm2: float, fyt_mpa: float, d_mm: float) -> float:
    """s que exige el cortante: Vs = V/φ − Vc, s = Av·fyt·d/Vs (C.11.4.7.2, φ = 0,75); inf si Vs ≤ 0."""
    vs = max(0.0, v_kn / PHI_CORTANTE - vc_kn)
    return math.inf if vs == 0 else av_mm2 * fyt_mpa * d_mm / (vs * 1000)


def _s_redondeo(s: float) -> float:
    """Redondea hacia abajo al paso de 25 mm. Si el resultado queda bajo S_MIN el llamador descarta el armado: antes
    se imponía max(S_MIN, ·) y un estribo a 50 mm se publicaba aunque la norma exigiera 34 mm (#559 lote 2b, D-01)."""
    return math.floor(s / PASO_S) * PASO_S


def barras_con_gancho(b: float, n: int, dia: str, est: str, rec: float) -> int:
    """Mínimo de barras intermedias de una cara que necesitan gancho suplementario según C.7.10.5.3 (PDF oficial, pág. 360).

    Las barras de esquina las apoya el estribo. Además, toda barra alterna debe quedar apoyada (no puede haber dos barras
    seguidas sin apoyo) y ninguna barra puede quedar a más de 150 mm libres de una barra apoyada. Barras repartidas por
    igual entre las esquinas del estribo; búsqueda exacta, porque n ≤ 8."""
    if n <= 2:
        return 0
    db = DIAMETRO_MM[dia]
    x0 = rec + DIAMETRO_MM[est] + db / 2
    paso = (b - 2 * x0) / (n - 1)
    xs = [x0 + i * paso for i in range(n)]
    for k in range(n - 1):
        for sel in itertools.combinations(range(1, n - 1), k):
            ap = {0, n - 1, *sel}
            if any(i not in ap and i + 1 not in ap for i in range(n - 1)):
                continue
            if all(min(abs(xs[i] - xs[j]) for j in ap) - db <= LIBRE_MAX_SOPORTE_MM + 1e-9 for i in range(n) if i not in ap):
                return k
    return n - 2


def ganchos_por_estribo(b: float, n_sup: int, n_inf: int, dia: str, est: str, rec: float) -> int:
    """Ganchos suplementarios por estribo de confinamiento. Cada gancho es vertical y amarra una barra superior y una inferior
    en la misma posición: con igual número de barras arriba y abajo basta el mayor de las dos caras; con números distintos
    las posiciones no coinciden y se cuenta la suma (lado seguro)."""
    g_sup = barras_con_gancho(b, n_sup, dia, est, rec)
    g_inf = barras_con_gancho(b, n_inf, dia, est, rec)
    return max(g_sup, g_inf) if n_sup == n_inf else g_sup + g_inf


def contar_estribos_confinamiento(ln_mm: float, h: float, s_conf: float) -> int:
    """Estribos de las dos zonas de confinamiento (2h desde cada cara, el primero a 50 mm): los mismos de contar_estribos."""
    len_conf = min(2 * h, ln_mm / 2)
    return 2 * (math.ceil((len_conf - 50.0) / s_conf) + 1)


def contar_estribos(ln_mm: float, h: float, s_conf: float, s_centro: float, sismico: bool) -> int:
    """Número de estribos de una viga de luz libre ln: confinamiento en 2h de cada extremo (primero a 50 mm) + zona central."""
    if not sismico:
        return math.ceil(ln_mm / s_centro) + 1
    len_conf = min(2 * h, ln_mm / 2)
    n_conf = contar_estribos_confinamiento(ln_mm, h, s_conf)
    return n_conf + max(0, math.ceil((ln_mm - 2 * len_conf) / s_centro) - 1)


def disenar(b: float, h: float, dem: DemandaViga, nivel: str, m: Materiales, *, recubrimiento: float = 40.0,
            columna_c1: Optional[float] = None, columna_c2: Optional[float] = None) -> list[DisenoViga]:
    """Diseños factibles (uno por diámetro de barra y estribo viable) para la sección b×h; vacío si ninguno cumple.

    columna_c1: dimensión de la columna paralela a la viga; columna_c2: perpendicular (para C.21.5.1.4).
    En DES, sin c1/c2 NO se verifican C.21.5.1.4 ni C.21.7.2.3: el contrato público las exige (#559 lote 2b, D-04) y el
    orquestador siempre las pasa; omitirlas solo es admisible en llamadas internas que verifican el nudo por otra vía.
    """
    if nivel not in NIVELES:
        raise ValueError(f"nivel '{nivel}' no válido: {NIVELES}")
    for nombre, x in (("b", b), ("h", h)):
        if not (math.isfinite(x) and x > 0):
            raise ValueError(f"{nombre} debe ser finito y positivo")
    if not (math.isfinite(recubrimiento) and recubrimiento >= 0):
        raise ValueError("recubrimiento debe ser finito y no negativo")
    verificar_fc_capacidad(m.fc, nivel)
    sismico = nivel in ("DMO", "DES")
    ln_mm = dem.luz_libre_m * 1000
    # C.10.7.1(a): con ℓn ≤ 4h es viga de gran altura (cortante por C.11.7, puntal-tensor); el motor no la diseña (#505).
    geom: list[Verificacion] = [Verificacion("No es viga de gran altura: ℓn > 4h", 4 * h / 1000, dem.luz_libre_m, "m",
                                             ln_mm > 4 * h, "C.10.7.1", "con ℓn ≤ 4h aplica C.10.7 / C.11.7, fuera de alcance")]
    if nivel == "DMO":
        geom.append(Verificacion("Ancho b ≥ 200 mm", 200.0, b, "mm", b >= 200.0, "C.21.3.4.1"))
    if nivel == "DES":
        bmin = min(0.3 * h, 250.0)
        geom.append(Verificacion("Ancho b ≥ mín(0,3h; 250 mm)", bmin, b, "mm", b >= bmin, "C.21.5.1.3"))
        if columna_c1 and columna_c2:
            bmax = columna_c2 + 2 * min(columna_c2, 0.75 * columna_c1)
            geom.append(Verificacion("Ancho b ≤ c2 + 2·mín(c2; 0,75·c1)", b, bmax, "mm", b <= bmax, "C.21.5.1.4",
                                     "demanda=b, capacidad=bmax"))
    if any(not g.cumple for g in geom):
        return []

    salida: list[DisenoViga] = []
    for dia in BARRAS:
        for est in ESTRIBOS:
            d = _d(h, dia, est, recubrimiento)
            if d <= 0 or (nivel == "DES" and ln_mm < 4 * d):     # C.21.5.1.2 solo en DES; en DMO no existe (#505)
                continue
            n_cap = _n_max(b, dia, est, recubrimiento)
            n_sup = _n_min_para(dem.M_neg_apoyo, b, d, dia, m, n_cap)
            n_inf = _n_min_para(max(dem.M_pos_vano, dem.M_pos_apoyo), b, d, dia, m, n_cap)
            if n_sup is None or n_inf is None:
                continue
            A1 = AREA_MM2[dia]
            if sismico:
                # relación momento positivo / negativo en la cara y mínimo en cualquier sección (todas las barras continuas)
                k_cara, k_luz = RATIO_POS_NEG[nivel], RATIO_VANO[nivel]
                mn_s = _mn_nominal(n_sup * A1, b, d, m.fc, m.fy)[0]
                while n_inf <= n_cap and _mn_nominal(n_inf * A1, b, d, m.fc, m.fy)[0] < k_cara * mn_s:
                    n_inf += 1
                while n_sup <= n_cap and _mn_nominal(n_sup * A1, b, d, m.fc, m.fy)[0] < k_luz * _mn_nominal(n_inf * A1, b, d, m.fc, m.fy)[0]:
                    n_sup += 1
                if n_sup > n_cap or n_inf > n_cap:
                    continue
                if max(n_sup, n_inf) * A1 / (b * d) > RHO_MAX:
                    continue
            d_est = DIAMETRO_MM[est]
            Av = 2 * AREA_MM2[est]
            raiz = math.sqrt(m.fc)
            vc = 0.17 * raiz * b * d / 1000
            if sismico:
                # #559 lote 2b (S-05): cada momento con su cara traccionada y la otra capa a compresión (C.10.2).
                # Sin la segunda capa Mpr (DES) y Mn (DMO) quedaban subestimados y con ellos la demanda Ve.
                fy_cap = FACTOR_MPR * m.fy if nivel == "DES" else m.fy
                dp = h - d
                m_a = momento_nominal_doble(n_sup * A1, n_inf * A1, b, d, dp, m.fc, fy_cap)
                m_b = momento_nominal_doble(n_inf * A1, n_sup * A1, b, d, dp, m.fc, fy_cap)
            else:
                m_a = m_b = 0.0
            if sismico:
                ve, v_sismo, _ = cortante_por_capacidad(m_a, m_b, dem.luz_libre_m, dem.w_grav, dem.V_gravedad)
            else:
                ve, v_sismo = dem.V_max, 0.0
            v_diseno_ext = max(ve, dem.V_max)
            vc_ext = 0.0 if (nivel == "DES" and v_sismo >= 0.5 * ve) else vc
            vs_req_ext = max(0.0, v_diseno_ext / PHI_CORTANTE - vc_ext)
            vs_max = 0.66 * raiz * b * d / 1000
            if vs_req_ext > vs_max:
                continue
            fyt = m.fyt_cortante                                           # ≤ 420 MPa (C.11.4.2, #475)
            s_shear_ext = math.inf if vs_req_ext == 0 else Av * fyt * d / (vs_req_ext * 1000)
            av_min_s = Av * fyt / max(0.062 * raiz * b, 0.35 * b)         # s máx por Av,mín (C.11.4.6.3)
            if sismico:
                s_conf_norma = min(d / 4, 8 * DIAMETRO_MM[dia], 24 * d_est, 300.0)         # C.21.5.3.2 / C.21.3.4.6
                s_conf = _s_redondeo(min(s_conf_norma, s_shear_ext, av_min_s))
                if s_conf > s_conf_norma + 1e-9 or s_conf < S_MIN:
                    continue
                v_centro = max(dem.V_centro, ve - dem.w_grav * 2 * h / 1000) if nivel != "DMI" else dem.V_centro
                vs_req_c = max(0.0, v_centro / PHI_CORTANTE - vc)
                s_shear_c = math.inf if vs_req_c == 0 else Av * fyt * d / (vs_req_c * 1000)
                s_max_c = min(d / 2, 600.0) if vs_req_c <= 0.33 * raiz * b * d / 1000 else min(d / 4, 300.0)
                s_centro = _s_redondeo(min(s_max_c, s_shear_c, av_min_s, d / 2))
                if s_centro < S_MIN or vs_req_c > vs_max:
                    continue
                n_est = contar_estribos(ln_mm, h, s_conf, s_centro, True)
            else:
                s_max = min(d / 2, 600.0) if vs_req_ext <= 0.33 * raiz * b * d / 1000 else min(d / 4, 300.0)
                s_conf = s_centro = _s_redondeo(min(s_max, s_shear_ext, av_min_s))
                if s_centro < S_MIN:
                    continue
                n_est = contar_estribos(ln_mm, h, s_centro, s_centro, False)
            v: list[Verificacion] = list(geom)
            if nivel == "DES" and columna_c1:
                db20 = NUDO_DB_COLUMNA * DIAMETRO_MM[dia]
                v.append(Verificacion("Columna c1 ≥ 20·db de la barra de viga (nudo)", db20, columna_c1, "mm", columna_c1 >= db20,
                                      "C.21.7.2.3", "concreto de peso normal; demanda=20·db, capacidad=c1 paralela a la viga"))
            v.extend(_verificaciones(b, h, d, dia, est, n_sup, n_inf, s_conf, s_centro, dem, nivel, m, ve, v_sismo,
                                     vc_ext, vc, Av, sismico))
            g_est = n_gan = 0
            if nivel in ("DES", "DMO"):
                # C.21.5.3.3 (DES, #476) y C.21.3.4.7 (DMO, #504): con estribos cerrados de confinamiento, soporte lateral de
                # C.7.10.5.3. Los ganchos no se suman a Av (lado seguro) y van solo en las zonas de confinamiento.
                req = max(barras_con_gancho(b, n_sup, dia, est, recubrimiento), barras_con_gancho(b, n_inf, dia, est, recubrimiento))
                g_est = ganchos_por_estribo(b, n_sup, n_inf, dia, est, recubrimiento)
                n_gan = g_est * contar_estribos_confinamiento(ln_mm, h, s_conf)
                v.append(Verificacion("Soporte lateral de las barras longitudinales en la zona de confinamiento", req, g_est,
                                      "ganchos/estribo", g_est >= req, NORMA_SOPORTE_LATERAL[nivel],
                                      "demanda = barras intermedias de la cara más exigente que requieren apoyo; capacidad = "
                                      "ganchos suplementarios provistos por estribo"
                                      + (" (135° y 90° alternados, C.21.5.3.6)" if nivel == "DES" else "")))
            salida.append(DisenoViga(b, h, dia, n_sup, n_inf, est, s_conf, s_centro, n_est, nivel, tuple(v), g_est, n_gan))
    return [x for x in salida if x.cumple]


def _verificaciones(b, h, d, dia, est, n_sup, n_inf, s_conf, s_centro, dem, nivel, m, ve, v_sismo, vc_ext, vc, Av, sismico):
    A1 = AREA_MM2[dia]
    raiz = math.sqrt(m.fc)
    vs_max = 0.66 * raiz * b * d / 1000                           # C.11.4.7.9: la capacidad publicada no acredita más Vs (D-02)
    v: list[Verificacion] = []
    for nombre, n, M in (("superior", n_sup, dem.M_neg_apoyo), ("inferior", n_inf, max(dem.M_pos_vano, dem.M_pos_apoyo))):
        mn, eps = _mn_nominal(n * A1, b, d, m.fc, m.fy)
        v.append(Verificacion(f"Flexión {nombre} φMn ≥ Mu", M, PHI_FLEXION * mn, "kN·m", PHI_FLEXION * mn >= M, "C.10.2 / C.9.3.2.1"))
        v.append(Verificacion(f"εt ≥ 0,005 ({nombre})", 0.005, eps, "-", eps >= 0.005, "C.10.3.4"))
        rho = n * A1 / (b * d)
        rho_min = max(math.sqrt(m.fc) / (4 * m.fy), 1.4 / m.fy)
        v.append(Verificacion(f"ρ ≥ ρmín ({nombre})", rho_min, rho, "-", rho >= rho_min, "C.10.5.1"))
        if sismico:
            v.append(Verificacion(f"ρ ≤ 0,025 ({nombre})", rho, RHO_MAX, "-", rho <= RHO_MAX, "C.21.3.4.3 / C.21.5.2.1"))
    if sismico:
        v.append(Verificacion("≥ 2 barras continuas arriba y abajo", 2, min(n_sup, n_inf), "barras", min(n_sup, n_inf) >= 2,
                              "C.21.3.4.3 / C.21.5.2.1"))
        if nivel == "DES":
            v.append(Verificacion("Luz libre ln ≥ 4d", 4 * d / 1000, dem.luz_libre_m, "m", dem.luz_libre_m * 1000 >= 4 * d,
                                  "C.21.5.1.2"))
        mn_s = _mn_nominal(n_sup * A1, b, d, m.fc, m.fy)[0]
        mn_i = _mn_nominal(n_inf * A1, b, d, m.fc, m.fy)[0]
        k1, k2 = RATIO_POS_NEG[nivel], RATIO_VANO[nivel]
        c1, c2 = ("C.21.3.4.4", "C.21.3.4.4") if nivel == "DMO" else ("C.21.5.2.2", "C.21.5.2.2")
        v.append(Verificacion(f"Mn⁺ ≥ {k1:.2f}·Mn⁻ en la cara", k1 * mn_s, mn_i, "kN·m", mn_i >= k1 * mn_s, c1))
        mayor = max(mn_s, mn_i)
        v.append(Verificacion(f"Mn en cualquier sección ≥ {k2:.2f}·Mn,máx", k2 * mayor, min(mn_s, mn_i), "kN·m",
                              min(mn_s, mn_i) >= k2 * mayor, c2))
        s_norma = min(d / 4, 8 * DIAMETRO_MM[dia], 24 * DIAMETRO_MM[est], 300.0)
        v.append(Verificacion("s confinamiento ≤ mín(d/4; 8db; 24dest; 300) en 2h", s_conf, s_norma, "mm", s_conf <= s_norma,
                              "C.21.5.3.2 / C.21.3.4.6"))
        fi = "C.21.5.4.1/.2" if nivel == "DES" else "C.21.3.3"
        nota = "Mpr=1,25fy con φ=1,0 (verificado en la notación C.2); φ cortante=0,75 (C.9.3.2.3)" if nivel == "DES" else "C.21.3.3(a)/(b) recuperado en el corpus (etapa 1); se usa Mn"
        s_cap = min(Av * m.fyt_cortante * d / s_conf / 1000, vs_max)
        phi_vn = PHI_CORTANTE * (vc_ext + s_cap)
        v.append(Verificacion("Cortante por capacidad φ(Vc+Vs) ≥ Ve (zona de confinamiento)", max(ve, dem.V_max), phi_vn, "kN",
                              phi_vn >= max(ve, dem.V_max), fi, nota))
        s_cap_c = min(Av * m.fyt_cortante * d / s_centro / 1000, vs_max)
        v_centro = max(dem.V_centro, ve - dem.w_grav * 2 * h / 1000)
        phi_vn_c = PHI_CORTANTE * (vc + s_cap_c)
        v.append(Verificacion("Cortante zona central φ(Vc+Vs) ≥ Vu", v_centro, phi_vn_c, "kN", phi_vn_c >= v_centro, "C.11.2.1.1 / C.11.4.7.2"))
        v.append(Verificacion("s zona central ≤ d/2", s_centro, d / 2, "mm", s_centro <= d / 2 + 1e-9, "C.21.3.4.8 / C.11.4.5.1"))
    else:
        vs_prov = min(Av * m.fyt_cortante * d / s_centro / 1000, vs_max)
        phi_vn = PHI_CORTANTE * (vc + vs_prov)
        v.append(Verificacion("Cortante φ(Vc+Vs) ≥ Vu", dem.V_max, phi_vn, "kN", phi_vn >= dem.V_max, "C.11.2.1.1 / C.11.4.7.2",
                              "Vs limitado a 0,66√f'c·b·d (C.11.4.7.9)"))
        vs_req = max(0.0, dem.V_max / PHI_CORTANTE - vc)
        s_max = min(d / 2, 600.0) if vs_req <= 0.33 * raiz * b * d / 1000 else min(d / 4, 300.0)
        v.append(Verificacion("Separación de estribos s ≤ s,máx", s_centro, s_max, "mm", s_centro <= s_max + 1e-9, "C.11.4.5.1"))
    return v
