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
"""
from __future__ import annotations

import math

import numpy as np
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

INCOGNITAS_MAX = 60000
DIVISIONES_MIN = 6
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
    permeabilidad_horizontal_m_s: float = Field(gt=0, le=1)
    permeabilidad_vertical_m_s: float = Field(gt=0, le=1)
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
    caudal_m3_s_m: float
    factor_forma: float = Field(description="q/(k·ΔH) con k = √(kx·kz): equivale a Nf/Nd de una red dibujada")
    carga_punta_m: float = Field(description="Carga total en la punta de la tablestaca (sobre la superficie)")
    gradiente_salida: float
    gradiente_critico: float
    factor_seguridad_sifonamiento: float
    exceso_carga_medio_prisma_m: float
    factor_seguridad_levantamiento: float
    caudal_entrada_m3_s_m: float
    caudal_bajo_punta_m3_s_m: float
    caudal_salida_m3_s_m: float
    residuo_masa: float
    residuo_laplace: float
    malla: str
    divisiones_usadas: int
    diferencia_malla_caudal: Optional[float] = Field(None, description="|q − q_malla_mitad|/q")
    diferencia_malla_gradiente: Optional[float] = Field(None, description="|i − i_malla_mitad|/i")
    pasos: tuple[str, ...]
    advertencias: tuple[str, ...]


def _resolver(s: SolicitudRedFlujo, nd_pedidas: int, minimo: int = 6) -> ResultadoRedFlujo:
    T, d = s.espesor_estrato_m, s.hincado_m
    area = (s.ancho_aguas_arriba_m + s.ancho_aguas_abajo_m) * T
    nd = min(nd_pedidas, int(d / math.sqrt(area / (INCOGNITAS_MAX * 0.95))))
    if nd < minimo:
        raise ValueError(f"Abstención: con este dominio solo caben {nd} celdas en el hincado (mínimo {minimo}); "
                         "reduzca los anchos laterales")
    dx = d / nd
    nl = max(1, round(s.ancho_aguas_arriba_m / dx))
    nr = max(1, round(s.ancho_aguas_abajo_m / dx))
    nb = max(6, round((T - d) / dx))               # filas bajo la punta (al menos 6 en el hueco), de (T − d)/nb
    nx, nz = nl + nr, nd + nb
    dzs = np.array([d / nd] * nd + [(T - d) / nb] * nb)   # la punta cae exactamente en la cara entre las filas nd−1 y nd
    kx, kz = s.permeabilidad_horizontal_m_s, s.permeabilidad_vertical_m_s
    # Celdas (i columna 0..nx-1, j fila 0..nz-1 desde la superficie); la tablestaca está entre las columnas nl-1 y nl,
    # en las filas 0..nd-1.
    N = nx * nz
    idx = lambda i, j: j * nx + i  # noqa: E731
    cxs = kx * dzs / dx                                    # conductancia horizontal de cada fila
    czs = kz * dx / ((dzs[:-1] + dzs[1:]) / 2)             # conductancia vertical entre filas j y j+1
    c_sup = kz * dx / (dzs[0] / 2)                          # de la primera fila a la superficie
    filas, cols, vals = [], [], []
    b = np.zeros(N)
    diag = np.zeros(N)
    bloqueo = nd
    for j in range(nz):
        for i in range(nx):
            p = idx(i, j)
            if i + 1 < nx and not (i == nl - 1 and j < bloqueo):
                q = idx(i + 1, j)
                c = cxs[j]
                filas += [p, q]; cols += [q, p]; vals += [-c, -c]
                diag[p] += c; diag[q] += c
            if j + 1 < nz:
                q = idx(i, j + 1)
                c = czs[j]
                filas += [p, q]; cols += [q, p]; vals += [-c, -c]
                diag[p] += c; diag[q] += c
            if j == 0:                            # superficie: carga impuesta a media celda
                diag[p] += c_sup
                b[p] += c_sup * (s.carga_aguas_arriba_m if i < nl else s.carga_aguas_abajo_m)
    filas += list(range(N)); cols += list(range(N)); vals += list(diag)
    K = coo_matrix((vals, (filas, cols)), shape=(N, N)).tocsr()
    h = spsolve(K, b)
    res_lap = float(np.abs(K @ h - b).max()) / max(float(np.abs(b).max()), 1e-30)
    H1, H2 = s.carga_aguas_arriba_m, s.carga_aguas_abajo_m
    hg = h.reshape(nz, nx)
    q_in = float(sum(c_sup * (H1 - hg[0, i]) for i in range(nl)))
    q_out = float(sum(c_sup * (hg[0, i] - H2) for i in range(nl, nx)))
    q_bajo = float(sum(cxs[j] * (hg[j, nl - 1] - hg[j, nl]) for j in range(bloqueo, nz)))
    res_masa = max(abs(q_in - q_out), abs(q_in - q_bajo)) / max(q_in, 1e-30)
    if res_masa > TOL_MASA or res_lap > 1e-8:
        raise ValueError(f"Abstención: la red de flujo no conserva la masa (residuo {res_masa:.2e}) o no satisface "
                         f"Laplace ({res_lap:.2e})")
    gw, gp = s.peso_especifico_agua_kn_m3, s.peso_especifico_saturado_kn_m3 - s.peso_especifico_agua_kn_m3
    ic = gp / gw
    # gradiente de salida: celda de superficie junto a la tablestaca, aguas abajo, entre su centro y la superficie
    i_sal = (hg[0, nl] - H2) / (dzs[0] / 2)
    # levantamiento: prisma de ancho d/2 y profundidad d aguas abajo; exceso de carga en su base (cara z = d)
    ancho = max(1, round(d / 2 / dx))
    base = [(hg[bloqueo - 1, i] * dzs[bloqueo] + hg[bloqueo, i] * dzs[bloqueo - 1]) / (dzs[bloqueo - 1] + dzs[bloqueo])
            for i in range(nl, min(nl + ancho, nx))]           # interpolada en la cara z = d
    ha = float(np.mean(base)) - H2
    fs_lev = gp * d / (gw * ha) if ha > 0 else math.inf
    punta = float((hg[bloqueo - 1, nl - 1] + hg[bloqueo - 1, nl] + hg[bloqueo, nl - 1] + hg[bloqueo, nl]) / 4)
    k_eq = math.sqrt(kx * kz)
    dH = H1 - H2
    adv = ["Volúmenes finitos: el gradiente de salida es el promedio sobre media celda junto a la tablestaca. La malla "
           "converge por debajo (q e i_salida bajos, FS altos): vea la diferencia con la malla de la mitad."]
    if nd < nd_pedidas:
        adv.append(f"Malla reducida a {nd} celdas en el hincado (pedidas {nd_pedidas}) para no pasar de "
                   f"{INCOGNITAS_MAX} incógnitas; con malla gruesa el caudal sale algo bajo (≈ 1,5 % con 12 celdas).")
    if min(s.ancho_aguas_arriba_m, s.ancho_aguas_abajo_m) < 2 * T:
        adv.append("Algún ancho lateral es menor que 2T: los bordes impermeables truncan la red y reducen el caudal "
                   "respecto a un dominio extenso.")
    pasos = (f"Malla {nx} × {nz} celdas: Δx = {dx:.4g} m; Δz = {dzs[0]:.4g} m sobre la punta y {dzs[-1]:.4g} m bajo ella; "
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
                             divisiones_usadas=nd, malla=f"{nx} × {nz} celdas, Δx = {dx:.4g} m, Δz = {dzs[0]:.4g}/{dzs[-1]:.4g} m", pasos=pasos,
                             advertencias=tuple(adv))


TOL_MALLA_AVISO = 0.03
TOL_MALLA_ABSTENCION = 0.10


def resolver_red_flujo(s: SolicitudRedFlujo) -> ResultadoRedFlujo:
    """Resuelve con la malla pedida y con la mitad de divisiones; informa la diferencia y se abstiene si pasa del 10 %."""
    fina = _resolver(s, s.divisiones_hincado)
    gruesa = _resolver(s, max(4, fina.divisiones_usadas // 2), minimo=4)       # malla de control
    dq = abs(fina.caudal_m3_s_m - gruesa.caudal_m3_s_m) / fina.caudal_m3_s_m
    di = abs(fina.gradiente_salida - gruesa.gradiente_salida) / fina.gradiente_salida
    if max(dq, di) > TOL_MALLA_ABSTENCION:
        raise ValueError(f"Abstención: la red no ha convergido (con la mitad de divisiones q cambia {dq:.1%} e i_salida "
                         f"{di:.1%}); aumente divisiones_hincado o reduzca los anchos")
    adv = list(fina.advertencias)
    if max(dq, di) > TOL_MALLA_AVISO:
        adv.append(f"Convergencia de malla moderada: con la mitad de divisiones q cambia {dq:.1%} e i_salida {di:.1%}; "
                   "el FS real es algo menor que el informado.")
    pasos = fina.pasos + (f"Malla de la mitad ({gruesa.divisiones_usadas} divisiones): Δq = {dq:.2%}, Δi_salida = {di:.2%}.",)
    return fina.model_copy(update=dict(diferencia_malla_caudal=dq, diferencia_malla_gradiente=di,
                                       advertencias=tuple(adv), pasos=pasos))
