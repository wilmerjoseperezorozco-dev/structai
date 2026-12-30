"""Verificador puntal-tensor tridimensional (#1203, #1195) para el encepado de 4 pilotes.

Mismo alcance que `puntal_tensor.verificar`, pero en el espacio. Los numerales son los mismos y se leyeron en el PDF oficial de la
NSR-10, págs. C-223 a C-226:
- C-A.2.2: equilibrio de nudos en x, y, z;
- C-A.2.5: ángulo ≥ 25° entre los ejes de cualquier puntal y cualquier tensor que entran en un nodo;
- C-A.3.1 y C-A.3.2: Fns = fce·Acs en los dos extremos, con fce = el menor entre 0,85·βs·f'c y 0,85·βn·f'c;
- C-A.4.1: Fnt = Ats·fy;
- C-A.5.1 a C-A.5.3: caras de apoyo y de carga. C-A.5.3 pide, en modelos 3D, que el área de cada cara cumpla C-A.5.1
  y que su forma sea similar a la proyección del puntal. Se verifica el área; la forma queda en pendientes.

A diferencia del plano, cada extremo de puntal lleva su área Acs en mm², no un ancho por el espesor. Solo resuelve
cerchas isostáticas: si el sistema de nudos no es cuadrado o es singular, se abstiene.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal, Optional

import numpy as np

from .puntal_tensor import (ANGULO_MIN_GRADOS, BETA_N, BETA_N_DOS_O_MAS, BETA_S, PHI, AbstencionCatalogo,
                            TipoPuntal, Verificacion, _BETA_S_CON_LAMBDA, _positivos)

_TOL = 1e-6
_COND_MAX = 1e10
_EJES = ("x", "y", "z")


@dataclass(frozen=True)
class Barra3D:
    i: str
    j: str
    tipo: Literal["puntal", "tensor"]
    area_i_mm2: float = 0.0                    # puntal: Acs en el extremo i
    area_j_mm2: float = 0.0
    tipo_puntal: TipoPuntal = "botella"
    area_acero_mm2: Optional[float] = None


@dataclass(frozen=True)
class Apoyo3D:
    restricciones: tuple[str, ...]             # subconjunto de ("x", "y", "z")
    area_mm2: float                            # cara de apoyo (p. ej. la cabeza del pilote)
    cara_de_apoyo: bool = True


@dataclass(frozen=True)
class Modelo3D:
    nodos: dict[str, tuple[float, float, float]]   # m, z hacia arriba
    barras: tuple[Barra3D, ...]
    cargas: dict[str, tuple[float, float, float]]  # kN mayoradas
    apoyos: dict[str, Apoyo3D]
    fc_mpa: float
    fy_mpa: float = 420.0
    lambda_concreto: float = 1.0
    areas_carga_mm2: dict[str, float] = field(default_factory=dict)

    def __post_init__(self):
        for v in (self.fc_mpa, self.fy_mpa, self.lambda_concreto):
            if not (math.isfinite(v) and v > 0):
                raise ValueError("f'c, fy y λ finitos y positivos")
        if not 0.75 <= self.lambda_concreto <= 1.0:
            raise ValueError("λ entre 0,75 y 1,0 (C.8.6.1)")
        # #1203: un área infinita daba VERIFICADO con capacidad infinita
        numeros = [x for p in (*self.nodos.values(), *self.cargas.values()) for x in p] + [x for b in self.barras for x in (b.area_i_mm2, b.area_j_mm2)]
        numeros += [b.area_acero_mm2 for b in self.barras if b.area_acero_mm2 is not None] + [a.area_mm2 for a in self.apoyos.values()]
        if not all(math.isfinite(x) for x in numeros):
            raise ValueError("coordenadas, cargas y áreas deben ser números finitos")
        if not all(math.isfinite(x) and x > 0 for x in self.areas_carga_mm2.values()):
            raise ValueError("las áreas de carga deben ser finitas y positivas")
        for b in self.barras:
            if b.tipo not in ("puntal", "tensor"):             # #1203: un tipo desconocido se saltaba sus verificaciones y salía VERIFICADO
                raise ValueError(f"barra {b.i}-{b.j}: tipo «{b.tipo}» no válido; use puntal o tensor")
            if b.i not in self.nodos or b.j not in self.nodos or b.i == b.j:
                raise ValueError(f"barra {b.i}-{b.j}: nodos inexistentes o repetidos")
            if b.tipo == "puntal" and min(b.area_i_mm2, b.area_j_mm2) <= 0:
                raise ValueError(f"puntal {b.i}-{b.j}: áreas de los dos extremos positivas")
        for n, a in self.apoyos.items():
            if n not in self.nodos or not set(a.restricciones) <= set(_EJES) or not a.restricciones:
                raise ValueError(f"apoyo {n}: nodo inexistente o restricciones fuera de x, y, z")
        for n in list(self.cargas) + list(self.areas_carga_mm2):
            if n not in self.nodos:
                raise ValueError(f"nodo {n} no existe")


@dataclass(frozen=True)
class Fuerza3D:
    i: str
    j: str
    tipo: str
    fuerza_kn: float
    longitud_m: float
    area_acero_requerida_mm2: Optional[float] = None


@dataclass(frozen=True)
class Resultado3D:
    estado: Literal["VERIFICADO", "ABSTENCION"]
    cumple_lo_verificado: bool
    motivo_abstencion: str
    fuerzas: tuple[Fuerza3D, ...]
    reacciones_kn: dict[str, tuple[float, float, float]]
    tipo_nodo: dict[str, str]
    verificaciones: tuple[Verificacion, ...]
    pendientes: tuple[str, ...]


def _dir(m: Modelo3D, b: Barra3D) -> tuple[np.ndarray, float]:
    v = np.array(m.nodos[b.j], float) - np.array(m.nodos[b.i], float)
    L = float(np.linalg.norm(v))
    if L <= 0:
        raise ValueError(f"barra {b.i}-{b.j} de longitud nula")
    return v / L, L


def _abst(motivo, fuerzas=(), reac=None, tipo=None, verifs=()) -> Resultado3D:
    return Resultado3D("ABSTENCION", False, motivo, tuple(fuerzas), reac or {}, tipo or {}, tuple(verifs), ())


def resolver_3d(m: Modelo3D) -> tuple[np.ndarray, dict[str, tuple[float, float, float]]] | str:
    ids = list(m.nodos)
    pos = {n: k for k, n in enumerate(ids)}
    incog: list[tuple[str, object]] = [("barra", k) for k in range(len(m.barras))]
    for n, a in m.apoyos.items():
        incog += [(e, n) for e in _EJES if e in a.restricciones]
    neq = 3 * len(ids)
    if len(incog) != neq:
        return (f"la cercha espacial no es isostática: {len(incog)} incógnitas para {neq} ecuaciones; el verificador "
                "solo resuelve cerchas isostáticas")
    A = np.zeros((neq, neq))
    f = np.zeros(neq)
    for c, (t, ref) in enumerate(incog):
        if t == "barra":
            b = m.barras[ref]
            u, _ = _dir(m, b)
            A[3 * pos[b.i]:3 * pos[b.i] + 3, c] += u
            A[3 * pos[b.j]:3 * pos[b.j] + 3, c] -= u
        else:
            A[3 * pos[ref] + _EJES.index(t), c] = 1.0
    for n, carga in m.cargas.items():
        f[3 * pos[n]:3 * pos[n] + 3] -= np.array(carga, float)
    if np.linalg.cond(A) > _COND_MAX:
        return "la cercha espacial es inestable (mecanismo): el sistema de nudos es singular"
    x = np.linalg.solve(A, f)
    if np.max(np.abs(A @ x - f)) > _TOL * max(1.0, np.max(np.abs(f))):
        return "el equilibrio no cierra numéricamente"
    reac = {n: [0.0, 0.0, 0.0] for n in m.apoyos}
    for c, (t, ref) in enumerate(incog):
        if t != "barra":
            reac[ref][_EJES.index(t)] = float(x[c])
    return x[: len(m.barras)], {n: tuple(v) for n, v in reac.items()}


def _angulo(m: Modelo3D, n: str, a: Barra3D, b: Barra3D) -> float:
    ua, _ = _dir(m, a)
    ub, _ = _dir(m, b)
    ua = ua if a.i == n else -ua
    ub = ub if b.i == n else -ub
    ang = math.degrees(math.acos(max(-1.0, min(1.0, float(ua @ ub)))))
    return min(ang, 180.0 - ang)


def verificar_3d(m: Modelo3D) -> Resultado3D:
    r = resolver_3d(m)
    if isinstance(r, str):
        return _abst(r)
    F, reac = r
    fuerzas = []
    for b, Fk in zip(m.barras, F):
        _, L = _dir(m, b)
        req = Fk * 1e3 / (PHI * m.fy_mpa) if b.tipo == "tensor" and Fk > _TOL else None
        fuerzas.append(Fuerza3D(b.i, b.j, b.tipo, float(Fk), L, req))
    for b, fb in zip(m.barras, fuerzas):
        if b.tipo == "puntal" and fb.fuerza_kn > _TOL:
            return _abst(f"la barra {b.i}-{b.j} se declaró puntal y sale en tracción ({fb.fuerza_kn:.1f} kN)", fuerzas,
                         reac)
        if b.tipo == "tensor" and fb.fuerza_kn < -_TOL:
            return _abst(f"la barra {b.i}-{b.j} se declaró tensor y sale en compresión ({fb.fuerza_kn:.1f} kN)",
                         fuerzas, reac)
    escala = max([1.0] + [abs(x.fuerza_kn) for x in fuerzas])
    nula = {id(b) for b, fb in zip(m.barras, fuerzas) if abs(fb.fuerza_kn) <= max(_TOL, 1e-9 * escala)}
    tens = {n: [b for b in m.barras if b.tipo == "tensor" and n in (b.i, b.j) and id(b) not in nula] for n in m.nodos}
    tipo = {n: ("CCC" if not t else "CCT" if len(t) == 1 else "CTT") for n, t in tens.items()}
    beta_n = {n: (BETA_N[len(t)] if len(t) < 2 else BETA_N_DOS_O_MAS) for n, t in tens.items()}
    verifs = []
    for n in m.nodos:
        for p in (b for b in m.barras if b.tipo == "puntal" and n in (b.i, b.j) and id(b) not in nula):
            for t in tens[n]:
                ang = _angulo(m, n, p, t)
                verifs.append(Verificacion(f"Ángulo puntal {p.i}-{p.j} / tensor {t.i}-{t.j} en el nodo {n}",
                                           ANGULO_MIN_GRADOS, ang, "°", ang >= ANGULO_MIN_GRADOS, "C-A.2.5",
                                           "demanda = mínimo exigido; capacidad = ángulo entre ejes en 3D"))
    if any(not v.cumple for v in verifs):
        peor = min(verifs, key=lambda v: v.capacidad)
        return _abst(f"{peor.nombre}: {peor.capacidad:.1f}° < 25° (C-A.2.5)", fuerzas, reac, tipo, verifs)
    fc = m.fc_mpa
    for b, fb in zip(m.barras, fuerzas):
        Fu = abs(fb.fuerza_kn)
        if id(b) in nula:
            continue
        if b.tipo == "puntal":
            bs = BETA_S[b.tipo_puntal] * (m.lambda_concreto if b.tipo_puntal in _BETA_S_CON_LAMBDA else 1.0)
            for extremo, area in ((b.i, b.area_i_mm2), (b.j, b.area_j_mm2)):
                fce = min(0.85 * bs * fc, 0.85 * beta_n[extremo] * fc)
                cap = PHI * fce * area / 1e3
                verifs.append(Verificacion(f"Puntal {b.i}-{b.j} en el extremo {extremo}", Fu, cap, "kN", Fu <= cap,
                                           "C-A.3.1, C-A-2, C-A-3, C-A-8, C.9.3.2.6",
                                           f"fce = {fce:.2f} MPa (βs = {bs:.2f}, βn = {beta_n[extremo]:.2f}), "
                                           f"Acs = {area:.0f} mm²"))
        elif Fu > _TOL and b.area_acero_mm2 is not None:
            cap = PHI * b.area_acero_mm2 * m.fy_mpa / 1e3
            verifs.append(Verificacion(f"Tensor {b.i}-{b.j}", Fu, cap, "kN", Fu <= cap, "C-A.4.1, C-A-6, C.9.3.2.6",
                                       f"Ats = {b.area_acero_mm2:.0f} mm²"))
    pend = []
    for n, a in m.apoyos.items():
        if not a.cara_de_apoyo:
            pend.append(f"Nodo {n}: sin cara de apoyo; la región que recibe la reacción NO se verifica aquí.")
            continue
        R = float(np.linalg.norm(reac[n]))
        cap = PHI * 0.85 * beta_n[n] * fc * a.area_mm2 / 1e3
        verifs.append(Verificacion(f"Zona nodal del apoyo {n} (cara de apoyo)", R, cap, "kN", R <= cap,
                                   "C-A.5.1, C-A.5.3, C-A-7, C-A-8", f"βn = {beta_n[n]:.2f} ({tipo[n]})"))
    for n, area in m.areas_carga_mm2.items():
        P = float(np.linalg.norm(m.cargas.get(n, (0.0, 0.0, 0.0))))
        cap = PHI * 0.85 * beta_n[n] * fc * area / 1e3
        verifs.append(Verificacion(f"Zona nodal de la carga {n} (cara de la columna)", P, cap, "kN", P <= cap,
                                   "C-A.5.1, C-A.5.3, C-A-7, C-A-8", f"βn = {beta_n[n]:.2f} ({tipo[n]})"))
    for n, f in m.cargas.items():
        if n not in m.areas_carga_mm2 and any(f):
            pend.append(f"Nodo {n}: recibe carga y no se declaró su área; la cara de carga (C-A.5) NO se verifica.")
    pend.append("C-A.5.3: la forma de cada cara de las zonas nodales debe ser similar a la proyección del extremo de "
                "los puntales; NO se verifica (solo el área).")
    for b, fb in zip(m.barras, fuerzas):               # #1203: sin área declarada el tensor no se comparaba y no se decía
        if b.tipo == "tensor" and id(b) not in nula and b.area_acero_mm2 is None:
            pend.append(f"Tensor {b.i}-{b.j}: sin área declarada, NO VERIFICADO; requiere {fb.area_acero_requerida_mm2:.0f} mm² (Fu/(φ·fy)).")
    pend.append("Anclaje de los tensores (C-A.4.3): NO VERIFICADO en el modelo 3D.")
    for b in m.barras:
        if id(b) in nula:
            pend.append(f"Barra {b.i}-{b.j}: fuerza nula con esta carga; no se verifica.")
    return Resultado3D("VERIFICADO", all(v.cumple for v in verifs), "", tuple(fuerzas), reac, tipo, tuple(verifs),
                       tuple(pend))


@dataclass(frozen=True)
class PropuestaCatalogo3D:
    caso: str
    modelo: Modelo3D
    theta_grados: float                        # puntal respecto a la horizontal
    brazo_m: float
    advertencias: tuple[str, ...]


def encepado_cuatro_pilotes(separacion_x_m: float, separacion_y_m: float, h_mm: float, diametro_pilote_mm: float,
                            pu_kn: float, columna_x_mm: float, columna_y_mm: float, ancho_tensor_mm: float,
                            empotramiento_pilote_mm: float, fc_mpa: float, fy_mpa: float = 420.0,
                            profundidad_nodo_superior_mm: Optional[float] = None,
                            area_tensor_x_mm2: Optional[float] = None, area_tensor_y_mm2: Optional[float] = None,
                            lambda_concreto: float = 1.0) -> PropuestaCatalogo3D | AbstencionCatalogo:
    """Encepado de 4 pilotes en rectángulo, con la columna centrada, como pirámide atirantada: cuatro puntales de la
    columna a las cabezas de los pilotes y cuatro tensores sobre los pilotes (dos en x, dos en y). El tensor va a
    e + wt/2 del fondo (e = empotramiento) y el nodo de la columna a wc/2 bajo la cara superior.

    C.15.5.3: si el eje de un pilote está a más de 2 veces la distancia de la cara superior del encepado a la parte
    superior del pilote, el catálogo se abstiene. Con C-A, βs = 0,60λ (C-A.3.2.2(b)).

    Áreas de los puntales (SUPUESTO DECLARADO, editable), análogas al caso plano:
    - en el pilote: Acs = Ap·senθ + wt·dq·cosθ, con Ap el área del pilote y dq = d·√π/2 su lado equivalente;
    - bajo la columna: Acs = (cx·cy/4)·senθ + wc·(mín(cx, cy)/2)·cosθ.
    Apoyos: el pilote 1 restringe x, y, z; el 2, y, z; el 3 y el 4, z (cercha isostática; con carga axial centrada las
    reacciones horizontales son nulas)."""
    if not _positivos(separacion_x_m, separacion_y_m, h_mm, diametro_pilote_mm, pu_kn, columna_x_mm, columna_y_mm,
                      ancho_tensor_mm, empotramiento_pilote_mm):
        raise ValueError("dimensiones, anchos y Pu deben ser positivos")
    caso = "encepado de 4 pilotes"
    sx, sy = separacion_x_m / 2, separacion_y_m / 2
    dist_mm = math.hypot(sx, sy) * 1000.0
    libre = h_mm - empotramiento_pilote_mm
    if dist_mm > 2 * libre:
        return AbstencionCatalogo(caso, f"eje pilote–columna {dist_mm:.0f} mm > 2·{libre:.0f} mm (cara superior del "
                                  "encepado a la parte superior del pilote): debe cumplir C.11.11 y C.15.5.4, no C-A",
                                  "C.15.5.3")
    wt, wc = ancho_tensor_mm, (profundidad_nodo_superior_mm or ancho_tensor_mm)
    z0 = (empotramiento_pilote_mm + wt / 2) / 1000.0
    z = (h_mm - wc / 2) / 1000.0 - z0
    if z <= 0:
        raise ValueError("el tensor y el nodo superior no caben en la altura")
    theta = math.atan2(z, math.hypot(sx, sy))
    s, c = math.sin(theta), math.cos(theta)
    ap = math.pi * diametro_pilote_mm ** 2 / 4
    dq = diametro_pilote_mm * math.sqrt(math.pi) / 2
    a_pil = ap * s + wt * dq * c
    a_col = columna_x_mm * columna_y_mm / 4 * s + wc * min(columna_x_mm, columna_y_mm) / 2 * c
    nodos = {"P1": (-sx, -sy, z0), "P2": (sx, -sy, z0), "P3": (sx, sy, z0), "P4": (-sx, sy, z0), "C": (0.0, 0.0, z0 + z)}
    barras = tuple(Barra3D(p, "C", "puntal", a_pil, a_col, "botella") for p in ("P1", "P2", "P3", "P4")) + (
        Barra3D("P1", "P2", "tensor", area_acero_mm2=area_tensor_x_mm2),
        Barra3D("P4", "P3", "tensor", area_acero_mm2=area_tensor_x_mm2),
        Barra3D("P2", "P3", "tensor", area_acero_mm2=area_tensor_y_mm2),
        Barra3D("P1", "P4", "tensor", area_acero_mm2=area_tensor_y_mm2))
    apoyos = {"P1": Apoyo3D(("x", "y", "z"), ap), "P2": Apoyo3D(("y", "z"), ap), "P3": Apoyo3D(("z",), ap),
              "P4": Apoyo3D(("z",), ap)}
    m = Modelo3D(nodos, barras, {"C": (0.0, 0.0, -pu_kn)}, apoyos, fc_mpa, fy_mpa, lambda_concreto,
                 {"C": columna_x_mm * columna_y_mm})
    adv = ("Áreas de los extremos de los puntales por un supuesto geométrico declarado (no es texto de la NSR-10).",
           "βs = 0,60λ por C.15.5.3 (C-A.3.2.2(b)), aunque haya refuerzo transversal.",
           "Columna centrada con carga axial: los momentos de la columna, el peso propio y las cargas excéntricas no se "
           "incluyen (con momento, las reacciones de los pilotes dejan de ser iguales).")
    return PropuestaCatalogo3D(caso, m, math.degrees(theta), z, adv)
