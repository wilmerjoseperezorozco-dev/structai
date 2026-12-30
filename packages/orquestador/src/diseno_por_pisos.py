"""Secciones distintas por piso: asignación óptima vigas+columnas por MILP con verificación exacta.

Problema: elegir para cada piso j una sección (columna cuadrada c, viga b×h) de una biblioteca, minimizando el costo APU total,
sujeto a deriva (A.6.4), estabilidad (Q), diseño completo de vigas y columnas por piso, columna fuerte–viga débil entre pisos
y reglas constructivas (la columna no crece hacia arriba; máximo de secciones distintas de columna y de viga).

Por qué no es un MILP "puro": la rigidez de un piso depende de los vecinos, así que la deriva no es separable. Se resuelve así:
  1. Biblioteca: cada sección candidata se analiza y diseña como pórtico UNIFORME (ruta escalar de referencia, `Portico.resolver`),
     lo que da, por piso, su costo.
  2. MILP (scipy/HiGHS): x[j,s] binaria; un candidato por piso; deriva de cada piso linealizada alrededor de la mejor asignación
     verificada, con el efecto de cambiar la sección de CUALQUIER piso (#1574); columna no creciente; tope de secciones
     distintas; cortes que excluyen asignaciones ya evaluadas. Si ningún uniforme cumple, se linealiza alrededor del de menor
     deriva.
  3. Verificación EXACTA de la asignación: primero la deriva (un análisis lateral) y, si cumple, análisis matricial del pórtico
     real con secciones por piso y diseño por piso de arriba hacia abajo, con la columna fuerte–viga débil contra la columna
     superior real. Lo medido corrige la linealización; si mejora, se vuelve a linealizar alrededor de lo hallado.
  El resultado es la mejor asignación VERIFICADA entre las exploradas; no se afirma optimalidad global (la deriva
  del MILP es una linealización). El ahorro se mide contra el mejor pórtico uniforme de la MISMA biblioteca.

Supuestos adicionales: ancho de nudo para la cara de la viga = menor de las dos columnas adyacentes (conservador en momento);
ΣMnb de los vigas del piso j contra la columna j y la columna j+1; el nudo de la base (cimentación) no se verifica.
"""
from __future__ import annotations

import dataclasses
import itertools
import math
import time
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from scipy.optimize import LinearConstraint, Bounds, milp
from scipy.sparse import coo_matrix

from . import diseno_integral as _di
from . import diseno_portico as _dp
from . import cartilla_portico as _cart
from . import grilla_vectorizada as _gv
from . import segundo_orden as _so
from . import sismo_portico as _sp
from .diseno_inverso import FC_MPA_POR_CALIDAD

_col, _dv, _viga, _cant, _cb, _pt = _di._col, _di._dv, _di._viga, _di._cant, _di._cb, _di._pt

COLUMNAS_MM = (400, 500, 600, 700)
BASES_MM = (250.0, 300.0, 350.0)
ALTURAS_MM = (500.0, 600.0, 700.0, 800.0)
Q_MAX = _di.Q_MAX
MAX_ITER = 400
LIMITE_TIEMPO_S = 60.0          # tope de la búsqueda MILP+verificación; si se agota se devuelve el mejor verificado y se avisa
# Presupuesto de TRABAJO (#1268): la búsqueda se corta por trabajo hecho, no por reloj, para que la misma solicitud dé la misma
# respuesta en cualquier máquina (#1246). Unidad = un análisis solo lateral (caso E) del pórtico; una evaluación completa
# (D, L, E y diseño de cada piso) cuesta PESO_EVALUACION unidades (medido: ~0,46 s frente a ~0,03 s en el caso de #1264).
PESO_EVALUACION = 15
# Resolver el MILP también cuesta y crece con los pisos: se cobra n unidades (2n con topes de secciones distintas) para que el
# presupuesto acote el tiempo (#1574). Aproximado: medido entre 0,1 y 1 s por MILP.
# Con la deriva dentro, el MILP se corta por brecha y por nodos (determinista), no por reloj: la deriva ya es aproximada y
# demostrar el último 0,1 % llegó a costar minutos (#1574). Clave: ¿se minimiza el exceso de deriva?
LIMITES_MILP = {False: {"mip_rel_gap": 2e-3, "node_limit": 300}, True: {"mip_rel_gap": 0.3, "node_limit": 1}}
MAX_BUSCAR_PARTIDA = 10         # intentos de hallar un primer diseño minimizando la deriva; después se abstiene
FALLOS_PARA_RELINEALIZAR = 12   # sin ningún diseño que cumpla, tras estos fallos se linealiza alrededor del de menor deriva
RESERVA_EVALUACIONES = 8        # solo se vuelve a linealizar si después alcanza para evaluar al menos estas asignaciones
PISO_TOLERANCIA = 0.03          # tolerancia mínima de la cota aun con costos calibrados
TOLERANCIA_COTA = 0.05          # el costo del MILP viene de pórticos uniformes: puede sobreestimar el real hasta ~esta fracción

SUPUESTOS = (
    "Cada piso tiene su propia sección de columna cuadrada y de viga; dentro del piso todas iguales.",
    "El MILP usa la deriva de cada piso linealizada alrededor de la mejor asignación verificada y la corrige con lo medido en cada verificación; el resultado es la mejor asignación verificada, no un óptimo global demostrado.",
    "Verificación exacta con análisis matricial del pórtico real; diseño por piso de arriba hacia abajo, la columna fuerte–viga débil se verifica contra la columna superior ya diseñada. El nudo de la base no se verifica.",
    "Cara de la viga: ancho de nudo = menor de las dos columnas adyacentes (conservador en momento).",
    "Nudo DES de la cabeza del piso j (#418) con la columna del piso j: cortante (C.21.7.4.1) y refuerzo transversal "
    "(C.21.7.3.1) con el estribo de esa columna y la altura de la viga del piso j. En DMO, el refuerzo transversal del nudo "
    "(C.11.10.2) y, en DES y DMO, el anclaje con gancho de la viga del piso j en el nudo exterior (C.21.7.5.1 / C.12.5, #516).",
) + _di.SUPUESTOS[2:]


# Causas de descarte de una viga candidata en el diseño del piso (#1300); el diagnóstico las lee del motivo
RECHAZO_ANCLAJE = "anclaje de la viga en el nudo exterior (C.21.7.5.1 / C.12.5)"
RECHAZO_NUDO_CORTANTE = "cortante del nudo (C.21.7.4.1)"
RECHAZO_COLUMNA = "columna (flexocompresión o columna fuerte–viga débil, C.21.6.2)"
RECHAZO_NUDO_REFUERZO = "refuerzo transversal del nudo (C.21.7.3 / C.11.10.2)"
RECHAZO_TRASLAPO = "traslapo de la columna fuera de la mitad central (C.21.6.3.2)"


def traslapo_columna_cabe(cap: str, dc, c: float, arriba, c_arriba: Optional[float], hp_arriba_mm: Optional[float],
                          hp_mm: float, primer_piso: bool, recubrimiento_mm: float, fc: float, fy: float) -> bool:
    """C.21.6.3.2 dentro del diseño (#1300): en DES el traslapo de las barras de la columna va en la mitad central del
    piso. Se exige que quepa el traslapo con la columna de arriba (en la mitad central del piso de arriba) y, en el primer
    piso, el del arranque (en la mitad central del primer piso). Mismo cálculo que la cartilla: C.12.15.3 y la fila de
    C.12.2.2 demostrada con la geometría."""
    if cap != "DES":
        return True
    if arriba is not None and hp_arriba_mm is not None:
        cond = _cart.condiciones_ld_columna((dc, arriba), (c, c_arriba), recubrimiento_mm)
        if _cart._traslapo_mm((dc.dia, arriba.dia), fc, fy, cond.buenas) > hp_arriba_mm / 2.0 + 1e-9:
            return False
    if primer_piso:
        cond = _cart.condiciones_ld_columna((dc,), (c,), recubrimiento_mm)
        if _cart._traslapo_mm((dc.dia,), fc, fy, cond.buenas) > hp_mm / 2.0 + 1e-9:
            return False
    return True


@dataclass(frozen=True)
class Seccion:
    c: float
    b: float
    h: float


@dataclass(frozen=True)
class ResultadoPiso:
    piso: int
    seccion: Seccion
    viga: object
    columna: object
    costo_viga: float
    costo_columna: float
    deriva: float
    cortante_diseno_kn: float
    q: float
    razon_scwb: float
    motivo: str = ""
    juegos_nudo: int = 0                 # juegos de estribo en el nudo de la cabeza del piso (DES C.21.7.3 #418; DMO C.11.10.2 #516)

    @property
    def costo(self) -> float:
        return self.costo_viga + self.costo_columna

    @property
    def factible(self) -> bool:
        return not self.motivo


@dataclass(frozen=True)
class Evaluacion:
    pisos: tuple[ResultadoPiso, ...]
    deriva_ok: bool
    basal: Optional[dict] = None

    @property
    def factible(self) -> bool:
        return self.deriva_ok and all(x.factible for x in self.pisos)

    @property
    def costo(self) -> float:
        return sum(x.costo for x in self.pisos)

    @property
    def asignacion(self) -> tuple[Seccion, ...]:
        return tuple(x.seccion for x in self.pisos)


@dataclass(frozen=True)
class InformePisos:
    capacidad: str
    sismo: Optional[dict]
    optimo: Optional[Evaluacion]
    uniforme: Optional[Evaluacion]
    ahorro_pct: Optional[float]
    biblioteca: int
    iteraciones: tuple[dict, ...]
    diagnostico: dict
    supuestos: tuple[str, ...] = field(default_factory=lambda: SUPUESTOS)


# --------------------------------------------------------------------- modelo por pisos
def _pesos(p: _dp.ProyectoPortico, asign: tuple[Seccion, ...], nx: int) -> tuple[float, ...]:
    n = len(asign)
    viva = _dp.viva_sismica_kn_m(p)                       # 0,25·L en depósitos o bodegas (#709); antes se omitía aquí (#1352)
    vigas = [(p.carga_muerta_kn_m + viva + _dp.PESO_UNIT_KN_M3 * s.b / 1000 * s.h / 1000) * sum(p.luces_m) for s in asign]
    col = [_dp.PESO_UNIT_KN_M3 * (s.c / 1000) ** 2 * p.alturas_piso_m[j] * nx for j, s in enumerate(asign)]
    return tuple(vigas[i] + 0.5 * col[i] + (0.5 * col[i + 1] if i + 1 < n else 0.0) for i in range(n))


def _modelo_pisos(p: _dp.ProyectoPortico, asign: tuple[Seccion, ...]):
    Ec = 4700.0 * math.sqrt(FC_MPA_POR_CALIDAD[p.calidad_concreto]) * 1000.0
    nx, ny = len(p.luces_m) + 1, len(p.alturas_piso_m) + 1
    xs = [0.0]
    for L in p.luces_m:
        xs.append(xs[-1] + L)
    ys = [0.0]
    for H in p.alturas_piso_m:
        ys.append(ys[-1] + H)
    nodos = [_pt.Nodo(xs[i], ys[j]) for j in range(ny) for i in range(nx)]
    nid = lambda i, j: j * nx + i
    elementos, vigas_p = [], []
    for j in range(ny - 1):
        c = asign[j].c / 1000
        for i in range(nx):
            elementos.append(_pt.Elemento(nid(i, j), nid(i, j + 1), Ec, c * c, _dp.FACTOR_I_COLUMNA * c**4 / 12))
    for j in range(1, ny):
        s = asign[j - 1]
        lista = []
        for i in range(nx - 1):
            lista.append(len(elementos))
            elementos.append(_pt.Elemento(nid(i, j), nid(i + 1, j), Ec, s.b * s.h / 1e6,
                                          _dp.FACTOR_I_VIGA * (s.b / 1000) * (s.h / 1000) ** 3 / 12))
        vigas_p.append(lista)
    apoyos = {nid(i, 0): (True, True, True) for i in range(nx)}
    w_pp = [_dp.PESO_UNIT_KN_M3 * s.b / 1000 * s.h / 1000 for s in asign]
    return _pt.Portico(nodos, elementos, apoyos), vigas_p, w_pp, nid, nx, ny


def _k_piso(p, asign, j: int, nx: int, fc: float) -> float:
    """k·ℓu del entrepiso j (m): k de Jackson–Moreland, pórtico desplazable, base empotrada ψ=1, rigideces agrietadas."""
    ec = 4700.0 * math.sqrt(fc) * 1e6
    n = len(asign)
    sc = lambda m: ec * _dp.FACTOR_I_COLUMNA * (asign[m].c / 1000) ** 4 / 12 / p.alturas_piso_m[m]
    sb = lambda m, L: ec * _dp.FACTOR_I_VIGA * (asign[m].b / 1000) * (asign[m].h / 1000) ** 3 / 12 / L
    lu = p.alturas_piso_m[j] - asign[j].h / 1000
    mejor = 0.0
    for i in range(nx):
        adj = ([p.luces_m[i - 1]] if i > 0 else []) + ([p.luces_m[i]] if i < nx - 1 else [])
        sb_top = sum(sb(j, L) for L in adj)
        psi_top = (sc(j) + (sc(j + 1) if j + 1 < n else 0.0)) / sb_top
        psi_bot = 1.0 if j == 0 else (sc(j - 1) + sc(j)) / sum(sb(j - 1, L) for L in adj)
        pm = 0.5 * (psi_top + psi_bot)
        k = (20 - pm) / 20 * math.sqrt(1 + pm) if pm < 2 else 0.9 * math.sqrt(1 + pm)
        mejor = max(mejor, max(k, 1.0) * lu)
    return mejor


def _demanda_columna_piso(p, asign, f, fe, ux, nx, j: int, mat, con_sismo: bool):
    """DemandaColumna del entrepiso j (columnas del piso j y nudos de su cabeza). f: (columnas, 6, casos). → (dem, q) o (None, q)."""
    n = len(asign)
    _nom, C = _gv._combos(_cb.COMBINACIONES_NSR10, con_sismo)
    nc = f.shape[2]
    Cc = C[:, :nc]
    ic = [j * nx + i for i in range(nx)]
    fj = f[ic]
    comb = np.einsum("kc,nac->kna", Cc, fj)
    P = comb[:, :, 0]
    Mns = np.einsum("kc,nac->kna", Cc[:, :2], fj[:, :, :2])[:, :, [2, 5]]
    delta_s, q = 1.0, 0.0
    if con_sismo:
        gravedad = float((1.2 * fj[:, 0, 0] + 1.0 * fj[:, 0, 1]).sum())
        vus = float(sum(fe[j:]))
        ux0 = [0.0] + list(ux)
        dlt = abs(ux0[j + 1] - ux0[j])
        q = gravedad * dlt / (vus * p.alturas_piso_m[j]) if vus > 0 else 0.0
        if q > Q_MAX:
            return None, q
        if q > _col.Q_SIN_AMPLIFICAR:
            delta_s = 1.0 / (1.0 - q)
        Ms = np.einsum("k,na->kna", Cc[:, 2], fj[:, [2, 5], 2])
        Vs = np.einsum("k,n->kn", Cc[:, 2], fj[:, 1, 2])
    else:
        Ms, Vs = np.zeros_like(Mns), np.zeros_like(P)
    V_ns = np.einsum("kc,nc->kn", Cc[:, :2], fj[:, 1, :2])
    es_e = (np.abs(Cc[:, 2]) > 0) if nc == 3 else np.zeros(len(Cc), dtype=bool)
    nudos = []
    if es_e.any():
        P_up = np.einsum("kc,nc->kn", Cc, f[[(j + 1) * nx + i for i in range(nx)], 0, :]) if j + 1 < n else None
        for i in range(nx):
            nudos.append((0 < i < nx - 1, P[es_e, i], P_up[es_e, i] if P_up is not None else None))
    gD, gL = float(np.abs(fj[:, 0, 0]).sum()), float(np.abs(fj[:, 0, 1]).sum())
    beta = _col.beta_dns_por_combinacion(Cc[:, 0], gD, Cc[:, 0] * gD + Cc[:, 1] * gL, P.shape[1])
    lu = p.alturas_piso_m[j] - asign[j].h / 1000
    dem = _col.DemandaColumna(
        P=P.ravel(), M_ns=Mns.reshape(-1, 2), M_s=Ms.reshape(-1, 2), V=float(np.abs(V_ns + delta_s * Vs).max()),
        V_sismo=float(np.abs(delta_s * Vs).max()), delta_s=delta_s, k_lu_max_m=_k_piso(p, asign, j, nx, mat.fc),
        lu_min_m=lu, lu_max_m=lu, beta_dns=beta, nudos=tuple(nudos), P_sismo=P[es_e].ravel() if es_e.any() else None,
        pu_max_por_columna=P.max(axis=0))                                       # alcance C.21.3.2 / C.21.6.1 (#487)
    return dem, q


def q_pisos(p, asign, a) -> list[float]:
    """Q de cada entrepiso de una asignación ya analizada (`_analizar_asignacion`)."""
    n, nx, f = len(asign), a["nx"], a["f"]
    if a["fe"] is None:
        return [0.0] * n
    grav = [float((1.2 * f[j * nx:(j + 1) * nx, 0, 0] + f[j * nx:(j + 1) * nx, 0, 1]).sum()) for j in range(n)]
    return list(_so.q_entrepisos(grav, a["fe"], a["ux"], p.alturas_piso_m))


def _costo_col_piso(p, d, c: float, nx: int, j: int, juegos_nudo: int = 0) -> float:
    return nx * (_di._costo_col_cache(d.h, d.n_barras, d.dia, d.estribo, d.n_estribos + juegos_nudo, p.alturas_piso_m[j] * 1000,
                                      p.calidad_concreto, p.recubrimiento_mm, p.mano_obra_acero, p.items_obra)
                 + _di.costo_acero_extra_columna(p, d, p.alturas_piso_m[j]))           # #460 F4


def _analizar_asignacion(p: _dp.ProyectoPortico, asign: tuple[Seccion, ...], ctx, solo_lateral: bool = False):
    """Análisis matricial exacto de una asignación: fuerzas sísmicas, D/L/E, fuerzas de columna y derivas por piso.

    solo_lateral=True resuelve solo el caso E: las derivas y las fuerzas sísmicas son las mismas (no dependen de D ni de L),
    pero `res` y `f` traen solo E. Lo usan la linealización y el filtro de deriva, que solo leen derivas (#1268)."""
    n = len(p.alturas_piso_m)
    if len(asign) != n:
        raise ValueError("Una sección por piso")
    nx = len(p.luces_m) + 1
    fe, cbz, pesos = None, None, None
    if ctx is not None:
        pesos = _pesos(p, asign, nx)
        cbz = _sp.fuerzas_escalar(ctx, pesos, _sp.alturas_nivel_m(p.alturas_piso_m),
                                   _sp.peso_base_kn(p.alturas_piso_m[0], nx, (asign[0].c, asign[0].c)))
        fe = tuple(cbz.fuerzas_diseno_kn)
    elif p.fuerzas_laterales_kn:
        fe = tuple(p.fuerzas_laterales_kn)
    modelo, vigas_p, w_pp, nid, nx, ny = _modelo_pisos(p, asign)
    w_col = _sp.pesos_columna_kn(p.alturas_piso_m, [(s.c, s.c) for s in asign])
    casos = {} if solo_lateral and fe is not None else {
        "D": _pt.Caso("D", uniformes={k: p.carga_muerta_kn_m + w_pp[j] for j in range(n) for k in vigas_p[j]},
                      nodales={nid(i, j + 1): (0.0, -w_col[j], 0.0) for j in range(n) for i in range(nx)}),
        "L": _pt.Caso("L", uniformes={k: p.carga_viva_kn_m for j in range(n) for k in vigas_p[j]})}
    if fe is not None:
        casos["E"] = _pt.Caso("E", nodales={nid(i, j): (fe[j - 1] / nx, 0.0, 0.0) for j in range(1, ny) for i in range(nx)})
    res = {k: modelo.resolver(c) for k, c in casos.items()}
    f = np.zeros((nx * (ny - 1), 6, len(casos)))
    for ic in range(nx * (ny - 1)):
        for ci, k in enumerate(casos):
            f[ic, :, ci] = res[k].f_extremos[ic]
    ux = _dp._ux_niveles(res, nid, nx, ny) if fe is not None else []
    factor = cbz.r * cbz.sa_deriva / cbz.sa if cbz is not None else 1.0
    ux0 = [0.0] + list(ux)
    derivas = [abs(ux0[j + 1] - ux0[j]) * factor / p.alturas_piso_m[j] for j in range(n)] if fe is not None else [math.nan] * n
    return dict(modelo=modelo, vigas_p=vigas_p, w_pp=w_pp, res=res, fe=fe, cbz=cbz, nx=nx, ny=ny, f=f, ux=ux, derivas=derivas, casos=casos)


def evaluar_asignacion(p: _dp.ProyectoPortico, asign: tuple[Seccion, ...], cap: str, ctx, mat,
                       vigas_por_seccion: int = _di.VIGAS_POR_SECCION, descartar_por_deriva: bool = False) -> Evaluacion:
    """Análisis matricial exacto + diseño por piso (arriba→abajo) de una asignación de secciones por piso.

    descartar_por_deriva: si la deriva ya incumple, no se diseña (el análisis cuesta ms; el diseño, decenas de ms)."""
    n = len(p.alturas_piso_m)
    con_sismo = ctx is not None or bool(p.fuerzas_laterales_kn)
    a = _analizar_asignacion(p, asign, ctx)
    modelo, vigas_p, w_pp, res, fe, cbz = a["modelo"], a["vigas_p"], a["w_pp"], a["res"], a["fe"], a["cbz"]
    nx, f, ux, derivas = a["nx"], a["f"], a["ux"], a["derivas"]
    deriva_ok = True
    if ctx is not None:
        deriva_ok = max(derivas) * p.factor_deriva_fisurada <= _dp.DERIVA_MAX
    if descartar_por_deriva and not deriva_ok:
        vac = [ResultadoPiso(piso=j, seccion=asign[j], viga=None, columna=None, costo_viga=math.nan, costo_columna=math.nan,
                             deriva=derivas[j], cortante_diseno_kn=float(sum(fe[j:])), q=0.0, razon_scwb=math.nan,
                             motivo="deriva") for j in range(n)]
        return Evaluacion(tuple(vac), False, None)
    resultados: dict[int, ResultadoPiso] = {}
    q_todos = q_pisos(p, asign, a)
    cv_sup, c_sup = None, None
    dc_sup = None            # diseño de la columna de arriba (para el traslapo de C.21.6.3.2)
    for j in range(n - 1, -1, -1):
        s = asign[j]
        v_dis = float(sum(fe[j:])) if fe is not None else math.nan
        base = dict(piso=j, seccion=s, viga=None, columna=None, costo_viga=math.nan, costo_columna=math.nan,
                    deriva=derivas[j], cortante_diseno_kn=v_dis, q=0.0, razon_scwb=math.nan)
        c_eff = min(s.c, asign[j + 1].c) if j + 1 < n else s.c
        pj = dataclasses.replace(p, columna_mm=(c_eff, c_eff))
        ds = _so.delta_nudo(q_todos, j + 1)
        if not math.isfinite(ds):                                  # Q > 1/3 en un entrepiso del nudo
            base["q"] = q_todos[j]
            resultados[j] = ResultadoPiso(**base, motivo="Q > 1/3 (requiere segundo orden)")
            cv_sup = dc_sup = None
            continue
        dem_v, _gob = _dp._demanda(pj, modelo, vigas_p[j], res, w_pp[j], s.h, ds)
        disenos = _dv.disenar(s.b, s.h, dem_v, cap, mat, recubrimiento=p.recubrimiento_mm, columna_c1=c_eff, columna_c2=c_eff)
        if not disenos:
            resultados[j] = ResultadoPiso(**base, motivo="sin diseño de viga")
            cv_sup = dc_sup = None
            continue
        baratos = sorted(((_dp._costo_nivel(pj, x), x) for x in disenos), key=lambda t: t[0])[:vigas_por_seccion]
        dem_c, q = _demanda_columna_piso(p, asign, f, fe, ux, nx, j, mat, con_sismo)
        base["q"] = q
        if dem_c is None:
            resultados[j] = ResultadoPiso(**base, motivo="Q > 1/3 (requiere segundo orden)")
            cv_sup = dc_sup = None
            continue
        mejor = None
        rechazos: list[str] = []      # por qué se descartó cada viga candidata (#1300: diagnóstico accionable)
        for c_viga, dv in baratos:
            if not _di.anclaje_nudo(cap, dv, s.c, mat, p.recubrimiento_mm):      # C.21.7.5.1 / C.12.5 (#516)
                rechazos.append(RECHAZO_ANCLAJE)
                continue
            if cap == "DES" and _di.nudos_des(dv, s.c, mat, max(p.alturas_piso_m), nx, p.recubrimiento_mm) > 1.0:   # #418, nudo en la cabeza del piso j
                rechazos.append(RECHAZO_NUDO_CORTANTE)
                continue
            mneg, mpos = _di._mn_viga(dv, mat, p.recubrimiento_mm)
            cols = _col.disenar_columna(s.c, s.c, dem_c, cap, mat, recubrimiento=p.recubrimiento_mm,
                                        mnb_int=mneg + mpos, mnb_ext=max(mneg, mpos), cv_sup=cv_sup)
            if not cols:
                rechazos.append(RECHAZO_COLUMNA)
                continue
            hp_sup = p.alturas_piso_m[j + 1] * 1000.0 if j + 1 < n else None
            caben = [x for x in cols if traslapo_columna_cabe(cap, x, s.c, dc_sup, asign[j + 1].c if j + 1 < n else None,
                                                           hp_sup, p.alturas_piso_m[j] * 1000.0, j == 0,
                                                           p.recubrimiento_mm, mat.fc, mat.fy)]
            # Con empalmes mecánicos permitidos (C.21.1.6) se usan solo si ningún armado traslapado cabe: su costo no está
            # en el objetivo (sin precio verificado), así que no se dejan competir con los traslapos.
            cols = caben if caben or not p.empalme_mecanico_columnas else cols
            if not cols:
                rechazos.append(RECHAZO_TRASLAPO)
                continue
            opciones = [(_costo_col_piso(p, x, s.c, nx, j, jn), x, jn) for x in cols
                        if (jn := _di._juegos_nudo(cap, x, dv, mat, p.recubrimiento_mm)) is not None]   # C.21.7.3 / C.11.10.2
            if not opciones:
                rechazos.append(RECHAZO_NUDO_REFUERZO)
                continue
            c_col, dc, jn = min(opciones, key=lambda t: t[0])
            if mejor is None or c_viga + c_col < mejor[0]:
                mejor = (c_viga + c_col, c_viga, c_col, dv, dc, jn)
        if mejor is None:
            causas = ", ".join(dict.fromkeys(rechazos))
            resultados[j] = ResultadoPiso(**base, motivo="sin diseño de columna (o columna fuerte–viga débil)"
                                          + (f": {causas}" if causas else ""))
            cv_sup = dc_sup = None
            continue
        _t, c_viga, c_col, dv, dc, jn = mejor
        razon = next((v.capacidad for v in dc.verificaciones if v.norma == "C.21.6.2.2"), math.nan)
        base.update(viga=dv, columna=dc, costo_viga=c_viga, costo_columna=c_col, razon_scwb=razon, juegos_nudo=jn)
        resultados[j] = ResultadoPiso(**base)
        cv_sup = _col.curva(s.c, s.c, dc.n_cara, dc.dia, dc.estribo, p.recubrimiento_mm, mat.fc, mat.fy)
        dc_sup = dc
    basal = None
    if cbz is not None:
        _fz = tuple(float(x) for x in cbz.fuerzas_elasticas_kn)
        basal = {"Vs_elastico_kn": cbz.vs_kn, "Vs_diseno_kn": cbz.vs_kn / cbz.r, "R": cbz.r, "T_s": cbz.T,
                 "peso_sismico_kn": cbz.peso_total_kn, "deriva_max_pct_hp": 100 * max(derivas)}
    return Evaluacion(tuple(resultados[j] for j in range(n)), deriva_ok, basal)


# --------------------------------------------------------------------- MILP
def _resolver_milp(costos, permitido, secciones, n, tope_col, tope_viga, no_crecer, cortes, derivas=None):
    """costos[j][s] (nan = no disponible), permitido[j][s] bool. → lista de índices por piso o None.

    derivas = (base[i], cambio[i][j][s], limite, elastico): deriva del piso i ≈ base[i] + Σ_j cambio[i][j][s_j] ≤ limite (#1574).
    Con elastico=True se minimiza el exceso de deriva y el costo solo desempata: sirve para hallar un punto de partida."""
    var = {}
    for j in range(n):
        for s in range(len(secciones)):
            if permitido[j][s] and not math.isnan(costos[j][s]):
                var[(j, s)] = len(var)
    nv = len(var)
    if nv == 0:
        return None, None
    col_keys = sorted({secciones[s].c for (_j, s) in var})
    viga_keys = sorted({(secciones[s].b, secciones[s].h) for (_j, s) in var})
    ny_c = len(col_keys) if tope_col else 0
    ny_v = len(viga_keys) if tope_viga else 0
    elastico = derivas is not None and derivas[3]
    N = nv + ny_c + ny_v + (1 if elastico else 0)          # la última variable es el exceso relativo de deriva
    obj = np.zeros(N)
    for (j, s), k in var.items():
        obj[k] = costos[j][s]
    if elastico:
        obj *= 1e-3 / max(float(obj.max()) * n, 1e-12)
        obj[N - 1] = 1.0
    filas, lb, ub = [], [], []

    def nueva(coefs, lo, hi):
        filas.append(coefs)
        lb.append(lo)
        ub.append(hi)

    for j in range(n):
        nueva({k: 1.0 for (jj, s), k in var.items() if jj == j}, 1.0, 1.0)
    if derivas is not None:
        base, cambio, lim, _e = derivas
        for i in range(n):
            coefs = {k: float(cambio[i][j][s]) / lim for (j, s), k in var.items()}
            if elastico:
                coefs[N - 1] = -1.0
            nueva(coefs, -np.inf, 1.0 - float(base[i]) / lim)
    if no_crecer:
        # c_j ≥ c_{j+1}  ⇔  para todo umbral v:  Σ_{c_t ≥ v} x[j+1,t]  ≤  Σ_{c_s ≥ v} x[j,s]
        for j in range(n - 1):
            for v in col_keys:
                coefs = {}
                for (jj, s), k in var.items():
                    if secciones[s].c >= v:
                        if jj == j + 1:
                            coefs[k] = coefs.get(k, 0.0) + 1.0
                        elif jj == j:
                            coefs[k] = coefs.get(k, 0.0) - 1.0
                if coefs:
                    nueva(coefs, -np.inf, 0.0)
    if tope_col:
        for j in range(n):                             # agregada por piso: misma región entera, relajación más ajustada (#1574)
            for q, c in enumerate(col_keys):
                nueva({**{k: 1.0 for (jj, s), k in var.items() if jj == j and secciones[s].c == c}, nv + q: -1.0}, -np.inf, 0.0)
        nueva({nv + i: 1.0 for i in range(ny_c)}, 0.0, float(tope_col))
    if tope_viga:
        for j in range(n):
            for q, bh in enumerate(viga_keys):
                nueva({**{k: 1.0 for (jj, s), k in var.items() if jj == j and (secciones[s].b, secciones[s].h) == bh},
                       nv + ny_c + q: -1.0}, -np.inf, 0.0)
        nueva({nv + ny_c + i: 1.0 for i in range(ny_v)}, 0.0, float(tope_viga))
    for corte in cortes:
        coefs = {var[(j, s)]: 1.0 for j, s in enumerate(corte) if (j, s) in var}
        if len(coefs) == len(corte):
            nueva(coefs, -np.inf, float(n - 1))
    rows, cols, vals = [], [], []
    for r_, coefs in enumerate(filas):
        for k, v in coefs.items():
            rows.append(r_)
            cols.append(k)
            vals.append(v)
    A = coo_matrix((vals, (rows, cols)), shape=(len(filas), N)).tocsr()
    integ = np.ones(N)
    sup = np.ones(N)
    if elastico:
        integ[N - 1], sup[N - 1] = 0, np.inf
    r = milp(obj, constraints=LinearConstraint(A, lb, ub), integrality=integ, bounds=Bounds(0, sup),
             options=None if derivas is None else LIMITES_MILP[elastico])
    if r.x is None:
        return None, None
    elegido = [None] * n
    for (j, s), k in var.items():
        if r.x[k] > 0.5:
            elegido[j] = s
    return elegido, float(r.fun if r.success else r.mip_dual_bound)      # cortado por nodos: lo que acota es la cota dual


def _linealizar(p, ctx, secciones, ref: tuple[Seccion, ...]):
    """(base[i], cambio[i][j][s]): deriva de cada piso i con la asignación `ref` y lo que cambia al poner la sección s en el piso
    j. Exacta para UN cambio; para varios se suman los cambios. Se guarda la deriva de TODOS los pisos: rigidizar o ablandar uno
    altera la de los vecinos, y mirar solo la propia descartaba asignaciones que sí cumplen (#1574). Cuesta n·S análisis laterales."""
    n = len(ref)
    base = np.array(_analizar_asignacion(p, ref, ctx, solo_lateral=True)["derivas"])
    cambio = np.zeros((n, n, len(secciones)))
    for j in range(n):
        for s, sec in enumerate(secciones):
            if sec != ref[j]:
                a = _analizar_asignacion(p, ref[:j] + (sec,) + ref[j + 1:], ctx, solo_lateral=True)
                cambio[:, j, s] = np.array(a["derivas"]) - base
    return base, cambio


def _corregir(base, cambio, ref, secciones, sel, medida) -> None:
    """Ajusta el modelo para que sea exacto en la asignación recién medida: reparte el error entre los pisos que cambiaron.
    La corrección va en los dos sentidos y se borra al volver a linealizar; no castiga una sección para siempre (#1574)."""
    pisos = [j for j, s in enumerate(sel) if secciones[s] != ref[j]]
    if pisos:
        error = medida - base - sum(cambio[:, j, sel[j]] for j in pisos)
        for j in pisos:
            cambio[:, j, sel[j]] += error / len(pisos)


def diseno_por_pisos(p: _dp.ProyectoPortico, *, columnas_mm=COLUMNAS_MM, bases_mm=BASES_MM, alturas_mm=ALTURAS_MM,
                     max_columnas_distintas: Optional[int] = None, max_vigas_distintas: Optional[int] = None,
                     columna_no_crece: bool = True, max_iter: int = MAX_ITER,
                     tolerancia_cota: float = TOLERANCIA_COTA, limite_tiempo_s: float = LIMITE_TIEMPO_S,
                     presupuesto_trabajo: Optional[int] = None) -> InformePisos:
    """presupuesto_trabajo (unidades, ver PESO_EVALUACION): None = sin tope de trabajo. limite_tiempo_s es un freno de
    emergencia; si actúa, el resultado depende de la velocidad de la máquina y el diagnóstico lo declara."""
    t0 = time.perf_counter()
    if p.calidad_concreto not in FC_MPA_POR_CALIDAD:
        raise ValueError(f"calidad_concreto '{p.calidad_concreto}' no soportada: {sorted(FC_MPA_POR_CALIDAD)}")
    cap, info = _dp._capacidad(p)
    _viga.verificar_fc_capacidad(FC_MPA_POR_CALIDAD[p.calidad_concreto], cap)   # C.21.1.4.2 (#474)
    ctx = _dp._ctx_sismico(p, cap, info)
    fc = FC_MPA_POR_CALIDAD[p.calidad_concreto]
    mat = _viga.Materiales(fc=fc, fy=p.fy_mpa, fyt=p.fy_mpa)
    n = len(p.alturas_piso_m)
    secciones = [Seccion(float(c), float(b), float(h)) for c in columnas_mm for b in bases_mm for h in alturas_mm]
    S = len(secciones)
    usado = 0                                          # trabajo consumido (unidades), determinista
    cabe = lambda u: presupuesto_trabajo is None or usado + u <= presupuesto_trabajo
    # 1. biblioteca (pórticos uniformes)
    costo = [[math.nan] * S for _ in range(n)]
    deriva_u = [math.inf] * S
    uniformes: list[tuple[int, Evaluacion]] = []
    for s, sec in enumerate(secciones):
        ev = evaluar_asignacion(p, (sec,) * n, cap, ctx, mat)
        usado += PESO_EVALUACION
        for j, pj in enumerate(ev.pisos):
            if pj.factible:
                costo[j][s] = pj.costo
        deriva_u[s] = max(x.deriva for x in ev.pisos)
        if ev.factible:
            uniformes.append((s, ev))
    uniforme = min((e for _s, e in uniformes), key=lambda e: e.costo, default=None)
    t_bib = time.perf_counter() - t0
    # 2-3. MILP + verificación
    limite = _dp.DERIVA_MAX / max(p.factor_deriva_fisurada, 1e-9)
    presupuesto_agotado = False
    ref = modelo = None        # asignación alrededor de la que se linealiza la deriva
    if ctx is not None:
        # sin uniforme que cumpla se parte del de menor deriva: la búsqueda puede hallar uno con secciones distintas (#1574)
        ref = uniforme.asignacion if uniforme is not None else (secciones[min(range(S), key=lambda s: deriva_u[s])],) * n
        if cabe(n * S):
            modelo = _linealizar(p, ctx, secciones, ref)
            usado += n * S
        else:
            presupuesto_agotado = True
    cortes: list[tuple[int, ...]] = []
    mejor: Optional[Evaluacion] = uniforme        # el mejor pórtico uniforme ya está verificado: es la cota de partida
    log: list[dict] = []
    completa = True
    sobreestima = 0.0          # mayor sobreestimación observada del costo del MILP frente al exacto (cota calibrada)
    observado = False
    milp_iteraciones = 0
    peso_milp = n * (2 if max_columnas_distintas or max_vigas_distintas else 1)
    libre = [[True] * S for _ in range(n)]
    fallos, partidas, menor_exceso = 0, 0, (math.inf, None)
    for it in range(max_iter):
        if presupuesto_agotado or not cabe(peso_milp + 1 + PESO_EVALUACION):
            log.append({"iteracion": it, "estado": "presupuesto de trabajo agotado"})
            presupuesto_agotado, completa = True, False
            break
        if time.perf_counter() - t0 > limite_tiempo_s:
            log.append({"iteracion": it, "estado": "tiempo agotado"})
            completa = False
            break
        milp_iteraciones += 1
        usado += peso_milp
        resolver = lambda derivas: _resolver_milp(costo, libre, secciones, n, max_columnas_distintas, max_vigas_distintas,
                                                  columna_no_crece, cortes, derivas)
        sel, obj = resolver(None if modelo is None else (*modelo, limite, False))
        aproximado = False                             # ¿la asignación viene de minimizar la deriva y no el costo?
        if sel is None and modelo is not None and mejor is None and partidas < MAX_BUSCAR_PARTIDA:
            partidas += 1
            sel, obj = resolver((*modelo, limite, True))
            aproximado = True
        if sel is None:
            completa = modelo is None or resolver(None)[0] is None
            log.append({"iteracion": it, "estado": "MILP infactible: no quedan asignaciones"})
            break
        tol = max(PISO_TOLERANCIA, 1.5 * sobreestima) if observado else tolerancia_cota
        if mejor is not None and obj * (1 - tol) >= mejor.costo:
            if modelo is not None:                     # la deriva del MILP es aproximada: solo es completa si la cota cierra sin ella
                _s, cota = resolver(None)
                completa = cota is None or cota * (1 - tol) >= mejor.costo
            log.append({"iteracion": it, "estado": "cota del MILP (con tolerancia) ya no puede mejorar el mejor verificado", "cota": obj})
            break
        asign = tuple(secciones[s] for s in sel)
        cortes.append(tuple(sel))
        if modelo is not None:                         # filtro barato: un análisis lateral antes del diseño completo
            medida = np.array(_analizar_asignacion(p, asign, ctx, solo_lateral=True)["derivas"])
            usado += 1
            _corregir(*modelo, ref, secciones, sel, medida)
            if medida.max() > limite:
                fallos += 1
                log.append({"iteracion": it, "asignacion": [(a.c, a.b, a.h) for a in asign], "costo_milp": None if aproximado else obj,
                            "factible": False, "costo_exacto": None, "motivos": ["deriva"]})
                if medida.max() < menor_exceso[0]:
                    menor_exceso = (float(medida.max()), asign)
                if mejor is None and fallos >= FALLOS_PARA_RELINEALIZAR and menor_exceso[1] not in (None, ref) and cabe(n * S):
                    ref, fallos = menor_exceso[1], 0
                    modelo = _linealizar(p, ctx, secciones, ref)
                    usado += n * S
                continue
        if not cabe(PESO_EVALUACION):
            log.append({"iteracion": it, "estado": "presupuesto de trabajo agotado"})
            presupuesto_agotado, completa = True, False
            break
        ev = evaluar_asignacion(p, asign, cap, ctx, mat, descartar_por_deriva=True)
        usado += PESO_EVALUACION
        entrada = {"iteracion": it, "asignacion": [(a.c, a.b, a.h) for a in asign], "costo_milp": None if aproximado else obj,
                   "factible": ev.factible, "costo_exacto": ev.costo if ev.factible else None}
        if ev.factible:
            if not aproximado:
                observado = True
                sobreestima = max(sobreestima, (obj - ev.costo) / obj)
            if mejor is None or ev.costo < mejor.costo:
                mejor = ev
                if modelo is not None and cabe(n * S + RESERVA_EVALUACIONES * PESO_EVALUACION):
                    ref = ev.asignacion            # sin presupuesto se conserva el modelo ya corregido (determinista)
                    modelo = _linealizar(p, ctx, secciones, ref)
                    usado += n * S
        else:
            entrada["motivos"] = [pj.motivo for pj in ev.pisos if pj.motivo] + ([] if ev.deriva_ok else ["deriva"])
        for j, pj in enumerate(ev.pisos):               # costo exacto en contexto: se adopta el menor (estimación optimista)
            if pj.factible and not (costo[j][sel[j]] <= pj.costo):
                costo[j][sel[j]] = pj.costo
        log.append(entrada)
    ahorro = None
    if mejor is not None and uniforme is not None:
        ahorro = 100.0 * (uniforme.costo - mejor.costo) / uniforme.costo
    diag = {"biblioteca": S, "uniformes_factibles": len(uniformes), "t_biblioteca_s": round(t_bib, 2),
            "t_total_s": round(time.perf_counter() - t0, 2), "iteraciones": len(log), "busqueda_completa": completa and len(log) < max_iter,
            "milp_iteraciones": milp_iteraciones, "trabajo_usado": usado, "presupuesto_trabajo": presupuesto_trabajo,
            "presupuesto_agotado": presupuesto_agotado}
    return InformePisos(cap, info, mejor, uniforme, ahorro, S, tuple(log), diag)
