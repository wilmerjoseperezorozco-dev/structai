"""Corte del refuerzo longitudinal de vigas por la envolvente de momentos (#1294): barras continuas mínimas + bastones.

Por nivel (una viga diseñada por nivel, la misma en todos los vanos):

1. **Barras continuas** de cara exterior a cara exterior, con gancho de 90° en los extremos. Se toma el mayor número que
   exijan:
   - al menos 2 arriba y abajo (C.21.5.2.1 DES; C.21.3.4.3 DMO; en DMI, 2 de montaje arriba, por construcción);
   - As,mín de C.10.5.1 en cualquier sección, arriba y abajo (DES y DMO; en DMI, abajo);
   - en cualquier sección, ¼ (DES, C.21.5.2.2) o ⅕ (DMO, C.21.3.4.4) de la mayor resistencia en las caras;
   - abajo: ¼ del refuerzo positivo hasta el apoyo (C.12.11.1); en la cara, Mn⁺ ≥ ½·Mn⁻ (DES) o ⅓·Mn⁻ (DMO); y la
     demanda positiva de la envolvente en las caras.
2. **Bastones superiores** en cada apoyo, con el número de barras que pide la demanda de esa cara. Se prolongan más allá
   del punto de inflexión de la envolvente max(d, 12db, ln/16) (C.12.12.3), así que terminan en zona de compresión y no
   activan C.12.10.5. Además, al menos d o 12db más allá del corte teórico (C.12.10.3) y ℓd desde la cara, con ψt = 1,3
   (C.12.2.4(a)). Cruzan el nudo interior; en el nudo exterior terminan con gancho de 90°.
3. **Bastones inferiores** en cada vano donde la envolvente positiva supera la resistencia de las continuas. Se extienden
   max(d, 12db) más allá del corte teórico (C.12.10.3) y ℓd a cada lado del momento máximo. Donde terminan en tracción se
   verifica C.12.10.5.1 (Vu ≤ ⅔·φVn); si no se cumple, el bastón se lleva hasta la cara y 150 mm dentro del apoyo.

Verificación independiente: en una malla fina de cada vano se recuentan las barras presentes y se comprueba que
φMn(barras presentes) ≥ Mu de la envolvente, arriba y abajo. El margen mínimo va en la respuesta; si es negativo, el flujo
se abstiene.
"""
from __future__ import annotations

import importlib
import math
from dataclasses import dataclass

import numpy as np

from . import cartilla_portico as cart
from . import diseno_portico as _dp

_fig = importlib.import_module("motor_concreto.figuras_acero")
_viga = importlib.import_module("motor_concreto.viga")
_dv = _dp._dv
_cb = _dp._cb
PHI_FLEXION, PHI_CORTANTE = 0.9, 0.75
PSI_T_SUPERIOR = 1.3            # C.12.2.4(a): más de 300 mm de concreto fresco debajo de la barra
FRACCION_SECCION = {"DES": 0.25, "DMO": 0.20, "DMI": 0.0}     # C.21.5.2.2 / C.21.3.4.4
FRACCION_CARA_POSITIVA = {"DES": 0.5, "DMO": 1 / 3, "DMI": 0.0}
DENTRO_APOYO_MM = 150.0         # C.12.11.1
PUNTOS = 401


@dataclass(frozen=True)
class CortePiso:
    piso: int
    continuas_superior: int
    continuas_inferior: int
    ld_superior_mm: float
    ld_inferior_mm: float
    margen_superior_knm: float     # mín(φMn presente − Mu⁻) en la malla
    margen_inferior_knm: float
    renglones: tuple            # cart.Renglon de las barras longitudinales de la viga (continuas + bastones)
    kg_corridas: float          # las mismas vigas con todas las barras corridas
    kg_con_bastones: float


def _n_para(m_knm: float, a1: float, b: float, d: float, fc: float, fy: float, n_max: int) -> int:
    """Menor número de barras con φMn ≥ m (n_max si ninguno alcanza)."""
    for n in range(1, n_max + 1):
        if PHI_FLEXION * _dv._mn_nominal(n * a1, b, d, fc, fy)[0] >= m_knm - 1e-9:
            return n
    return n_max


def _barra(marca, piso, uso, dia, n, a, b, gancho_izq, gancho_der, norma) -> cart.Renglon:
    largo = b - a
    pierna = cart.pierna_gancho_90_m(dia)
    if gancho_izq and gancho_der:
        f = _fig.barra_C(dia, largo, pierna, pierna)
    elif gancho_izq or gancho_der:
        f = _fig.barra_L(dia, largo, pierna)
    else:
        f = _fig.barra_recta(dia, largo)
    return cart.Renglon(marca, "viga", piso, uso, dia, f.tipo, n, f.longitud_corte_m, norma)


def _primera(mask: np.ndarray) -> int | None:
    i = np.flatnonzero(mask)
    return int(i[0]) if i.size else None


def cortar_nivel(p: _dp.ProyectoPortico, pisos, j: int, modelo, res, vigas, fc: float) -> CortePiso:
    rp = pisos[j]
    dv = rp.viga
    k = j + 1
    rec, fy = p.recubrimiento_mm, p.fy_mpa
    nivel = dv.nivel
    a1 = _viga.AREA_MM2[dv.dia]
    db = _fig._db(dv.dia)
    d = _dv._d(dv.h, dv.dia, dv.estribo_dia, rec)
    mn = lambda n: _dv._mn_nominal(n * a1, dv.b, d, fc, fy)[0]                      # noqa: E731
    c_ext = rp.seccion.c
    c_cara = min(c_ext, pisos[j + 1].seccion.c) if j + 1 < len(pisos) else c_ext
    ld = _fig.longitud_desarrollo_traccion_mm(dv.dia, fc, fy)
    ld_sup = max(ld * (PSI_T_SUPERIOR if dv.h - rec - db > 300.0 else 1.0), 300.0)
    ld_inf = ld
    ext = max(d, 12 * db)
    as_min = max(math.sqrt(fc) / (4 * fy), 1.4 / fy) * dv.b * d                     # C.10.5.1
    n_asmin = math.ceil(as_min / a1 - 1e-9)
    mn_cara = max(mn(dv.n_sup), mn(dv.n_inf))
    frac = FRACCION_SECCION[nivel]
    # C.21.5.2.2 / C.21.3.4.4 comparan resistencias (nominales): Mn(n) ≥ frac·Mn_cara
    n_frac = next((n for n in range(1, max(dv.n_sup, dv.n_inf) + 1) if mn(n) >= frac * mn_cara - 1e-9), 0) if frac else 0
    sismico = nivel in ("DES", "DMO")

    xs_eje = np.concatenate([[0.0], np.cumsum(p.luces_m)])
    envs = []
    for v, kel in enumerate(vigas):
        L = p.luces_m[v]
        xi, xf = c_cara / 2000.0, L - c_cara / 2000.0
        env = _cb.envolvente(modelo, res, kel, n=PUNTOS, posiciones_extra=(xi, xf))
        envs.append((L, xi, xf, env))
    m_pos_caras = max(max(e.en(xi)["M_max"], e.en(xf)["M_max"], 0.0) for L, xi, xf, e in envs)

    n_c_sup = min(dv.n_sup, max(2, n_asmin if sismico else 0, n_frac))
    n_c_inf = min(dv.n_inf, max(2, math.ceil(dv.n_inf / 4), n_asmin, n_frac,
                                next((n for n in range(1, dv.n_inf + 1)
                                      if mn(n) >= FRACCION_CARA_POSITIVA[nivel] * mn(dv.n_sup) - 1e-9), dv.n_inf),
                                _n_para(m_pos_caras, a1, dv.b, d, fc, fy, dv.n_inf)))
    phi_c_sup, phi_c_inf = PHI_FLEXION * mn(n_c_sup), PHI_FLEXION * mn(n_c_inf)

    # extremos globales de las barras (m): cara exterior − recubrimiento
    x_izq, x_der = -c_ext / 2000.0 + rec / 1000.0, xs_eje[-1] + c_ext / 2000.0 - rec / 1000.0
    renglones = []
    norma_c = "C.21.5.2.1, C.21.5.2.2, C.12.11.1" if nivel == "DES" else ("C.21.3.4.3, C.21.3.4.4, C.12.11.1" if nivel == "DMO"
                                                                          else "C.10.5.1, C.12.11.1")
    renglones.append(_barra(f"V{k}-S", k, "superior", dv.dia, n_c_sup, x_izq, x_der, True, True, norma_c))
    renglones.append(_barra(f"V{k}-I", k, "inferior", dv.dia, n_c_inf, x_izq, x_der, True, True, norma_c))

    # ---- bastones superiores: un grupo por apoyo
    grupos = []      # [a, b, n]
    for s in range(len(xs_eje)):
        lados = []
        if s > 0:
            lados.append(("izq", envs[s - 1]))
        if s < len(envs):
            lados.append(("der", envs[s]))
        mu = 0.0
        for lado, (L, xi, xf, e) in lados:
            mu = max(mu, -e.en(xf if lado == "izq" else xi)["M_min"])
        n_req = _n_para(mu, a1, dv.b, d, fc, fy, dv.n_sup)
        if n_req <= n_c_sup:
            continue
        a_g = x_izq if s == 0 else None
        b_g = x_der if s == len(xs_eje) - 1 else None
        for lado, (L, xi, xf, e) in lados:
            ln = xf - xi
            req = np.maximum(-e.M_min, 0.0)
            if lado == "der":       # desde la cara izquierda del vano hacia la derecha
                dentro = (e.x >= xi) & (e.x <= xf)
                xx, rr = e.x[dentro], req[dentro]
                dist = xx - xi
            else:                   # desde la cara derecha del vano hacia la izquierda
                dentro = (e.x >= xi) & (e.x <= xf)
                xx, rr = e.x[dentro][::-1], req[dentro][::-1]
                dist = xf - xx
            i_corte, i_pi = _primera(rr <= phi_c_sup), _primera(rr <= 1e-9)
            if i_pi is None:
                largo = ln
            else:
                d_corte = dist[i_corte] if i_corte is not None else dist[i_pi]
                largo = max(d_corte + ext / 1000.0, dist[i_pi] + max(d, 12 * db, ln * 1000 / 16) / 1000.0, ld_sup / 1000.0)
            largo = min(largo, ln)
            x0 = xs_eje[s - 1] if lado == "izq" else xs_eje[s]
            if lado == "izq":
                a_g = x0 + (xf - largo)
            else:
                b_g = x0 + xi + largo
        grupos.append([a_g, b_g, n_req - n_c_sup])
    grupos.sort()
    fusion = []
    for g in grupos:
        if fusion and g[0] <= fusion[-1][1] + 1e-9:
            fusion[-1][1] = max(fusion[-1][1], g[1])
            fusion[-1][2] = max(fusion[-1][2], g[2])
        else:
            fusion.append(list(g))
    for m, (a_g, b_g, n) in enumerate(fusion, start=1):
        renglones.append(_barra(f"V{k}-SB{m}", k, "superior_baston", dv.dia, n, a_g, b_g, abs(a_g - x_izq) < 1e-9,
                                abs(b_g - x_der) < 1e-9, "C.12.10.3, C.12.12.3, C.12.2.4(a)"))

    # ---- bastones inferiores: uno por vano
    av = 2 * _viga.AREA_MM2[dv.estribo_dia]
    bastones_inf = []
    for v, (L, xi, xf, e) in enumerate(envs):
        req = np.maximum(e.M_max, 0.0)
        dentro = (e.x >= xi) & (e.x <= xf)
        mu = float(req[dentro].max())
        n_req = _n_para(mu, a1, dv.b, d, fc, fy, dv.n_inf)
        if n_req <= n_c_inf:
            continue
        sobre = dentro & (req > phi_c_inf + 1e-9)
        idx = np.flatnonzero(sobre)
        xa, xb = e.x[idx[0]], e.x[idx[-1]]
        x_max = e.x[dentro][int(np.argmax(req[dentro]))]
        ini = min(xa - ext / 1000.0, x_max - ld_inf / 1000.0)
        fin = max(xb + ext / 1000.0, x_max + ld_inf / 1000.0)

        def _cortante_ok(x: float) -> bool:
            dc = min(x - xi, xf - x) * 1000.0
            s = dv.s_conf if (nivel != "DMI" and dc <= 2 * dv.h) else dv.s_centro
            vc = 0.0 if (nivel == "DES" and dc <= 2 * dv.h) else 0.17 * math.sqrt(fc) * dv.b * d
            phi_vn = PHI_CORTANTE * (vc + av * fy * d / s) / 1000.0
            q = e.en(x)
            return max(abs(q["V_max"]), abs(q["V_min"])) <= 2.0 / 3.0 * phi_vn + 1e-9      # C.12.10.5.1
        ini = xi - DENTRO_APOYO_MM / 1000.0 if (ini <= xi or not _cortante_ok(ini)) else ini
        fin = xf + DENTRO_APOYO_MM / 1000.0 if (fin >= xf or not _cortante_ok(fin)) else fin
        x0 = xs_eje[v]
        bastones_inf.append((x0 + ini, x0 + fin, n_req - n_c_inf))
    for m, (a_g, b_g, n) in enumerate(bastones_inf, start=1):
        renglones.append(_barra(f"V{k}-IB{m}", k, "inferior_baston", dv.dia, n, a_g, b_g, False, False,
                                "C.12.10.3, C.12.10.5.1, C.12.11.1"))

    # ---- verificación independiente: barras presentes contra la envolvente
    marg_s = marg_i = math.inf
    for v, (L, xi, xf, e) in enumerate(envs):
        dentro = (e.x >= xi) & (e.x <= xf)
        for x, mmin, mmax in zip(e.x[dentro], e.M_min[dentro], e.M_max[dentro]):
            X = xs_eje[v] + x
            ns = n_c_sup + sum(n for a_g, b_g, n in fusion if a_g - 1e-9 <= X <= b_g + 1e-9)
            ni = n_c_inf + sum(n for a_g, b_g, n in bastones_inf if a_g - 1e-9 <= X <= b_g + 1e-9)
            marg_s = min(marg_s, PHI_FLEXION * mn(ns) - max(-mmin, 0.0))
            marg_i = min(marg_i, PHI_FLEXION * mn(ni) - max(mmax, 0.0))
    if marg_s < -1e-6 or marg_i < -1e-6:
        raise ValueError(f"Bastones del nivel {k}: alguna sección queda sin cubrir (margen superior {marg_s:.2f} kN·m, "
                         f"inferior {marg_i:.2f} kN·m); revise el diseño de la viga")
    corrida = _barra("x", k, "superior", dv.dia, dv.n_sup + dv.n_inf, x_izq, x_der, True, True, "")
    return CortePiso(piso=k, continuas_superior=n_c_sup, continuas_inferior=n_c_inf, ld_superior_mm=ld_sup,
                     ld_inferior_mm=ld_inf, margen_superior_knm=marg_s, margen_inferior_knm=marg_i,
                     renglones=tuple(renglones), kg_corridas=corrida.kg, kg_con_bastones=sum(r.kg for r in renglones))
