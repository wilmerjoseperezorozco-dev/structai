"""F2b de #1203 (#1195): de las densidades de la optimización topológica a una cercha puntal-tensor.

Procedimiento del F0 (docs/investigacion/TOPOLOGIA_PUNTAL_TENSOR_F0_2026-12.md §5):
1. binarizar las densidades con un umbral declarado (0,5 por defecto);
2. adelgazar hasta un esqueleto de un píxel con Zhang y Suen (1984);
3. detectar nodos (extremos y bifurcaciones), recorrer las ramas y fusionar los nodos cercanos;
4. simplificar: contraer las ramas cortas que llegan a una carga o un apoyo, quitar ramas colgantes sin carga ni apoyo, enderezar nodos de paso (grado 2) y llevar cada carga y
   cada apoyo a su nodo más cercano;
5. analizar la cercha con `puntal_tensor.resolver`: si no es isostática o es un mecanismo, ABSTENCIÓN (la F3 lo
   propone al ingeniero); si lo es, cada barra se clasifica como puntal o tensor por el signo de su fuerza y la cercha
   se verifica por el Apéndice C-A con `puntal_tensor.verificar`.

Métricas: se reporta el acero que pide la cercha (Σ T·L/(φ·fy), indicador SR). STS y TRS de Xia et al. (2020)
quedan pendientes hasta leer sus definiciones en el artículo: no se inventan.

Los anchos de puntales y apoyos no salen del esqueleto: son datos declarados (un ancho uniforme editable).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

import numpy as np

from .puntal_tensor import Apoyo, Barra, ModeloPuntalTensor, ResultadoPuntalTensor, PHI, resolver, verificar

UMBRAL_DEFECTO = 0.5
_VECINOS = ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))   # P2..P9 de Zhang y Suen


def binarizar(densidades: np.ndarray, umbral: float = UMBRAL_DEFECTO) -> np.ndarray:
    if not 0.0 < umbral < 1.0:
        raise ValueError("umbral en (0, 1)")
    return np.asarray(densidades) > umbral


def zhang_suen(img: np.ndarray) -> np.ndarray:
    """Adelgazamiento de Zhang y Suen (1984): dos subiteraciones hasta que no cambia ningún píxel."""
    a = np.pad(np.asarray(img, bool).astype(np.uint8), 1)
    while True:
        cambio = False
        for paso in (0, 1):
            p = [np.roll(np.roll(a, -di, 0), -dj, 1) for di, dj in _VECINOS]      # p[k] = vecino P(k+2)
            b = sum(p)
            seq = p + [p[0]]
            transiciones = sum(((seq[k] == 0) & (seq[k + 1] == 1)).astype(np.uint8) for k in range(8))
            p2, p4, p6, p8 = p[0], p[2], p[4], p[6]
            if paso == 0:
                c1, c2 = p2 * p4 * p6, p4 * p6 * p8
            else:
                c1, c2 = p2 * p4 * p8, p2 * p6 * p8
            borrar = (a == 1) & (b >= 2) & (b <= 6) & (transiciones == 1) & (c1 == 0) & (c2 == 0)
            borrar[0, :] = borrar[-1, :] = borrar[:, 0] = borrar[:, -1] = False
            if borrar.any():
                a[borrar] = 0
                cambio = True
        if not cambio:
            return a[1:-1, 1:-1].astype(bool)


@dataclass(frozen=True)
class Grafo:
    nodos: dict[str, tuple[float, float]]      # (x, z) en m
    aristas: tuple[tuple[str, str], ...]


def _vecinos_px(sk: np.ndarray, i: int, j: int):
    for di, dj in _VECINOS:
        y, x = i + di, j + dj
        if 0 <= y < sk.shape[0] and 0 <= x < sk.shape[1] and sk[y, x]:
            yield y, x


def grafo_del_esqueleto(sk: np.ndarray, dx_m: float, dz_m: float, tolerancia_fusion_m: float,
                        forzados: tuple[tuple[int, int], ...] = ()) -> Grafo:
    """Nodos = píxeles con grado ≠ 2; las ramas entre ellos son aristas. Los nodos a menos de la tolerancia se
    fusionan (centroide). `forzados` son píxeles que también son nodos (los de las cargas y los apoyos). Fila 0 = borde superior; el centro del píxel (i, j) está en x = (j + ½)·dx,
    z = (nely − i − ½)·dz."""
    nely = sk.shape[0]
    pix = [(int(i), int(j)) for i, j in zip(*np.nonzero(sk))]
    enc = set(pix)

    def cruces(q):
        # número de cruce: transiciones 0→1 alrededor del píxel (1 = extremo, 2 = línea, ≥ 3 = bifurcación); a
        # diferencia del conteo de vecinos, no marca como nodo los escalones diagonales de una línea
        v = [((q[0] + di, q[1] + dj) in enc) for di, dj in _VECINOS]
        return sum(1 for k in range(8) if not v[k] and v[(k + 1) % 8]) or (1 if any(v) else 0)
    clave = {q for q in pix if cruces(q) != 2} | {q for q in forzados if q in enc}
    if not clave and pix:
        clave = {pix[0]}
    coord = {q: ((q[1] + 0.5) * dx_m, (nely - q[0] - 0.5) * dz_m) for q in pix}
    padre = {q: q for q in clave}

    def raiz(q):
        while padre[q] != q:
            padre[q] = padre[padre[q]]
            q = padre[q]
        return q
    forz = set(forzados)
    lista = sorted(clave)
    for ia in range(len(lista)):
        for ib in range(ia + 1, len(lista)):
            qa, qb = lista[ia], lista[ib]
            if qa in forz and qb in forz:
                continue                       # dos cargas o apoyos no se funden entre sí
            (xa, za), (xb, zb) = coord[qa], coord[qb]
            if math.hypot(xa - xb, za - zb) <= tolerancia_fusion_m:
                ra, rb = raiz(qa), raiz(qb)
                if ra != rb:
                    padre[ra if ra not in forz else rb] = rb if ra not in forz else ra
    grupos: dict[tuple[int, int], list] = {}
    for q in clave:
        grupos.setdefault(raiz(q), []).append(q)
    nombre, nodos = {}, {}
    for k, (r, qs) in enumerate(sorted(grupos.items())):
        n = f"N{k}"
        fz = [q for q in qs if q in forz]
        base = fz if fz else qs                # un nodo forzado conserva su posición
        nodos[n] = (float(np.mean([coord[q][0] for q in base])), float(np.mean([coord[q][1] for q in base])))
        for q in qs:
            nombre[q] = n
    aristas = set()
    for q in clave:
        for v in _vecinos_px(sk, *q):
            vistos = {q, v}
            cur = v
            while cur not in clave:
                sig = [w for w in _vecinos_px(sk, *cur) if w not in vistos]
                if not sig:
                    break
                sig.sort(key=lambda w: (w not in clave, abs(w[0] - cur[0]) + abs(w[1] - cur[1])))
                cur = sig[0]
                vistos.add(cur)
            if cur in clave and nombre[cur] != nombre[q]:
                aristas.add(tuple(sorted((nombre[q], nombre[cur]))))
    return Grafo(nodos, tuple(sorted(aristas)))


def _cercano(nodos: dict[str, tuple[float, float]], p: tuple[float, float]) -> tuple[str, float]:
    n = min(nodos, key=lambda k: math.hypot(nodos[k][0] - p[0], nodos[k][1] - p[1]))
    return n, math.hypot(nodos[n][0] - p[0], nodos[n][1] - p[1])


def simplificar(g: Grafo, protegidos: set[str], rama_corta_m: float = 0.0) -> Grafo:
    """Hasta que no cambie nada:
    - contrae la rama de un nodo protegido (carga o apoyo) de grado 1 cuando mide ≤ `rama_corta_m`: es el artefacto
      del esqueleto en las uniones agudas, donde la bifurcación queda hacia adentro del material;
    - quita ramas colgantes (nodos de grado 1 no protegidos);
    - elimina nodos de paso de grado 2 casi colineales (< 10°) que no estén protegidos."""
    nodos, aristas = dict(g.nodos), set(g.aristas)
    while True:
        grado = {n: 0 for n in nodos}
        for a, b in aristas:
            grado[a] += 1
            grado[b] += 1
        contraer = None
        for n in protegidos:
            if grado.get(n) == 1:
                (o,) = [x for e in aristas if n in e for x in e if x != n]
                if o not in protegidos and math.dist(nodos[n], nodos[o]) <= rama_corta_m:
                    contraer = (n, o)
                    break
        if contraer:
            n, o = contraer
            aristas = {tuple(sorted((n if a == o else a, n if b == o else b))) for a, b in aristas}
            aristas = {e for e in aristas if e[0] != e[1]}
            nodos.pop(o)
            continue
        hojas = [n for n, k in grado.items() if k <= 1 and n not in protegidos]
        if hojas:
            for n in hojas:
                nodos.pop(n)
                aristas = {e for e in aristas if n not in e}
            continue
        hecho = False
        for n, k in grado.items():
            if k != 2 or n in protegidos:
                continue
            (a,), (b,) = [[x for x in e if x != n] for e in aristas if n in e]
            va = np.subtract(nodos[a], nodos[n])
            vb = np.subtract(nodos[b], nodos[n])
            cos = float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb)))
            if cos < -math.cos(math.radians(10)) and a != b:
                aristas = {e for e in aristas if n not in e} | {tuple(sorted((a, b)))}
                nodos.pop(n)
                hecho = True
                break
        if not hecho:
            return Grafo(nodos, tuple(sorted(aristas)))


@dataclass(frozen=True)
class ResultadoEsqueleto:
    estado: str                                # "VERIFICADO" o "ABSTENCION"
    motivo_abstencion: str
    grafo: Grafo
    modelo: Optional[ModeloPuntalTensor]
    verificacion: Optional[ResultadoPuntalTensor]
    acero_requerido_cm3: float                 # Σ T·L/(φ·fy): indicador SR
    pendientes: tuple[str, ...]


def cercha_desde_densidades(densidades: np.ndarray, ancho_m: float, alto_m: float,
                            cargas: dict[tuple[float, float], tuple[float, float]],
                            apoyos: dict[tuple[float, float], Apoyo], espesor_mm: float, fc_mpa: float,
                            ancho_puntal_mm: float, fy_mpa: float = 420.0, umbral: float = UMBRAL_DEFECTO,
                            tolerancia_fusion_m: Optional[float] = None,
                            tolerancia_ubicacion_m: Optional[float] = None,
                            mover_a_puntos_declarados: bool = False,
                            rama_corta_m: Optional[float] = None) -> ResultadoEsqueleto:
    """Extrae la cercha de las densidades (nely × nelx) de un dominio de `ancho_m` × `alto_m` y la verifica.

    `cargas` y `apoyos` van por su posición física (x, z) en m: cada una se lleva al nodo del esqueleto más cercano;
    si queda a más de la tolerancia (por defecto el 10 % de la mayor dimensión: el esqueleto corre por el centro del
    material, a media franja del borde), abstención. Las ramas cortas de una carga o un apoyo (≤ `rama_corta_m`, por
    defecto el mismo 10 %) se contraen hacia ese nodo (artefacto de las uniones agudas). Los puntales llevan el ancho uniforme
    `ancho_puntal_mm` en los dos extremos (dato declarado)."""
    d = np.asarray(densidades, float)
    nely, nelx = d.shape
    dx, dz = ancho_m / nelx, alto_m / nely
    tol_f = tolerancia_fusion_m if tolerancia_fusion_m is not None else 3 * max(dx, dz)
    tol_u = tolerancia_ubicacion_m if tolerancia_ubicacion_m is not None else 0.1 * max(ancho_m, alto_m)
    rama = rama_corta_m if rama_corta_m is not None else 0.1 * max(ancho_m, alto_m)
    pend = ["Anchos de puntales y apoyos: dato uniforme declarado, no medido en el esqueleto.",
            "STS y TRS de Xia et al. (2020): pendientes hasta leer sus definiciones en el artículo.",
            f"Umbral de binarización {umbral}: la sensibilidad a este umbral no se reporta aquí."]
    sk = zhang_suen(binarizar(d, umbral))
    pix = np.argwhere(sk)
    if not len(pix):
        return ResultadoEsqueleto("ABSTENCION", "el esqueleto está vacío", Grafo({}, ()), None, None, 0.0, tuple(pend))
    xs, zs = (pix[:, 1] + 0.5) * dx, (nely - pix[:, 0] - 0.5) * dz
    forz = {}
    for p in list(cargas) + list(apoyos):
        k = int(np.argmin(np.hypot(xs - p[0], zs - p[1])))
        dist = float(math.hypot(xs[k] - p[0], zs[k] - p[1]))
        if dist > tol_u:
            return ResultadoEsqueleto("ABSTENCION", f"el punto {p} queda a {dist:.3f} m del esqueleto (> {tol_u:.3f} m): "
                                      "la OT no lleva material a esa carga o apoyo", Grafo({}, ()), None, None, 0.0,
                                      tuple(pend))
        forz[p] = (int(pix[k, 0]), int(pix[k, 1]))
    g0 = grafo_del_esqueleto(sk, dx, dz, tol_f, tuple(forz.values()))
    ubic = {p: _cercano(g0.nodos, ((q[1] + 0.5) * dx, (nely - q[0] - 0.5) * dz))[0] for p, q in forz.items()}
    if len(set(ubic.values())) < len(ubic):
        return ResultadoEsqueleto("ABSTENCION", "dos cargas o apoyos caen en el mismo nodo del esqueleto tras la fusión",
                                  g0, None, None, 0.0, tuple(pend))
    # por defecto los nodos de carga y apoyo quedan donde la OT pone el material (eje del esqueleto); con
    # mover_a_puntos_declarados se llevan al punto físico declarado (p. ej. la cara de la placa)
    nodos = dict(g0.nodos)
    if mover_a_puntos_declarados:
        for p, n in ubic.items():
            nodos[n] = p
    g = simplificar(Grafo(nodos, g0.aristas), set(ubic.values()), rama)
    cargas_n: dict[str, tuple[float, float]] = {}
    for p, (fx, fz) in cargas.items():
        x0, z0 = cargas_n.get(ubic[p], (0.0, 0.0))
        cargas_n[ubic[p]] = (x0 + fx, z0 + fz)
    apoyos_n = {ubic[p]: a for p, a in apoyos.items()}
    barras = tuple(Barra(a, b, "tensor") for a, b in g.aristas)
    try:
        m_prueba = ModeloPuntalTensor(g.nodos, barras, cargas_n, apoyos_n, espesor_mm, fc_mpa, fy_mpa)
    except ValueError as e:
        return ResultadoEsqueleto("ABSTENCION", f"cercha inválida: {e}", g, None, None, 0.0, tuple(pend))
    r = resolver(m_prueba)
    if isinstance(r, str):
        return ResultadoEsqueleto("ABSTENCION", f"{r} ({len(g.nodos)} nodos, {len(g.aristas)} barras): la F3 la propone "
                                  "al ingeniero para editarla", g, m_prueba, None, 0.0, tuple(pend))
    F, _ = r
    barras = tuple(Barra(b.i, b.j, "puntal" if Fk < 0 else "tensor",
                         ancho_puntal_mm if Fk < 0 else 0.0, ancho_puntal_mm if Fk < 0 else 0.0)
                   for b, Fk in zip(barras, F))
    m = ModeloPuntalTensor(g.nodos, barras, cargas_n, apoyos_n, espesor_mm, fc_mpa, fy_mpa)
    v = verificar(m)
    acero = 0.0
    for b, Fk in zip(barras, F):
        if Fk > 0:
            (xi, zi), (xj, zj) = g.nodos[b.i], g.nodos[b.j]
            acero += Fk * 1e3 / (PHI * fy_mpa) * math.hypot(xj - xi, zj - zi)   # mm² · m = cm³
    return ResultadoEsqueleto(v.estado, v.motivo_abstencion, g, m, v, acero, tuple(pend))
