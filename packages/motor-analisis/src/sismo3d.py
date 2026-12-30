"""Fuerza horizontal equivalente en 3D con torsión accidental, desplazamientos y derivas NSR-10 (#274, F1).

Numerales leídos en el corpus `nsr10_chunks` (2026-11-19):
  A.3.6.7.1  torsión accidental: la masa se desplaza ±0,05 de la dimensión del piso perpendicular a la dirección.
  A.3.6.7.2  la excentricidad centro de masa - centro de rigidez la refleja el propio modelo (diafragma rígido con el
             maestro en el centro de masa).
  A.3.6-2    Ax = [δmax / (1,2·δprom)]² ≤ 3,0 con irregularidad torsional 1aP o 1bP (Tabla A.3-6: 1aP si
             1,2 < δmax/δprom ≤ 1,4; 1bP si > 1,4; derivas de los extremos con la torsión accidental sin amplificar, Ax = 1).
  A.6.2-1    δt = r·θ;   A.6.2-4  δtot = |δcm| + |δt| + |δpd|   (δpd: F3, aquí solo se evalúa Qi).
  A.6.2-2    Qi = Pi·Δcm / (Vi·hpi): P-Δ obligatorio si Qi > 0,10; potencialmente inestable si Qi > 0,30.
  A.6.3.1.1  sin 1aP/1bP: deriva = diferencia de δcm entre pisos consecutivos (mayor de las dos direcciones).
  A.6.3-1    con 1aP/1bP: Δmax = √Σj (δtot,j^i − δtot,j^(i−1))² en todos los ejes de columna.
  A.6.4.1    Tabla A.6.4-1: 1,0 % hpi (concreto, acero, madera, mampostería que falla por flexión); 0,5 % hpi
             (mampostería que falla por cortante). A.6.4.1.1: con secciones fisuradas, deriva × 0,7.
             A.6.4.1.5: sin límite en edificaciones de un piso.
Las fuerzas por piso son Fs sin dividir por R (las de A.4.3, que entran a la deriva); las calcula motor-geopot.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .portico3d import Caso3D, Portico3D

EXCENTRICIDAD_ACCIDENTAL = 0.05
AX_MAX = 3.0
RAZON_1AP, RAZON_1BP = 1.2, 1.4
Q_PDELTA, Q_INESTABLE = 0.10, 0.30


def factor_p_delta(q: float) -> float | None:
    """A.6.2.3.2: con Qi > 0,10 las fuerzas internas por cargas laterales se multiplican por 1/(1 − Qi) en ese piso.
    None si Qi > 0,30 (potencialmente inestable: no hay factor aplicable sin C.10.11.6.2(b))."""
    if isinstance(q, bool) or not isinstance(q, (int, float)) or not math.isfinite(q) or q < 0:
        raise ValueError(f"Qi debe ser un número finito no negativo (A.6.2-2); se recibió {q!r}")
    if q > Q_INESTABLE:
        return None
    return 1.0 / (1.0 - q) if q > Q_PDELTA else 1.0


def _estado_p_delta(filas) -> str:
    """'no_requerido', 'incluido' (δpd sumado a las derivas) o 'inestable_no_verificado' (algún Qi > 0,30)."""
    qs = [f["Qi"] for f in filas]
    if any(q > Q_INESTABLE for q in qs):
        return "inestable_no_verificado"
    return "incluido" if any(q > Q_PDELTA for q in qs) else "no_requerido"
LIMITE_DERIVA = {"general": 0.010, "mamposteria_cortante": 0.005}
FACTOR_FISURADA = 0.7


@dataclass(frozen=True)
class Piso:
    """Datos de un piso, de abajo hacia arriba, en el mismo orden que sus diafragmas."""
    diafragma: str
    altura_entrepiso_m: float          # hpi
    dim_x_m: float                     # dimensión de la planta en X (para la excentricidad de las fuerzas en Y)
    dim_y_m: float                     # dimensión de la planta en Y (para las fuerzas en X)
    carga_vertical_kn: float           # Pi de A.6.2-2: muerta + viva del piso, sin mayorar por encima de 1 (A.13)
    peso_sismico_kn: float | None = None   # peso de la masa M (A.5.2.2): muerta, y 25 % de la viva en depósitos o bodegas (#1234)


def exigir_pesos_coherentes(p: Piso) -> None:
    """La masa sísmica lleva toda la muerta y a lo sumo una fracción de la viva: no puede pesar más que Pi = D + L (#1234)."""
    if p.peso_sismico_kn is None:
        return
    if not (math.isfinite(p.peso_sismico_kn) and p.peso_sismico_kn > 0):
        raise ValueError(f"Piso {p.diafragma}: el peso sísmico debe ser positivo (A.5.2.2)")
    if p.peso_sismico_kn > p.carga_vertical_kn * (1 + 1e-9):
        raise ValueError(f"Piso {p.diafragma}: el peso sísmico ({p.peso_sismico_kn:g} kN) supera la carga vertical muerta + viva "
                         f"({p.carga_vertical_kn:g} kN). La masa incluye la muerta y solo parte de la viva (NSR-10 A.13): revise "
                         "carga_vertical_kn, que define Pi en P-Delta (A.6.2-2)")


def _ejes(modelo: Portico3D, pisos: list[Piso]) -> list[list[int]]:
    """Por piso, los nodos cuyo eje vertical corta la planta del piso de abajo (A.6.3.1.2). Abajo no hace falta un nodo: el
    diafragma rígido da el desplazamiento de cualquiera de sus puntos. Un nodo fuera de esa planta (voladizo) no tiene punto
    con qué compararse y queda por fuera; si no queda ninguno, la deriva no se puede verificar (#1638)."""
    dia = {d.nombre: d for d in modelo.diafragmas}
    filas = [list(dia[pisos[0].diafragma].nodos)]
    for abajo, p in zip(pisos, pisos[1:]):
        xs, ys = zip(*((modelo.nodos[k].x, modelo.nodos[k].y) for k in dia[abajo.diafragma].nodos))
        fila = [k for k in dia[p.diafragma].nodos if min(xs) - 1e-6 <= modelo.nodos[k].x <= max(xs) + 1e-6
                and min(ys) - 1e-6 <= modelo.nodos[k].y <= max(ys) + 1e-6]
        if not fila:
            raise ValueError(f"Ningún eje del piso {p.diafragma} cae sobre la planta del piso {abajo.diafragma}: la deriva del "
                             "A.6.3.1.2 compara puntos del mismo eje vertical y aquí no hay. Revise las coordenadas")
        filas.append(fila)
    return filas


def ejes_sin_revisar(modelo: Portico3D, pisos: list[Piso]) -> list[str]:
    """Pisos con nodos en voladizo sobre el piso de abajo, cuya deriva de punto no se revisa (#1638)."""
    dia = {d.nombre: d for d in modelo.diafragmas}
    return [p.diafragma for p, fila in zip(pisos, _ejes(modelo, pisos)) if len(fila) < len(dia[p.diafragma].nodos)]


def indice_estabilidad(P: float, deriva_cm: float, V: float, h: float, piso: str = "sin nombre") -> float:
    """Qi = P·Δcm/(V·h) (A.6.2-2). Con V = 0 y deriva el cociente no existe: no se puede decir que P-Delta no haga falta (#786)."""
    if not all(math.isfinite(v) for v in (P, deriva_cm, V, h)) or h <= 0 or P < 0 or V < 0:
        raise ValueError("Qi (A.6.2-2) necesita P y V no negativos, h positiva y valores finitos")
    if V > 0:
        return P * abs(deriva_cm) / (V * h)
    if P * abs(deriva_cm) > 1e-9 * h:
        raise ValueError(f"Piso {piso}: el cortante es cero pero el piso se deforma, y Qi (A.6.2-2) queda sin definir. La fuerza "
                         "sísmica de A.4.3 es mayor que cero en todos los pisos: revise las del último nivel")
    return 0.0


def _casos(pisos: list[Piso], fx: list[float], fy: list[float], ax: dict[str, list[float]]):
    casos = []
    for dirn, fuerzas in (("x", fx), ("y", fy)):
        for signo in (+1, -1):
            maes = {}
            for i, (p, F) in enumerate(zip(pisos, fuerzas)):
                dim = p.dim_y_m if dirn == "x" else p.dim_x_m
                mz = signo * ax[dirn][i] * EXCENTRICIDAD_ACCIDENTAL * dim * F
                # fuerza en +x con la masa corrida en +y produce Mz = −F·e; en +y con masa en +x, Mz = +F·e
                maes[p.diafragma] = (F, 0.0, -mz) if dirn == "x" else (0.0, F, mz)
            casos.append((f"E{dirn}{'+' if signo > 0 else '-'}e", dirn, Caso3D(f"E{dirn}", maestros=maes)))
    return casos


def _desplazamientos(modelo: Portico3D, r, piso: Piso, k: int):
    """(δtot,x, δtot,y, δcm,x, δcm,y) en el piso del eje vertical del nodo k, según A.6.2-4 (sin P-Δ)."""
    d = next(dd for dd in modelo.diafragmas if dd.nombre == piso.diafragma)
    ux, uy, th = r.maestros[piso.diafragma]
    rx = modelo.nodos[k].y - d.y_cm     # brazo perpendicular a X
    ry = modelo.nodos[k].x - d.x_cm     # brazo perpendicular a Y
    return abs(ux) + abs(rx * th), abs(uy) + abs(ry * th), ux, uy


def _con_signo(modelo: Portico3D, r, piso: Piso, k: int) -> tuple[float, float]:
    """Desplazamiento real (δx, δy) del eje vertical del nodo k en el piso, con su signo (#1643)."""
    d = next(dd for dd in modelo.diafragmas if dd.nombre == piso.diafragma)
    ux, uy, th = r.maestros[piso.diafragma]
    return ux - (modelo.nodos[k].y - d.y_cm) * th, uy + (modelo.nodos[k].x - d.x_cm) * th


def analizar_fhe(modelo: Portico3D, pisos: list[Piso], fx: list[float], fy: list[float], sistema: str,
                 secciones_fisuradas: bool, max_iter: int = 20, particiones_acomodan_deriva: bool = False) -> dict:
    """particiones_acomodan_deriva: condición de A.6.4.1.5 (pág. 120) para eximir del límite a un piso; sin declararla,
    el límite se aplica (L2c-02, #559)."""
    if len(pisos) != len(fx) or len(pisos) != len(fy):
        raise ValueError("Debe haber una fuerza por piso en cada dirección (NSR-10 A.4.3)")
    for nombre, fuerzas in (("fx", fx), ("fy", fy)):
        # L2c-10 (#559): Fs de A.4.3 es una magnitud; con signo, Qi (A.6.2-2) se anularía y ocultaría P-Δ.
        if any(not math.isfinite(f) or f < 0 for f in fuerzas):
            raise ValueError(f"Las fuerzas sísmicas {nombre} deben ser finitas y no negativas (magnitudes de A.4.3); "
                             "la dirección se cubre con los casos ±.")
    if sistema not in LIMITE_DERIVA:
        raise ValueError(f"Sistema '{sistema}' no reconocido (Tabla A.6.4-1); válidos: {', '.join(LIMITE_DERIVA)}")
    nombres = [d.nombre for d in modelo.diafragmas]
    if [p.diafragma for p in pisos] != nombres:
        raise ValueError("Los pisos deben darse de abajo hacia arriba, uno por diafragma y en el mismo orden")
    for p in pisos:
        if min(p.altura_entrepiso_m, p.dim_x_m, p.dim_y_m) <= 0 or p.carga_vertical_kn < 0:
            raise ValueError("Altura de entrepiso y dimensiones de planta deben ser positivas")
        exigir_pesos_coherentes(p)
    pares = _ejes(modelo, pisos)
    n = len(pisos)
    ax = {"x": [1.0] * n, "y": [1.0] * n}
    for it in range(max_iter):
        resultados = [(nom, d, modelo.resolver(c)) for nom, d, c in _casos(pisos, fx, fy, ax)]
        nuevo = {"x": [1.0] * n, "y": [1.0] * n}
        razones = {"x": [0.0] * n, "y": [0.0] * n}
        for _, d, r in resultados:
            j = 0 if d == "x" else 1
            for i, p in enumerate(pisos):
                der = []
                for k in pares[i]:
                    # deriva de extremo incluyendo torsión, con signo (A.3-6 compara extremos)
                    ux, uy, th = r.maestros[p.diafragma]
                    dd = next(x for x in modelo.diafragmas if x.nombre == p.diafragma)
                    brazo = -(modelo.nodos[k].y - dd.y_cm) if j == 0 else (modelo.nodos[k].x - dd.x_cm)
                    sup = (ux if j == 0 else uy) + brazo * th
                    if i > 0:
                        ub, vb, tb = r.maestros[pisos[i - 1].diafragma]
                        db = next(x for x in modelo.diafragmas if x.nombre == pisos[i - 1].diafragma)
                        brazo_b = -(modelo.nodos[k].y - db.y_cm) if j == 0 else (modelo.nodos[k].x - db.x_cm)
                        inf = (ub if j == 0 else vb) + brazo_b * tb
                    else:
                        inf = 0.0
                    der.append(sup - inf)
                der = np.abs(der)
                prom = 0.5 * (der.max() + der.min())
                razon = float(der.max() / prom) if prom > 0 else 1.0
                razones[d][i] = max(razones[d][i], razon)
                if razon > RAZON_1AP:
                    nuevo[d][i] = max(nuevo[d][i], min((razon / RAZON_1AP) ** 2, AX_MAX))
        if it == 0:                                                  # #1644: la Tabla A.3-6 clasifica con Ax = 1
            irregular = max(max(razones["x"]), max(razones["y"]))
        if all(abs(nuevo[d][i] - ax[d][i]) < 1e-3 for d in ax for i in range(n)):
            break                                                    # resultados se calcularon con este mismo ax
        ax = {d: [max(a, b) for a, b in zip(ax[d], nuevo[d])] for d in ax}
    else:
        # #728: sin convergencia, Ax y los resultados vendrían de iteraciones distintas; no se emite veredicto
        raise ValueError(f"La amplificación torsional Ax (A.3.6-2) no convergió en {max_iter} iteraciones")
    tipo = "1bP" if irregular > RAZON_1BP else "1aP" if irregular > RAZON_1AP else "ninguna"

    limite = LIMITE_DERIVA[sistema]
    factor = FACTOR_FISURADA if secciones_fisuradas else 1.0
    P = np.cumsum([p.carga_vertical_kn for p in pisos][::-1])[::-1]
    filas, peor = [], 0.0
    for nom, d, r in resultados:
        V = np.cumsum((fx if d == "x" else fy)[::-1])[::-1]
        for i, p in enumerate(pisos):
            j = 0 if d == "x" else 1
            cm = r.maestros[p.diafragma][j] - (r.maestros[pisos[i - 1].diafragma][j] if i > 0 else 0.0)
            if tipo == "ninguna":
                deriva = abs(cm)
                regla = "A.6.3.1.1 (centro de masa)"
            else:
                deriva = 0.0
                for k in pares[i]:
                    a = _desplazamientos(modelo, r, p, k)
                    b = _desplazamientos(modelo, r, pisos[i - 1], k) if i > 0 else (0.0,) * 4
                    fa = _con_signo(modelo, r, p, k)
                    fb = _con_signo(modelo, r, pisos[i - 1], k) if i > 0 else (0.0, 0.0)
                    # #1643: A.6.2-4 suma magnitudes; si dos pisos se mueven en sentidos opuestos, restarlas esconde deriva real
                    deriva = max(deriva, math.hypot(a[0] - b[0], a[1] - b[1]), math.hypot(fa[0] - fb[0], fa[1] - fb[1]))
                regla = "A.6.3-1 (ejes de columna, δtot de A.6.2-4)"
            Q = indice_estabilidad(P[i], cm, V[i], p.altura_entrepiso_m, p.diafragma)
            # #747: A.6.2-3 δpd = δcm·Qi/(1 − Qi) si Qi > 0,10, sumado en valor absoluto (A.6.2-4); con Qi > 0,30 no
            # hay deriva verificable (potencialmente inestable; C.10.11.6.2(b) no se evalúa)
            pd = abs(cm) * Q / (1.0 - Q) if Q_PDELTA < Q <= Q_INESTABLE else 0.0
            deriva = deriva + pd
            razon = factor * deriva / p.altura_entrepiso_m
            uso = razon / limite
            peor = max(peor, uso)
            filas.append({"caso": nom, "piso": p.diafragma, "deriva_m": deriva, "deriva_cm_m": abs(cm),
                          "deriva_relativa": razon, "uso_limite": uso, "regla": regla, "Qi": Q,
                          "deriva_p_delta_m": pd, "factor_fuerzas_p_delta": factor_p_delta(Q),
                          "p_delta": "inestable" if Q > Q_INESTABLE else ("incluido" if Q > Q_PDELTA else "no")})
    un_piso = n == 1
    exento = un_piso and bool(particiones_acomodan_deriva)
    inestable = any(f["Qi"] > Q_INESTABLE for f in filas)
    # #1637: A.6.4.1.5 exime del límite de deriva, no de la estabilidad de A.6.2.3
    cumple = None if inestable else (exento or bool(peor <= 1.0))
    return {"derivas": filas, "uso_max_limite": peor, "cumple_deriva": cumple, "estado_p_delta": _estado_p_delta(filas),
            "sin_limite_un_piso": exento, "un_piso": un_piso, "limite_deriva": limite, "factor_fisuradas": factor,
            "irregularidad_torsional": tipo, "razon_torsional_max": irregular, "Ax": ax, "iteraciones_Ax": it + 1,
            "Qi_max": max(f["Qi"] for f in filas)}
