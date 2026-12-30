"""Cuarto de bombas (#336 F7): bomba principal, jockey, NPSH desde el tanque subterráneo, tanque y espacio del cuarto.

Física en código (no normativa):
  - presión atmosférica según la altitud (atmósfera estándar): P = 101,325 · (1 − 2,25577e-5 · h)^5,25588 kPa;
  - presión de vapor del agua (Antoine, 1–100 °C): log10 P[mmHg] = 8,07131 − 1730,63 / (233,426 + T);
  - NPSH_disponible = (P_atm − P_vapor)/γ + (z_agua_mín − z_eje) − h_f,succión, en metros de columna de agua;
  - potencia en el eje = Q · ΔP / η.
Datos del proyecto, sin valores por defecto y con fuente:
  - catálogo de bombas con sus curvas (ΔP, NPSH requerido y eficiencia contra Q), su punto nominal, sus dimensiones
    y su costo;
  - criterios de curva (fracciones de Q y P nominal que exige la norma aplicable, p. ej. NFPA 20), rango admisible
    del caudal de diseño respecto al nominal, caudales en que se revisa el NPSH y margen de NPSH;
  - tamaños comerciales de motor y factor de servicio;
  - caudal de la jockey y su margen de presión sobre la principal;
  - geometría del tanque (altura útil máxima, altura no útil bajo la succión, borde libre, relación de lados) y
    holguras del cuarto;
  - si la norma aplicable admite succión negativa (agua bajo el eje de la bomba). Si no la admite, la bomba
    horizontal sobre un tanque subterráneo se rechaza y se informa: la alternativa es una bomba vertical tipo turbina
    o bajar el cuarto, y eso lo decide el diseñador.
El motor NO aprueba la selección: entrega la propuesta y sus verificaciones.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field
from typing import Optional

from . import hidraulica as h

G = h.GAMMA_AGUA_KPA_M


def presion_atmosferica_kpa(altitud_m: float) -> float:
    return 101.325 * (1 - 2.25577e-5 * altitud_m) ** 5.25588


def presion_vapor_kpa(t_c: float) -> float:
    if not 1 <= t_c <= 100:
        raise ValueError("Antoine (agua) válida entre 1 y 100 °C")
    return 10 ** (8.07131 - 1730.63 / (233.426 + t_c)) * 0.133322


def _interp(pts: list, q: float) -> Optional[float]:
    """Interpolación lineal en una curva [(Q, y)] ordenada; None fuera del rango (no se extrapola)."""
    qs = [p[0] for p in pts]
    if q < qs[0] - 1e-9 or q > qs[-1] + 1e-9:
        return None
    i = min(max(bisect.bisect_left(qs, q), 1), len(qs) - 1)
    (q0, y0), (q1, y1) = pts[i - 1], pts[i]
    return y0 if q1 == q0 else y0 + (y1 - y0) * (q - q0) / (q1 - q0)


@dataclass(frozen=True)
class Bomba:
    id: str
    q_nominal_lpm: float
    p_nominal_kpa: float
    curva_kpa: tuple            # ((Q L/min, ΔP kPa), ...) desde Q = 0 (cierre)
    npshr_m: tuple              # ((Q, NPSH requerido m), ...)
    eficiencia: tuple           # ((Q, η), ...)
    largo_m: float              # huella del grupo bomba-motor
    ancho_m: float
    costo: float

    def __post_init__(self):
        for c in (self.curva_kpa, self.npshr_m, self.eficiencia):
            if len(c) < 2 or any(not b[0] > a[0] for a, b in zip(c, c[1:])):      # #978: dos valores para un mismo caudal no son una curva
                raise ValueError(f"{self.id}: curva sin ordenar, con caudales repetidos o con menos de 2 puntos")
        if self.curva_kpa[0][0] != 0:
            raise ValueError(f"{self.id}: la curva debe empezar en Q = 0 (cierre)")
        for c in (self.curva_kpa, self.npshr_m, self.eficiencia):
            for q, y in c:
                if not (math.isfinite(q) and math.isfinite(y)) or q < 0 or y < 0:
                    raise ValueError(f"{self.id}: punto de curva no finito o negativo ({q!r}, {y!r})")
        if any(eta > 1 for _, eta in self.eficiencia):
            raise ValueError(f"{self.id}: eficiencia > 1 (declárela como fracción, no en %)")
        for q, eta in self.eficiencia:                                # #978: Q·ΔP/η crece sin límite junto a un η = 0
            if eta == 0 and q > 0 and (_interp(list(self.curva_kpa), q) or 0) > 0:
                raise ValueError(f"{self.id}: eficiencia 0 a {q:g} L/min, donde la curva todavía da presión: la potencia no se puede acotar")
        for nombre in ("q_nominal_lpm", "p_nominal_kpa", "largo_m", "ancho_m"):
            x = getattr(self, nombre)
            if not math.isfinite(x) or x <= 0:
                raise ValueError(f"{self.id}: {nombre} debe ser finito y > 0")


@dataclass(frozen=True)
class CriterioCurva:
    fraccion_q_nominal: float          # p. ej. 0 (cierre) o 1,5
    p_min_frac: Optional[float]        # ΔP mínima como fracción de la nominal en ese caudal
    p_max_frac: Optional[float]

    def __post_init__(self):           # #336: con NaN la comparación es falsa y la bomba «cumplía»; sin límites no se revisaba nada
        h._finito_positivo("fracción de Q nominal del criterio", self.fraccion_q_nominal, cero=True)
        lim = [x for x in (self.p_min_frac, self.p_max_frac) if x is not None]
        if not lim:
            raise ValueError("el criterio de curva debe declarar al menos un límite de presión")
        for x in lim:
            h._finito_positivo("fracción de presión nominal del criterio", x, cero=True)
        if len(lim) == 2 and self.p_min_frac > self.p_max_frac:
            raise ValueError("criterio de curva con el mínimo mayor que el máximo")


@dataclass(frozen=True)
class Succion:
    altitud_m: float
    temperatura_c: float
    z_agua_min_m: float                # nivel mínimo útil del tanque
    z_eje_bomba_m: float
    tuberia: h.Tuberia
    largo_m: float                     # largo real + equivalente de accesorios de la succión
    admite_succion_negativa: bool      # lo que diga la norma aplicable
    fuente: str

    def __post_init__(self):           # #336: z_agua = NaN daba NPSH NaN y la bomba «cumplía»
        for nombre in ("altitud_m", "temperatura_c", "z_agua_min_m", "z_eje_bomba_m"):
            x = getattr(self, nombre)
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
                raise ValueError(f"succión: {nombre} debe ser un número finito; se recibió {x!r}")
        if not -500 <= self.altitud_m <= 6000:
            raise ValueError("succión: altitud fuera de −500 a 6000 m")
        presion_vapor_kpa(self.temperatura_c)
        h._finito_positivo("largo de la succión", self.largo_m, cero=True)
        if not self.fuente.strip():
            raise ValueError("declare la fuente de los datos de succión")


@dataclass(frozen=True)
class CriteriosBomba:
    curva: tuple                       # (CriterioCurva, ...)
    q_diseno_frac_nominal: tuple       # (mín, máx) admisibles para Q_diseño / Q_nominal
    q_npsh_frac_nominal: tuple         # fracciones del Q nominal donde se revisa NPSH (p. ej. (1.0, 1.5))
    margen_npsh_m: float
    motores_kw: tuple                  # tamaños comerciales
    factor_servicio: float
    q_jockey_lpm: float
    margen_jockey_kpa: float           # presión de la jockey sobre la de cierre de la principal
    fuente: str

    def __post_init__(self):
        if not self.fuente.strip():
            raise ValueError("declare la fuente de los criterios de bomba")
        if not self.curva or not self.q_npsh_frac_nominal:            # #336: sin criterios la bomba «cumplía» sin revisar nada
            raise ValueError("declare al menos un criterio de curva y un caudal para revisar el NPSH")
        # #336: con un margen de NPSH negativo la bomba «cumplía» aunque cavitara
        for nombre in ("margen_npsh_m", "q_jockey_lpm", "margen_jockey_kpa"):
            h._finito_positivo(nombre, getattr(self, nombre), cero=True)
        h._finito_positivo("factor_servicio", self.factor_servicio)
        for x in (*self.q_diseno_frac_nominal, *self.q_npsh_frac_nominal, *self.motores_kw):
            h._finito_positivo("fracción de Q nominal o tamaño de motor", x)
        if self.q_diseno_frac_nominal[0] > self.q_diseno_frac_nominal[1]:
            raise ValueError("q_diseno_frac_nominal debe ir de menor a mayor")


@dataclass
class Verificacion:
    bomba: str
    cumple: bool
    motivos: list
    dp_en_diseno_kpa: Optional[float] = None
    npsha_m: dict = field(default_factory=dict)
    npshr_m: dict = field(default_factory=dict)
    p_eje_max_kw: Optional[float] = None
    motor_kw: Optional[float] = None


def potencia_eje_max_kw(b: Bomba) -> Optional[float]:
    """Máximo de P(Q) = Q·ΔP(Q)/η(Q) sobre el tramo de curva con datos de eficiencia (#712).

    Con la interpolación lineal del propio motor, en cada intervalo entre puntos de quiebre de AMBAS curvas
    ΔP = p0 + p1·Q y η = e0 + e1·Q, así que P(Q) es racional y puede tener el máximo DENTRO del intervalo:
    dP/dQ = 0  ⇔  p1·e1·Q² + 2·p1·e0·Q + p0·e0 = 0. Se evalúan los extremos y las raíces que caen dentro.
    Antes solo se evaluaban los puntos de la curva de presión, y el máximo interior quedaba por fuera."""
    qmin = max(b.curva_kpa[0][0], b.eficiencia[0][0])
    qmax = min(b.curva_kpa[-1][0], b.eficiencia[-1][0])
    if qmax <= qmin:
        return None
    quiebres = sorted({q for q, _ in (*b.curva_kpa, *b.eficiencia) if qmin <= q <= qmax} | {qmin, qmax})

    def pot(q: float) -> Optional[float]:
        dp, eta = _interp(list(b.curva_kpa), q), _interp(list(b.eficiencia), q)
        if dp is None or eta is None or eta <= 0:
            return None
        return (q / 60000.0) * dp / eta

    candidatos = list(quiebres)
    for qa, qb in zip(quiebres, quiebres[1:]):
        if qb - qa <= 1e-12:
            continue
        pa, pb = _interp(list(b.curva_kpa), qa), _interp(list(b.curva_kpa), qb)
        ea, eb = _interp(list(b.eficiencia), qa), _interp(list(b.eficiencia), qb)
        p1, e1 = (pb - pa) / (qb - qa), (eb - ea) / (qb - qa)
        p0, e0 = pa - p1 * qa, ea - e1 * qa
        a2, a1, a0 = p1 * e1, 2 * p1 * e0, p0 * e0
        if abs(a2) > 1e-15:
            disc = a1 * a1 - 4 * a2 * a0
            raices = [] if disc < 0 else [(-a1 + sg * math.sqrt(disc)) / (2 * a2) for sg in (1, -1)]
        elif abs(a1) > 1e-15:
            raices = [-a0 / a1]
        else:
            raices = []
        candidatos += [r for r in raices if qa < r < qb]
    pots = [x for x in (pot(q) for q in candidatos) if x is not None]
    return max(pots) if pots else None


def npsh_disponible_m(s: Succion, q_lpm: float) -> float:
    hf_m = h.perdida_hw_kpa(q_lpm, s.tuberia.d_int_m, s.tuberia.c_hw, s.largo_m) / G
    return (presion_atmosferica_kpa(s.altitud_m) - presion_vapor_kpa(s.temperatura_c)) / G \
        + (s.z_agua_min_m - s.z_eje_bomba_m) - hf_m


def verificar_bomba(b: Bomba, q_d: float, p_d: float, s: Succion, c: CriteriosBomba) -> Verificacion:
    h._finito_positivo("caudal de diseño", q_d)
    h._finito_positivo("presión de diseño", p_d)
    v = Verificacion(b.id, True, [])
    if s.z_agua_min_m < s.z_eje_bomba_m and not s.admite_succion_negativa:
        v.motivos.append("succión negativa (agua bajo el eje) no admitida: bomba vertical tipo turbina o bajar el cuarto")
    r = q_d / b.q_nominal_lpm
    if not c.q_diseno_frac_nominal[0] - 1e-9 <= r <= c.q_diseno_frac_nominal[1] + 1e-9:
        v.motivos.append(f"Q_diseño = {r:.2f} · Q_nominal, fuera de {c.q_diseno_frac_nominal}")
    v.dp_en_diseno_kpa = _interp(list(b.curva_kpa), q_d)
    if v.dp_en_diseno_kpa is None or v.dp_en_diseno_kpa < p_d - 1e-9:
        v.motivos.append(f"no entrega {p_d:.1f} kPa a {q_d:.0f} L/min")
    for cc in c.curva:
        q = cc.fraccion_q_nominal * b.q_nominal_lpm
        dp = _interp(list(b.curva_kpa), q)
        if dp is None:
            v.motivos.append(f"la curva no llega a {cc.fraccion_q_nominal:.2f} · Q_nominal")
            continue
        f = dp / b.p_nominal_kpa
        if cc.p_min_frac is not None and f < cc.p_min_frac - 1e-9:
            v.motivos.append(f"a {cc.fraccion_q_nominal:.2f}·Q_nom da {f:.2f}·P_nom < {cc.p_min_frac}")
        if cc.p_max_frac is not None and f > cc.p_max_frac + 1e-9:
            v.motivos.append(f"a {cc.fraccion_q_nominal:.2f}·Q_nom da {f:.2f}·P_nom > {cc.p_max_frac}")
    for fr in c.q_npsh_frac_nominal:
        q = fr * b.q_nominal_lpm
        a, rq = npsh_disponible_m(s, q), _interp(list(b.npshr_m), q)
        v.npsha_m[fr], v.npshr_m[fr] = a, rq
        if rq is None or a < rq + c.margen_npsh_m - 1e-9:
            v.motivos.append(f"NPSH a {fr:.2f}·Q_nom: disponible {a:.2f} m < requerido {rq} + margen {c.margen_npsh_m}")
    if not b.eficiencia[0][0] - 1e-9 <= q_d <= b.eficiencia[-1][0] + 1e-9:
        v.motivos.append(f"la curva de eficiencia no cubre Q_diseño = {q_d:.0f} L/min: la potencia no se puede acotar")
    # #336: el máximo de potencia solo vale donde hay curva de eficiencia. Los criterios exigen a la bomba operar hasta su mayor
    # fracción de Q nominal: si la eficiencia no llega hasta ahí, el motor elegido podría quedarse corto.
    q_exigido = max([q_d, *(cc.fraccion_q_nominal * b.q_nominal_lpm for cc in c.curva)])
    if b.eficiencia[-1][0] + 1e-9 < q_exigido and b.eficiencia[-1][0] + 1e-9 >= q_d:
        v.motivos.append(f"la curva de eficiencia llega a {b.eficiencia[-1][0]:.0f} L/min y los criterios exigen operar hasta "
                         f"{q_exigido:.0f}: la potencia máxima no se puede acotar")
    v.p_eje_max_kw = potencia_eje_max_kw(b)
    if v.p_eje_max_kw is not None:
        req = v.p_eje_max_kw * c.factor_servicio
        v.motor_kw = next((m for m in sorted(c.motores_kw) if m >= req - 1e-9), None)
        if v.motor_kw is None:
            v.motivos.append(f"ningún motor del catálogo cubre {req:.1f} kW")
    v.cumple = not v.motivos
    return v


@dataclass(frozen=True)
class GeometriaTanque:
    altura_util_max_m: float
    altura_no_util_m: float            # bajo la boca de succión (incluida la sumergencia antivórtice declarada)
    borde_libre_m: float
    relacion_lados: float              # largo / ancho
    fuente: str

    def __post_init__(self):
        for n, v in (("altura útil", self.altura_util_max_m), ("relación de lados", self.relacion_lados)):
            if not (math.isfinite(v) and v > 0):
                raise ValueError(f"tanque: {n} debe ser un número positivo ({v})")
        for n, v in (("altura no útil", self.altura_no_util_m), ("borde libre", self.borde_libre_m)):
            if not (math.isfinite(v) and v >= 0):
                raise ValueError(f"tanque: {n} no puede ser negativo ({v})")


@dataclass
class Tanque:
    volumen_util_m3: float
    largo_m: float
    ancho_m: float
    altura_total_m: float
    altura_util_m: float

    @property
    def volumen_bruto_m3(self) -> float:
        return self.largo_m * self.ancho_m * self.altura_total_m


def dimensionar_tanque(volumen_util_m3: float, g: GeometriaTanque) -> Tanque:
    """Planta con la relación de lados declarada y la altura útil máxima. El tanque es subterráneo, así que se busca
    la menor huella."""
    if not (math.isfinite(volumen_util_m3) and volumen_util_m3 > 0):
        raise ValueError(f"tanque: el volumen útil debe ser positivo ({volumen_util_m3})")
    hu = g.altura_util_max_m
    area = volumen_util_m3 / hu
    ancho = math.sqrt(area / g.relacion_lados)
    return Tanque(volumen_util_m3, g.relacion_lados * ancho, ancho, hu + g.altura_no_util_m + g.borde_libre_m, hu)


@dataclass(frozen=True)
class Holguras:
    entre_equipos_m: float
    perimetral_m: float
    tablero_largo_m: float             # tableros de control (principal y jockey) en la misma fila
    tablero_ancho_m: float
    fuente: str


@dataclass
class CuartoBombas:
    principal: Verificacion
    candidatas: list
    p_jockey_kpa: float
    q_jockey_lpm: float
    largo_m: float
    ancho_m: float

    @property
    def area_m2(self) -> float:
        return self.largo_m * self.ancho_m


def disenar(q_d: float, p_d: float, catalogo: list, s: Succion, c: CriteriosBomba, jockey: Bomba,
            holg: Holguras) -> CuartoBombas:
    """Elige la bomba principal más barata que cumple todas las verificaciones, y dimensiona la jockey y el cuarto.
    q_d y p_d vienen de F6 (caudal total con mangueras y P_bomba)."""
    ver = [verificar_bomba(b, q_d, p_d, s, c) for b in catalogo]
    ok = [(b, v) for b, v in zip(catalogo, ver) if v.cumple]
    if not ok:
        raise ValueError("ninguna bomba del catálogo cumple: " + "; ".join(f"{v.bomba}: {v.motivos}" for v in ver))
    # #336: la jockey se exige sobre la presión de cierre de la principal, así que se elige entre las que esta jockey puede sostener
    da = _interp(list(jockey.curva_kpa), c.q_jockey_lpm)
    pares = [(b, v, b.curva_kpa[0][1] + c.margen_jockey_kpa) for b, v in ok]
    con_jockey = [x for x in pares if da is not None and da >= x[2]]
    if not con_jockey:
        raise ValueError(f"la jockey {jockey.id} no entrega {min(x[2] for x in pares):.0f} kPa a {c.q_jockey_lpm:.0f} L/min, lo menos que "
                         "exigen las principales que cumplen")
    b, v, p_jockey = min(con_jockey, key=lambda x: x[0].costo)
    largo = b.largo_m + jockey.largo_m + holg.tablero_largo_m + 2 * holg.entre_equipos_m + 2 * holg.perimetral_m
    ancho = max(b.ancho_m, jockey.ancho_m, holg.tablero_ancho_m) + 2 * holg.perimetral_m
    return CuartoBombas(v, ver, p_jockey, c.q_jockey_lpm, largo, ancho)
