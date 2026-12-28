"""Métodos energéticos y de flexibilidad sobre el pórtico plano (#1240 F2).

- Trabajo virtual (carga unitaria): Δ = Σ ∫ m·(M/EI + κ_T) dx + Σ n·(N·L/EA + α·ΔT·L + e), con M, N del estado real y
  m, n del estado virtual (fuerza o par unitario en el punto y la dirección pedidos). κ_T = α·ΔT_gradiente/h es la
  curvatura térmica y e el error de fabricación (barra más larga en e).
- Castigliano (segunda vía, solo con cargas): Δ = ∂U/∂P, con U = Σ ∫ M²/2EI dx + Σ N²L/2EA y P una carga ficticia en
  el punto; U es cuadrática en P, así que la diferencia central es exacta salvo redondeo.
- Método de las fuerzas: se liberan los redundantes declarados (reacciones de apoyo) hasta una estructura primaria
  isostática y se impone la compatibilidad δ·X = −Δ0, con δij = Σ ∫ mi·mj/EI + ni·nj·L/EA.

La temperatura y los errores de fabricación entran al estado real como fuerzas de empotramiento f0 = −k·d, con d la
deformación libre del elemento, para que valgan también en estructuras hiperestáticas.

Verificación independiente (#1245): el desplazamiento por trabajo virtual se compara con el de la rigidez directa;
las redundantes y los momentos de extremo del método de las fuerzas, con los de la rigidez. Si no coinciden, el motor
se abstiene. Las integrales se hacen con Gauss–Legendre de 3 puntos por elemento (exacta hasta grado 5: M es a lo sumo
cuadrático y M² cuártico).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .portico import Caso, Portico

GDL = {"ux": 0, "uy": 1, "rz": 2}
TOL = 1e-7
_GL = (np.array([-math.sqrt(0.6), 0.0, math.sqrt(0.6)]), np.array([5 / 9, 8 / 9, 5 / 9]))


@dataclass(frozen=True)
class Deformacion:
    """Deformación impuesta en un elemento: temperatura uniforme y gradiente (inferior − superior), error de longitud."""
    alfa: float = 0.0
    dt_uniforme: float = 0.0
    dt_gradiente: float = 0.0
    peralte: float = 1.0
    error: float = 0.0

    def curvatura(self) -> float:
        return self.alfa * self.dt_gradiente / self.peralte

    def alargamiento(self, L: float) -> float:
        return self.alfa * self.dt_uniforme * L + self.error


def empotramiento_termico(modelo: Portico, deformaciones: dict[int, Deformacion]) -> dict[int, np.ndarray]:
    out = {}
    for idx, d in deformaciones.items():
        e = modelo.elementos[idx]
        L = modelo.longitud(e)
        k = modelo._k_local(e, L)
        kap = d.curvatura()
        libre = np.array([0.0, 0.0, -kap * L / 2, d.alargamiento(L), 0.0, kap * L / 2])
        out[idx] = -k @ libre
    return out


def grado_hiperestaticidad(modelo: Portico) -> int:
    """3m − c + r − 3j + G: c extremos articulados, G nudos con todas las barras articuladas (su giro no existe y la
    restricción de giro que tengan no aporta reacción)."""
    llegan: dict[int, list[bool]] = {}
    for e in modelo.elementos:
        llegan.setdefault(e.i, []).append(e.rotula_i)
        llegan.setdefault(e.j, []).append(e.rotula_j)
    todos_art = {n for n, rs in llegan.items() if all(rs)}
    c = sum(len(e.liberados) for e in modelo.elementos)
    r = sum(sum(1 for k, v in enumerate(res) if v and not (k == 2 and n in todos_art)) for n, res in modelo.apoyos.items())
    return 3 * len(modelo.elementos) - c + r - 3 * len(modelo.nodos) + len(todos_art)


def _producto(modelo: Portico, ra, rb, deform: dict[int, Deformacion] | None = None) -> tuple[float, list[dict]]:
    """Σ ∫ Mb·(Ma/EI + κ) dx + Σ Nb·(Na·L/EA + δ) con el detalle por elemento."""
    total, det = 0.0, []
    for idx, e in enumerate(modelo.elementos):
        L = modelo.longitud(e)
        xs = (L / 2) * (_GL[0] + 1)
        w = _GL[1] * L / 2
        ma, mb = modelo.diagrama(ra, idx, xs)["M"], modelo.diagrama(rb, idx, xs)["M"]
        na, nb = -ra.f_extremos[idx][0], -rb.f_extremos[idx][0]
        d = (deform or {}).get(idx)
        flex = float(np.sum(w * ma * mb)) / (e.E * e.I)
        axial = na * nb * L / (e.E * e.A)
        term = float(np.sum(w * mb)) * d.curvatura() + nb * d.alfa * d.dt_uniforme * L if d else 0.0
        fab = nb * d.error if d else 0.0
        det.append(dict(elemento=idx, flexion=flex, axial=axial, temperatura=term, fabricacion=fab))
        total += flex + axial + term + fab
    return total, det


def _energia(modelo: Portico, r) -> float:
    u = 0.0
    for idx, e in enumerate(modelo.elementos):
        L = modelo.longitud(e)
        xs = (L / 2) * (_GL[0] + 1)
        m = modelo.diagrama(r, idx, xs)["M"]
        n = -r.f_extremos[idx][0]
        u += float(np.sum(_GL[1] * L / 2 * m * m)) / (2 * e.E * e.I) + n * n * L / (2 * e.E * e.A)
    return u


def _unitaria(nudo: int, gdl: str, valor: float = 1.0) -> dict[int, tuple[float, float, float]]:
    v = [0.0, 0.0, 0.0]
    v[GDL[gdl]] = valor
    return {nudo: tuple(v)}


def _sumar(nod: dict, extra: dict) -> dict:
    out = dict(nod)
    for k, v in extra.items():
        out[k] = tuple(a + b for a, b in zip(out.get(k, (0.0, 0.0, 0.0)), v))
    return out


def trabajo_virtual(modelo: Portico, caso: Caso, nudo: int, gdl: str, deform: dict[int, Deformacion]) -> dict:
    if not 0 <= nudo < len(modelo.nodos):
        raise ValueError(f"Nudo inexistente {nudo}")
    if nudo in modelo.apoyos and modelo.apoyos[nudo][GDL[gdl]]:
        raise ValueError(f"El nudo {nudo} tiene restringido {gdl}: su desplazamiento es cero por apoyo")
    if gdl == "rz" and nudo in modelo.giro_liberado:
        raise ValueError(f"El nudo {nudo} es una rótula de todas sus barras: cada barra gira distinto y el giro del nudo "
                         "no está definido")
    f0 = empotramiento_termico(modelo, deform)
    real = modelo.resolver(Caso(caso.nombre, caso.nodales, caso.uniformes, f0))
    virtual = modelo.resolver(Caso("virtual", _unitaria(nudo, gdl)))
    delta, detalle = _producto(modelo, real, virtual, deform)
    rigidez = float(real.u[nudo, GDL[gdl]])
    escala = max(abs(rigidez), abs(delta), 1e-15)
    res_k = abs(delta - rigidez) / escala
    cast = None
    if not deform:
        cargas = [abs(v) for t in caso.nodales.values() for v in t] + [abs(w) * modelo.longitud(modelo.elementos[k])
                                                                         for k, w in caso.uniformes.items()]
        p = max(cargas + [1.0])
        up = _energia(modelo, modelo.resolver(Caso("+", _sumar(caso.nodales, _unitaria(nudo, gdl, p)), caso.uniformes)))
        um = _energia(modelo, modelo.resolver(Caso("-", _sumar(caso.nodales, _unitaria(nudo, gdl, -p)), caso.uniformes)))
        cast = (up - um) / (2 * p)
        # U es del orden de p²·flexibilidad: el redondeo de la diferencia escala con ella, no con Δ
        res_c = abs(cast - delta) / max(escala, 1e-12 * abs(up) / p)
    else:
        res_c = 0.0
    if res_k > TOL or res_c > 1e-5:
        raise ValueError(f"Abstención: el trabajo virtual ({delta:.6g}) no coincide con la rigidez directa ({rigidez:.6g})"
                         + (f" o con Castigliano ({cast:.6g})" if cast is not None else "")
                         + f" (residuos {res_k:.2e}, {res_c:.2e})")
    return dict(real=real, virtual=virtual, delta=delta, detalle=detalle, rigidez=rigidez, castigliano=cast,
                residuo_rigidez=res_k, residuo_castigliano=res_c if cast is not None else None)


def metodo_fuerzas(modelo: Portico, caso: Caso, redundantes: list[tuple[int, str]], deform: dict[int, Deformacion],
                   grado_max: int) -> dict:
    g = grado_hiperestaticidad(modelo)
    if g == 0:
        raise ValueError("La estructura es isostática: no hay redundantes que liberar (use el pórtico o el trabajo virtual)")
    if g > grado_max:
        raise ValueError(f"Abstención: grado de hiperestaticidad {g} > {grado_max}; el método de las fuerzas a mano no es "
                         "el adecuado, use la rigidez directa (/analisis/portico)")
    if len(redundantes) != g:
        raise ValueError(f"El grado de hiperestaticidad es {g}: declare exactamente {g} redundantes (hay {len(redundantes)})")
    if len(set(redundantes)) != len(redundantes):
        raise ValueError("Redundantes repetidas")
    apoyos = {n: list(v) for n, v in modelo.apoyos.items()}
    for n, gd in redundantes:
        if n not in apoyos or not apoyos[n][GDL[gd]]:
            raise ValueError(f"La redundante ({n}, {gd}) no es una reacción: el nudo no tiene restringido ese movimiento")
        apoyos[n][GDL[gd]] = False
    apoyos_p = {n: tuple(v) for n, v in apoyos.items() if any(v)}
    try:
        prim = Portico(modelo.nodos, modelo.elementos, apoyos_p)
    except ValueError as ex:
        raise ValueError(f"Abstención: al liberar esas redundantes la estructura primaria es inestable ({ex}); elija otras") from ex
    if grado_hiperestaticidad(prim) != 0:
        raise ValueError("La estructura primaria no es isostática: elija otras redundantes")
    f0 = empotramiento_termico(prim, deform)
    r0 = prim.resolver(Caso(caso.nombre, caso.nodales, caso.uniformes, f0))
    ri = [prim.resolver(Caso(f"X{k}", _unitaria(n, gd))) for k, (n, gd) in enumerate(redundantes)]
    d = np.array([[_producto(prim, ri[a], ri[b])[0] for b in range(g)] for a in range(g)])
    d0 = np.array([_producto(prim, r0, ri[a], deform)[0] for a in range(g)])
    X = np.linalg.solve(d, -d0)
    # Comparación con la rigidez directa de la estructura original.
    full = modelo.resolver(Caso(caso.nombre, caso.nodales, caso.uniformes, empotramiento_termico(modelo, deform)))
    xk = np.array([full.reacciones[n][GDL[gd]] for n, gd in redundantes])
    esc = max(float(np.abs(xk).max()), float(np.abs(X).max()), 1e-12)
    res_x = float(np.abs(X - xk).max()) / esc
    mf, mk = [], []
    for idx in range(len(modelo.elementos)):
        mf.append(r0.f_extremos[idx] + sum(X[a] * ri[a].f_extremos[idx] for a in range(g)))
        mk.append(full.f_extremos[idx])
    esc_m = max(max(float(np.abs(v).max()) for v in mk), 1e-12)
    res_m = max(float(np.abs(a - b).max()) for a, b in zip(mf, mk)) / esc_m
    if max(res_x, res_m) > TOL:
        raise ValueError(f"Abstención: el método de las fuerzas no coincide con la rigidez directa (redundantes "
                         f"{res_x:.2e}, fuerzas de extremo {res_m:.2e})")
    return dict(grado=g, d=d, d0=d0, X=X, x_rigidez=xk, extremos=mf, residuo=max(res_x, res_m))
