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

- C-A.4.3.2–C-A.4.3.3: en cada extremo donde termina un tensor, la longitud disponible desde la salida de la zona
  nodal extendida debe ser ≥ la longitud de desarrollo de la fuerza del tensor: barra recta por C.12.2.2 (tabla) con
  C.12.2.4, C.12.2.5 y el mínimo de 300 mm de C.12.2.1; gancho estándar por C.12.5.2 con C.12.5.3 y el mínimo
  max(8db, 150 mm) de C.12.5.1; √f'c ≤ 8,3 MPa (C.12.1.2). Solo si el ingeniero declara el `AnclajeTensor`.

Abstenciones (nunca «cumple»): cercha hiperestática o inestable (el sistema de nudos no es cuadrado o es singular),
ángulo < 25°, barra declarada puntal que sale en tracción o al revés. Lo que NO se verifica queda en `pendientes`: el
anclaje de los extremos sin `AnclajeTensor` y los dispositivos mecánicos, la continuidad de C-A.4.3.1, el refuerzo
transversal de C-A.3.3 cuando se usa βs = 0,75 y las dimensiones de las zonas nodales extendidas.
`cumple_lo_verificado` habla solo de lo verificado.

Los «apoyos» que son la unión con una columna o el corte hacia una región-B (C-A.2.1) se declaran sin cara de apoyo y
quedan en pendientes; las barras de fuerza nula (estabilizadoras) no cuentan en C-A.2.5 ni en el tipo de nodo.

La geometría la propone el catálogo o la optimización topológica (F2b), y el ingeniero la puede editar: el verificador
no la cambia. Catálogo (F2a): `viga_alta_carga_concentrada`, `viga_alta_carga_distribuida`, `mensula_corta` (C.11.8
solo como advertencia), `extremo_rebajado` (colgante), `extremo_rebajado_barras_inclinadas` y su combinación
`extremo_rebajado_combinado`, `encepado_dos_pilotes` (C.15.5.3) y
`encepado_cuatro_pilotes`, que delega en el verificador 3D (`puntal_tensor_3d`). Estado CANDIDATA, sin endpoint hasta la F4 de #1195.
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
    # False: el «apoyo» es la unión con una columna o el corte hacia una región-B adyacente (C-A.2.1), no una placa;
    # no tiene cara de apoyo que verificar por C-A.5 y queda en pendientes.
    cara_de_apoyo: bool = True


TipoAnclaje = Literal["recto", "gancho", "mecanico"]
_DIVISOR_C12_2_2 = {(True, "favorable"): 2.1, (False, "favorable"): 1.7, (True, "otros"): 1.4, (False, "otros"): 1.1}
_DB_MAX_BARRA_PEQUENA_MM = 20.0                # C.12.2.2: barras No. 6 (3/4") ó 20M y menores
_RAIZ_FC_MAX_MPA = 8.3                         # C.12.1.2
_LD_MIN_RECTA_MM = 300.0                       # C.12.2.1


@dataclass(frozen=True)
class AnclajeTensor:
    """Anclaje del tensor i-j en su extremo `nodo` (C-A.4.3).

    `longitud_disponible_mm` va desde el punto donde el centroide del tensor sale de la zona nodal extendida
    (C-A.4.3.2) hasta el extremo de la barra recta o el borde exterior del gancho, ya descontado el recubrimiento. La
    NSR-10 no define en C-A.1 la «zona nodal extendida»: `longitud_disponible_nodo_apoyo` da una estimación con un
    supuesto geométrico declarado, pero el dato lo fija el ingeniero."""
    i: str
    j: str
    nodo: str
    tipo: TipoAnclaje
    diametro_barra_mm: float
    longitud_disponible_mm: float
    condicion_c12_2_2: Literal["favorable", "otros"] = "otros"   # favorable: separación y recubrimiento ≥ db con estribos mínimos, o separación ≥ 2db y recubrimiento ≥ db
    psi_t: float = 1.0                         # C.12.2.4(a): 1,3 si hay más de 300 mm de concreto fresco debajo
    psi_e: float = 1.0                         # C.12.2.4(b): 1,0 sin recubrimiento epóxico; 1,2 o 1,5 epóxico
    gancho_recubrimiento_c12_5_3a: bool = False   # factor 0,7
    gancho_confinado_c12_5_3bc: bool = False      # factor 0,8

    def __post_init__(self):
        for v in (self.diametro_barra_mm, self.longitud_disponible_mm):
            if not (math.isfinite(v) and v > 0):
                raise ValueError("anclaje: diámetro y longitud disponible finitos y positivos")
        if self.psi_t not in (1.0, 1.3) or self.psi_e not in (1.0, 1.2, 1.5):
            raise ValueError("anclaje: ψt ∈ {1,0; 1,3} y ψe ∈ {1,0; 1,2; 1,5} (C.12.2.4)")


def longitud_disponible_nodo_apoyo(ancho_apoyo_mm: float, ancho_tensor_mm: float, theta_grados: float,
                                   voladizo_mm: float, recubrimiento_mm: float) -> float:
    """Longitud disponible en un nodo CCT sobre una placa de apoyo, medida desde el borde exterior de la placa.

    SUPUESTO DECLARADO (no es texto de la NSR-10, que no define la zona nodal extendida): la zona nodal extendida se
    limita por la prolongación del borde interior del puntal, que pasa por la esquina interior de la placa con el
    ángulo θ del puntal; el centroide del tensor (a wt/2 de la cara) la cruza a ℓb + (wt/2)/tanθ del borde exterior.
    Se suma el voladizo del elemento más allá de la placa y se resta el recubrimiento del extremo."""
    if not (0 < theta_grados < 90) or min(ancho_apoyo_mm, ancho_tensor_mm) <= 0 or min(voladizo_mm, recubrimiento_mm) < 0:
        raise ValueError("ancho de apoyo y de tensor positivos, 0 < θ < 90°, voladizo y recubrimiento ≥ 0")
    return ancho_apoyo_mm + 0.5 * ancho_tensor_mm / math.tan(math.radians(theta_grados)) + voladizo_mm - recubrimiento_mm


def longitud_desarrollo_mm(a: AnclajeTensor, fy_mpa: float, fc_mpa: float, lam: float,
                           razon_as: float = 1.0) -> tuple[float, str] | str:
    """ℓd o ℓdh requerida (mm) y la nota de cálculo, o el motivo de no calcularla.

    `razon_as` = As requerido / As suministrado (C.12.2.5 y C.12.5.3(d)): C-A.4.3.2 pide desarrollar la fuerza del
    tensor, no fy, así que la reducción aplica."""
    raiz = min(math.sqrt(fc_mpa), _RAIZ_FC_MAX_MPA)
    db = a.diametro_barra_mm
    r = min(1.0, max(0.0, razon_as))
    if a.tipo == "recto":
        pequena = db <= _DB_MAX_BARRA_PEQUENA_MM
        div = _DIVISOR_C12_2_2[(pequena, a.condicion_c12_2_2)]
        psi = min(a.psi_t * a.psi_e, 1.7)
        ld0 = fy_mpa * psi / (div * lam * raiz) * db
        ld = max(ld0 * r, _LD_MIN_RECTA_MM)
        return ld, (f"barra recta: ℓd = fy·ψtψe/({div}·λ·√f'c)·db = {ld0:.0f} mm (C.12.2.2, ψtψe = {psi:.2f}); "
                    f"× As req/As sum = {r:.3f} (C.12.2.5); mínimo 300 mm (C.12.2.1)")
    if a.tipo == "gancho":
        if a.psi_e != 1.0:
            return ("gancho con recubrimiento epóxico: C.12.5.2 de la NSR-10 publicada no da el factor ψe para "
                    "ganchos epóxicos (el texto asigna 0,75 al concreto liviano, que es λ); no se calcula")
        f = (0.7 if a.gancho_recubrimiento_c12_5_3a else 1.0) * (0.8 if a.gancho_confinado_c12_5_3bc else 1.0)
        ldh0 = 0.24 * fy_mpa / (lam * raiz) * db
        ldh = max(ldh0 * f * r, 8 * db, 150.0)
        return ldh, (f"gancho estándar: ℓdh = 0,24·fy/(λ·√f'c)·db = {ldh0:.0f} mm (C.12.5.2); × {f:.2f} (C.12.5.3 a–c) "
                     f"× {r:.3f} (C.12.5.3 d); mínimo max(8db, 150 mm) (C.12.5.1)")
    return "dispositivo mecánico: su capacidad se demuestra con ensayos o datos del fabricante, no con C.12"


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
    anclajes: tuple[AnclajeTensor, ...] = ()   # C-A.4.3: uno por extremo de tensor que se quiera verificar

    def __post_init__(self):
        for v in (self.espesor_mm, self.fc_mpa, self.fy_mpa, self.lambda_concreto):
            if not (math.isfinite(v) and v > 0):
                raise ValueError("espesor, f'c, fy y λ deben ser finitos y positivos")
        if not 0.75 <= self.lambda_concreto <= 1.0:
            raise ValueError("λ entre 0,75 y 1,0 (C.8.6.1)")
        # #1195: un ancho o un área infinitos daban VERIFICADO
        numeros = [x for p in (*self.nodos.values(), *self.cargas.values()) for x in p]
        numeros += [x for b in self.barras for x in (b.ancho_i_mm, b.ancho_j_mm, b.area_acero_mm2 or 0.0)]
        numeros += [a.ancho_mm for a in self.apoyos.values()] + list(self.anchos_carga_mm.values())
        if not all(math.isfinite(x) for x in numeros):
            raise ValueError("coordenadas, cargas, anchos, áreas y placas deben ser números finitos")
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
        tens = {frozenset((b.i, b.j)) for b in self.barras if b.tipo == "tensor"}
        vistos = set()
        for a in self.anclajes:
            if frozenset((a.i, a.j)) not in tens or a.nodo not in (a.i, a.j):
                raise ValueError(f"anclaje {a.i}-{a.j} en {a.nodo}: no es un extremo de un tensor del modelo")
            clave = (frozenset((a.i, a.j)), a.nodo)
            if clave in vistos:
                raise ValueError(f"anclaje {a.i}-{a.j} en {a.nodo} repetido")
            vistos.add(clave)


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
    # Barras de fuerza nula (p. ej. la diagonal que vuelve isostático un arco simétrico): no existen físicamente bajo
    # esta carga; no cuentan en el tipo de nodo ni en el ángulo de C-A.2.5, y se declaran en pendientes.
    escala = max([1.0] + [abs(x.fuerza_kn) for x in fuerzas])
    nula = {id(b) for b, fb in zip(m.barras, fuerzas) if abs(fb.fuerza_kn) <= max(_TOL_FUERZA_KN, 1e-9 * escala)}
    tensores_en = {n: [b for b in m.barras if b.tipo == "tensor" and n in (b.i, b.j) and id(b) not in nula]
                   for n in m.nodos}
    tipo_nodo = {n: ("CCC" if not t else "CCT" if len(t) == 1 else "CTT") for n, t in tensores_en.items()}
    beta_n = {n: (BETA_N[len(t)] if len(t) < 2 else BETA_N_DOS_O_MAS) for n, t in tensores_en.items()}
    # C-A.2.5
    for n in m.nodos:
        pun = [b for b in m.barras if b.tipo == "puntal" and n in (b.i, b.j) and id(b) not in nula]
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
        if id(b) in nula:
            continue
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
    sin_cara = []
    for n, a in m.apoyos.items():
        if not a.cara_de_apoyo:
            sin_cara.append(n)
            continue
        Rn = math.hypot(*reac[n])
        cap = PHI * 0.85 * beta_n[n] * fc * a.ancho_mm * b_mm / 1e3
        verifs.append(Verificacion(f"Zona nodal del apoyo {n} (cara de apoyo)", Rn, cap, "kN", Rn <= cap,
                                   "C-A.5.1, C-A-7, C-A-8", f"βn = {beta_n[n]:.2f} ({tipo_nodo[n]})"))
    for n, w in m.anchos_carga_mm.items():
        Pn = math.hypot(*m.cargas.get(n, (0.0, 0.0)))
        cap = PHI * 0.85 * beta_n[n] * fc * w * b_mm / 1e3
        verifs.append(Verificacion(f"Zona nodal de la carga {n} (cara de la placa)", Pn, cap, "kN", Pn <= cap,
                                   "C-A.5.1, C-A-7, C-A-8", f"βn = {beta_n[n]:.2f} ({tipo_nodo[n]})"))
    # C-A.4.3: anclaje en cada extremo donde el tensor termina (sin otro tensor colineal que lo continúe)
    pend = []
    anclajes = {(frozenset((a.i, a.j)), a.nodo): a for a in m.anclajes}
    for b, fb in zip(m.barras, fuerzas):
        if b.tipo != "tensor" or id(b) in nula:
            continue
        for n in (b.i, b.j):
            sigue = [t for t in tensores_en[n] if t is not b and _angulo_entre(m, n, b, t) < 1.0]
            a = anclajes.get((frozenset((b.i, b.j)), n))
            if sigue:
                if a is None:
                    pend.append(f"Tensor {b.i}-{b.j} continúa en el nodo {n}: la zona nodal debe desarrollar la "
                                "diferencia de fuerzas a cada lado (C-A.4.3.1); NO VERIFICADO.")
                continue
            if a is None:
                pend.append(f"Anclaje del tensor {b.i}-{b.j} en el nodo {n} (C-A.4.3): NO VERIFICADO; declare un "
                            "AnclajeTensor con la barra y la longitud disponible.")
                continue
            as_sum = b.area_acero_mm2
            razon = (fb.area_acero_requerida_mm2 / as_sum) if as_sum else 1.0
            ld = longitud_desarrollo_mm(a, m.fy_mpa, m.fc_mpa, m.lambda_concreto, razon)
            if isinstance(ld, str):
                pend.append(f"Anclaje del tensor {b.i}-{b.j} en el nodo {n}: {ld}; NO VERIFICADO.")
                continue
            req, nota = ld
            numeral = "C-A.4.3.3" if len(tensores_en[n]) >= 2 else "C-A.4.3.2"
            verifs.append(Verificacion(f"Anclaje del tensor {b.i}-{b.j} en el nodo {n}", req, a.longitud_disponible_mm,
                                       "mm", req <= a.longitud_disponible_mm,
                                       f"{numeral}, " + ("C.12.2" if a.tipo == "recto" else "C.12.5") + ", C.12.1.2",
                                       "demanda = longitud de desarrollo requerida; capacidad = longitud disponible "
                                       "desde la zona nodal extendida (dato). " + nota))
            if a.tipo == "gancho":
                pend.append(f"Gancho del tensor {b.i}-{b.j} en {n}: la geometría del gancho estándar (C.7.1) y el "
                            "confinamiento de C.12.5.4 no se verifican.")
    for n, f in m.cargas.items():                                     # #1203: la omisión no se nombraba
        if n not in m.anchos_carga_mm and any(f):
            pend.append(f"Nodo {n}: recibe carga y no se declaró el ancho de la placa; la cara de carga (C-A.5) NO se verifica.")
    for n in sin_cara:
        rx, rz = reac[n]
        pend.append(f"Nodo {n}: unión con la columna o corte hacia la región-B (C-A.2.1); la región que recibe "
                    f"({rx:.1f}; {rz:.1f}) kN NO se verifica aquí.")
    for b in m.barras:
        if id(b) in nula:
            pend.append(f"Barra {b.i}-{b.j}: fuerza nula con esta carga (estabiliza la cercha); no se verifica y deja "
                        "de ser nula con cargas asimétricas.")
    if any(b.tipo == "puntal" and b.tipo_puntal == "botella_con_refuerzo" for b in m.barras):
        pend.append("Se usó βs = 0,75: el refuerzo transversal de C-A.3.3 (ec. C-A-4 si f'c ≤ 40 MPa) NO se verificó.")
    if any(b.tipo == "tensor" and b.area_acero_mm2 is None for b in m.barras):
        pend.append("Tensores sin área declarada: se da el área requerida Fu/(φ·fy); elija las barras. En sus anclajes "
                    "se tomó As requerido / As suministrado = 1.")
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


@dataclass(frozen=True)
class AbstencionCatalogo:
    """El catálogo no propone geometría: el caso no se puede modelar como cercha plana, o la norma no permite C-A."""
    caso: str
    motivo: str
    norma: str


def _positivos(*vals: float) -> bool:
    return all(math.isfinite(v) and v > 0 for v in vals)


def viga_alta_carga_distribuida(luz_m: float, h_mm: float, b_mm: float, wu_kn_m: float, ancho_apoyo_mm: float,
                                ancho_tensor_mm: float, fc_mpa: float, fy_mpa: float = 420.0, n_cargas: int = 2,
                                profundidad_nodo_superior_mm: Optional[float] = None,
                                tipo_puntal: TipoPuntal = "botella", area_tensor_mm2: Optional[float] = None,
                                lambda_concreto: float = 1.0) -> PropuestaCatalogo:
    """Viga de gran altura simplemente apoyada con carga mayorada uniforme `wu_kn_m` sobre la luz entre centros de
    apoyo, idealizada en `n_cargas` cargas nodales iguales (Schlaich et al. 1987: la carga repartida se reemplaza por
    resultantes; con n = 2, cada mitad wu·L/2 en L/4 y 3L/4).

    Cercha (n par, cargas simétricas): cada carga baja por su propio puntal al apoyo de su mitad (abanico), un cordón
    superior horizontal de puntales une los nodos de carga y un tensor inferior une los apoyos. Una diagonal-tensor del
    nodo central izquierdo al apoyo derecho vuelve la cercha isostática; con la carga simétrica su fuerza es nula y el
    verificador la declara (no cuenta en el ángulo ni en el tipo de nodo).

    Anchos (geometría de nodo usual, editable): el apoyo se reparte entre los puntales del abanico en proporción a su
    fuerza vertical (cara de apoyo ℓb) y a su fuerza horizontal (cara del tensor wt): ws = ℓb·(Pi/R)·senθ +
    wt·(Hi/ΣH)·cosθ; arriba, cada puntal toma su largo tributario s = L/n y la parte de la cara vertical wc:
    ws = s·senθ + wc·(Hi/ΣH)·cosθ. El cordón superior tiene ancho wc."""
    if not _positivos(luz_m, h_mm, b_mm, wu_kn_m, ancho_apoyo_mm, ancho_tensor_mm):
        raise ValueError("luz, h, b, wu y anchos de apoyo y tensor deben ser positivos")
    if n_cargas < 2 or n_cargas % 2:
        raise ValueError("n_cargas debe ser par y ≥ 2 (cargas simétricas, una mitad a cada apoyo)")
    wt, wc = ancho_tensor_mm, (profundidad_nodo_superior_mm or ancho_tensor_mm)
    z = (h_mm - wt / 2 - wc / 2) / 1000.0
    if z <= 0:
        raise ValueError("el tensor y el cordón superior no caben en la altura")
    s_m = luz_m / n_cargas
    p = wu_kn_m * s_m
    z0 = wt / 2000.0
    k = n_cargas // 2
    xs = [(i + 0.5) * s_m for i in range(n_cargas)]
    nodos = {"A": (0.0, z0), "B": (luz_m, z0)} | {f"N{i + 1}": (x, z0 + z) for i, x in enumerate(xs)}
    dist = [x if i < k else luz_m - x for i, x in enumerate(xs)]             # distancia horizontal al apoyo propio
    thetas = [math.atan2(z, d) for d in dist]
    h_i = [p / math.tan(t) for t in thetas]
    sum_h = sum(h_i[:k])
    R = p * k
    barras = []
    for i in range(n_cargas):
        apoyo = "A" if i < k else "B"
        sn, cs = math.sin(thetas[i]), math.cos(thetas[i])
        w_ap = ancho_apoyo_mm * (p / R) * sn + wt * (h_i[i] / sum_h) * cs
        w_ar = s_m * 1000.0 * sn + wc * (h_i[i] / sum_h) * cs
        barras.append(Barra(apoyo, f"N{i + 1}", "puntal", w_ap, w_ar, tipo_puntal))
    for i in range(n_cargas - 1):
        barras.append(Barra(f"N{i + 1}", f"N{i + 2}", "puntal", wc, wc, tipo_puntal))
    barras.append(Barra("A", "B", "tensor", area_acero_mm2=area_tensor_mm2))
    barras.append(Barra(f"N{k}", "B", "tensor"))                             # estabilizadora, fuerza nula
    m = ModeloPuntalTensor(nodos, tuple(barras), {f"N{i + 1}": (0.0, -p) for i in range(n_cargas)},
                           {"A": Apoyo("fijo", ancho_apoyo_mm), "B": Apoyo("rodillo", ancho_apoyo_mm)},
                           b_mm, fc_mpa, fy_mpa, lambda_concreto, {f"N{i + 1}": s_m * 1000.0 for i in range(n_cargas)})
    adv = []
    ln = luz_m * 1000.0 - ancho_apoyo_mm
    if ln > 4 * h_mm:
        adv.append(f"ℓn = {ln:.0f} mm > 4h = {4 * h_mm:.0f} mm: con carga repartida no es viga de gran altura "
                   "(C.10.7.1(a)); se diseña por flexión (región-B).")
    adv.append(f"Carga wu·L = {wu_kn_m * luz_m:.1f} kN sobre la luz entre centros de apoyo, en {n_cargas} cargas de "
               f"{p:.1f} kN: más puntos de discretización cambian θ del puntal más tendido y el ancho de los nodos.")
    adv.append("Solo cargas simétricas: con carga asimétrica la diagonal estabilizadora toma fuerza y la geometría "
               "debe revisarse.")
    return PropuestaCatalogo(f"viga de gran altura, carga repartida en {n_cargas} cargas nodales", m,
                             math.degrees(thetas[k - 1]), z, tuple(adv))


def mensula_corta(av_mm: float, h_mm: float, b_mm: float, vu_kn: float, nuc_kn: float, ancho_placa_mm: float,
                  ancho_tensor_mm: float, ancho_columna_mm: float, eje_barras_columna_mm: float,
                  ancho_nodo_columna_mm: float, fc_mpa: float, fy_mpa: float = 420.0,
                  altura_borde_exterior_mm: Optional[float] = None, tipo_puntal: TipoPuntal = "botella",
                  area_tensor_mm2: Optional[float] = None, lambda_concreto: float = 1.0) -> PropuestaCatalogo:
    """Ménsula corta (C.11.8.1 permite C-A con av/d < 2): un puntal de la carga a la columna y un tensor horizontal
    superior anclado en la columna. x = 0 en la cara de la columna (x > 0 hacia la ménsula), z = 0 en el borde
    inferior de la ménsula en la cara de la columna.

    Nodos: A = (av, h − wt/2) bajo la placa, con Vu hacia abajo y Nuc hacia afuera; B = (−(c − e), h − wt/2), anclaje del
    tensor en las barras exteriores de la columna (c = ancho de la columna, e = distancia de su borde exterior al eje de
    esas barras); C = (−a/2, 0), nodo CCC dentro de la columna con caras de largo a = `ancho_nodo_columna_mm`.
    B y C son la unión con la columna: reciben la reacción y no tienen cara de apoyo que verificar (C-A.2.1).
    Anchos del puntal: en A (CCT) ws = ℓp·senθ + wt·cosθ; en C (CCC) ws = a·(senθ + cosθ).

    C.11.8 (C.11.8.2, C.11.8.3.2.1, C.11.8.3.4, C.11.8.5) se compara SOLO como advertencia: no entra en
    `cumple_lo_verificado`. C.11.8.1 dice que C.11.8.2, C.11.8.3.2.1, C.11.8.3.2.2, C.11.8.5, C.11.8.6 y C.11.8.7
    también aplican cuando se diseña con C-A: el ingeniero debe cumplirlos."""
    if not _positivos(av_mm, h_mm, b_mm, vu_kn, ancho_placa_mm, ancho_tensor_mm, ancho_columna_mm,
                      eje_barras_columna_mm, ancho_nodo_columna_mm):
        raise ValueError("av, h, b, Vu y los anchos deben ser positivos")
    if not (math.isfinite(nuc_kn) and nuc_kn >= 0):
        raise ValueError("Nuc ≥ 0 (tracción horizontal hacia afuera)")
    if eje_barras_columna_mm >= ancho_columna_mm:
        raise ValueError("el eje de las barras exteriores debe quedar dentro de la columna")
    wt, a = ancho_tensor_mm, ancho_nodo_columna_mm
    zt = (h_mm - wt / 2) / 1000.0
    if zt <= 0:
        raise ValueError("el tensor no cabe en la altura")
    nodos = {"A": (av_mm / 1000.0, zt), "B": (-(ancho_columna_mm - eje_barras_columna_mm) / 1000.0, zt),
             "C": (-a / 2000.0, 0.0)}
    theta = math.atan2(zt, (av_mm + a / 2) / 1000.0)
    s, c = math.sin(theta), math.cos(theta)
    barras = (Barra("A", "C", "puntal", ancho_placa_mm * s + wt * c, a * (s + c), tipo_puntal),
              Barra("A", "B", "tensor", area_acero_mm2=area_tensor_mm2))
    m = ModeloPuntalTensor(nodos, barras, {"A": (nuc_kn, -vu_kn)},
                           {"B": Apoyo("fijo", a, cara_de_apoyo=False), "C": Apoyo("fijo", a, cara_de_apoyo=False)},
                           b_mm, fc_mpa, fy_mpa, lambda_concreto, {"A": ancho_placa_mm})
    d = h_mm - wt / 2
    rel = av_mm / d
    adv = []
    if rel >= 2:
        adv.append(f"av/d = {rel:.2f} ≥ 2: C.11.8.1 no permite tratarla como ménsula; es un voladizo (región-B).")
    elif rel > 1 or nuc_kn > vu_kn:
        adv.append(f"av/d = {rel:.2f}, Nuc/Vu = {nuc_kn / vu_kn:.2f}: no aplica la alternativa de C.11.8.3 y C.11.8.4 "
                   "(exige av/d ≤ 1 y Nuc ≤ Vu, C.11.8.1); solo C-A.")
    else:
        adv.append(f"av/d = {rel:.2f} ≤ 1 y Nuc ≤ Vu: C.11.8.1 también permite C.11.8.3 y C.11.8.4 (no calculado aquí).")
    if nuc_kn < 0.2 * vu_kn:
        adv.append(f"Nuc = {nuc_kn:.1f} kN < 0,2·Vu = {0.2 * vu_kn:.1f} kN: C.11.8.3.4 exige Nuc ≥ 0,2Vu salvo "
                   "disposiciones especiales que eviten la tracción.")
    if lambda_concreto == 1.0:
        vn_max = min(0.2 * fc_mpa, 3.3 + 0.08 * fc_mpa, 11.0) * b_mm * d / 1e3
        adv.append(f"C.11.8.3.2.1 (concreto de peso normal): Vn ≤ {vn_max:.1f} kN, φVn = {PHI * vn_max:.1f} kN "
                   f"{'≥' if PHI * vn_max >= vu_kn else '<'} Vu = {vu_kn:.1f} kN "
                   f"({'cumple' if PHI * vn_max >= vu_kn else 'INCUMPLE'}; comparación, no verificación C-A).")
    else:
        adv.append("Concreto liviano: el límite de C.11.8.3.2.2 no se calcula aquí.")
    asc_min = 0.04 * (fc_mpa / fy_mpa) * b_mm * d
    adv.append(f"C.11.8.5: Asc ≥ 0,04(f'c/fy)·b·d = {asc_min:.0f} mm²; compárelo con el área del tensor.")
    if altura_borde_exterior_mm is not None:
        ok = altura_borde_exterior_mm >= 0.5 * d
        adv.append(f"C.11.8.2: altura en el borde exterior {altura_borde_exterior_mm:.0f} mm "
                   f"{'≥' if ok else '<'} 0,5d = {0.5 * d:.0f} mm{'' if ok else ' (INCUMPLE)'}.")
    else:
        adv.append("C.11.8.2: altura en el borde exterior del área de apoyo ≥ 0,5d, sin dato.")
    adv.append("C.11.8.6 y C.11.8.7: anclaje del tensor en la cara frontal (soldado a barra transversal, lazo u otro "
               "anclaje positivo) y placa dentro de la porción recta de las barras: NO verificados.")
    return PropuestaCatalogo("ménsula corta (puntal a la columna + tensor superior)", m, math.degrees(theta), zt,
                             tuple(adv))


def extremo_rebajado(h_mm: float, h_nariz_mm: float, b_mm: float, vu_kn: float, nuc_kn: float,
                     distancia_apoyo_mm: float, longitud_rebaje_mm: float, distancia_colgante_mm: float,
                     ancho_apoyo_mm: float, ancho_tensor_nariz_mm: float, ancho_tensor_inferior_mm: float,
                     profundidad_cordon_superior_mm: float, fc_mpa: float, fy_mpa: float = 420.0,
                     ancho_puntales_interiores_mm: Optional[float] = None, tipo_puntal: TipoPuntal = "botella",
                     lambda_concreto: float = 1.0) -> PropuestaCatalogo:
    """Extremo rebajado (dapped end), SOLO el subsistema con colgante vertical. La viga va de x = 0 (extremo) hacia la
    luz; z = 0 en el borde inferior de la sección completa, de altura h; la nariz tiene altura h_nariz y el rebaje
    termina en x = ℓd. La reacción Vu (hacia arriba) y Nuc (hacia el extremo) entran como cargas en el apoyo de la nariz;
    la cercha las lleva hasta un corte hacia la región-B (C-A.2.1).

    Nodos: 1 = apoyo de la nariz (x_ap, z1), z1 = h − h_nariz + wtn/2; 2 = arriba del colgante (x_h, h − wc/2) con
    x_h = ℓd + distancia del rebaje al eje del colgante; 4 = abajo del colgante (x_h, wtb/2); 3 = anclaje del tensor de la
    nariz (x_h + (z2 − z1), z1), con un abanico de puntales desde 2 (a 45°) y desde 4; 5 y 6 = corte a una altura útil
    del colgante (x_h + z2 − z4), arriba y abajo, donde empieza la región-B.
    Barras: puntal 1-2, tensor 1-3 (refuerzo de la nariz), puntales 2-3 y 4-3, tensor colgante 2-4, cordón superior
    2-5, diagonal 4-5 (45°), tensor inferior 4-6. El colgante toma Vu más la componente vertical del puntal 2-3.

    El segundo subsistema está en `extremo_rebajado_barras_inclinadas` y la combinación en `extremo_rebajado_combinado`."""
    if not _positivos(h_mm, h_nariz_mm, b_mm, vu_kn, distancia_apoyo_mm, longitud_rebaje_mm, distancia_colgante_mm,
                      ancho_apoyo_mm, ancho_tensor_nariz_mm, ancho_tensor_inferior_mm, profundidad_cordon_superior_mm):
        raise ValueError("dimensiones, anchos y Vu deben ser positivos")
    if not (math.isfinite(nuc_kn) and nuc_kn >= 0):
        raise ValueError("Nuc ≥ 0")
    if not h_nariz_mm < h_mm:
        raise ValueError("la nariz debe ser menos alta que la sección completa")
    if not distancia_apoyo_mm < longitud_rebaje_mm:
        raise ValueError("el apoyo debe quedar sobre la nariz (antes de la esquina entrante)")
    wtn, wtb, wc = ancho_tensor_nariz_mm, ancho_tensor_inferior_mm, profundidad_cordon_superior_mm
    wi = ancho_puntales_interiores_mm or wc
    z1, z2, z4 = (h_mm - h_nariz_mm + wtn / 2) / 1e3, (h_mm - wc / 2) / 1e3, wtb / 2e3
    if not z4 < h_mm / 1e3 - h_nariz_mm / 1e3 < z1 < z2:
        raise ValueError("los tensores y el cordón superior no caben en las alturas dadas")
    x1, xh = distancia_apoyo_mm / 1e3, (longitud_rebaje_mm + distancia_colgante_mm) / 1e3
    x3, xc = xh + (z2 - z1), xh + (z2 - z4)
    nodos = {"1": (x1, z1), "2": (xh, z2), "3": (x3, z1), "4": (xh, z4), "5": (xc, z2), "6": (xc, z4)}
    theta = math.atan2(z2 - z1, xh - x1)
    s, c = math.sin(theta), math.cos(theta)
    barras = (Barra("1", "2", "puntal", ancho_apoyo_mm * s + wtn * c, wi, tipo_puntal),
              Barra("1", "3", "tensor"),
              Barra("2", "3", "puntal", wi, wi, tipo_puntal),
              Barra("4", "3", "puntal", wi, wi, tipo_puntal),
              Barra("2", "4", "tensor"),
              Barra("2", "5", "puntal", wc, wc, tipo_puntal),
              Barra("4", "5", "puntal", wi, wi, tipo_puntal),
              Barra("4", "6", "tensor"))
    m = ModeloPuntalTensor(nodos, barras, {"1": (-nuc_kn, vu_kn)},
                           {"5": Apoyo("fijo", wc, cara_de_apoyo=False), "6": Apoyo("fijo", wtb, cara_de_apoyo=False)},
                           b_mm, fc_mpa, fy_mpa, lambda_concreto, {"1": ancho_apoyo_mm})
    adv = ("Solo el subsistema con colgante; con barras inclinadas, véase extremo_rebajado_combinado.",
           "El tensor inferior 4-6 se ancla en el nodo 4, junto a la esquina entrante: su anclaje (C-A.4.3) es crítico "
           "en extremos rebajados; declárelo con AnclajeTensor.",
           f"Anchos de los puntales interiores = {wi:.0f} mm (dato editable); la región-B desde el corte (nodos 5 y 6) "
           "se diseña aparte con las reacciones del corte.",
           "Si Nuc < 0,2·Vu, compárese con C.11.8.3.4 (escrito para ménsulas; aquí solo referencia).")
    return PropuestaCatalogo("extremo rebajado (subsistema con colgante)", m, math.degrees(theta), z2 - z1, adv)


def extremo_rebajado_barras_inclinadas(h_mm: float, h_nariz_mm: float, b_mm: float, vu_kn: float,
                                      distancia_apoyo_mm: float, longitud_rebaje_mm: float, ancho_apoyo_mm: float,
                                      ancho_tensor_inferior_mm: float, profundidad_cordon_superior_mm: float,
                                      fc_mpa: float, fy_mpa: float = 420.0,
                                      ancho_puntales_interiores_mm: Optional[float] = None,
                                      tipo_puntal: TipoPuntal = "botella", area_inclinada_mm2: Optional[float] = None,
                                      lambda_concreto: float = 1.0) -> PropuestaCatalogo:
    """Extremo rebajado, subsistema con barras inclinadas a 45° que cruzan la esquina entrante. Mismos ejes que
    `extremo_rebajado`. Solo toma cortante: Nuc va al subsistema con colgante (tensor de la nariz).

    Nodos: 1 = apoyo (x_ap, z1) con z1 = h − h_nariz; 7 = sobre el apoyo bajo el borde superior (x_ap, z2), z2 = h − wc/2;
    8 = extremo inferior de la barra inclinada (x_ap + z2 − z4, z4), z4 = wtb/2; 9 y 10 = corte hacia la región-B a una
    altura útil más (x8 + z2 − z4), arriba y abajo.
    Barras: puntal vertical 1-7 sobre la placa, tensor inclinado 7-8 (45°), cordón superior 7-9, diagonal 8-9 (45°),
    tensor inferior 8-10 y el puntal 1-9, de fuerza nula sin Nuc, que vuelve isostática la cercha (C-A.2.4 permite que
    el tensor 7-8 lo atraviese). A mano: C17 = Vu, T78 = √2·Vu, C79 = Vu, C89 = √2·Vu, T8-10 = 2·Vu."""
    if not _positivos(h_mm, h_nariz_mm, b_mm, vu_kn, distancia_apoyo_mm, longitud_rebaje_mm, ancho_apoyo_mm,
                      ancho_tensor_inferior_mm, profundidad_cordon_superior_mm):
        raise ValueError("dimensiones, anchos y Vu deben ser positivos")
    if not (h_nariz_mm < h_mm and distancia_apoyo_mm < longitud_rebaje_mm):
        raise ValueError("la nariz debe ser menos alta que la sección y el apoyo debe quedar sobre la nariz")
    wtb, wc = ancho_tensor_inferior_mm, profundidad_cordon_superior_mm
    wi = ancho_puntales_interiores_mm or wc
    z1, z2, z4 = (h_mm - h_nariz_mm) / 1e3, (h_mm - wc / 2) / 1e3, wtb / 2e3
    if not z4 < z1 < z2:
        raise ValueError("el tensor inferior y el cordón superior no caben en las alturas dadas")
    x1, xd = distancia_apoyo_mm / 1e3, longitud_rebaje_mm / 1e3
    x8 = x1 + (z2 - z4)
    z_en_rebaje = z2 - (xd - x1)
    if z_en_rebaje < z1 or x8 <= xd:
        raise ValueError(f"la barra a 45° desde el nodo sobre el apoyo no cruza la esquina entrante dentro del concreto "
                         f"(a x = ℓd queda a z = {z_en_rebaje * 1e3:.0f} mm; la nariz empieza en {z1 * 1e3:.0f} mm): "
                         "acerque el apoyo al rebaje o use solo el colgante")
    x9 = x8 + (z2 - z4)
    nodos = {"1": (x1, z1), "7": (x1, z2), "8": (x8, z4), "9": (x9, z2), "10": (x9, z4)}
    barras = (Barra("1", "7", "puntal", ancho_apoyo_mm, wi, tipo_puntal),
              Barra("7", "8", "tensor", area_acero_mm2=area_inclinada_mm2),
              Barra("7", "9", "puntal", wc, wc, tipo_puntal),
              Barra("8", "9", "puntal", wi, wi, tipo_puntal),
              Barra("8", "10", "tensor"),
              Barra("1", "9", "puntal", wi, wi, tipo_puntal))
    m = ModeloPuntalTensor(nodos, barras, {"1": (0.0, vu_kn)},
                           {"9": Apoyo("fijo", wc, cara_de_apoyo=False), "10": Apoyo("fijo", wtb, cara_de_apoyo=False)},
                           b_mm, fc_mpa, fy_mpa, lambda_concreto, {"1": ancho_apoyo_mm})
    adv = ("Subsistema con barras inclinadas: solo cortante; Nuc lo toma el tensor de la nariz del subsistema con colgante.",
           "La barra inclinada 7-8 se ancla arriba en la nariz y abajo más allá de la esquina entrante: los dos anclajes "
           "(C-A.4.3) son críticos; declárelos con AnclajeTensor.",
           f"Anchos de los puntales interiores = {wi:.0f} mm (dato editable); la región-B desde el corte (nodos 9 y 10) "
           "se diseña aparte.")
    return PropuestaCatalogo("extremo rebajado (subsistema con barras inclinadas)", m, 45.0, z2 - z4, adv)


@dataclass(frozen=True)
class ExtremoRebajadoCombinado:
    fraccion_colgante: float
    colgante: ResultadoPuntalTensor
    inclinadas: ResultadoPuntalTensor
    apoyo_combinado: Verificacion
    cumple_lo_verificado: bool
    pendientes: tuple[str, ...]


def extremo_rebajado_combinado(fraccion_colgante: float = 0.5, **kw) -> ExtremoRebajadoCombinado:
    """Combina los dos subsistemas del extremo rebajado repartiendo Vu: `fraccion_colgante`·Vu y todo Nuc al colgante,
    el resto de Vu a las barras inclinadas. Cada cercha está en equilibrio con su parte, así que su suma también lo está
    (C-A.2.2). La placa de apoyo se reparte en la misma proporción para los anchos de los puntales de cada cercha, y la
    cara de apoyo se verifica una vez con la reacción total (C-A.5.1, βn = 0,80: la nariz ancla el tensor 1-3).

    `kw` son los argumentos de `extremo_rebajado`; el reparto es una decisión del ingeniero, no de la norma."""
    if not 0.0 < fraccion_colgante < 1.0:
        raise ValueError("fracción del colgante entre 0 y 1 (sin incluir: para un solo subsistema use su función)")
    a = fraccion_colgante
    vu, nuc, lb = kw["vu_kn"], kw["nuc_kn"], kw["ancho_apoyo_mm"]
    p1 = extremo_rebajado(**{**kw, "vu_kn": a * vu, "ancho_apoyo_mm": a * lb})
    claves = ("h_mm", "h_nariz_mm", "b_mm", "distancia_apoyo_mm", "longitud_rebaje_mm", "ancho_tensor_inferior_mm",
              "profundidad_cordon_superior_mm", "fc_mpa", "fy_mpa", "ancho_puntales_interiores_mm", "tipo_puntal",
              "lambda_concreto")
    p2 = extremo_rebajado_barras_inclinadas(vu_kn=(1 - a) * vu, ancho_apoyo_mm=(1 - a) * lb,
                                            **{k: kw[k] for k in claves if k in kw})
    r1, r2 = verificar(p1.modelo), verificar(p2.modelo)
    m = p1.modelo
    R = math.hypot(vu, nuc)
    cap = PHI * 0.85 * BETA_N[1] * m.fc_mpa * lb * m.espesor_mm / 1e3
    v = Verificacion("Cara de apoyo de la nariz con la reacción total", R, cap, "kN", R <= cap, "C-A.5.1, C-A-7, C-A-8",
                     f"βn = 0,80 (CCT por el tensor de la nariz); placa completa {lb:.0f} mm")
    pend = ("Las dos cerchas se superponen como campos de esfuerzo; donde sus puntales comparten concreto (sobre la "
            "placa y junto a la esquina entrante) la suma de esfuerzos NO se verifica.",
            f"Reparto de Vu: {a:.0%} al colgante y {1 - a:.0%} a las barras inclinadas (decisión del ingeniero).")
    ok = r1.estado == r2.estado == "VERIFICADO" and r1.cumple_lo_verificado and r2.cumple_lo_verificado and v.cumple
    return ExtremoRebajadoCombinado(a, r1, r2, v, ok, pend)


def encepado_dos_pilotes(separacion_pilotes_m: float, h_mm: float, ancho_encepado_mm: float, diametro_pilote_mm: float,
                         pu_kn: float, columna_plano_mm: float, columna_normal_mm: float, ancho_tensor_mm: float,
                         empotramiento_pilote_mm: float, fc_mpa: float, fy_mpa: float = 420.0,
                         profundidad_nodo_superior_mm: Optional[float] = None, area_tensor_mm2: Optional[float] = None,
                         lambda_concreto: float = 1.0) -> PropuestaCatalogo | AbstencionCatalogo:
    """Encepado de 2 pilotes como cercha plana en el plano de los pilotes: dos puntales de la columna a las cabezas de
    los pilotes y un tensor entre ellas, sobre las cabezas (centroide a e + wt/2 del fondo, e = empotramiento).

    C.15.5.3: si la distancia del eje de un pilote al eje de la columna supera 2 veces la distancia entre la cara
    superior del encepado y la parte superior del pilote, el encepado debe cumplir C.11.11 y C.15.5.4 y el catálogo se
    abstiene. Si se usa C-A, fce de los puntales por C-A.3.2.2(b): βs = 0,60λ, sin opción de 0,75.

    Ancho normal al plano (conservador): el menor entre el del encepado, el lado del cuadrado de igual área que el
    pilote (d·√π/2) y la dimensión de la columna normal al plano; así la cara de apoyo es el área del pilote.
    Anchos de puntal: en el pilote (CCT) ws = dq·senθ + wt·cosθ con dq = d·√π/2; bajo la columna (CCC partido en dos)
    ws = (c/2)·senθ + wc·cosθ."""
    if not _positivos(separacion_pilotes_m, h_mm, ancho_encepado_mm, diametro_pilote_mm, pu_kn, columna_plano_mm,
                      columna_normal_mm, ancho_tensor_mm, empotramiento_pilote_mm):
        raise ValueError("dimensiones, anchos y Pu deben ser positivos")
    caso = "encepado de 2 pilotes"
    sep_mm = separacion_pilotes_m * 1000.0
    libre = h_mm - empotramiento_pilote_mm
    if sep_mm / 2 > 2 * libre:
        return AbstencionCatalogo(caso, f"eje pilote–columna {sep_mm / 2:.0f} mm > 2·{libre:.0f} mm (cara superior del "
                                  "encepado a la parte superior del pilote): debe cumplir C.11.11 y C.15.5.4, no C-A",
                                  "C.15.5.3")
    wt, wc = ancho_tensor_mm, (profundidad_nodo_superior_mm or ancho_tensor_mm)
    z0 = (empotramiento_pilote_mm + wt / 2) / 1000.0
    z = (h_mm - wc / 2) / 1000.0 - z0
    if z <= 0:
        raise ValueError("el tensor y el nodo superior no caben en la altura")
    dq = diametro_pilote_mm * math.sqrt(math.pi) / 2
    b_ef = min(ancho_encepado_mm, dq, columna_normal_mm)
    theta = math.atan2(z, separacion_pilotes_m / 2)
    s, c = math.sin(theta), math.cos(theta)
    w_pil, w_col = dq * s + wt * c, columna_plano_mm / 2 * s + wc * c
    nodos = {"A": (0.0, z0), "B": (separacion_pilotes_m, z0), "C": (separacion_pilotes_m / 2, z0 + z)}
    barras = (Barra("A", "C", "puntal", w_pil, w_col, "botella"), Barra("B", "C", "puntal", w_pil, w_col, "botella"),
              Barra("A", "B", "tensor", area_acero_mm2=area_tensor_mm2))
    m = ModeloPuntalTensor(nodos, barras, {"C": (0.0, -pu_kn)}, {"A": Apoyo("fijo", dq), "B": Apoyo("rodillo", dq)},
                           b_ef, fc_mpa, fy_mpa, lambda_concreto, {"C": columna_plano_mm})
    adv = (f"Ancho normal al plano b = {b_ef:.0f} mm (mín. de encepado, lado equivalente del pilote {dq:.0f} mm y "
           "columna): el concreto del encepado fuera de ese ancho no se cuenta.",
           "βs = 0,60λ por C.15.5.3 (C-A.3.2.2(b)), aunque haya refuerzo transversal.",
           "El peso propio del encepado y la flexión de la columna no se incluyen: Pu es la carga axial en la base.")
    return PropuestaCatalogo(caso, m, math.degrees(theta), z, adv)


def encepado_cuatro_pilotes(*args, **kwargs):
    """Encepado de 4 pilotes: el flujo de fuerzas es tridimensional y lo resuelve `puntal_tensor_3d` (cercha espacial).
    Se mantiene aquí por compatibilidad."""
    from .puntal_tensor_3d import encepado_cuatro_pilotes as _f
    return _f(*args, **kwargs)
