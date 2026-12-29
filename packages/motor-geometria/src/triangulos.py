"""Resolución de triángulos (#1284): cada caso por dos métodos que no comparten fórmula.

LLL: tangente del ángulo mitad con el área de Herón–Kahan · ley de cosenos.
LAL: ley de cosenos en forma estable · ley de tangentes con Mollweide.
ALA y AAL: ley de senos · intersección de las dos visuales en coordenadas.
LLA: ley de senos (dos arcosenos) · ecuación de segundo grado en el lado c.
"""
from __future__ import annotations

import itertools
import math
from typing import Optional

from .nucleo import CONDICION_MAX, comparar, finito
from .schemas import (Abstencion, CasoAAL, CasoALA, CasoLAL, CasoLLA, CasoLLL, IntervalosTriangulo, Rango, SolicitudTriangulo,
                      Triangulo, ValorTriangulo)

T = tuple[float, float, float, float, float, float]   # a, b, c, A, B, C (ángulos en radianes)
_TANGENTE = 4 * 2.220446049250313e-16   # |b·sen A/a − 1| que ya es redondeo; de ahí a 5e-13 el motor se abstiene (#1284)


def _inverso(x: float) -> float:
    return 1.0 / x if x > 0 else math.inf


def area_heron(a: float, b: float, c: float) -> float:
    """Herón en el orden de Kahan: no pierde cifras en triángulos muy aplanados."""
    x, y, z = sorted((a, b, c), reverse=True)
    return 0.25 * math.sqrt(max(0.0, (x + (y + z)) * (z - (x - y)) * (z + (x - y)) * (x + (y - z))))


def exigir_triangulo(a: float, b: float, c: float) -> None:
    x, y, z = sorted((a, b, c), reverse=True)
    if x >= y + z:
        raise ValueError(f"Los lados {a:g}, {b:g} y {c:g} m no forman un triángulo: el mayor debe ser menor que la suma de los otros dos.")


# ── camino 1 y camino 2 de cada caso ──────────────────────────────────────────────────────────────
def lll_1(a: float, b: float, c: float) -> list[T]:
    exigir_triangulo(a, b, c)
    k = 4 * area_heron(a, b, c)
    return [(a, b, c, *(2 * math.atan2(k, (y + z) ** 2 - x * x) for x, y, z in ((a, b, c), (b, a, c), (c, a, b))))]


def lll_2(a: float, b: float, c: float) -> list[T]:
    def ang(x: float, y: float, z: float) -> float:
        return math.acos(max(-1.0, min(1.0, (y * y + z * z - x * x) / (2 * y * z))))
    return [(a, b, c, ang(a, b, c), ang(b, a, c), ang(c, a, b))]


def lal_1(a: float, b: float, C: float) -> list[T]:
    c = math.sqrt((a - b) ** 2 + 4 * a * b * math.sin(C / 2) ** 2)
    return [(a, b, c, math.atan2(a * math.sin(C), b - a * math.cos(C)), math.atan2(b * math.sin(C), a - b * math.cos(C)), C)]


def lal_2(a: float, b: float, C: float) -> list[T]:
    media, semidif = (math.pi - C) / 2, math.atan((a - b) / (a + b) / math.tan(C / 2))
    if abs(semidif) > math.pi / 4:               # cos(semidif) → 0 pierde cifras en triángulos angostos: se usa la otra de Mollweide
        c = (a - b) * math.cos(C / 2) / math.sin(semidif)
    else:
        c = (a + b) * math.sin(C / 2) / math.cos(semidif)
    return [(a, b, c, media + semidif, media - semidif, C)]


def _tercero(A: float, B: float) -> float:
    C = math.pi - A - B
    if C <= 0:
        raise ValueError(f"A + B = {math.degrees(A + B):g}° no deja lugar al tercer ángulo: la suma debe ser menor que 180°.")
    return C


def ala_1(A: float, B: float, c: float) -> list[T]:
    C = _tercero(A, B)
    d = c / math.sin(C)
    return [(d * math.sin(A), d * math.sin(B), c, A, B, C)]


def ala_2(A: float, B: float, c: float) -> list[T]:
    """A en el origen y B en (c, 0): el vértice C es el cruce de las dos visuales."""
    C = _tercero(A, B)
    ux, uy, vx, vy = math.cos(A), math.sin(A), -math.cos(B), math.sin(B)
    t = c * vy / (ux * vy - uy * vx)
    x, y = t * ux, t * uy
    return [(math.hypot(x - c, y), math.hypot(x, y), c, A, B, C)]


def aal_1(A: float, B: float, a: float) -> list[T]:
    C, d = _tercero(A, B), a / math.sin(A)
    return [(a, d * math.sin(B), d * math.sin(C), A, B, C)]


def aal_2(A: float, B: float, a: float) -> list[T]:
    """Lo mismo que ALA con el lado a: B en el origen, C en (a, 0) y visuales con B y C."""
    C = _tercero(A, B)
    a_, b_, c_, *_ = ala_2(B, C, a)[0]           # lados opuestos a B, C y A
    return [(c_, a_, b_, A, B, C)]


def lla_1(a: float, b: float, A: float) -> list[T]:
    s = b * math.sin(A) / a
    if abs(s - 1) <= _TANGENTE:
        candidatos = [math.pi / 2]
    elif s > 1:
        return []
    else:
        candidatos = [math.asin(s), math.pi - math.asin(s)]
    sol = []
    for B in candidatos:
        C = math.pi - A - B
        if C > 1e-15 and not (B > math.pi / 2 and a >= b):      # a ≥ b obliga a que B sea agudo
            sol.append((a, b, a * math.sin(C) / math.sin(A), A, B, C))
    return sol


def lla_2(a: float, b: float, A: float) -> list[T]:
    """c² − 2·b·cos A·c + (b² − a²) = 0; cada raíz positiva es un triángulo."""
    m, h = b * math.cos(A), b * math.sin(A)
    if abs(h / a - 1) <= _TANGENTE:
        raices = [m]
    elif h > a:
        return []
    else:
        q = math.sqrt((a - h) * (a + h))
        r = m + math.copysign(q, m)              # primero la raíz sin cancelación; la otra sale del producto de raíces
        raices = sorted((r, (b - a) * (b + a) / r), reverse=True)
    return [(a, b, c, A, math.atan2(h, c - m), math.atan2(c * math.sin(A), b - c * math.cos(A))) for c in raices if c > 1e-15 * b]


# ── condicionamiento ──────────────────────────────────────────────────────────────────────────────
def _condicion(d, sol: list[T]) -> float:
    """Amplificación de un error relativo de los datos en los ángulos o en los lados calculados."""
    if isinstance(d, CasoLLL):
        lados = (d.a_m, d.b_m, d.c_m)
        return max(lados) ** 2 * _inverso(2 * area_heron(*lados))
    if isinstance(d, CasoLAL):
        return max(d.a_m, d.b_m) * _inverso(sol[0][2])
    if isinstance(d, CasoALA):
        return _inverso(math.sin(sol[0][5]))
    if isinstance(d, CasoAAL):
        return _inverso(min(math.sin(sol[0][3]), math.sin(sol[0][5])))
    A = math.radians(d.A_grados)
    s = d.b_m * math.sin(A) / d.a_m                    # |cos B| = √|1 − s²|: también mide qué tan cerca estuvo de cerrar
    return max(_inverso(math.sin(A)), _inverso(math.sqrt(abs((1 - s) * (1 + s)))))


_CASOS: dict[type, tuple[str, str, tuple[str, ...]]] = {
    CasoLLL: ("Ángulo mitad con el área de Herón", "Ley de cosenos", ("a_m", "b_m", "c_m")),
    CasoLAL: ("Ley de cosenos", "Ley de tangentes y Mollweide", ("a_m", "b_m", "C_grados")),
    CasoALA: ("Ley de senos", "Intersección de visuales en coordenadas", ("A_grados", "B_grados", "c_m")),
    CasoAAL: ("Ley de senos", "Intersección de visuales en coordenadas", ("A_grados", "B_grados", "a_m")),
    CasoLLA: ("Ley de senos", "Ecuación de segundo grado en c", ("a_m", "b_m", "A_grados")),
}


def camino_1(d, x: float, y: float, z: float) -> list[T]:
    """Primer método; x, y, z son los datos del caso en el orden de _CASOS, con los ángulos en radianes."""
    if isinstance(d, CasoLLL):
        return lll_1(x, y, z)
    if isinstance(d, CasoLAL):
        return lal_1(x, y, z)
    if isinstance(d, CasoALA):
        return ala_1(x, y, z)
    if isinstance(d, CasoAAL):
        return aal_1(x, y, z)
    return lla_1(x, y, z)


def camino_2(d, x: float, y: float, z: float) -> list[T]:
    """Segundo método, sin fórmulas en común con el primero."""
    if isinstance(d, CasoLLL):
        return lll_2(x, y, z)
    if isinstance(d, CasoLAL):
        return lal_2(x, y, z)
    if isinstance(d, CasoALA):
        return ala_2(x, y, z)
    if isinstance(d, CasoAAL):
        return aal_2(x, y, z)
    return lla_2(x, y, z)


def _area(t: T) -> float:
    return 0.5 * t[0] * t[1] * math.sin(t[5])


def _tipo(t: T) -> str:
    mayor = max(t[3:])
    return "rectangulo" if abs(mayor - math.pi / 2) < 1e-9 else "acutangulo" if mayor < math.pi / 2 else "obtusangulo"


def _criticos(d, ejes: list[tuple[float, ...]]) -> list[tuple[float, float, float]]:
    """Puntos interiores donde un lado, un ángulo o el área deja de crecer (#1630).

    Salen de anular cada derivada parcial. Ninguna salida anula dos parciales a la vez en un triángulo real, así que basta con
    un dato crítico y los otros dos en sus extremos.
    """
    puntos = []
    for i, eje in enumerate(ejes):
        j, k = (n for n in range(3) if n != i)
        for p, q in itertools.product((ejes[j][0], ejes[j][-1]), (ejes[k][0], ejes[k][-1])):
            if isinstance(d, CasoLLL):                       # ángulo opuesto a otro lado máximo, y área máxima
                xs = [math.sqrt(abs(p * p - q * q)), math.hypot(p, q)]
            elif isinstance(d, CasoLAL):                     # c mínimo si es perpendicular al lado; A, B y área al variar C
                xs = [p * math.cos(q)] if i < 2 else [math.acos(min(p, q) / max(p, q)), math.pi / 2]
            elif isinstance(d, CasoALA):                     # A + B = 90°: lado mínimo
                xs = [math.pi / 2 - p] if i < 2 else []
            elif isinstance(d, CasoAAL):                     # seno máximo, A + B = 90° y área máxima
                xs = [math.pi / 2, math.pi / 2 - p, (math.pi - p) / 2] if i < 2 else []
            elif i == 0:
                xs = []
            elif i == 1:                                     # LLA, b con (p, q) = (a, A): C = 90° y C = B
                xs = [p / math.tan(q), p * math.cos(q / 2) / math.sin(q)]
            else:                                            # LLA, A con (p, q) = (a, b): B máximo y C = 90°
                xs = [math.pi / 2, math.atan2(p, q)]
            for x in xs:
                if eje[0] < x < eje[-1]:
                    v = [0.0, 0.0, 0.0]
                    v[i], v[j], v[k] = x, p, q
                    puntos.append((v[0], v[1], v[2]))
    return puntos


def _intervalos(campos: tuple[str, ...], base: list[float], d, n: int) -> tuple[Optional[list[IntervalosTriangulo]], str]:
    """Mínimo y máximo de cada salida: extremos y centro de los datos más los puntos críticos interiores (#1630)."""
    mallas = []
    for campo, v in zip(campos, base):
        u = d.incertidumbre_angulo_grados if campo.endswith("grados") else d.incertidumbre_lado_m
        u = math.radians(u) if u is not None and campo.endswith("grados") else (u or 0.0)
        mallas.append((v - u, v, v + u) if u else (v,))
    casos = []
    for combo in [*itertools.product(*mallas), *_criticos(d, mallas)]:
        if any(x <= 0 or (campo.endswith("grados") and x >= math.pi) for x, campo in zip(combo, campos)):
            return None, "La incertidumbre declarada llega a un lado o un ángulo nulo: no hay intervalo."
        try:
            sol = camino_1(d, *combo)
        except ValueError:
            sol = []
        if len(sol) != n:
            return None, ("Dentro de la incertidumbre declarada cambia el número de triángulos posibles: la medida no alcanza para "
                          "asegurar esta solución.")
        casos.append(sol)
    salida = []
    for i in range(n):
        filas = [(*c[i][:3], *(math.degrees(x) for x in c[i][3:]), _area(c[i])) for c in casos]
        salida.append(IntervalosTriangulo(**{k: Rango(minimo=min(f[j] for f in filas), maximo=max(f[j] for f in filas))
                                             for j, k in enumerate(IntervalosTriangulo.model_fields)}))
    return salida, ""


def resolver(s: SolicitudTriangulo) -> tuple[ValorTriangulo, list[str]]:
    d = s.datos
    n1, n2, campos = _CASOS[type(d)]
    base = [math.radians(getattr(d, c)) if c.endswith("grados") else getattr(d, c) for c in campos]
    sol1 = camino_1(d, *base)
    cond = _condicion(d, sol1)
    tangente = isinstance(d, CasoLLA) and len(sol1) == 1 and sol1[0][4] == math.pi / 2
    avisos: list[str] = []
    if tangente:
        cond = math.inf
        avisos.append("Caso tangente: a = b·sen A. Es un solo triángulo, pero cualquier diferencia en la medida lo convierte en dos o en "
                      "ninguno.")
    elif cond > CONDICION_MAX:
        motivo = (f"El problema amplifica los errores más de {CONDICION_MAX:.0e} veces: el triángulo es casi una línea o la solución es casi "
                  "tangente. Mida otro lado u otro ángulo.")
        return ValorTriangulo(n_soluciones=None, soluciones=[], numero_condicion=finito(cond), pasos=[],
                              abstencion=Abstencion(regla="mal_condicionado", motivo=motivo)), avisos
    sol2 = camino_2(d, *base)
    k = 1.0 if tangente else cond
    verifs = [comparar(n1, n2, [(x - y) / max(t[:3]) for x, y in zip(t[:3], q[:3])] + [x - y for x, y in zip(t[3:], q[3:])], k)
              for t, q in zip(sol1, sol2)]
    if len(sol1) != len(sol2) or not all(v.coincide for v in verifs):
        return ValorTriangulo(n_soluciones=None, soluciones=[], numero_condicion=finito(cond), pasos=[], abstencion=Abstencion(
            regla="caminos_no_coinciden", motivo=f"{n1} y {n2} no dan el mismo resultado: no se entrega ninguno.")), avisos
    inter: Optional[list[IntervalosTriangulo]] = None
    if sol1 and (d.incertidumbre_lado_m is not None or d.incertidumbre_angulo_grados is not None):
        inter, aviso = _intervalos(campos, base, d, len(sol1))
        if aviso:
            avisos.append(aviso)
    tri = [Triangulo(a_m=t[0], b_m=t[1], c_m=t[2], A_grados=math.degrees(t[3]), B_grados=math.degrees(t[4]), C_grados=math.degrees(t[5]),
                     area_m2=_area(t), perimetro_m=sum(t[:3]), tipo=_tipo(t), verificacion=v, intervalos=inter[i] if inter else None)
           for i, (t, v) in enumerate(zip(sol1, verifs))]
    return ValorTriangulo(n_soluciones=len(tri), soluciones=tri, numero_condicion=finito(cond),
                          pasos=_pasos(d, tri, n1, n2), abstencion=None), avisos


def _pasos(d, tri: list[Triangulo], n1: str, n2: str) -> list[str]:
    p = [f"Caso {d.caso}: " + ", ".join(f"{k.split('_')[0]} = {getattr(d, k):g}{'°' if k.endswith('grados') else ' m'}" for k in _CASOS[type(d)][2])]
    if isinstance(d, CasoLLA):
        h = d.b_m * math.sin(math.radians(d.A_grados))
        p.append(f"Altura b·sen A = {h:.6g} m frente a a = {d.a_m:g} m y b = {d.b_m:g} m: {len(tri)} triángulo(s)")
    for i, t in enumerate(tri, 1):
        p.append(f"Solución {i} por «{n1}»: a = {t.a_m:.6g}, b = {t.b_m:.6g}, c = {t.c_m:.6g} m; "
                 f"A = {t.A_grados:.6g}°, B = {t.B_grados:.6g}°, C = {t.C_grados:.6g}°")
        p.append(f"Repetida por «{n2}»: difiere en {t.verificacion.residuo_relativo:.1e} (tolerancia {t.verificacion.tolerancia:.0e})")
    return p
