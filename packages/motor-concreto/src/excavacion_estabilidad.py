"""Estabilidad de taludes de excavación por equilibrio límite (Bishop simplificado), por metro de frente (deformación plana). Fase 1a del frente de excavaciones.

Qué hace: dado el perfil del talud (altura, ángulo, bermas), un suelo homogéneo (c, φ, γ), el nivel freático, una sobrecarga en la corona y un coeficiente sísmico
seudoestático, busca la superficie circular más crítica y entrega su factor de seguridad; con él halla el ángulo máximo que cumple el factor exigido por la NSR-10.

Norma (leída del PDF fuente el 2026-11-09):
- H.5.1.2.1: la estabilidad de excavaciones sin soporte se revisa con un método de equilibrio límite con superficies cinemáticamente posibles, considerando agua,
  profundidad, inclinación, agrietamiento cerca de la corona y sobrecargas. La norma NO da un ángulo ni una tabla de inclinaciones. La cohesión de las arcillas puede
  disminuir hasta 30 % en un mes (parámetro `reducir_cohesion`).
- Tabla H.2.4-1 (FSBM, esfuerzos efectivos): taludes estáticos 1,50 (diseño) y 1,25 (construcción); seudoestáticos 1,05 y 1,00, con parámetros sísmicos de construcción
  iguales al 50 % de los de diseño. FSBUM (resistencia no drenada Su): 1,80 y 1,40 estáticos; con sismo no se permite. H.2.4.2 admite Su solo para taludes TEMPORALES
  en cohesivos saturados y no fisurados, y no para taludes permanentes, materiales no saturados o fisurados, ni análisis seudoestáticos.

HIPÓTESIS DE INVESTIGACIÓN (no están en la norma): (1) Bishop simplificado; cada superficie es el arco entre dos puntos cualesquiera del terreno, incluidos dos de la misma cara (#1430), con rejilla y refinamiento; (2) suelo homogéneo; (3) freática
horizontal, con presión de poros hidrostática limitada a la superficie del terreno (sin red de flujo): si queda sobre el fondo de la excavación hay flujo y se marca `requiere_abatimiento`; (4) grieta de tracción con empuje hidrostático ½γw·zw² si el nivel freático la corta o si se declara llena (`grieta_llena`, #1056); seca en otro caso de
profundidad 2c/(γ√Ka) (conservadora respecto de una grieta inexistente); (5) sobrecarga en franja uniforme sin dispersión (la parte que cae sobre la masa trasera que corta la grieta se descarta junto con ella); (5b) la superficie de falla no baja más de 1,2·H bajo el pie salvo que se dé `prof_estrato_firme` (hipótesis de estrato firme, no dato: ver `en_borde_dominio`); (6) sismo como fuerza horizontal kh·W en el
centroide de cada dovela. No cubre falla de fondo, flujo, suelos estratificados ni superficies no circulares. No es un estudio geotécnico (H.1): los parámetros son del sitio.
"""
from __future__ import annotations

import math
import sys
import warnings
from bisect import bisect_right
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor.entradas import es_magnitud  # noqa: E402


def _exigir_finitos(**valores) -> None:
    """#1053: NaN, ±inf y booleanos se rechazan antes de cualquier comparación (NaN < 0 es falso y se colaría como «sin efecto»)."""
    for nombre, v in valores.items():
        if not es_magnitud(v):
            raise ValueError(f"{nombre} debe ser un número real finito (no booleano); se recibió {v!r}")

GAMMA_AGUA_KN_M3 = 9.81
FS_BASICO = {                        # Tabla H.2.4-1: (estado, sismo) -> (FSBM efectivos, FSBUM no drenado)
    ("diseno", False): (1.50, 1.80),
    ("construccion", False): (1.25, 1.40),
    ("diseno", True): (1.05, None),
    ("construccion", True): (1.00, None),
}
FRACCION_SISMO_CONSTRUCCION = 0.50   # nota (*) de la Tabla H.2.4-1
N_DOVELAS, FS_INVALIDO = 60, 1.0e3
PROF_BASE = 1.2              # cota de búsqueda bajo el pie, fracción de la altura, si no se da `prof_estrato_firme`
CUERDA_MIN = 0.05            # cuerda mínima del arco, fracción de la altura: por debajo es un desprendimiento local del borde
FLECHAS = (0.01, 0.03, 0.06, 0.1, 0.15, 0.2, 0.27, 0.35, 0.45)     # flecha/cuerda del arco en la rejilla
N_PULIDOS = 6
FACTOR_RADIO_MAX = 15.0      # R máximo = 15 x max(H, retiro de la corona)


@dataclass(frozen=True)
class SueloExc:
    gamma: float                    # peso unitario sobre el nivel freático (kN/m3)
    c_kpa: float                    # cohesión efectiva (o Su si phi = 0 en análisis no drenado)
    phi_deg: float                  # fricción efectiva
    gamma_sat: float | None = None  # peso unitario saturado; si None, igual a gamma

    def __post_init__(self) -> None:
        _exigir_finitos(gamma=self.gamma, c_kpa=self.c_kpa, phi_deg=self.phi_deg)
        if self.gamma_sat is not None:
            _exigir_finitos(gamma_sat=self.gamma_sat)
        if self.gamma <= 0 or self.c_kpa < 0 or not 0.0 <= self.phi_deg < 60.0:
            raise ValueError("suelo: gamma > 0, c >= 0 y 0 <= phi < 60°")
        if self.gamma_sat is not None and not (self.gamma_sat > GAMMA_AGUA_KN_M3 and self.gamma_sat >= self.gamma):    # #679
            raise ValueError(f"suelo: gamma_sat debe ser mayor que el peso del agua ({GAMMA_AGUA_KN_M3} kN/m³) y no menor que gamma")

    @property
    def gamma_saturado(self) -> float:
        return self.gamma if self.gamma_sat is None else self.gamma_sat


def reducir_cohesion(suelo: SueloExc, fraccion: float = 0.30) -> SueloExc:
    """H.5.1.2.1: la cohesión de arcillas puede disminuir hasta 30 % en un mes de excavación abierta."""
    _exigir_finitos(fraccion=fraccion)
    if not 0.0 <= fraccion < 1.0:
        raise ValueError("fraccion en [0, 1)")
    return replace(suelo, c_kpa=suelo.c_kpa * (1.0 - fraccion))


@dataclass(frozen=True)
class Perfil:
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    altura: float
    x_cresta: float

    def terreno(self, x):
        return np.interp(x, self.xs, self.ys)


def perfil_talud(altura: float, angulo_deg: float, bermas: tuple[tuple[float, float], ...] = ()) -> Perfil:
    """Pie en (0, 0), fondo de la excavación a la izquierda, corona a la derecha. `bermas`: ((cota sobre el pie, ancho), ...) con 0 < cota < altura, en orden ascendente."""
    _exigir_finitos(altura=altura, angulo_deg=angulo_deg)
    for i, (y_b, a_b) in enumerate(bermas):
        _exigir_finitos(**{f"bermas[{i}].cota": y_b, f"bermas[{i}].ancho": a_b})
    if altura <= 0 or not 0.0 < angulo_deg <= 90.0:
        raise ValueError("altura > 0 y ángulo en (0°, 90°]")
    cots = [y for y, _ in bermas]
    if any(not 0.0 < y < altura for y in cots) or cots != sorted(cots) or any(a <= 0 for _, a in bermas):
        raise ValueError("bermas: cota entre 0 y la altura, ascendentes y de ancho > 0")
    cot = 1.0 / math.tan(math.radians(angulo_deg)) if angulo_deg < 90.0 else 0.0
    x, y, pts = 0.0, 0.0, [(0.0, 0.0)]
    for yb, ancho in list(bermas) + [(altura, 0.0)]:
        x += max((yb - y) * cot, 1e-6)
        y = yb
        pts.append((x, y))
        if ancho > 0:
            x += ancho
            pts.append((x, y))
    ext = 100.0 * altura
    pts = [(-ext, 0.0)] + pts + [(x + ext, altura)]
    return Perfil(tuple(p[0] for p in pts), tuple(p[1] for p in pts), altura, x)


def factor_seguridad_requerido(estado: str, sismo: bool, analisis: str = "efectivo") -> float:
    """Tabla H.2.4-1. `analisis`: 'efectivo' (c', φ'; FSBM) o 'no_drenado' (Su; FSBUM, solo taludes temporales de cohesivos saturados no fisurados, sin sismo)."""
    if estado not in ("diseno", "construccion") or analisis not in ("efectivo", "no_drenado"):
        raise ValueError("estado: 'diseno'|'construccion'; analisis: 'efectivo'|'no_drenado'")
    basico, no_drenado = FS_BASICO[(estado, bool(sismo))]
    if analisis == "efectivo":
        return basico
    if no_drenado is None:
        raise ValueError("H.2.4.2/Tabla H.2.4-1: con sismo seudoestático no se permite el análisis con resistencia no drenada")
    return no_drenado


def kh_construccion(kh_diseno: float) -> float:
    """Nota (*) de la Tabla H.2.4-1: los parámetros sísmicos de construcción son el 50 % de los de diseño."""
    _exigir_finitos(kh_diseno=kh_diseno)
    if kh_diseno < 0:
        raise ValueError("kh_diseno debe ser >= 0")
    return FRACCION_SISMO_CONSTRUCCION * kh_diseno


def altura_critica_vertical_rankine(suelo: SueloExc) -> float:
    """4c/(γ√Ka) = 4c/γ · tan(45° + φ/2): altura del corte vertical sin soporte con empuje activo de Rankine (cierre planar; con φ = 0 el mejor círculo es algo más crítico: 3,83c/γ frente a 4c/γ)."""
    return 4.0 * suelo.c_kpa / suelo.gamma * math.tan(math.radians(45.0 + suelo.phi_deg / 2.0))


@dataclass(frozen=True)
class ResultadoTalud:
    fs: float
    xc: float
    yc: float
    radio: float
    profundidad_grieta_m: float
    requiere_abatimiento: bool
    en_borde_dominio: bool = False          # el óptimo toca la cota de radio o de profundidad, o un círculo más profundo daría menos: el FS depende de esa cota (ver prof_estrato_firme)
    agua_grieta_m: float = 0.0              # altura de agua en la grieta con la que se calculó el empuje hidrostático (#1056)


def _cortes_circulo(xc, yc, radio, perfil: Perfil) -> list[float]:
    """Abscisas donde la mitad inferior del círculo corta el terreno (intersección exacta con cada segmento)."""
    cortes = []
    for x0, y0, x1, y1 in zip(perfil.xs, perfil.ys, perfil.xs[1:], perfil.ys[1:]):
        dx, dy, ex, ey = x1 - x0, y1 - y0, x0 - xc, y0 - yc
        a, b, c = dx * dx + dy * dy, ex * dx + ey * dy, ex * ex + ey * ey - radio * radio
        disc = b * b - a * c
        if disc <= 0.0:
            continue
        for t in ((-b - math.sqrt(disc)) / a, (-b + math.sqrt(disc)) / a):
            if 0.0 <= t <= 1.0 and y0 + t * dy <= yc:
                cortes.append(x0 + t * dx)
    return sorted(cortes)


def _arco_deslizante(xc, yc, radio, perfil: Perfil) -> tuple[float, float] | None:
    """(x_izq, x_der) del último tramo del círculo bajo el terreno, el de más arriba. Si al prolongarse por el aire el círculo
    vuelve a tocar el fondo de la excavación, esa otra parte no pertenece a la masa que desliza (#1430)."""
    cortes = _cortes_circulo(xc, yc, radio, perfil)
    tol = 1e-9 * max(radio, 1.0)

    def bajo_tierra(x: float) -> bool:
        k = min(max(bisect_right(perfil.xs, x), 1), len(perfil.xs) - 1)
        x0, y0, x1, y1 = perfil.xs[k - 1], perfil.ys[k - 1], perfil.xs[k], perfil.ys[k]
        return y0 + (y1 - y0) * (x - x0) / (x1 - x0) - (yc - math.sqrt(max(radio**2 - (x - xc) ** 2, 0.0))) > tol
    if not cortes or bajo_tierra(0.5 * (cortes[-1] + xc + radio)):
        return None                    # no aflora por arriba
    for a, b in zip(cortes[-2::-1], cortes[:0:-1]):
        if b - a > tol and bajo_tierra(0.5 * (a + b)):
            k = cortes.index(a)        # hacia la izquierda, mientras siga bajo tierra (un corte en un vértice aparece dos veces)
            while k > 0 and (cortes[k] - cortes[k - 1] <= tol or bajo_tierra(0.5 * (cortes[k] + cortes[k - 1]))):
                k -= 1
            if k == 0 and bajo_tierra(0.5 * (cortes[0] + xc - radio)):
                return None            # el extremo izquierdo no aflora
            return cortes[k], b
    return None


def _fs_circulo(xc, yc, radio, perfil: Perfil, suelo: SueloExc, y_agua, q, q_x, kh, z_grieta, zw_grieta=0.0, y_min=math.inf) -> float:
    arco = _arco_deslizante(xc, yc, radio, perfil)
    if arco is None:
        return FS_INVALIDO             # el círculo no aflora a ambos lados: no es un mecanismo de talud
    x_izq, x_der = arco
    y_izq, y_der = (yc - math.sqrt(max(radio**2 - (x - xc) ** 2, 0.0)) for x in arco)
    if y_der <= y_izq or math.hypot(x_der - x_izq, y_der - y_izq) < CUERDA_MIN * perfil.altura or _fondo_arco(xc, yc, radio, x_izq) < -y_min:
        return FS_INVALIDO
    hw = 0.0
    if z_grieta > 0.0:
        # La grieta vertical separa la parte posterior: esa masa no desliza. El arco termina donde está z bajo la corona (o en su punto más bajo).
        xk = xc + math.sqrt(max(radio**2 - (yc - (y_der - z_grieta)) ** 2, 0.0)) if yc - radio < y_der - z_grieta else xc
        if xk - x_izq < (x_der - x_izq) / 12.0:
            return FS_INVALIDO
        ybk = yc - math.sqrt(max(radio**2 - (xk - xc) ** 2, 0.0))
        # Solo el agua entre el punto donde el círculo corta la grieta (hc ≤ z) y su superficie (a z − zw de la corona) empuja la masa.
        hc = min(z_grieta, float(perfil.terreno(xk)) - ybk)
        hw = max(0.0, hc - (z_grieta - zw_grieta)) if zw_grieta > 0.0 else 0.0
        x_der = xk
    b = (x_der - x_izq) / N_DOVELAS
    xm = x_izq + b * (np.arange(N_DOVELAS) + 0.5)
    yb = yc - np.sqrt(np.maximum(radio**2 - (xm - xc) ** 2, 1e-12))
    yt = np.maximum(perfil.terreno(xm), yb)
    h = yt - yb
    sin_a = (xm - xc) / radio
    cos_a = np.sqrt(np.maximum(1.0 - sin_a**2, 1e-12))
    if y_agua is None:
        w = suelo.gamma * h * b
        u = np.zeros_like(h)
    else:
        arriba = np.maximum(yt - np.maximum(yb, y_agua), 0.0)
        abajo = np.maximum(np.minimum(yt, y_agua) - yb, 0.0)
        w = (suelo.gamma * arriba + suelo.gamma_saturado * abajo) * b
        u = GAMMA_AGUA_KN_M3 * np.maximum(np.minimum(y_agua, yt) - yb, 0.0)        # carga piezométrica limitada a la superficie del terreno
    if q > 0.0:
        w = w + q * b * ((xm >= q_x[0]) & (xm <= q_x[1]))
    tan_phi = math.tan(math.radians(suelo.phi_deg))
    motor = float((w * sin_a).sum()) + (float((kh * w * (yc - 0.5 * (yt + yb))).sum()) / radio if kh > 0 else 0.0)
    if hw > 0.0:
        # #1056 (USACE EM 1110-2-1902 §2-2f): agua en la grieta = empuje hidrostático ½·γw·hw² hacia el pie, aplicado a
        # hw/3 sobre el punto donde el círculo corta la grieta; su brazo respecto del centro es como el de la fuerza sísmica.
        pw = 0.5 * GAMMA_AGUA_KN_M3 * hw ** 2
        motor += pw * (yc - (ybk + hw / 3.0)) / radio
    if motor <= 1e-9:
        return FS_INVALIDO
    resistencia = suelo.c_kpa * b + np.maximum(w - u * b, 0.0) * tan_phi
    # fs = G(fs) por Newton. La validez de m_alfa se exige en la solución, no en los tanteos: descartar un círculo por un tanteo ocultaba mecanismos (#1430).
    fs = float(resistencia.sum()) / motor
    if fs <= 0.0:
        return FS_INVALIDO if suelo.c_kpa > 0.0 or tan_phi > 0.0 else 0.0
    for _ in range(80):
        m_alfa = cos_a + sin_a * tan_phi / fs
        m = np.maximum(m_alfa, 0.2)
        g = float((resistencia / m).sum()) / motor
        pendiente = float((resistencia * sin_a * (m_alfa > 0.2) / m**2).sum()) * tan_phi / (fs * fs * motor)
        nuevo = fs - (fs - g) / (1.0 - pendiente) if pendiente < 0.9 else g
        nuevo = nuevo if nuevo > 0.0 else g
        if abs(nuevo - fs) < 1e-7:
            return nuevo if (cos_a + sin_a * tan_phi / nuevo > 0.2).all() else FS_INVALIDO
        fs = nuevo
        if fs < 1e-3:
            return fs                  # sin equilibrio posible (base empinada y muy saturada): el talud no se sostiene
    return fs if fs < 0.2 else FS_INVALIDO             # sin converger solo se acepta el que ya indica colapso


def _fondo_arco(xc, yc, radio, x_izq) -> float:
    """Cota más baja del arco que desliza: el punto inferior del círculo solo cuenta si el arco pasa por él."""
    return yc - radio if x_izq < xc else yc - math.sqrt(max(radio**2 - (x_izq - xc) ** 2, 0.0))


def _circulo(p1: tuple[float, float], p2: tuple[float, float], flecha: float) -> tuple[float, float, float] | None:
    """(xc, yc, R) del arco cóncavo hacia arriba entre dos puntos del terreno; `flecha` es la relación flecha/cuerda."""
    (x1, y1), (x2, y2) = p1, p2
    cuerda = math.hypot(x2 - x1, y2 - y1)
    if x2 <= x1 or y2 <= y1 or cuerda <= 0.0 or not 1e-4 <= flecha <= 1.0:
        return None
    f = flecha * cuerda
    radio = (0.25 * cuerda**2 + f * f) / (2.0 * f)
    return 0.5 * (x1 + x2) - (y2 - y1) / cuerda * (radio - f), 0.5 * (y1 + y2) + (x2 - x1) / cuerda * (radio - f), radio


def factor_seguridad_talud(perfil: Perfil, suelo: SueloExc, prof_freatico: float | None = None, sobrecarga_kpa: float = 0.0,
                           sobrecarga_x: tuple[float, float] | None = None, kh: float = 0.0, grieta_traccion: bool = True,
                           prof_estrato_firme: float | None = None, grieta_llena: bool = False) -> ResultadoTalud:
    """FS mínimo de Bishop simplificado. `prof_freatico`: profundidad del agua bajo la corona (m); None = sin agua. `sobrecarga_x`: (x_ini, x_fin) de la franja en el sistema del perfil.
    `prof_estrato_firme`: profundidad (m, bajo el pie) de un estrato firme que limita la superficie de falla. Si es None se ASUME 1,2·H (cota de búsqueda, no un dato
    del sitio): en φ = 0 con sismo el FS decrece sin límite al agrandar el círculo, así que el resultado depende de esa cota y `en_borde_dominio` lo señala."""
    _exigir_finitos(sobrecarga_kpa=sobrecarga_kpa, kh=kh)
    if prof_freatico is not None:
        _exigir_finitos(prof_freatico=prof_freatico)
    if prof_estrato_firme is not None:
        _exigir_finitos(prof_estrato_firme=prof_estrato_firme)
    if sobrecarga_x is not None:
        if len(sobrecarga_x) != 2:
            raise ValueError("sobrecarga_x debe ser (x_ini, x_fin)")
        _exigir_finitos(sobrecarga_x_ini=sobrecarga_x[0], sobrecarga_x_fin=sobrecarga_x[1])
        if sobrecarga_x[1] <= sobrecarga_x[0]:
            raise ValueError("sobrecarga_x: x_fin debe ser mayor que x_ini")
    if sobrecarga_kpa < 0 or kh < 0 or (prof_freatico is not None and prof_freatico < 0):
        raise ValueError("sobrecarga, kh y profundidad freática deben ser >= 0")
    if sobrecarga_kpa > 0 and sobrecarga_x is None:
        sobrecarga_x = (perfil.x_cresta, perfil.x_cresta + 5.0 * perfil.altura)
    y_agua = None if prof_freatico is None else perfil.altura - prof_freatico
    z_grieta = 0.0
    if grieta_traccion and suelo.c_kpa > 0:
        ka = math.tan(math.radians(45.0 - suelo.phi_deg / 2.0)) ** 2
        z_grieta = min(2.0 * suelo.c_kpa / (suelo.gamma * math.sqrt(ka)), 0.9 * perfil.altura)
    # #1056: agua en la grieta. `grieta_llena` = llena hasta la superficie (lluvia, escorrentía); si no, la que entra por el
    # nivel freático cuando corta la grieta.
    zw_grieta = z_grieta if grieta_llena else (max(0.0, z_grieta - prof_freatico) if prof_freatico is not None else 0.0)
    args = (perfil, suelo, y_agua, sobrecarga_kpa, sobrecarga_x or (0.0, 0.0), kh, z_grieta, zw_grieta)
    s = max(perfil.altura, perfil.x_cresta)
    if prof_estrato_firme is not None and prof_estrato_firme <= 0:
        raise ValueError("prof_estrato_firme debe ser > 0")
    r_max = FACTOR_RADIO_MAX * s
    y_min = prof_estrato_firme if prof_estrato_firme is not None else PROF_BASE * perfil.altura        # dominio de búsqueda: sin círculos gigantes ni más profundos que 1,2 H bajo el pie

    # Cada superficie se define por sus dos puntos en el terreno (longitud medida desde el pie) y su flecha.
    h = perfil.altura
    px, py = np.array(perfil.xs[1:-1]), np.array(perfil.ys[1:-1])
    largo = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(px), np.diff(py)))])

    fin = float(largo[-1])

    def punto(u: float) -> tuple[float, float]:
        if u <= 0.0:
            return u, 0.0
        return (perfil.x_cresta + u - fin, h) if u >= fin else (float(np.interp(u, largo, px)), float(np.interp(u, largo, py)))

    def fs_de(v, cota: float = y_min) -> float:
        circ = _circulo(punto(v[0]), punto(v[1]), math.exp(v[2]))
        if circ is None or circ[2] > r_max:
            return FS_INVALIDO
        return _fs_circulo(*circ, *args, cota)
    salidas = [-4.0 * h, -2.5 * h, -1.5 * h, -0.8 * h, -0.4 * h, -0.15 * h, 0.0]
    cara = sorted([fin * k / 12.0 for k in range(1, 12)] + [float(u) for u in largo[1:-1]])
    if y_agua is not None and 0.0 < y_agua < h:            # la cuña mojada del pie es un mecanismo propio
        u_agua = float(np.interp(y_agua, py, largo))
        cara = sorted({*cara, u_agua, 0.5 * u_agua, 0.25 * u_agua})
    salidas += cara
    coronas = [fin + h * k for k in (0.0, 0.05, 0.12, 0.2, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0, 3.0, 4.5)]
    candidatos = []
    for u in salidas:                      # los refinamientos parten de mecanismos distintos: el mejor de cada salida, hacia la corona y hacia la cara
        for llegadas, flechas in ((coronas, FLECHAS), (cara, FLECHAS[:6])):
            v = min(((fs_de((u, w, math.log(f))), u, w, math.log(f)) for w in llegadas if w > u for f in flechas), default=(FS_INVALIDO,))
            if v[0] < FS_INVALIDO:
                candidatos.append(v)
    if not candidatos:
        raise ValueError("no se halló ninguna superficie de falla circular válida para este perfil y suelo (FS indeterminado)")
    candidatos.sort()
    mejor = candidatos[0]
    corona = [v for v in candidatos if v[2] >= fin][:N_PULIDOS]
    for _, u0, w0, f0 in corona + [v for v in candidatos if v[2] < fin][:N_PULIDOS // 2]:
        if mejor[0] < 0.1:
            break                          # ya no se sostiene: afinar el valor no cambia nada
        inicial = [[u0, w0, f0], [u0 + 0.08 * h, w0, f0], [u0, w0 + 0.1 * h, f0], [u0, w0, f0 + 0.25]]
        r = minimize(fs_de, [u0, w0, f0], method="Nelder-Mead",
                     options={"initial_simplex": inicial, "xatol": 1e-4, "fatol": 1e-6, "maxiter": 250})
        if r.fun < mejor[0]:
            mejor = (float(r.fun), *map(float, r.x))
    xc, yc, radio = _circulo(punto(mejor[1]), punto(mejor[2]), math.exp(mejor[3]))
    fondo = _fondo_arco(xc, yc, radio, _arco_deslizante(xc, yc, radio, perfil)[0])
    en_borde = radio >= 0.98 * r_max
    if prof_estrato_firme is None:         # la cota es supuesta: ¿la toca el óptimo, o habría un círculo más profundo con menos FS?
        en_borde = en_borde or fondo <= -0.98 * y_min or any(
            fs_de((-k * h, fin + w * h, math.log(f)), 3.0 * h) < mejor[0]
            for k in (0.0, 1.0, 2.0, 3.0, 4.5, 6.0) for w in (1.0, 2.0, 3.0, 4.5, 6.0, 8.0) for f in FLECHAS[3:])
    return ResultadoTalud(mejor[0], xc, yc, radio, z_grieta, bool(y_agua is not None and y_agua > 0), en_borde,
                          zw_grieta)


def _rechazar_franja_fija(kw: dict, que_cambia: str) -> None:
    """#1208: con la franja en coordenadas fijas, al cambiar la geometría la corona se mueve y la carga puede entrar o salir de la masa
    deslizante; el FS deja de ser monótono y la bisección puede devolver un valor que no es el mayor admisible."""
    if kw.get("sobrecarga_x") is not None:
        raise ValueError(f"sobrecarga_x fija no se admite al buscar {que_cambia}: la corona se desplaza y la bisección no garantiza el máximo. "
                         "Omítala (la franja sigue a la corona) o evalúe cada geometría con factor_seguridad_talud")


def _exigir_fs_decreciente(evaluados: dict[float, float], que_cambia: str, tol: float = 0.01) -> None:
    """La bisección supone que el FS no sube al crecer la variable. Se comprueba en los puntos evaluados (tolerancia: ruido de la búsqueda del círculo)."""
    puntos = sorted(evaluados.items())
    for (a, fa), (b, fb) in zip(puntos, puntos[1:]):
        if fb > max(fa, 0.2) * (1.0 + tol):        # por debajo de 0,2 el valor es indicativo: el talud no se sostiene
            raise ValueError(f"El FS no decrece con {que_cambia} (FS {fa:.3f} en {a:.4g} y {fb:.3f} en {b:.4g}): no se puede afirmar el máximo")


def altura_critica_bishop(suelo: SueloExc, angulo_deg: float = 90.0, h_max: float = 200.0, tol: float = 1e-3, **kw) -> float:
    """Altura para FS = 1 con el ángulo dado (bisección; el FS decrece con la altura)."""
    _exigir_finitos(angulo_deg=angulo_deg, h_max=h_max, tol=tol)
    if h_max <= 0.05 or not 0.0 < tol < 1.0:
        raise ValueError("h_max > 0,05 m y tol en (0, 1)")
    _rechazar_franja_fija(kw, "la altura crítica")
    fs_en: dict[float, float] = {}

    def fs(h: float) -> float:
        fs_en[h] = factor_seguridad_talud(perfil_talud(h, angulo_deg), suelo, **kw).fs
        return fs_en[h]

    if fs(h_max) > 1.0:
        return float("inf")
    lo, hi = 0.05, h_max
    while hi - lo > tol * hi:
        mid = 0.5 * (lo + hi)
        if fs(mid) > 1.0:
            lo = mid
        else:
            hi = mid
    _exigir_fs_decreciente(fs_en, "la altura")
    return 0.5 * (lo + hi)


def angulo_maximo_seguro(*args, **kw) -> float | None:
    """OBSOLETO (#559, categoría G: el nombre se lee como autorización). Use `angulo_maximo_con_fs`."""
    warnings.warn("angulo_maximo_seguro está obsoleto: use angulo_maximo_con_fs (#559)", DeprecationWarning, stacklevel=2)
    return angulo_maximo_con_fs(*args, **kw)


def angulo_maximo_con_fs(altura: float, suelo: SueloExc, fs_requerido: float, angulo_min_deg: float = 10.0, resolucion_deg: float = 0.1, **kw) -> float | None:
    """Mayor ángulo de talud (grados desde la horizontal, 90 = vertical) con FS >= fs_requerido; None si ni el ángulo mínimo cumple. Bisección: supone que el FS no crece con el ángulo y lo comprueba en los puntos evaluados. `sobrecarga_x` fija se rechaza (#1208); por defecto la franja sigue a la corona."""
    _exigir_finitos(altura=altura, fs_requerido=fs_requerido, angulo_min_deg=angulo_min_deg, resolucion_deg=resolucion_deg)
    if fs_requerido <= 0 or resolucion_deg <= 0 or not 0.0 < angulo_min_deg < 90.0:
        raise ValueError("fs_requerido > 0, resolucion_deg > 0 y angulo_min_deg en (0°, 90°)")
    _rechazar_franja_fija(kw, "el ángulo máximo")
    fs_en: dict[float, float] = {}

    def fs(angulo: float) -> float:
        fs_en[angulo] = factor_seguridad_talud(perfil_talud(altura, angulo), suelo, **kw).fs
        return fs_en[angulo]

    if fs(90.0) >= fs_requerido:
        return 90.0
    if fs(angulo_min_deg) < fs_requerido:
        return None
    lo, hi = angulo_min_deg, 90.0
    while hi - lo > resolucion_deg:
        mid = 0.5 * (lo + hi)
        if fs(mid) >= fs_requerido:
            lo = mid
        else:
            hi = mid
    _exigir_fs_decreciente(fs_en, "el ángulo")
    return math.floor(lo / resolucion_deg) * resolucion_deg


@dataclass(frozen=True)
class DecisionExcavacion:
    """Resultado del selector: talud libre cuando cabe en el predio, contención temporal en caso contrario."""
    alternativa: str                      # "talud" | "contencion"
    angulo_deg: float | None              # ángulo máximo que alcanza el FS requerido (None si ninguno lo alcanza); orienta, no autoriza
    retiro_horizontal_m: float | None     # H / tan(beta): distancia en planta que ocupa el talud
    area_excavada_m2_por_m: float | None  # sección de corte por metro de longitud, ancho de fondo `ancho_fondo`
    fs_requerido: float
    advertencia: str | None = None


def decidir_talud_o_contencion(altura: float, suelo: SueloExc, distancia_lindero: float, estado: str = "construccion", sismo: bool = False,
                               analisis: str = "efectivo", ancho_fondo: float = 0.0, **kw) -> DecisionExcavacion:
    """Compara el talud más empinado que cumple la Tabla H.2.4-1 con el espacio disponible hasta el lindero. No dimensiona la contención ni calcula costos."""
    req = factor_seguridad_requerido(estado, sismo, analisis)
    kh = kw.get("kh", 0.0)
    _exigir_finitos(altura=altura, distancia_lindero=distancia_lindero, ancho_fondo=ancho_fondo, kh=kh)
    if distancia_lindero < 0 or ancho_fondo < 0:
        raise ValueError("distancia_lindero y ancho_fondo deben ser >= 0")
    if sismo and kh <= 0.0:
        raise ValueError("sismo=True exige kh > 0 (use kh_construccion(kh_diseno) para la condición de construcción): el FS requerido seudoestático no es comparable con un análisis estático")
    if kh > 0.0 and not sismo:
        raise ValueError("kh > 0 exige sismo=True para aplicar el FS requerido seudoestático de la Tabla H.2.4-1")
    ang = angulo_maximo_con_fs(altura, suelo, req, **kw)
    if ang is None:
        return DecisionExcavacion("contencion", None, None, None, req)
    if "prof_estrato_firme" not in kw and factor_seguridad_talud(perfil_talud(altura, ang), suelo, **kw).en_borde_dominio:
        return DecisionExcavacion("contencion", ang, None, None, req, "el FS del talud depende de la cota de búsqueda (estrato firme supuesto a 1,2 H): sin dato de sitio no se acepta el talud; pase prof_estrato_firme")
    retiro = 0.0 if ang >= 90.0 else altura / math.tan(math.radians(ang))
    area = altura * (ancho_fondo + 0.5 * retiro)
    alt = "talud" if retiro <= distancia_lindero else "contencion"
    return DecisionExcavacion(alt, ang, retiro, area, req)
