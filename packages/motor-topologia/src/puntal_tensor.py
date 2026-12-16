"""F2a de #1203 (#1195): verificación de un modelo puntal-tensor por el Apéndice C-A de la NSR-10.

`verificar(modelo)` toma una cercha plana (nodos, barras, cargas mayoradas, apoyos y anchos), resuelve las fuerzas por
equilibrio de nudos y comprueba, con los numerales leídos en el PDF oficial (dev/descargas/nsr10, págs. C-223 a C-226):

- C-A.2.2: equilibrio con las cargas y las reacciones (residuo del sistema);
- C-A.2.5: ángulo ≥ 25° entre cualquier puntal y cualquier tensor que entran en un mismo nodo;
- C-A.2.6 / C.9.3.2.6: φFn ≥ Fu con φ = 0,75;
- C-A.3.1–C-A.3.2: Fns = fce·Acs en los dos extremos, fce = el menor entre 0,85·βs·f'c (C-A-3) y el del nodo (C-A-8);
  βs = 1,0 prismático, 0,75λ en botella con refuerzo C-A.3.3, 0,60λ en botella sin él, 0,40 en elementos a tracción
  y 0,60λ en los demás casos;
- C-A.4.1: Fnt = Ats·fy (sin preesfuerzo);
- C-A.5.1–C-A.5.2: Fnn = fce·Anz en las caras de apoyo y de carga, fce = 0,85·βn·f'c con βn = 1,0 (CCC), 0,80 (un
  tensor) y 0,60 (dos o más tensores).

Abstenciones (nunca «cumple»): cercha hiperestática o inestable (el sistema de nudos no es cuadrado o es singular),
ángulo < 25°, barra declarada puntal que sale en tracción o al revés. Lo que NO se verifica queda en `pendientes`: el
anclaje de los tensores (C-A.4.3), el refuerzo transversal de C-A.3.3 cuando se usa βs = 0,75 y las dimensiones de las
zonas nodales extendidas. `cumple_lo_verificado` habla solo de lo verificado.

La geometría la propone el catálogo (`viga_alta_carga_concentrada`) o la optimización topológica (F2b), y el ingeniero
la puede editar: el verificador no la cambia. Estado CANDIDATA, sin endpoint hasta la F4 de #1195.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal, Optional

import numpy as np

PHI = 0.75                                     # C.9.3.2.6
ANGULO_MIN_GRADOS = 25.0                       # C-A.2.5
BETA_S = {"prismatico": 1.0, "botella_con_refuerzo": 0.75, "botella": 0.60, "traccion": 0.40, "otros": 0.60}   # C-A.3.2
_BETA_S_CON_LAMBDA = {"botella_con_refuerzo", "botella", "otros"}       # C-A.3.2.2 y C-A.3.2.4 llevan λ (C.8.6.1)
BETA_N = {0: 1.0, 1: 0.80}                     # C-A.5.2.1 y C-A.5.2.2; con 2 o más tensores, 0,60 (C-A.5.2.3)
BETA_N_DOS_O_MAS = 0.60
_TOL_FUERZA_KN = 1e-6
_COND_MAX = 1e10

TipoPuntal = Literal["prismatico", "botella_con_refuerzo", "botella", "traccion", "otros"]


@dataclass(frozen=True)
class Barra:
    i: str
    j: str
    tipo: Literal["puntal", "tensor"]
    ancho_i_mm: float = 0.0                    # puntal: ancho en el extremo i (ws); tensor: no se usa
    ancho_j_mm: float = 0.0
    tipo_puntal: TipoPuntal = "botella"        # C-A.3.2; sin datos del refuerzo transversal, botella sin refuerzo
    area_acero_mm2: Optional[float] = None     # tensor: None = calcular el área requerida


@dataclass(frozen=True)
class Apoyo:
    restriccion: Literal["fijo", "rodillo"]   # rodillo: solo reacción vertical
    ancho_mm: float                            # largo de la placa o del apoyo en el plano (cara de la zona nodal)


@dataclass(frozen=True)
class ModeloPuntalTensor:
    nodos: dict[str, tuple[float, float]]      # (x, z) en m, z hacia arriba
    barras: tuple[Barra, ...]
    cargas: dict[str, tuple[float, float]]     # (Fx, Fz) mayoradas en kN, z hacia arriba
    apoyos: dict[str, Apoyo]
    espesor_mm: float                          # b, ancho del elemento normal al plano
    fc_mpa: float
    fy_mpa: float = 420.0
    lambda_concreto: float = 1.0               # C.8.6.1
    anchos_carga_mm: dict[str, float] = field(default_factory=dict)   # placa de cada carga (cara de la zona nodal)

    def __post_init__(self):
        for v in (self.espesor_mm, self.fc_mpa, self.fy_mpa, self.lambda_concreto):
            if not (math.isfinite(v) and v > 0):
                raise ValueError("espesor, f'c, fy y λ deben ser finitos y positivos")
        if not 0.75 <= self.lambda_concreto <= 1.0:
            raise ValueError("λ entre 0,75 y 1,0 (C.8.6.1)")
        for b in self.barras:
            if b.i not in self.nodos or b.j not in self.nodos or b.i == b.j:
                raise ValueError(f"barra {b.i}-{b.j}: nodos inexistentes o repetidos")
            if b.tipo == "puntal" and min(b.ancho_i_mm, b.ancho_j_mm) <= 0:
                raise ValueError(f"puntal {b.i}-{b.j}: los anchos en los dos extremos deben ser positivos")
            if b.area_acero_mm2 is not None and not b.area_acero_mm2 > 0:
                raise ValueError(f"tensor {b.i}-{b.j}: área de acero positiva o None")
        for n in list(self.cargas) + list(self.apoyos) + list(self.anchos_carga_mm):
            if n not in self.nodos:
                raise ValueError(f"nodo {n} no existe")


@dataclass(frozen=True)
class Verificacion:
    nombre: str
    demanda: float
    capacidad: float
    unidad: str
    cumple: bool
    norma: str
    nota: str = ""


@dataclass(frozen=True)
class FuerzaBarra:
    i: str
    j: str
    tipo: str
    fuerza_kn: float                           # + tracción, − compresión
    longitud_m: float
    angulo_grados: float                       # respecto a la horizontal
    area_acero_requerida_mm2: Optional[float] = None


@dataclass(frozen=True)
class ResultadoPuntalTensor:
    estado: Literal["VERIFICADO", "ABSTENCION"]
    cumple_lo_verificado: bool
    motivo_abstencion: str
    fuerzas: tuple[FuerzaBarra, ...]
    reacciones_kn: dict[str, tuple[float, float]]
    tipo_nodo: dict[str, str]                  # CCC, CCT o CTT
    verificaciones: tuple[Verificacion, ...]
    pendientes: tuple[str, ...]
    acero_tensores_kg: float                   # Σ As·longitud entre nodos·7 850 kg/m³, sin anclajes ni traslapos


def _abstencion(motivo: str, fuerzas=(), reac=None, tipo_nodo=None, verifs=()) -> ResultadoPuntalTensor:
    return ResultadoPuntalTensor("ABSTENCION", False, motivo, tuple(fuerzas), reac or {}, tipo_nodo or {}, tuple(verifs),
                                 (), 0.0)


def _geom(m: ModeloPuntalTensor, b: Barra) -> tuple[float, float, float]:
    (xi, zi), (xj, zj) = m.nodos[b.i], m.nodos[b.j]
    L = math.hypot(xj - xi, zj - zi)
    if L <= 0:
        raise ValueError(f"barra {b.i}-{b.j} de longitud nula")
    return (xj - xi) / L, (zj - zi) / L, L


def resolver(m: ModeloPuntalTensor) -> tuple[np.ndarray, dict[str, tuple[float, float]]] | str:
    """Fuerzas (+ tracción) y reacciones por equilibrio de nudos, o el motivo si la cercha no es isostática y estable."""
    ids = list(m.nodos)
    pos = {n: k for k, n in enumerate(ids)}
    incog: list[tuple[str, object]] = [("barra", k) for k in range(len(m.barras))]
    for n, a in m.apoyos.items():
        incog += [("rx", n)] if a.restriccion == "fijo" else []
        incog += [("rz", n)]
    neq = 2 * len(ids)
    if len(incog) != neq:
        return (f"la cercha no es isostática: {len(incog)} incógnitas (barras + reacciones) para {neq} ecuaciones de "
                "equilibrio; el verificador solo resuelve cerchas isostáticas")
    A = np.zeros((neq, neq))
    f = np.zeros(neq)
    for c, (t, ref) in enumerate(incog):
        if t == "barra":
            b = m.barras[ref]
            cx, cz, _ = _geom(m, b)
            # tracción positiva: tira del nodo i hacia j y del nodo j hacia i
            A[2 * pos[b.i], c] += cx
            A[2 * pos[b.i] + 1, c] += cz
            A[2 * pos[b.j], c] -= cx
            A[2 * pos[b.j] + 1, c] -= cz
        else:
            A[2 * pos[ref] + (0 if t == "rx" else 1), c] = 1.0
    for n, (fx, fz) in m.cargas.items():
        f[2 * pos[n]] -= fx
        f[2 * pos[n] + 1] -= fz
    if np.linalg.cond(A) > _COND_MAX:
        return "la cercha es inestable (mecanismo): el sistema de nudos es singular"
    x = np.linalg.solve(A, f)
    if np.max(np.abs(A @ x - f)) > _TOL_FUERZA_KN * max(1.0, np.max(np.abs(f))):
        return "el equilibrio no cierra numéricamente"
    reac: dict[str, list[float]] = {n: [0.0, 0.0] for n in m.apoyos}
    for c, (t, ref) in enumerate(incog):
        if t != "barra":
            reac[ref][0 if t == "rx" else 1] = float(x[c])
    return x[: len(m.barras)], {n: (v[0], v[1]) for n, v in reac.items()}


def _angulo_entre(m: ModeloPuntalTensor, n: str, a: Barra, b: Barra) -> float:
    def dir_desde(barra):
        cx, cz, _ = _geom(m, barra)
        return (cx, cz) if barra.i == n else (-cx, -cz)
    (ax, az), (bx, bz) = dir_desde(a), dir_desde(b)
    c = max(-1.0, min(1.0, ax * bx + az * bz))
    ang = math.degrees(math.acos(c))
    return min(ang, 180.0 - ang)              # ángulo entre ejes (sin sentido)


def verificar(m: ModeloPuntalTensor) -> ResultadoPuntalTensor:
    r = resolver(m)
    if isinstance(r, str):
        return _abstencion(r)
    F, reac = r
    fuerzas, verifs = [], []
    for b, Fk in zip(m.barras, F):
        cx, cz, L = _geom(m, b)
        req = None
        if b.tipo == "tensor" and Fk > _TOL_FUERZA_KN:
            req = Fk * 1e3 / (PHI * m.fy_mpa)
        fuerzas.append(FuerzaBarra(b.i, b.j, b.tipo, float(Fk), L, math.degrees(math.atan2(abs(cz), abs(cx))), req))
    for b, fb in zip(m.barras, fuerzas):
        if b.tipo == "puntal" and fb.fuerza_kn > _TOL_FUERZA_KN:
            return _abstencion(f"la barra {b.i}-{b.j} se declaró puntal y sale en tracción ({fb.fuerza_kn:.1f} kN): "
                               "la geometría no transfiere la carga como se supuso", fuerzas, reac)
        if b.tipo == "tensor" and fb.fuerza_kn < -_TOL_FUERZA_KN:
            return _abstencion(f"la barra {b.i}-{b.j} se declaró tensor y sale en compresión ({fb.fuerza_kn:.1f} kN)",
                               fuerzas, reac)
    tensores_en = {n: [b for b in m.barras if b.tipo == "tensor" and n in (b.i, b.j)] for n in m.nodos}
    tipo_nodo = {n: ("CCC" if not t else "CCT" if len(t) == 1 else "CTT") for n, t in tensores_en.items()}
    beta_n = {n: (BETA_N[len(t)] if len(t) < 2 else BETA_N_DOS_O_MAS) for n, t in tensores_en.items()}
    # C-A.2.5
    for n in m.nodos:
        pun = [b for b in m.barras if b.tipo == "puntal" and n in (b.i, b.j)]
        for p in pun:
            for t in tensores_en[n]:
                ang = _angulo_entre(m, n, p, t)
                verifs.append(Verificacion(f"Ángulo puntal {p.i}-{p.j} / tensor {t.i}-{t.j} en el nodo {n}", ANGULO_MIN_GRADOS,
                                           ang, "°", ang >= ANGULO_MIN_GRADOS, "C-A.2.5",
                                           "demanda = mínimo exigido; capacidad = ángulo del modelo"))
    if any(not v.cumple for v in verifs):
        peor = min(verifs, key=lambda v: v.capacidad)
        return _abstencion(f"{peor.nombre}: {peor.capacidad:.1f}° < 25° (C-A.2.5); cambie la geometría",
                           fuerzas, reac, tipo_nodo, verifs)
    fc, b_mm = m.fc_mpa, m.espesor_mm
    for b, fb in zip(m.barras, fuerzas):
        Fu = abs(fb.fuerza_kn)
        if b.tipo == "puntal":
            bs = BETA_S[b.tipo_puntal] * (m.lambda_concreto if b.tipo_puntal in _BETA_S_CON_LAMBDA else 1.0)
            for extremo, w in ((b.i, b.ancho_i_mm), (b.j, b.ancho_j_mm)):
                fce = min(0.85 * bs * fc, 0.85 * beta_n[extremo] * fc)              # C-A.3.1 (a) y (b)
                cap = PHI * fce * w * b_mm / 1e3
                verifs.append(Verificacion(f"Puntal {b.i}-{b.j} en el extremo {extremo}", Fu, cap, "kN", Fu <= cap,
                                           "C-A.3.1, C-A-2, C-A-3, C-A-8, C.9.3.2.6",
                                           f"fce = {fce:.2f} MPa (βs = {bs:.2f}, βn = {beta_n[extremo]:.2f}), "
                                           f"Acs = {w:.0f} × {b_mm:.0f} mm²"))
        elif Fu > _TOL_FUERZA_KN and b.area_acero_mm2 is not None:
            cap = PHI * b.area_acero_mm2 * m.fy_mpa / 1e3
            verifs.append(Verificacion(f"Tensor {b.i}-{b.j}", Fu, cap, "kN", Fu <= cap, "C-A.4.1, C-A-6, C.9.3.2.6",
                                       f"Ats = {b.area_acero_mm2:.0f} mm², fy = {m.fy_mpa:g} MPa"))
    # C-A.5: caras de apoyo y de carga
    for n, a in m.apoyos.items():
        Rn = math.hypot(*reac[n])
        cap = PHI * 0.85 * beta_n[n] * fc * a.ancho_mm * b_mm / 1e3
        verifs.append(Verificacion(f"Zona nodal del apoyo {n} (cara de apoyo)", Rn, cap, "kN", Rn <= cap,
                                   "C-A.5.1, C-A-7, C-A-8", f"βn = {beta_n[n]:.2f} ({tipo_nodo[n]})"))
    for n, w in m.anchos_carga_mm.items():
        Pn = math.hypot(*m.cargas.get(n, (0.0, 0.0)))
        cap = PHI * 0.85 * beta_n[n] * fc * w * b_mm / 1e3
        verifs.append(Verificacion(f"Zona nodal de la carga {n} (cara de la placa)", Pn, cap, "kN", Pn <= cap,
                                   "C-A.5.1, C-A-7, C-A-8", f"βn = {beta_n[n]:.2f} ({tipo_nodo[n]})"))
    pend = ["Anclaje de cada tensor más allá de la zona nodal extendida (C-A.4.3): NO VERIFICADO."]
    if any(b.tipo == "puntal" and b.tipo_puntal == "botella_con_refuerzo" for b in m.barras):
        pend.append("Se usó βs = 0,75: el refuerzo transversal de C-A.3.3 (ec. C-A-4 si f'c ≤ 40 MPa) NO se verificó.")
    if any(b.tipo == "tensor" and b.area_acero_mm2 is None for b in m.barras):
        pend.append("Tensores sin área declarada: se da el área requerida Fu/(φ·fy); elija las barras y verifique el anclaje.")
    pend.append("Ancho de los tensores, de las caras internas de los nodos y de la zona nodal extendida (C-A.2.3): "
                "los anchos son dato del modelo.")
    acero = sum((b.area_acero_mm2 or fb.area_acero_requerida_mm2 or 0.0) * 1e-6 * fb.longitud_m * 7850.0
                for b, fb in zip(m.barras, fuerzas) if b.tipo == "tensor")
    return ResultadoPuntalTensor("VERIFICADO", all(v.cumple for v in verifs), "", tuple(fuerzas), reac, tipo_nodo,
                                 tuple(verifs), tuple(pend), acero)


# ── catálogo (F2a): geometrías clásicas como punto de partida ─────────────────────────────────────────────────
@dataclass(frozen=True)
class PropuestaCatalogo:
    caso: str
    modelo: ModeloPuntalTensor
    theta_grados: float
    brazo_m: float
    advertencias: tuple[str, ...]


def viga_alta_carga_concentrada(luz_m: float, h_mm: float, b_mm: float, pu_kn: float, ancho_apoyo_mm: float,
                                ancho_placa_mm: float, ancho_tensor_mm: float, fc_mpa: float, fy_mpa: float = 420.0,
                                profundidad_nodo_superior_mm: Optional[float] = None,
                                tipo_puntal: TipoPuntal = "botella", area_tensor_mm2: Optional[float] = None,
                                lambda_concreto: float = 1.0) -> PropuestaCatalogo:
    """Arco atirantado (Schlaich et al. 1987): dos puntales inclinados de los apoyos al nodo bajo la carga y un tensor
    inferior. Viga simplemente apoyada con la carga mayorada `pu_kn` en el centro de la luz `luz_m` (entre centros de
    apoyo). El tensor va a ancho_tensor/2 del borde inferior; el nodo superior, a la mitad de su profundidad wc (por
    defecto igual al ancho del tensor) bajo el borde superior.

    Anchos de los puntales (geometría de nodo usual, editable):
    - en el apoyo (nodo CCT): ws = ℓb·senθ + wt·cosθ;
    - bajo la carga (nodo CCC partido en dos mitades): ws = (ℓp/2)·senθ + wc·cosθ."""
    for v in (luz_m, h_mm, b_mm, pu_kn, ancho_apoyo_mm, ancho_placa_mm, ancho_tensor_mm):
        if not (math.isfinite(v) and v > 0):
            raise ValueError("luz, h, b, Pu, anchos de apoyo, placa y tensor deben ser positivos")
    wt, wc = ancho_tensor_mm, (profundidad_nodo_superior_mm or ancho_tensor_mm)
    z = (h_mm - wt / 2 - wc / 2) / 1000.0
    if z <= 0:
        raise ValueError("el tensor y el nodo superior no caben en la altura")
    theta = math.atan2(z, luz_m / 2)
    s, c = math.sin(theta), math.cos(theta)
    w_apoyo = ancho_apoyo_mm * s + wt * c
    w_carga = ancho_placa_mm / 2 * s + wc * c
    z0 = wt / 2000.0
    nodos = {"A": (0.0, z0), "B": (luz_m, z0), "C": (luz_m / 2, z0 + z)}
    barras = (Barra("A", "C", "puntal", w_apoyo, w_carga, tipo_puntal),
              Barra("B", "C", "puntal", w_apoyo, w_carga, tipo_puntal),
              Barra("A", "B", "tensor", area_acero_mm2=area_tensor_mm2))
    m = ModeloPuntalTensor(nodos, barras, {"C": (0.0, -pu_kn)}, {"A": Apoyo("fijo", ancho_apoyo_mm),
                                                                 "B": Apoyo("rodillo", ancho_apoyo_mm)},
                           b_mm, fc_mpa, fy_mpa, lambda_concreto, {"C": ancho_placa_mm})
    adv = []
    ln = luz_m * 1000.0 - ancho_apoyo_mm
    if ln > 4 * h_mm:
        adv.append(f"ℓn = {ln:.0f} mm > 4h = {4 * h_mm:.0f} mm y la carga está a más de 2h del apoyo: no es viga de gran "
                   "altura (C.10.7.1); la región central es región-B y se diseña por flexión.")
    adv.append(f"Cara vertical del nodo superior: H = C·cosθ sobre wc·b con βn = 1,0 (CCC) no se verifica aparte; "
               f"wc = {wc:.0f} mm es dato.")
    return PropuestaCatalogo("viga de gran altura, carga concentrada en el centro", m, math.degrees(theta), z, tuple(adv))
