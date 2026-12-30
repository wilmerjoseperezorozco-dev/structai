"""Diseño integral de pórtico plano: vigas + columnas + columna fuerte–viga débil, con costo total APU.

Extiende `diseno_portico` (que diseña solo las vigas con columna dada). Aquí la sección de columna es VARIABLE:

  para cada lado de columna cuadrada c:
    1. análisis vectorizado de TODAS las secciones de viga (rigidez lineal en A, I; casos D, L, E juntos) + fuerzas en
       los extremos de todas las columnas                                              (grilla_vectorizada)
    2. máscara de deriva (A.6.4) y de estabilidad (Q, C.10.10.5.2)
    3. diseño exacto de las vigas sobrevivientes → las K más baratas por sección
    4. ΣMnb real de cada diseño de viga (Mn⁻ + Mn⁺ en nudo interior, el mayor en nudo exterior)
    5. diseño de columna que cumple flexo-compresión (todas las combinaciones, magnificada), columna fuerte–viga débil
       (ΣMnc ≥ 1,2·ΣMnb con la Pu más desfavorable de cada nudo), cortante por capacidad y confinamiento
    6. costo total = vigas + columnas (APU) → mínimo global sobre la rejilla (c, b, h)
  el óptimo se reanaliza con la ruta escalar de referencia y se compara con la vectorizada (vigas Y columnas).

El óptimo es sobre la rejilla declarada, con una sección de columna y una de viga en todo el pórtico. Ver SUPUESTOS.
"""
from __future__ import annotations

import dataclasses
import importlib
import math
import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional

import numpy as np

from . import diseno_portico as _dp
from . import grilla_vectorizada as _gv
from . import segundo_orden as _so
from .cargador import cargar_motor
from .diseno_inverso import FC_MPA_POR_CALIDAD

cargar_motor("motor-concreto", "motor_concreto")
_col = importlib.import_module("motor_concreto.columna")
_nudo = importlib.import_module("motor_concreto.nudo")
_fig = importlib.import_module("motor_concreto.figuras_acero")
_dv, _viga, _cant, _cb, _pt, _cc = _dp._dv, _dp._viga, _dp._cant, _dp._cb, _dp._pt, _dp._cc

COLUMNAS_MM = tuple(range(300, 751, 50))
VIGAS_POR_SECCION = 3                    # diseños de viga más baratos que se prueban contra la columna
Q_MAX = 1.0 / 3.0                        # δs ≤ 1,5 (ACI 318-08 10.10.7.? : por encima se exige análisis de segundo orden)
PARIDAD_MAX = 1e-6
VCOL_COMPATIBLE = True                   # #418: Vcol = ΣMpr/H de las vigas; False → Vcol = 0 (solo para medir sensibilidad)

SUPUESTOS = _dp.SUPUESTOS[:1] + (
    "Una sola sección de columna cuadrada y una de viga en todo el pórtico; el óptimo es el mínimo sobre la rejilla declarada, no un óptimo continuo.",
    "Flexión uniaxial en el plano del pórtico, sin torsión ni biaxial. Esfuerzos en el eje del nudo (no se reducen a la cara: conservador).",
    "Columna fuerte–viga débil (C.21.6.2.2, DES): ΣMnb = Mn⁻ + Mn⁺ en nudo interior y el mayor de ambos en nudo exterior, sin aporte de losa (conservador); ΣMnc con la Pu más desfavorable de las combinaciones con E.",
    "Esbeltez: k de Jackson–Moreland (base empotrada ψ=1), magnificación δns (Cm=1) y δs = 1/(1−Q) con Q por entrepiso; rechaza Q > 1/3 y kℓu/r > 100. Magnificación y límite δs ≤ 1,5 (Q ≤ 1/3) verificados en C.10.10.6/.7; el k de Jackson–Moreland (nomograma) no está en el corpus.",
    "Pn,max 0,75 verificado (C.10.3.6.2, C.10-2). Ash en DES (C.21-7/-8) y Mpr=1,25fy verificados (C.21.6.4.4, notación C.2). so y ℓo en DMO verificados (C.21.3.5.6).",
    "Nudos DES (C.21.7.2.1, C.21.7.4.1, φ = 0,85 de C.9.3.4(c); #418): Vu = 1,25·fy·(As⁻ + As⁺) en nudo interior y el mayor en "
    "exterior, menos Vcol = ΣMpr/H con la mayor altura de piso; sin vigas transversales (pórtico plano): nudo interior con "
    "dos caras opuestas (γ = 1,2) si bw ≥ 0,75·c, si no γ = 1,0; nudo exterior γ = 1,0; viga centrada. Refuerzo "
    "transversal del nudo DES (C.21.7.3.1, #418): el mismo estribo y ganchos de la columna con Ash de C-21-7/-8 y s de "
    "C.21.6.4.3, ⌈h_viga/s⌉ juegos en cada nudo, sumados al costo; sin la reducción de C.21.7.3.2 porque en el pórtico "
    "plano no se conocen las vigas transversales. Nudos DMO (C.21.3.5.12 → C.11.10.2, #516): Av ≥ Av,min de C.11-13 con "
    "el estribo y los ganchos de la columna y s ≤ so de C.21.3.5.6 (C.11.10 no fija separación), ⌈h_viga/s⌉ juegos "
    "sumados al costo. Anclaje de las barras de viga con gancho de 90° en el nudo exterior (#516): ℓdh de C.21.7.5.1 "
    "(DES) o de C.12.5.2 sin los factores de C.12.5.3 (DMO) ≤ c − recubrimiento; si no cabe, se descarta la viga. En "
    "DMI no se verifican nudos ni anclaje.",
    "Costo = vigas + columnas, costo directo APU (Barranquilla 2026). No se diseñan cimentación ni losas. Desde #460 el "
    "costo de columnas incluye por defecto un traslapo clase B en tracción por barra y por piso (C.12.15.1, C.21.6.3.2; "
    "traslapo_columnas=False lo quita) y admite un recargo para barras #9 en adelante (factor_precio_barra_grande); "
    "no incluye conectores mecánicos ni el traslapo de las vigas.",
    "Mano de obra: cuadrilla por ml de elemento (formaleta, concreto y vibrado); el acero se cobra aparte solo si se da "
    "mano_obra_acero (#528: destajo COP/kg o jornal con rendimiento kg/día, reportados en campo, no medidos).",
    "items_obra (#528 F2: formaleta COP/m², concreto COP/m³ y desperdicios de una sola fuente de campo; reemplaza la "
    "cuadrilla por ml; apagado por defecto).",
) + _dp.SUPUESTOS[-1:]


@dataclass(frozen=True)
class CandidatoIntegral:
    c: float
    b: float
    h: float
    viga: object
    columna: object
    costo_vigas: float
    costo_columnas: float
    costo_directo: float
    deriva: float
    q_max: float
    razon_scwb: float                    # menor ΣMnc/(1,2·ΣMnb); NaN si no aplica (DMI/DMO)
    demanda_viga: object = None
    juegos_nudo: int = 0                 # juegos de estribo dentro de cada nudo: DES C.21.7.3 (#418), DMO C.11.10.2 (#516); 0 en DMI


@dataclass(frozen=True)
class InformeIntegral:
    capacidad: str
    sismo: Optional[dict]
    optimo: Optional[CandidatoIntegral]
    ranking: tuple[CandidatoIntegral, ...]
    evaluadas: int
    factibles: int
    basal: Optional[dict]
    diagnostico: dict
    supuestos: tuple[str, ...] = field(default_factory=lambda: SUPUESTOS)


@lru_cache(maxsize=4096)
def _costo_col_cache(c: float, n_barras: int, dia: str, est: str, n_est: int, hp_mm: float, calidad: str, rec: float,
                     mo=None, items=None) -> float:
    # ganchos suplementarios: n_cara − 2 por dirección en cada estribo, los que el diseño supone (C.7.10.5.3, #488)
    n_cara = (n_barras + 4) // 4
    l_gan = 2 * max(n_cara - 2, 0) * n_est * _cc.longitud_gancho_m(c, rec, est)
    geo = _cant.GeometriaElementoConcreto(
        tipo=_cant.TipoElementoConcreto.COLUMNA, base_m=c / 1000, altura_m=c / 1000, longitud_m=hp_mm / 1000,
        recubrimiento_m=rec / 1000, refuerzo_longitudinal=_cant.RefuerzoLongitudinal(n_barras, dia),
        estribos=_cant.Estribos(est, hp_mm / 1000 / max(n_est - 1, 1), longitud_ganchos_m=l_gan))
    return _cant.calcular_apu_dinamico(geo, calidad_concreto=calidad, run_montecarlo=False, mano_obra_acero=mo,
                                     items_obra=items).costo_directo


DESPERDICIO_ACERO = 0.03                 # el mismo del renglón de acero del APU (motor-apu `calcular_apu_dinamico`)


def costo_acero_extra_columna(p: _dp.ProyectoPortico, d, hp_m: float) -> float:
    """#460 F4: costo adicional de UNA columna de un entrepiso por (a) el recargo de las barras #9 en adelante
    (`factor_precio_barra_grande`) y (b) un traslapo clase B en tracción por barra (`traslapo_columnas`, C.12.15.1; en DES
    los empalmes de columna se diseñan como de tracción, C.21.6.3.2). Con los valores por defecto devuelve 0. No incluye
    conectores mecánicos (sin precio) ni el alambre adicional."""
    if not p.factor_precio_barra_grande > 0:
        raise ValueError("factor_precio_barra_grande debe ser positivo")
    f = p.factor_precio_barra_grande if int(d.dia) >= 9 else 1.0
    if f == 1.0 and not p.traslapo_columnas:
        return 0.0
    # #528 F1: los kg del traslapo también se figuran y se instalan; el recargo de barra grande es del material, no de la mano de obra
    kg_m = _cant.peso_barra_kg_m(d.dia) * d.n_barras
    io = p.items_obra   # #528 F2: con ítems de obra, el precio y el desperdicio del acero son los del ítem
    precio = (_cant.P["ACE_FIG_KG"] * (1.0 + DESPERDICIO_ACERO) if io is None
              else io.precio_acero * (1.0 + io.desperdicio_acero))
    extra = (f - 1.0) * kg_m * hp_m * precio
    if p.traslapo_columnas:
        lap_m = _fig.traslapo_traccion_mm(d.dia, FC_MPA_POR_CALIDAD[p.calidad_concreto], p.fy_mpa, "B") / 1000.0
        extra += f * kg_m * lap_m * precio
        if p.mano_obra_acero is not None:
            extra += _cant.costo_mano_obra_acero(_cant.TipoElementoConcreto.COLUMNA, kg_m * lap_m, 0.0, d.dia, p.mano_obra_acero)
    return extra


def costo_columnas(p: _dp.ProyectoPortico, d, nx: int, juegos_nudo: int = 0) -> float:
    """Costo directo de todas las columnas: nx por entrepiso, con la altura de cada entrepiso. juegos_nudo: estribos
    dentro del nudo de la cabeza de cada entrepiso (C.21.7.3, #418), que el conteo en la luz libre no incluye."""
    return sum(nx * (_costo_col_cache(d.h, d.n_barras, d.dia, d.estribo, d.n_estribos + juegos_nudo, hp * 1000,
                                      p.calidad_concreto, p.recubrimiento_mm, p.mano_obra_acero, p.items_obra)
                     + costo_acero_extra_columna(p, d, hp))
               for hp in p.alturas_piso_m)


def refuerzo_nudo_des(dc, dv, mat, rec: float, cuatro_caras: bool = False):
    """Refuerzo transversal del nudo DES (C.21.7.3) con el estribo de la columna dc y la viga dv (#418 F3b)."""
    return _nudo.refuerzo_transversal_nudo(nivel="DES", h=dc.h, b=dc.b, n_cara=dc.n_cara, dia=dc.dia, estribo=dc.estribo,
                                           fc=mat.fc, fyt=mat.fyt, h_viga_min=dv.h, cuatro_caras=cuatro_caras,
                                           bw_max=dv.b, recubrimiento=rec)


def refuerzo_nudo_dmo(dc, dv, mat):
    """Refuerzo transversal del nudo DMO (C.21.3.5.12 → C.11.10.2) con el estribo de la columna dc y la viga dv (#516)."""
    return _nudo.refuerzo_transversal_nudo_dmo(h=dc.h, b=dc.b, n_cara=dc.n_cara, dia=dc.dia, estribo=dc.estribo,
                                               fc=mat.fc, fyt=mat.fyt, h_viga_max=dv.h)


def _juegos_nudo(cap: str, dc, dv, mat, rec: float) -> Optional[int]:
    """Juegos del nudo para el costo: DES C.21.7.3 (#418), DMO C.11.10.2 (#516), 0 en DMI; None si el nudo no cumple
    (candidato descartado)."""
    if cap == "DES":
        r = refuerzo_nudo_des(dc, dv, mat, rec)
    elif cap == "DMO":
        r = refuerzo_nudo_dmo(dc, dv, mat)
    else:
        return 0
    return r.n_juegos if r.cumple else None


def anclaje_nudo(cap: str, dv, c: float, mat, rec: float) -> bool:
    """Anclaje con gancho de 90° de las barras de la viga en el nudo exterior (C.21.7.5.1 en DES, C.12.5 en DMO; #516).
    True en DMI (no se verifica)."""
    if cap not in ("DES", "DMO"):
        return True
    return _nudo.anclaje_gancho_nudo(nivel=cap, dia=dv.dia, fy=mat.fy, fc=mat.fc, hc=c, recubrimiento=rec).cumple


def _mn_viga(d, m, rec: float) -> tuple[float, float]:
    """(Mn⁻ con el acero superior, Mn⁺ con el inferior) nominales, kN·m. rec: el recubrimiento del proyecto (#1269)."""
    dd = _dv._d(d.h, d.dia, d.estribo_dia, rec)
    a = _viga.AREA_MM2[d.dia]
    return (_dv._mn_nominal(d.n_sup * a, d.b, dd, m.fc, m.fy)[0], _dv._mn_nominal(d.n_inf * a, d.b, dd, m.fc, m.fy)[0])


def nudos_des(dv, c: float, mat, h_max_m: float, nx: int, rec: float) -> float:
    """Mayor utilización Vu/φVn de los nudos del pórtico plano DES (#418); > 1 = no cumple. nx: número de ejes de columna."""
    return max(r.utilizacion for _t, _c, r in chequeos_nudo_des(dv, c, mat, h_max_m, nx, rec))


def chequeos_nudo_des(dv, c: float, mat, h_max_m: float, nx: int, rec: float) -> list:
    """[(tipo 'ext'|'int', confinamiento, ResultadoNudo)] de los nudos del pórtico plano DES (#418); los expone la cartilla
    de punta a punta (#1296)."""
    a = _viga.AREA_MM2[dv.dia]
    as_neg, as_pos = dv.n_sup * a, dv.n_inf * a
    dd = _dv._d(dv.h, dv.dia, dv.estribo_dia, rec)
    mpr = [_dv._mn_nominal(x, dv.b, dd, mat.fc, _nudo.FACTOR_FY_PROBABLE * mat.fy)[0] for x in (as_neg, as_pos)]
    out = []
    # #1300: γ sale de la geometría (C.21.7.4.1, regla de ¾ de la cara). En el pórtico plano llegan vigas por las caras
    # paralelas: una en el nudo exterior, dos opuestas en el interior; las ortogonales no se conocen (lado seguro). Antes se
    # pasaba solo una etiqueta, que el motor ignora sin `vigas` (#559 N-03): todo nudo interior quedaba con γ = 1,0.
    casos = [("ext", _nudo.VigasNudo(paralela_1=dv.b))]
    if nx > 2:
        casos.append(("int", _nudo.VigasNudo(paralela_1=dv.b, paralela_2=dv.b)))
    for tipo, vigas in casos:
        conf = _nudo.caras_confinadas(c, c, vigas).confinamiento
        if tipo == "int":
            vcol = (mpr[0] + mpr[1]) / h_max_m * 1000 if VCOL_COMPATIBLE else 0.0
            r = _nudo.chequear_nudo(nivel="DES", fc=mat.fc, fy=mat.fy, hc=c, bc=c, bw=dv.b, vigas=vigas,
                                    as_neg_izq=as_neg, as_pos_izq=as_pos, as_neg_der=as_neg, as_pos_der=as_pos, vcol_n=vcol)
        else:
            vcol = max(mpr) / h_max_m * 1000 if VCOL_COMPATIBLE else 0.0
            r = _nudo.chequear_nudo(nivel="DES", fc=mat.fc, fy=mat.fy, hc=c, bc=c, bw=dv.b, vigas=vigas,
                                    as_neg_izq=as_neg, as_pos_izq=as_pos, vcol_n=vcol)
        out.append((tipo, conf, r))
    return out


def _ks(p, c: float, b_v: float, h_v: float, nx: int, fc: float):
    ec = 4700.0 * math.sqrt(fc) * 1e6                              # N/m²: solo importan cocientes
    ic = _dp.FACTOR_I_COLUMNA * (c / 1000) ** 4 / 12
    ib = _dp.FACTOR_I_VIGA * (b_v / 1000) * (h_v / 1000) ** 3 / 12
    ny = len(p.alturas_piso_m)
    luces = p.luces_m
    lu_min, lu_max, k_lu = math.inf, 0.0, 0.0
    for j in range(ny):                                           # entrepiso j (de abajo hacia arriba)
        hp = p.alturas_piso_m[j]
        lu = hp - h_v / 1000
        lu_min, lu_max = min(lu_min, lu), max(lu_max, lu)
        for i in range(nx):
            vigas_i = [luces[i - 1]] if i > 0 else []
            vigas_i += [luces[i]] if i < nx - 1 else []
            sb_top = sum(ec * ib / L for L in vigas_i)
            sc_top = ec * ic / hp + (ec * ic / p.alturas_piso_m[j + 1] if j + 1 < ny else 0.0)
            psi_top = sc_top / sb_top if sb_top > 0 else 1e9
            psi_bot = 1.0 if j == 0 else (ec * ic / p.alturas_piso_m[j - 1] + ec * ic / hp) / sb_top
            psi_m = 0.5 * (psi_top + psi_bot)
            k = (20 - psi_m) / 20 * math.sqrt(1 + psi_m) if psi_m < 2 else 0.9 * math.sqrt(1 + psi_m)
            k_lu = max(k_lu, max(k, 1.0) * lu)
    return k_lu, lu_min, lu_max


def demanda_columnas(p: _dp.ProyectoPortico, tpl, lote, q: int, c: float, b_v: float, h_v: float, mat, cap_sismo: bool):
    """Arma DemandaColumna de la sección q desde las fuerzas vectorizadas; devuelve (dem, q_max)."""
    f = lote.col_f[q]                                              # (ncol, 6, casos)
    nx, ny = tpl.nx, len(p.alturas_piso_m) + 1
    nombres, C = _gv._combos(_cb.COMBINACIONES_NSR10, cap_sismo)
    ncasos = f.shape[2]
    Cc = C[:, :ncasos]
    comb = np.einsum("kc,nac->kna", Cc, f)                         # (K, ncol, 6)
    P = comb[:, :, 0]
    Mns = np.einsum("kc,nac->kna", Cc[:, :2], f[:, :, :2])[:, :, [2, 5]]
    delta_s, q_max = 1.0, 0.0
    if cap_sismo:
        fe = lote.fuerzas_e[q]
        ux = np.concatenate([[0.0], lote.ux_e[q]])
        gravedad = 1.2 * f[:, 0, 0] + 1.0 * f[:, 0, 1]             # P bajo 1,2D+1,0L por columna
        for j in range(ny - 1):
            en_piso = [ic for ic, (st, *_r) in enumerate(tpl.columnas) if st == j]
            sum_p = float(gravedad[en_piso].sum())
            vus = float(fe[j:].sum())
            dlt = abs(ux[j + 1] - ux[j])
            q_j = sum_p * dlt / (vus * p.alturas_piso_m[j]) if vus > 0 else 0.0
            q_max = max(q_max, q_j)
        if q_max > Q_MAX:
            return None, q_max
        if q_max > _col.Q_SIN_AMPLIFICAR:
            delta_s = 1.0 / (1.0 - q_max)
        Ms = np.einsum("k,na->kna", Cc[:, 2], f[:, [2, 5], 2])
        Vs = np.einsum("k,n->kn", Cc[:, 2], f[:, 1, 2])
    else:
        Ms = np.zeros_like(Mns)
        Vs = np.zeros_like(P)
    V_ns = np.einsum("kc,nc->kn", Cc[:, :2], f[:, 1, :2])
    V = np.abs(V_ns + delta_s * Vs).max()
    V_sismo = float(np.abs(delta_s * Vs).max())
    es_e = np.abs(Cc[:, 2]) > 0 if ncasos == 3 else np.zeros(len(Cc), dtype=bool)
    nudos = []
    if es_e.any():
        for j in range(1, ny):
            for i in range(nx):
                p_inf = P[es_e, (j - 1) * nx + i]
                p_sup = P[es_e, j * nx + i] if j < ny - 1 else None
                nudos.append((0 < i < nx - 1, p_inf, p_sup))
    gD = float(np.abs(f[:, 0, 0]).sum())
    gL = float(np.abs(f[:, 0, 1]).sum())
    beta = _col.beta_dns_por_combinacion(Cc[:, 0], gD, Cc[:, 0] * gD + Cc[:, 1] * gL, P.shape[1])
    k_lu, lu_min, lu_max = _ks(p, c, b_v, h_v, nx, mat.fc)
    dem = _col.DemandaColumna(P=P.ravel(), M_ns=Mns.reshape(-1, 2), M_s=Ms.reshape(-1, 2), V=float(V), V_sismo=V_sismo,
                              delta_s=delta_s, k_lu_max_m=k_lu, lu_min_m=lu_min, lu_max_m=lu_max, beta_dns=beta,
                              nudos=tuple(nudos), P_sismo=P[es_e].ravel() if es_e.any() else None,
                              pu_max_por_columna=P.max(axis=0))                 # alcance C.21.3.2 / C.21.6.1 (#487)
    return dem, q_max


def _tabla_secciones(grilla):
    bases, alturas = grilla if grilla is not None else (_dp.BASES_MM, _dp.ALTURAS_MM)
    bb, hh = np.meshgrid(np.asarray(bases, dtype=float), np.asarray(alturas, dtype=float), indexing="ij")
    return bb.ravel(), hh.ravel()


def diseno_integral(p: _dp.ProyectoPortico, top: int = 5, *, columnas_mm=COLUMNAS_MM, grilla: Optional[tuple] = None,
                    vigas_por_seccion: int = VIGAS_POR_SECCION, verificar_escalar: bool = True) -> InformeIntegral:
    """Mínimo costo total (vigas + columnas) sobre la rejilla (lado de columna) × (b, h de viga). Exige perfil_suelo o fuerzas dadas."""
    t0 = time.perf_counter()
    if p.calidad_concreto not in FC_MPA_POR_CALIDAD:
        raise ValueError(f"calidad_concreto '{p.calidad_concreto}' no soportada: {sorted(FC_MPA_POR_CALIDAD)}")
    cap, info = _dp._capacidad(p)
    _viga.verificar_fc_capacidad(FC_MPA_POR_CALIDAD[p.calidad_concreto], cap)   # C.21.1.4.2 (#474)
    ctx = _dp._ctx_sismico(p, cap, info)
    con_sismo = ctx is not None or bool(p.fuerzas_laterales_kn)
    fc = FC_MPA_POR_CALIDAD[p.calidad_concreto]
    mat = _viga.Materiales(fc=fc, fy=p.fy_mpa, fyt=p.fy_mpa)
    b_all, h_all = _tabla_secciones(grilla)
    n_lev = len(p.alturas_piso_m)
    cands: list[CandidatoIntegral] = []
    evaluadas = pasan_deriva = vigas_ok = 0
    t_vec = 0.0
    for c in columnas_mm:
        pc = dataclasses.replace(p, columna_mm=(float(c), float(c)))
        t1 = time.perf_counter()
        lote, tpl, nid, nx, ny, pesos, fuerzas = _dp._lote_vectorizado(pc, ctx, b_all, h_all, con_columnas=True)
        t_vec += time.perf_counter() - t1
        evaluadas += b_all.size
        ok = np.ones(b_all.size, dtype=bool)
        if ctx is not None:
            ok &= lote.deriva_max * p.factor_deriva_fisurada <= _dp.DERIVA_MAX
        pasan_deriva += int(ok.sum())
        for q in np.flatnonzero(ok):
            b, h = float(b_all[q]), float(h_all[q])
            dem_v = _dv.DemandaViga(luz_libre_m=lote.ln_min, M_neg_apoyo=float(lote.m_neg[q]), M_pos_apoyo=float(lote.m_pos_apoyo[q]),
                                    M_pos_vano=float(lote.m_pos_vano[q]), V_max=float(lote.v_max[q]), V_gravedad=float(lote.v_grav[q]),
                                    w_grav=float(lote.w_grav[q]), V_centro=float(lote.v_centro[q]))
            disenos = _dv.disenar(b, h, dem_v, cap, mat, recubrimiento=p.recubrimiento_mm, columna_c1=c, columna_c2=c)
            if not disenos:
                continue
            vigas_ok += 1
            baratos = sorted(((_dp._costo_nivel(pc, x), x) for x in disenos), key=lambda t: t[0])[:vigas_por_seccion]
            dem_c, q_max = demanda_columnas(pc, tpl, lote, int(q), float(c), b, h, mat, con_sismo)
            if dem_c is None:
                continue
            mejor = None
            for c_viga, dv in baratos:
                if not anclaje_nudo(cap, dv, float(c), mat, p.recubrimiento_mm):
                    continue
                if cap == "DES" and nudos_des(dv, float(c), mat, max(p.alturas_piso_m), nx, p.recubrimiento_mm) > 1.0:
                    continue
                mneg, mpos = _mn_viga(dv, mat, p.recubrimiento_mm)
                cols = _col.disenar_columna(float(c), float(c), dem_c, cap, mat, recubrimiento=p.recubrimiento_mm,
                                            mnb_int=mneg + mpos, mnb_ext=max(mneg, mpos))
                if not cols:
                    continue
                opciones = [(costo_columnas(pc, x, nx, jn), x, jn) for x in cols
                            if (jn := _juegos_nudo(cap, x, dv, mat, p.recubrimiento_mm)) is not None]
                if not opciones:
                    continue
                c_col, dc, jn = min(opciones, key=lambda t: t[0])
                total = c_viga * n_lev + c_col
                if mejor is None or total < mejor.costo_directo:
                    razon = next((v.capacidad for v in dc.verificaciones if v.norma == "C.21.6.2.2"), math.nan)
                    mejor = CandidatoIntegral(float(c), b, h, dv, dc, c_viga * n_lev, c_col, total, float(lote.deriva_max[q]),
                                              q_max, razon, dem_v, jn)
            if mejor is not None:
                cands.append(mejor)
    cands.sort(key=lambda x: x.costo_directo)
    t2 = time.perf_counter()
    basal = paridad = None
    if cands:
        o = cands[0]
        po = dataclasses.replace(p, columna_mm=(o.c, o.c))
        paridad, basal = _verificar_optimo(po, ctx, o, verificar_escalar)
    diag = {"secciones_por_columna": int(b_all.size), "lados_de_columna": len(tuple(columnas_mm)), "combinaciones_evaluadas": evaluadas,
            "pasan_deriva": pasan_deriva, "con_viga_factible": vigas_ok, "factibles_vigas_y_columnas": len(cands),
            "t_vectorizado_s": round(t_vec, 3), "t_total_s": round(t2 - t0, 3), "paridad_escalar_max_dif_rel": paridad}
    sup = SUPUESTOS + ((_dp.supuesto_bodega(p.deposito_o_bodega),) if ctx is not None else ())   # #709
    return InformeIntegral(cap, info, cands[0] if cands else None, tuple(cands[:top]), evaluadas, len(cands), basal, diag, sup)


def _verificar_optimo(po, ctx, o: CandidatoIntegral, verificar: bool):
    """Reanálisis con la ruta escalar (Portico.resolver): compara demandas de viga y fuerzas de columna con las vectorizadas."""
    cbz = pesos_o = None
    fuerzas_o = po.fuerzas_laterales_kn
    if ctx is not None:
        cbz, pesos_o = _dp._basal_escalar(po, ctx, o.b, o.h)
        fuerzas_o = cbz.fuerzas_diseno_kn
    modelo, vigas, res, w_pp = _dp._analizar(po, o.b, o.h, fuerzas_o)
    nx, ny = len(po.luces_m) + 1, len(po.alturas_piso_m) + 1
    ds = _so.delta_s(max(_dp._q_escalar(po, res, fuerzas_o, lambda i, j: j * nx + i, nx, ny)))
    dem_s, _gob = _dp._demanda(po, modelo, vigas, res, w_pp, o.h, ds)
    paridad = max(abs(getattr(dem_s, k) - getattr(o.demanda_viga, k)) / max(1.0, abs(getattr(dem_s, k)))
                  for k in ("M_neg_apoyo", "M_pos_apoyo", "M_pos_vano", "V_max", "V_centro", "V_gravedad", "w_grav"))
    lote1, tpl1, *_r = _dp._lote_vectorizado(po, ctx, np.array([o.b]), np.array([o.h]), con_columnas=True)
    casos = [k for k in ("D", "L", "E") if k in res]
    nx = tpl1.nx
    for ic, (st, i, _g, _kt) in enumerate(tpl1.columnas):
        for ci, caso in enumerate(casos):
            ref = res[caso].f_extremos[st * nx + i]
            dif = float(np.max(np.abs(ref - lote1.col_f[0, ic, :, ci]))) / max(1.0, float(np.max(np.abs(ref))))
            paridad = max(paridad, dif)
    if verificar and paridad > PARIDAD_MAX:
        raise RuntimeError(f"La ruta vectorizada difiere de la escalar de referencia ({paridad:.2e}); no se entrega el resultado")
    basal = None
    if cbz is not None:
        ny = len(po.alturas_piso_m) + 1
        basal = _dp._derivar_basal(po, ctx, o, res, (lambda i, j: j * nx + i), nx, ny, cbz, pesos_o)
    return paridad, basal
