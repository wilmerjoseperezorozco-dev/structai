"""Red de flujo 2D bajo una tablestaca (#1243 F2): Laplace en un estrato permeable sobre base impermeable.

Dominio: ancho B, espesor T del estrato permeable; tablestaca delgada e impermeable en x = xp, hincada d < T desde la
superficie. Contornos (cerrados): superficie aguas arriba (x < xp) con carga h = H1, superficie aguas abajo con
h = H2 (cargas medidas sobre la superficie del terreno), base y bordes laterales impermeables, y la tablestaca sin
paso de agua. kx·∂²h/∂x² + kz·∂²h/∂z² = 0 por volúmenes finitos (malla uniforme, conservativa), resuelto con
scipy.sparse.

Resultados: caudal por metro de ancho, gradiente de salida junto a la tablestaca, factores de seguridad al
sifonamiento (ic/i_salida) y al levantamiento de Terzaghi (prisma de d × d/2 aguas abajo: FS = γ′·d/(γw·ha), con ha el
exceso de carga medio en su base), y la carga en la punta.

Verificación independiente (#1245): conservación de masa. El caudal que entra por la superficie aguas arriba, el que
pasa bajo la punta de la tablestaca y el que sale aguas abajo deben ser iguales; y el residuo de la ecuación en los
nodos interiores, despreciable. Si no, el motor se abstiene.

Error de malla (#1325): la malla subestima siempre el caudal, el gradiente de salida y la carga en la base del prisma
(hasta 7 % con la punta cerca de la base), es decir, sobrestima los factores de seguridad. Por eso el resultado se
extrapola con dos mallas (Richardson, orden 1 por la singularidad de la punta) y se contrasta con la solución exacta por
transformación conforme para anchos laterales iguales. Con anchos distintos no hay solución cerrada: el caudal debe quedar
entre los exactos del ancho menor y del mayor (quitar terreno permeable nunca aumenta el caudal), pero el gradiente de
salida puede salirse de ese intervalo, así que se le suma MARGEN_MALLA. Lo mismo a la carga en la base del prisma.
El margen se midió contra una referencia sin malla (tests/referencia_modal.py) en 560 combinaciones de d/T (0,05 a 0,95),
anchos (0,3T a 6T, distintos) y kx/kz (0,2 a 30): en las 342 que no se abstienen, el gradiente y la carga del prisma quedan
entre 1,9 % y 4,2 % por encima del valor de referencia, nunca por debajo; el caudal, entre −0,12 % y +1,12 %.
"""
from __future__ import annotations

import math

import numpy as np
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.sparse import coo_matrix
from scipy.optimize import brentq
from scipy.sparse.linalg import spsolve
from scipy.special import ellipj, ellipk, ellipkm1

INCOGNITAS_MAX = 60000
TOL_MASA = 1e-6


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class SolicitudRedFlujo(_Modelo):
    espesor_estrato_m: float = Field(gt=0, le=100, description="T, hasta la base impermeable")
    ancho_aguas_arriba_m: float = Field(gt=0, le=500, description="Del borde izquierdo a la tablestaca")
    ancho_aguas_abajo_m: float = Field(gt=0, le=500)
    hincado_m: float = Field(gt=0, le=100, description="d, penetración de la tablestaca bajo la superficie")
    carga_aguas_arriba_m: float = Field(ge=0, le=100, description="H1: lámina de agua aguas arriba")
    carga_aguas_abajo_m: float = Field(ge=0, le=100, description="H2: lámina aguas abajo")
    # #1326: por debajo de 1e-15 m/s no hay suelo que medir (una arcilla compacta ronda 1e-11) y el producto kx·kz se anula
    permeabilidad_horizontal_m_s: float = Field(ge=1e-15, le=1)
    permeabilidad_vertical_m_s: float = Field(ge=1e-15, le=1)
    peso_especifico_saturado_kn_m3: float = Field(ge=9.7, le=30)
    peso_especifico_agua_kn_m3: float = Field(ge=9.7, le=10.2)
    divisiones_hincado: int = Field(20, ge=8, le=80, description="Celdas de malla en la longitud d")

    @model_validator(mode="after")
    def _geom(self):
        if self.hincado_m >= self.espesor_estrato_m:
            raise ValueError("Abstención: la tablestaca llega a la base impermeable; no hay flujo bajo ella (contorno cerrado)")
        if self.carga_aguas_arriba_m <= self.carga_aguas_abajo_m:
            raise ValueError("La carga aguas arriba debe superar a la de aguas abajo (si no, invierta el modelo)")
        if self.peso_especifico_saturado_kn_m3 <= self.peso_especifico_agua_kn_m3:
            raise ValueError("γsat debe superar a γw")
        return self


class ResultadoRedFlujo(_Modelo):
    caudal_m3_s_m: float = Field(description="Corregido por error de malla (nunca menor que el de la malla)")
    factor_forma: float = Field(description="q/(k·ΔH) con k = √(kx·kz): equivale a Nf/Nd de una red dibujada")
    carga_punta_m: float = Field(description="Carga total en la punta de la tablestaca (sobre la superficie)")
    gradiente_salida: float = Field(description="Junto a la tablestaca, corregido por error de malla")
    gradiente_critico: float
    factor_seguridad_sifonamiento: float
    exceso_carga_medio_prisma_m: Optional[float] = Field(
        description="Prisma de ancho d/2 y alto d; null si aguas abajo se modeló menos de d/2 (#1243)")
    factor_seguridad_levantamiento: Optional[float] = Field(description="null si el prisma no cabe en el modelo")
    caudal_entrada_m3_s_m: float = Field(description="Balance en la malla fina, sin corregir")
    caudal_bajo_punta_m3_s_m: float
    caudal_salida_m3_s_m: float
    residuo_masa: float
    residuo_laplace: float
    malla: str
    divisiones_usadas: int
    diferencia_malla_caudal: Optional[float] = Field(None, description="|q − q_malla_mitad|/q")
    diferencia_malla_gradiente: Optional[float] = Field(None, description="|i − i_malla_mitad|/i")
    gradiente_salida_malla: Optional[float] = Field(None, description="El de la malla fina, sin corregir")
    gradiente_salida_exacto: Optional[float] = Field(None, description="Transformación conforme; solo con anchos iguales")
    diferencia_con_exacta: Optional[float] = Field(
        None, description="Desvío relativo de lo extrapolado: de q e i con anchos iguales; solo de q con anchos distintos")
    pasos: tuple[str, ...]
    advertencias: tuple[str, ...]


def _malla(s: SolicitudRedFlujo) -> tuple[int, int, int, int]:
    """(nd, nl, nr, nb): celdas en el hincado, a cada lado y bajo la punta. Todas pares, para que la malla de control sea
    exactamente la mitad: sin eso, el redondeo de los anchos contamina la extrapolación (#1325)."""
    T, d = s.espesor_estrato_m, s.hincado_m
    area = (s.ancho_aguas_arriba_m + s.ancho_aguas_abajo_m) * T
    caben = int(d / math.sqrt(area / (INCOGNITAS_MAX * 0.95)))
    nd = 2 * (min(s.divisiones_hincado + s.divisiones_hincado % 2, caben) // 2)
    if nd < 8:
        raise ValueError(f"Abstención: con este dominio solo caben {caben} celdas en el hincado (mínimo 8); "
                         "reduzca los anchos laterales")
    par = lambda largo, minimo: 2 * max(minimo, round(largo * nd / d / 2))  # noqa: E731
    return nd, par(s.ancho_aguas_arriba_m, 2), par(s.ancho_aguas_abajo_m, 2), par(T - d, 4)


def _resolver(s: SolicitudRedFlujo, malla: tuple[int, int, int, int]) -> ResultadoRedFlujo:
    T, d = s.espesor_estrato_m, s.hincado_m
    nd, nl, nr, nb = malla
    nx, nz = nl + nr, nd + nb
    dxs = np.array([s.ancho_aguas_arriba_m / nl] * nl + [s.ancho_aguas_abajo_m / nr] * nr)   # anchos exactos
    dzs = np.array([d / nd] * nd + [(T - d) / nb] * nb)   # la punta cae exactamente en la cara entre las filas nd−1 y nd
    kx, kz = s.permeabilidad_horizontal_m_s, s.permeabilidad_vertical_m_s
    # Celdas (i columna 0..nx-1, j fila 0..nz-1 desde la superficie); la tablestaca está entre las columnas nl-1 y nl,
    # en las filas 0..nd-1.
    N = nx * nz
    idx = lambda i, j: j * nx + i  # noqa: E731
    cx = lambda i, j: kx * dzs[j] / ((dxs[i] + dxs[i + 1]) / 2)  # noqa: E731   conductancia entre columnas i e i+1
    czs = kz / ((dzs[:-1] + dzs[1:]) / 2)                  # conductancia vertical por unidad de ancho entre filas j y j+1
    c_sup = kz * dxs / (dzs[0] / 2)                         # de la primera fila a la superficie
    filas, cols, vals = [], [], []
    b = np.zeros(N)
    diag = np.zeros(N)
    bloqueo = nd
    for j in range(nz):
        for i in range(nx):
            p = idx(i, j)
            if i + 1 < nx and not (i == nl - 1 and j < bloqueo):
                q = idx(i + 1, j)
                c = cx(i, j)
                filas += [p, q]; cols += [q, p]; vals += [-c, -c]
                diag[p] += c; diag[q] += c
            if j + 1 < nz:
                q = idx(i, j + 1)
                c = czs[j] * dxs[i]
                filas += [p, q]; cols += [q, p]; vals += [-c, -c]
                diag[p] += c; diag[q] += c
            if j == 0:                            # superficie: carga impuesta a media celda
                diag[p] += c_sup[i]
                b[p] += c_sup[i] * (s.carga_aguas_arriba_m if i < nl else s.carga_aguas_abajo_m)
    filas += list(range(N)); cols += list(range(N)); vals += list(diag)
    K = coo_matrix((vals, (filas, cols)), shape=(N, N)).tocsr()
    h = spsolve(K, b)
    res_lap = float(np.abs(K @ h - b).max()) / max(float(np.abs(b).max()), 1e-30)
    H1, H2 = s.carga_aguas_arriba_m, s.carga_aguas_abajo_m
    hg = h.reshape(nz, nx)
    q_in = float(sum(c_sup[i] * (H1 - hg[0, i]) for i in range(nl)))
    q_out = float(sum(c_sup[i] * (hg[0, i] - H2) for i in range(nl, nx)))
    q_bajo = float(sum(cx(nl - 1, j) * (hg[j, nl - 1] - hg[j, nl]) for j in range(bloqueo, nz)))
    res_masa = max(abs(q_in - q_out), abs(q_in - q_bajo)) / max(q_in, 1e-30)
    if res_masa > TOL_MASA or res_lap > 1e-8:
        raise ValueError(f"Abstención: la red de flujo no conserva la masa (residuo {res_masa:.2e}) o no satisface "
                         f"Laplace ({res_lap:.2e})")
    gw, gp = s.peso_especifico_agua_kn_m3, s.peso_especifico_saturado_kn_m3 - s.peso_especifico_agua_kn_m3
    ic = gp / gw
    # gradiente de salida: celda de superficie junto a la tablestaca, aguas abajo, entre su centro y la superficie
    i_sal = (hg[0, nl] - H2) / (dzs[0] / 2)
    # levantamiento: prisma de ancho d/2 y profundidad d aguas abajo; exceso de carga en su base (cara z = d)
    # con celdas fraccionarias: d/2 no siempre es un número entero de celdas
    nb2 = d / 2 / dxs[nl]
    peso = [min(1.0, nb2 - i) for i in range(min(math.ceil(nb2 - 1e-9), nr))]
    base = [(hg[bloqueo - 1, nl + i] * dzs[bloqueo] + hg[bloqueo, nl + i] * dzs[bloqueo - 1])
            / (dzs[bloqueo - 1] + dzs[bloqueo]) for i in range(len(peso))]           # interpolada en la cara z = d
    ha = float(np.average(base, weights=peso)) - H2
    fs_lev = gp * d / (gw * ha) if ha > 0 else math.inf
    punta = float((hg[bloqueo - 1, nl - 1] + hg[bloqueo - 1, nl] + hg[bloqueo, nl - 1] + hg[bloqueo, nl]) / 4)
    k_eq = math.sqrt(kx) * math.sqrt(kz)
    dH = H1 - H2
    adv = []
    if nd < s.divisiones_hincado:
        adv.append(f"Malla reducida a {nd} celdas en el hincado (pedidas {s.divisiones_hincado}) para no pasar de "
                   f"{INCOGNITAS_MAX} incógnitas; la corrección por malla es mayor.")
    if min(s.ancho_aguas_arriba_m, s.ancho_aguas_abajo_m) < 2 * T:
        adv.append("Algún ancho lateral es menor que 2T: los bordes impermeables truncan la red y reducen el caudal "
                   "respecto a un dominio extenso.")
    pasos = (f"Malla {nx} × {nz} celdas: Δx = {dxs[0]:.4g} y {dxs[-1]:.4g} m; Δz = {dzs[0]:.4g} m sobre la punta y {dzs[-1]:.4g} m bajo ella; "
             f"tablestaca entre las columnas {nl - 1} y {nl} en {bloqueo} filas.",
             "kx·∂²h/∂x² + kz·∂²h/∂z² = 0 por volúmenes finitos; h = H1 y H2 en la superficie; base, bordes y "
             "tablestaca impermeables.",
             f"q = {q_in:.4e} m³/s/m (entrada), {q_bajo:.4e} (bajo la punta), {q_out:.4e} (salida); residuo "
             f"{res_masa:.1e}.",
             f"Factor de forma q/(k·ΔH) = {q_in / (k_eq * dH):.4g} (≈ Nf/Nd).",
             f"i_salida = {i_sal:.4g}, ic = γ′/γw = {ic:.4g}, FS = {ic / i_sal:.3g}.",
             f"Levantamiento (Terzaghi): ha = {ha:.4g} m, FS = γ′·d/(γw·ha) = {fs_lev:.3g}.")
    return ResultadoRedFlujo(caudal_m3_s_m=q_in, factor_forma=q_in / (k_eq * dH), carga_punta_m=punta,
                             gradiente_salida=i_sal, gradiente_critico=ic, factor_seguridad_sifonamiento=ic / i_sal,
                             exceso_carga_medio_prisma_m=ha, factor_seguridad_levantamiento=fs_lev,
                             caudal_entrada_m3_s_m=q_in, caudal_bajo_punta_m3_s_m=q_bajo, caudal_salida_m3_s_m=q_out,
                             residuo_masa=res_masa, residuo_laplace=res_lap,
                             divisiones_usadas=nd, malla=f"{nx} × {nz} celdas, Δx = {dxs[0]:.4g}/{dxs[-1]:.4g} m, Δz = {dzs[0]:.4g}/{dzs[-1]:.4g} m", pasos=pasos,
                             advertencias=tuple(adv))


TOL_MALLA_AVISO = 0.03
TOL_MALLA_ABSTENCION = 0.10
TOL_EXACTA = 0.03
MARGEN_MALLA = 0.03        # sobre lo extrapolado sin solución exacta; medido en test_red_flujo_referencia_1325.py


def exacta_simetrica(T: float, d: float, B: float, kx: float, kz: float) -> Optional[tuple[float, float]]:
    """(q/(k·ΔH), i_salida/ΔH) exactos con ancho B a cada lado, por transformación conforme.

    Con x′ = x·√(kz/kx) el medio es isótropo. El rectángulo |x′| < B′, 0 < z < T va al semiplano con s = sn(K·Z/B′),
    K′/K = T/B′ (s = tanh(πZ/2T) si B′ ≫ T): la superficie queda en |s| < 1 y la tablestaca, de 0 a i·a, con
    a = sc(K·d/B′ | 1 − m). Con r = √(s² + a²) la tablestaca se abre sobre |r| < a y la superficie va de a a b = √(1 + a²):
    ΔH = 2C·K(a/b)/b. De ahí q/(k·ΔH) = K(1/b)/(2K(a/b)) e i/ΔH = b·s′(0)/(2a·K(a/b)). Con T → ∞, i → ΔH/(πd).
    Devuelve None si el dominio es tan angosto que las funciones elípticas pierden precisión."""
    Bp = B * math.sqrt(kz / kx)
    if Bp / T < 0.15:
        return None
    if Bp / T > 5:                                          # error < 1e-6 frente al dominio infinito
        a, ds = math.tan(math.pi * d / (2 * T)), math.pi / (2 * T)
    else:
        m = brentq(lambda x: ellipkm1(x) / ellipk(x) - T / Bp, 1e-300, 1 - 1e-15)
        K = float(ellipk(m))
        sn, cn, _, _ = ellipj(K * d / Bp, 1 - m)
        a, ds = float(sn / cn), K / Bp
    b = math.hypot(1.0, a)
    Kk = float(ellipkm1(1 / (b * b)))                       # K(a/b), con 1 − k² = 1/b²
    return float(ellipk(1 / (b * b))) / (2 * Kk), b * ds / (2 * a * Kk)


def _desvio(x: float, lo: float, hi: float) -> float:
    return max((lo - x) / lo, (x - hi) / hi, 0.0)


def resolver_red_flujo(s: SolicitudRedFlujo) -> ResultadoRedFlujo:
    """Resuelve con la malla pedida y con la mitad, extrapola, y contrasta con la solución exacta."""
    malla = _malla(s)
    fina, gruesa = _resolver(s, malla), _resolver(s, tuple(n // 2 for n in malla))
    dq = abs(fina.caudal_m3_s_m - gruesa.caudal_m3_s_m) / fina.caudal_m3_s_m
    di = abs(fina.gradiente_salida - gruesa.gradiente_salida) / fina.gradiente_salida
    if max(dq, di) > TOL_MALLA_ABSTENCION:
        raise ValueError(f"Abstención: la red no ha convergido (con la mitad de divisiones q cambia {dq:.1%} e i_salida "
                         f"{di:.1%}); aumente divisiones_hincado o reduzca los anchos")

    def extrapolar(a: float, b: float) -> float:          # Richardson de orden 1 con la mitad exacta
        return 2 * a - b

    k_eq = math.sqrt(s.permeabilidad_horizontal_m_s) * math.sqrt(s.permeabilidad_vertical_m_s)
    dH = s.carga_aguas_arriba_m - s.carga_aguas_abajo_m
    q_ex = extrapolar(fina.caudal_m3_s_m, gruesa.caudal_m3_s_m)
    i_ex = extrapolar(fina.gradiente_salida, gruesa.gradiente_salida)
    ha_ex = extrapolar(fina.exceso_carga_medio_prisma_m, gruesa.exceso_carga_medio_prisma_m)

    anchos = sorted((s.ancho_aguas_arriba_m, s.ancho_aguas_abajo_m))
    ref = [exacta_simetrica(s.espesor_estrato_m, s.hincado_m, B, s.permeabilidad_horizontal_m_s,
                            s.permeabilidad_vertical_m_s) for B in anchos]
    if None in ref:
        raise ValueError("Abstención: el ancho lateral es muy pequeño frente al espesor (en la escala √(kz/kx)) y el error de "
                         "la malla no se puede contrastar; amplíe los anchos del modelo")
    iguales = anchos[1] - anchos[0] <= 1e-9 * anchos[1]
    qs = sorted(r[0] * k_eq * dH for r in ref)
    i_exacto = ref[0][1] * dH if iguales else None
    desvio = max((qs[0] - q_ex) / qs[0], (q_ex - qs[1]) / qs[1], 0.0)
    if iguales:
        desvio = max(desvio, abs(i_ex - i_exacto) / i_exacto)
    if desvio > TOL_EXACTA:
        raise ValueError(f"Abstención: la red extrapolada se aparta {desvio:.1%} de la solución exacta; aumente "
                         "divisiones_hincado o reduzca los anchos")
    adv = list(fina.advertencias)
    # lado seguro: nunca por debajo de la malla, de la extrapolación ni de la exacta
    q = max(fina.caudal_m3_s_m, q_ex, qs[0])
    i = max(fina.gradiente_salida, i_ex) * (1 + MARGEN_MALLA) if i_exacto is None else max(i_ex, i_exacto)
    ha = max(fina.exceso_carga_medio_prisma_m, ha_ex) * (1 + MARGEN_MALLA)
    if iguales:
        paso_ref = f"Solución exacta por transformación conforme: q = {qs[0]:.4e}, i = {i_exacto:.4g}; desvío {desvio:.2%}."
    else:
        paso_ref = (f"Anchos distintos: el caudal queda entre los exactos de los dos anchos ({qs[0]:.4e} a {qs[1]:.4e}); al "
                    f"gradiente se le suma un margen de {MARGEN_MALLA:.0%} por no tener solución exacta.")
    gw = s.peso_especifico_agua_kn_m3
    gp = s.peso_especifico_saturado_kn_m3 - gw
    fs_s, fs_l = fina.gradiente_critico / i, gp * s.hincado_m / (gw * ha)
    if max(dq, di) > TOL_MALLA_AVISO:
        adv.append(f"Corrección de malla apreciable: con la mitad de divisiones q cambia {dq:.1%} e i_salida {di:.1%}. Con "
                   "más divisiones_hincado la corrección baja.")
    pasos = fina.pasos + (
        f"Malla de la mitad ({gruesa.divisiones_usadas} divisiones): Δq = {dq:.2%}, Δi_salida = {di:.2%}.", paso_ref,
        f"Corregido por malla (lado seguro): q = {q:.4e} m³/s/m, i_salida = {i:.4g}, ha = {ha:.4g} m (con margen de {MARGEN_MALLA:.0%}); FS al sifonamiento = "
        f"{fs_s:.3g}, al levantamiento = {fs_l:.3g}.")
    if s.ancho_aguas_abajo_m < s.hincado_m / 2 * (1 - 1e-9):        # #1243: la franja modelada es más angosta que el prisma
        ha = fs_l = None
        falta = (f"El prisma de levantamiento mide d/2 = {s.hincado_m / 2:g} m de ancho y aguas abajo solo se modelaron "
                 f"{s.ancho_aguas_abajo_m:g} m: no se entrega factor de seguridad al levantamiento. Amplíe ancho_aguas_abajo_m, o revise "
                 "el fondo completo si la excavación es así de angosta.")
        adv.append(falta)
        pasos = pasos[:-1] + (f"Corregido por malla (lado seguro): q = {q:.4e} m³/s/m, i_salida = {i:.4g}; FS al sifonamiento = {fs_s:.3g}.",
                              falta)
    return fina.model_copy(update=dict(
        caudal_m3_s_m=q, factor_forma=q / (k_eq * dH), gradiente_salida=i, factor_seguridad_sifonamiento=fs_s,
        exceso_carga_medio_prisma_m=ha, factor_seguridad_levantamiento=fs_l, diferencia_malla_caudal=dq,
        diferencia_malla_gradiente=di, gradiente_salida_malla=fina.gradiente_salida, gradiente_salida_exacto=i_exacto,
        diferencia_con_exacta=desvio, advertencias=tuple(adv), pasos=pasos))
