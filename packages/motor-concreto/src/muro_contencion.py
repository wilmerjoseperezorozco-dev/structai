"""Muro de contención en voladizo, por metro de longitud: estabilidad externa (Fase 1).

Verifica volcamiento, deslizamiento sin empuje pasivo, excentricidad y presión de contacto con los valores de la Tabla H.6.9-1 y H.6.7 de la
NSR-10 (leídos del corpus el 2026-11-08). NO es un diseño completo: no verifica flexión ni cortante de la pantalla ni de la zapata (Fase 2), no
incluye sismo (Fase 3), ni estabilidad general del talud, asentamientos o socavación.

HIPÓTESIS de investigación (no están en la NSR-10 del corpus): empuje activo de Rankine con relleno plano inclinado un ángulo β, aplicado en el plano
vertical virtual que pasa por el extremo del talón y paralelo a la superficie del relleno; la sobrecarga se trata como una altura equivalente de
relleno q/γ; el rozamiento de la base es tan(2φ/3) salvo que se dé `mu_base`. El relleno se supone drenado (H.6.5 exige drenaje).

Coordenadas (m): x desde la punta de la puntera hacia el relleno, y desde la cara inferior de la zapata hacia arriba. La cara frontal de la pantalla es
vertical; la cara posterior se inclina de t_b (base) a t_c (corona).
Combinación: servicio (sin mayorar), como exigen los factores indirectos de la Tabla H.6.9-1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields, replace

import numpy as np

from .validacion import exigir_finitos
from .viga import GAMMA_CONCRETO_REFORZADO_KN_M3

# Tabla H.6.9-1 (NSR-10), condición estática.
FS_DESLIZAMIENTO_MIN = 1.60
FS_VOLCAMIENTO_MIN = 3.00
EXCENTRICIDAD_MAX_B = 1.0 / 6.0
DESPLANTE_MIN_M = 1.0                 # H.6.7(a)
GAMMA_CONCRETO_KN_M3 = GAMMA_CONCRETO_REFORZADO_KN_M3   # B.3.2, una sola constante (#463)


@dataclass(frozen=True)
class GeometriaMuro:
    h_pantalla: float     # altura de la pantalla sobre la zapata (m)
    h_zapata: float       # espesor de la zapata (m)
    t_corona: float       # espesor de la pantalla en la corona (m)
    t_base: float         # espesor de la pantalla en la base (m)
    b_puntera: float      # longitud de la puntera, hasta la cara frontal de la pantalla (m)
    b_talon: float        # longitud del talón, desde la cara posterior de la pantalla en la base (m)
    desplante: float = 1.0  # profundidad de la cara inferior de la zapata bajo el terreno frente al muro (m)
    perfil: str = "lineal"  # "lineal" o "parabolico": t(y) = t_c + (t_b - t_c)(1 - y/h)^n, n = 1 o 2 (y desde la base)
    dentellon_prof: float = 0.0    # profundidad del dentellón bajo la zapata (m); 0 = sin dentellón
    dentellon_ancho: float = 0.4   # ancho del dentellón (m)
    dentellon_x: float | None = None   # x de su cara frontal desde la punta; None = bajo la cara frontal de la pantalla
    bandeja_y: float = 0.0         # cota de la cara inferior de la bandeja sobre la cara superior de la zapata (m); 0 = sin bandeja
    bandeja_vuelo: float = 0.0     # vuelo de la bandeja hacia el relleno desde la cara posterior de la pantalla (m)
    bandeja_esp: float = 0.25      # espesor de la bandeja (m)
    contrafuerte_sep: float = 0.0  # separación entre ejes de contrafuertes (m); 0 = muro en voladizo. Con contrafuertes la pantalla es de espesor uniforme t_base
    contrafuerte_esp: float = 0.30  # espesor de cada contrafuerte (m); su longitud en planta llega hasta el extremo del talón
    anc_fuerza_kn_m: float = 0.0   # fuerza axial de servicio de los tirantes por metro de muro (kN/m); 0 = sin anclajes
    anc_y: float = 0.0             # cota del anclaje en la cara posterior de la pantalla sobre la cara superior de la zapata (m)
    anc_incl_deg: float = 15.0     # inclinación del tirante bajo la horizontal, hacia el relleno (grados)

    @property
    def ancho_base(self) -> float:
        return self.b_puntera + self.t_base + self.b_talon

    @property
    def tiene_dentellon(self) -> bool:
        return self.dentellon_prof > 0.0

    @property
    def tiene_bandeja(self) -> bool:
        return self.bandeja_y > 0.0 and self.bandeja_vuelo > 0.0

    @property
    def tiene_contrafuerte(self) -> bool:
        return self.contrafuerte_sep > 0.0

    @property
    def tiene_anclaje(self) -> bool:
        return self.anc_fuerza_kn_m > 0.0

    def espesor_pantalla(self, y):
        """Espesor de la pantalla a la altura y sobre su base (m)."""
        n = 1.0 if self.perfil == "lineal" else 2.0
        t_c = self.t_base if self.tiene_contrafuerte else self.t_corona      # con contrafuertes el espesor es uniforme
        return t_c + (self.t_base - t_c) * (1.0 - np.asarray(y) / self.h_pantalla) ** n

    def validar(self) -> None:
        exigir_finitos("geometría del muro", **_numericos(self))
        for nombre in ("h_pantalla", "h_zapata", "t_corona", "t_base", "b_puntera", "b_talon"):
            if getattr(self, nombre) <= 0:
                raise ValueError(f"{nombre} debe ser > 0")
        if self.t_corona > self.t_base:
            raise ValueError("t_corona no puede exceder t_base")
        if self.perfil not in ("lineal", "parabolico"):
            raise ValueError("perfil debe ser 'lineal' o 'parabolico'")
        if self.dentellon_prof < 0 or self.bandeja_y < 0 or self.bandeja_vuelo < 0:
            raise ValueError("dimensiones de dentellón/bandeja no pueden ser negativas")
        if self.tiene_bandeja and not (0 < self.bandeja_y + self.bandeja_esp < self.h_pantalla):
            raise ValueError("la bandeja debe quedar dentro de la altura de la pantalla")
        if self.tiene_dentellon and self.dentellon_x_efectivo + self.dentellon_ancho > self.ancho_base:
            raise ValueError("el dentellón se sale de la base")
        if self.tiene_contrafuerte:
            if self.contrafuerte_esp <= 0 or self.contrafuerte_sep <= self.contrafuerte_esp:
                raise ValueError("contrafuerte: el espesor debe ser > 0 y menor que la separación")
            if abs(self.t_corona - self.t_base) > 1e-9:
                raise ValueError("con contrafuertes la pantalla es de espesor uniforme: t_corona debe igualar t_base")
            if self.tiene_bandeja:
                raise ValueError("la bandeja de alivio no se combina con contrafuertes")
        if self.anc_fuerza_kn_m < 0 or (self.tiene_anclaje and not (0.0 < self.anc_y < self.h_pantalla and 0.0 < self.anc_incl_deg <= 60.0)):
            raise ValueError("anclaje: fuerza ≥ 0, cota dentro de la pantalla e inclinación en (0°, 60°]")

    @property
    def dentellon_x_efectivo(self) -> float:
        return self.b_puntera if self.dentellon_x is None else self.dentellon_x


@dataclass(frozen=True)
class Relleno:
    gamma: float          # kN/m3
    phi_deg: float        # ángulo de fricción efectivo
    beta_deg: float = 0.0  # inclinación de la superficie del relleno
    sobrecarga_kpa: float = 0.0


@dataclass(frozen=True)
class SueloApoyo:
    phi_deg: float
    q_adm_kpa: float
    c_kpa: float = 0.0
    mu_base: float | None = None   # si None: tan(2/3 φ) (HIPÓTESIS)
    eta_pasivo_dentellon: float = 0.0   # fracción del empuje pasivo neto (Kp − Ka) que el dentellón moviliza; 0 = lectura estricta de H.6.7(b)

    @property
    def mu(self) -> float:
        return self.mu_base if self.mu_base is not None else math.tan(math.radians(2.0 * self.phi_deg / 3.0))


@dataclass(frozen=True)
class ResultadoEstabilidad:
    cumple: bool
    motivos: tuple[str, ...]
    ka: float
    empuje_kn_m: float             # resultante del empuje activo (kN/m, paralela a la superficie)
    h_empuje_m: float              # altura del plano virtual medida desde la cara inferior de la zapata
    fs_volcamiento: float
    fs_deslizamiento: float
    excentricidad_m: float
    q_max_kpa: float
    q_min_kpa: float
    sum_v_kn_m: float
    volumen_concreto_m3_m: float
    area_encofrado_m2_m: float
    mu_usado: float = 0.0
    kh: float = 0.0
    empuje_dinamico_kn_m: float = 0.0
    ph_total_kn_m: float = 0.0


def coeficiente_activo_rankine(phi_deg: float, beta_deg: float = 0.0) -> float:
    """K_A de Rankine para relleno plano inclinado β: cosβ·(cosβ − √(cos²β − cos²φ)) / (cosβ + √(cos²β − cos²φ))."""
    if not 0.0 < phi_deg < 90.0:
        raise ValueError("phi_deg debe estar en (0, 90)")
    if not 0.0 <= beta_deg <= phi_deg:
        raise ValueError("beta_deg debe estar en [0, phi_deg]")
    b, p = math.radians(beta_deg), math.radians(phi_deg)
    raiz = math.sqrt(max(math.cos(b) ** 2 - math.cos(p) ** 2, 0.0))
    return math.cos(b) * (math.cos(b) - raiz) / (math.cos(b) + raiz)


def _poligono(vertices: list[tuple[float, float]]) -> tuple[float, float, float]:
    """(área, x del centroide, y del centroide) de un polígono simple por la fórmula del topógrafo."""
    v = np.asarray(vertices, dtype=float)
    x, y = v[:, 0], v[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    cruz = x * y1 - x1 * y
    area = cruz.sum() / 2.0
    if abs(area) < 1e-12:
        return 0.0, 0.0, 0.0
    return abs(area), float(((x + x1) * cruz).sum() / (6 * area)), float(((y + y1) * cruz).sum() / (6 * area))


def _perfil_trasero(g: GeometriaMuro, n: int = 41):
    ys = np.linspace(0.0, g.h_pantalla, n)
    return g.b_puntera + g.espesor_pantalla(ys), ys


def _piezas(g: GeometriaMuro, r: Relleno, gamma_c: float) -> list[tuple[str, float, float, float]]:
    """(nombre, fuerza vertical kN/m, x del centroide, y del centroide) de cada pieza: concreto y relleno sobre el talón, sin sobrecarga."""
    xf, hz = g.b_puntera, g.h_zapata
    xs, ys = _perfil_trasero(g)
    x_top = float(xs[-1])
    pant = _poligono([(xf, hz)] + [(float(x), hz + float(y)) for x, y in zip(xs, ys)] + [(xf, hz + g.h_pantalla)])
    zap = _poligono([(0, 0), (g.ancho_base, 0), (g.ancho_base, hz), (0, hz)])
    y_sup = hz + g.h_pantalla + (g.ancho_base - x_top) * math.tan(math.radians(r.beta_deg))
    tras = [(float(x), hz + float(y)) for x, y in zip(xs[::-1], ys[::-1])]
    suelo = _poligono([(float(xs[0]), hz), (g.ancho_base, hz), (g.ancho_base, y_sup)] + tras)
    out = [("pantalla", pant), ("zapata", zap), ("relleno_talon", suelo)]
    pesos = [(n, a * (gamma_c if n != "relleno_talon" else r.gamma), x, y) for n, (a, x, y) in out]
    if g.tiene_dentellon:
        xd = g.dentellon_x_efectivo
        pesos.append(("dentellon", g.dentellon_prof * g.dentellon_ancho * gamma_c, xd + g.dentellon_ancho / 2, -g.dentellon_prof / 2))
    if g.tiene_contrafuerte:
        # Triángulo de lado h_pantalla × b_talon con espesor contrafuerte_esp cada contrafuerte_sep; el hormigón reemplaza al relleno del talón (peso neto γc − γ)
        a_cf = 0.5 * g.h_pantalla * g.b_talon * g.contrafuerte_esp / g.contrafuerte_sep
        x_cf = g.b_puntera + g.t_base + g.b_talon / 3.0
        pesos.append(("contrafuerte", a_cf * (gamma_c - r.gamma), x_cf, hz + g.h_pantalla / 3.0))
    if g.tiene_bandeja:
        xr = g.b_puntera + float(g.espesor_pantalla(g.bandeja_y))
        yb = hz + g.bandeja_y
        a = g.bandeja_vuelo * g.bandeja_esp
        pesos.append(("bandeja", a * (gamma_c - r.gamma), xr + g.bandeja_vuelo / 2, yb + g.bandeja_esp / 2))
    return pesos


def fuerza_anclaje(g: GeometriaMuro) -> tuple[float, float, float, float]:
    """(componente horizontal Th, vertical Tv, x, y) de la fuerza que el tirante ejerce sobre la cara posterior de la pantalla, por metro de muro.
    Th se opone al empuje (hacia el relleno) y Tv carga hacia abajo porque el tirante se interna en el suelo en sentido descendente. (0,0,0,0) sin anclaje."""
    if not g.tiene_anclaje:
        return 0.0, 0.0, 0.0, 0.0
    ang = math.radians(g.anc_incl_deg)
    return (g.anc_fuerza_kn_m * math.cos(ang), g.anc_fuerza_kn_m * math.sin(ang),
            g.b_puntera + float(g.espesor_pantalla(g.anc_y)), g.h_zapata + g.anc_y)


def _cargas_verticales(g: GeometriaMuro, r: Relleno, gamma_c: float) -> list[tuple[str, float, float]]:
    return [(n, f, x) for n, f, x, _ in _piezas(g, r, gamma_c)]


def resistencia_dentellon(g: GeometriaMuro, r: Relleno, s: SueloApoyo, q_punta_kpa: float) -> tuple[float, float]:
    """(ΔR_punta, R_pasivo) en kN/m que aporta el dentellón a la resistencia al deslizamiento. Superficie de falla que lo rodea (sin empuje pasivo, H.6.7(b)):
    - ΔR_punta: sobre el ancho w de la punta la falla pasa por suelo (tan φ) en lugar de concreto-suelo (tan 2φ/3): (tan φ − μ)·q_punta·w·min(d_k/w, 1).
      Continua en d_k, nula sin dentellón. No aplica si el usuario fija `mu_base`.
    - R_pasivo: reacción neta mobilizada en las caras verticales = η·½(Kp − Ka)γ[(D + d_k)² − D²]; en reposo la cara frontal y la posterior se anulan
      (K0 simétrico), así que solo la parte desplazada cuenta, y esa es la que H.6.7(b) excluye: η = 0 por defecto (HIPÓTESIS η > 0 solo como sensibilidad)."""
    if not g.tiene_dentellon:
        return 0.0, 0.0
    punta = 0.0
    if s.mu_base is None:
        confinamiento = min(g.dentellon_prof / g.dentellon_ancho, 1.0)   # HIPÓTESIS: la falla solo se desvía por el suelo si la punta es al menos tan honda como ancha
        punta = max(math.tan(math.radians(s.phi_deg)) - s.mu, 0.0) * max(q_punta_kpa, 0.0) * g.dentellon_ancho * confinamiento
    pasivo = 0.0
    if s.eta_pasivo_dentellon > 0.0:
        kp = math.tan(math.radians(45.0 + s.phi_deg / 2.0)) ** 2
        ka = coeficiente_activo_rankine(s.phi_deg, 0.0)
        d, dk = g.desplante, g.dentellon_prof
        pasivo = s.eta_pasivo_dentellon * 0.5 * (kp - ka) * r.gamma * ((d + dk) ** 2 - d**2)
    return punta, pasivo


def coeficiente_activo_mononobe_okabe(phi_deg: float, beta_deg: float, kh: float, kv: float = 0.0) -> float:
    """K_AE de Mononobe-Okabe (muro vertical, rugosidad δ = β en el plano virtual). Devuelve inf si no hay solución (φ - θ - β < 0)."""
    phi, b = math.radians(phi_deg), math.radians(beta_deg)
    th = math.atan(kh / (1.0 - kv))
    d = b
    if phi - th - b < 0:
        return math.inf
    raiz = math.sqrt(math.sin(phi + d) * math.sin(phi - th - b) / (math.cos(d + th) * math.cos(b)))
    return math.cos(phi - th) ** 2 / (math.cos(th) * math.cos(d + th) * (1.0 + raiz) ** 2)


def _encofrado_y_volumen(g: GeometriaMuro, pesos, gamma_c: float) -> tuple[float, float]:
    xs, ys = _perfil_trasero(g)
    largo_trasero = float(np.hypot(np.diff(xs), np.diff(ys)).sum())
    vol = sum(f for n, f, _, _ in pesos if n in ("pantalla", "zapata", "dentellon")) / gamma_c
    if g.tiene_bandeja:
        vol += g.bandeja_vuelo * g.bandeja_esp
    enc = g.h_pantalla + largo_trasero + 2.0 * g.h_zapata + g.t_corona
    if g.tiene_contrafuerte:
        a_cf = 0.5 * g.h_pantalla * g.b_talon
        vol += a_cf * g.contrafuerte_esp / g.contrafuerte_sep
        enc += (2.0 * a_cf + g.contrafuerte_esp * math.hypot(g.h_pantalla, g.b_talon)) / g.contrafuerte_sep
    if g.tiene_bandeja:
        enc += 2.0 * g.bandeja_vuelo + g.bandeja_esp
    return vol, enc


def _empuje_estatico(g: GeometriaMuro, r: Relleno) -> tuple[float, float, float, float, float, float]:
    """(ka, h_virtual, pa_suelo, pa_sobrecarga, brazo_suelo, brazo_sobrecarga) sobre el plano virtual del talón."""
    ka = coeficiente_activo_rankine(r.phi_deg, r.beta_deg)
    x_top = g.b_puntera + g.t_corona
    h = g.h_zapata + g.h_pantalla + (g.ancho_base - x_top) * math.tan(math.radians(r.beta_deg))
    h_eq = r.sobrecarga_kpa / r.gamma
    return ka, h, 0.5 * ka * r.gamma * h * h, ka * r.gamma * h * h_eq, h / 3.0, h / 2.0


def _resolver(g, r, s, gamma_c, pesos, fuerzas_h, pv, kh, con_sobrecarga, lim) -> ResultadoEstabilidad:
    """Equilibrio de cuerpo rígido en servicio. `fuerzas_h` = [(F horizontal kN/m, brazo sobre la base)]; kh aplica inercia a las piezas."""
    B = g.ancho_base
    x_top = g.b_puntera + g.t_corona
    q_tal = r.sobrecarga_kpa * (B - x_top) if con_sobrecarga else 0.0
    inercia = [(kh * f, y) for _, f, _, y in pesos] if kh > 0 else []
    th, tv, x_a, y_a = fuerza_anclaje(g)
    if th > 0.0:
        fuerzas_h = list(fuerzas_h) + [(-th, y_a)]
    v_est = sum(f for _, f, _, _ in pesos) + pv + tv
    m_est = sum(f * x for _, f, x, _ in pesos) + pv * B + tv * x_a
    ph = sum(f for f, _ in fuerzas_h) + sum(f for f, _ in inercia)
    m_vuelco = sum(f * a for f, a in fuerzas_h) + sum(f * a for f, a in inercia)
    v_b, m_b = v_est + q_tal, m_est + q_tal * (x_top + (B - x_top) / 2.0)
    motivos = []
    if v_b <= 0:
        # #765: sin compresión neta en la base no hay distribución de contacto que calcular
        motivos.append("carga vertical neta en la base <= 0: levantamiento; estabilidad no evaluable (#765)")
        vol, enc = _encofrado_y_volumen(g, pesos, gamma_c)
        return ResultadoEstabilidad(False, tuple(motivos), coeficiente_activo_rankine(r.phi_deg, r.beta_deg), ph,
                                    0.0, 0.0, 0.0, math.inf, math.inf, 0.0, v_est, vol, enc, 0.0, kh, 0.0, ph)
    x_r = (m_b - m_vuelco) / v_b
    e = B / 2.0 - x_r
    # #765: la presión se calcula con |e| (el anclaje puede llevar la resultante hacia el talón). Fuera del tercio medio
    # el suelo no toma tracción: contacto parcial triangular de ancho 3·(B/2 − |e|); fuera de la base no hay equilibrio.
    if abs(e) <= B / 6.0:
        q_max, q_min = v_b / B * (1.0 + 6.0 * abs(e) / B), v_b / B * (1.0 - 6.0 * abs(e) / B)
    elif abs(e) < B / 2.0:
        q_max, q_min = 2.0 * v_b / (3.0 * (B / 2.0 - abs(e))), 0.0
    else:
        q_max, q_min = math.inf, 0.0
        lado = "hacia la punta" if e > 0 else "hacia el talón"
        motivos.append(f"resultante fuera de la base {lado} (|e| = {abs(e):.3f} m >= B/2 = {B / 2.0:.3f} m): sin equilibrio de contacto (#765)")
    q_punta = v_b / B * (1.0 + 12.0 * e * (B / 2.0 - (g.dentellon_x_efectivo + g.dentellon_ancho / 2.0)) / B**2)
    d_punta, r_pasivo = resistencia_dentellon(g, r, s, q_punta)
    resistencia = v_est * s.mu + s.c_kpa * B + d_punta + r_pasivo
    mu = (resistencia - s.c_kpa * B) / v_est
    fs_v = m_est / m_vuelco if m_vuelco > 0 else math.inf
    fs_d = resistencia / ph if ph > 0 else math.inf
    if m_vuelco < 0:
        # #765: el momento neto empuja hacia el relleno; el volcamiento alrededor de la punta no es el mecanismo y el
        # giro alrededor del talón no está modelado. No se reporta FS infinito por un signo no evaluado.
        fs_v = 0.0
        motivos.append(f"momento neto hacia el relleno ({-m_vuelco:.1f} kN·m/m, anclaje): volcamiento hacia el talón NO evaluado (#765)")
    if ph < 0:
        fs_d = 0.0
        motivos.append(f"fuerza horizontal neta hacia el relleno ({-ph:.1f} kN/m, anclaje): deslizamiento en ese sentido NO evaluado (#765)")
    if fs_v < lim["vol"] and m_vuelco >= 0:
        motivos.append(f"volcamiento {fs_v:.2f} < {lim['vol']} (H.6.9-1)")
    if fs_d < lim["des"] and ph >= 0:
        motivos.append(f"deslizamiento {fs_d:.2f} < {lim['des']} (H.6.9-1)")
    if abs(e) > lim["exc"] * B:
        lado = "hacia la punta" if e > 0 else "hacia el talón"
        motivos.append(f"excentricidad {abs(e):.3f} m {lado} > {lim['exc'] * B:.3f} m (H.6.9-1)")
    if q_max > s.q_adm_kpa * lim["q"]:
        motivos.append(f"presión máxima {q_max:.1f} kPa > {s.q_adm_kpa * lim['q']:.1f} kPa")
    if g.desplante < DESPLANTE_MIN_M:
        motivos.append(f"desplante {g.desplante:.2f} m < {DESPLANTE_MIN_M} m (H.6.7a)")
    vol, enc = _encofrado_y_volumen(g, pesos, gamma_c)
    ka = coeficiente_activo_rankine(r.phi_deg, r.beta_deg)
    return ResultadoEstabilidad(not motivos, tuple(motivos), ka, ph, 0.0, fs_v, fs_d, e, q_max, q_min, v_est, vol, enc, mu, kh, 0.0, ph)


LIM_ESTATICO = {"vol": FS_VOLCAMIENTO_MIN, "des": FS_DESLIZAMIENTO_MIN, "exc": EXCENTRICIDAD_MAX_B, "q": 1.0}
# Tabla H.6.9-1 seudoestático; la presión se compara con 2·q_adm porque F_SICP baja de 3,0 a 1,5 (Tabla H.4.7-1) si q_adm = q_ult/3 (HIPÓTESIS)
LIM_SISMICO = {"vol": 2.0, "des": 1.05, "exc": 0.25, "q": 2.0}


def _numericos(obj) -> dict:
    """Campos no textuales de un dataclass: deben ser magnitudes finitas (o None si son opcionales)."""
    return {f.name: getattr(obj, f.name) for f in fields(obj) if not isinstance(getattr(obj, f.name), str)}


def _validar_datos(g: GeometriaMuro, r: Relleno, s: SueloApoyo, **extra) -> None:
    """#764: NaN o ±inf en el suelo o en la sismicidad volvían falsas las comparaciones de incumplimiento y el muro
    salía «cumple». Se rechaza antes de calcular, con el nombre del dato."""
    g.validar()
    exigir_finitos("relleno", **_numericos(r))
    exigir_finitos("suelo de apoyo", **_numericos(s))
    exigir_finitos("muro", **extra)
    if not 0.0 <= s.eta_pasivo_dentellon <= 1.0:                # #903: es una fracción; con η > 1 se movilizaba más del 100 % del pasivo
        raise ValueError(f"eta_pasivo_dentellon = {s.eta_pasivo_dentellon:g}: es una fracción del empuje pasivo y va de 0 a 1")


def verificar_estabilidad(g: GeometriaMuro, r: Relleno, s: SueloApoyo, *, gamma_concreto: float = GAMMA_CONCRETO_KN_M3) -> ResultadoEstabilidad:
    """Verificación de estabilidad externa estática en servicio. Devuelve los factores y las razones de incumplimiento."""
    _validar_datos(g, r, s, gamma_concreto=gamma_concreto)
    ka, h, pa_s, pa_q, br_s, br_q = _empuje_estatico(g, r)
    beta = math.radians(r.beta_deg)
    pesos = _piezas(g, r, gamma_concreto)
    pv = (pa_s + pa_q) * math.sin(beta)
    res = _resolver(g, r, s, gamma_concreto, pesos, [(pa_s * math.cos(beta), br_s), (pa_q * math.cos(beta), br_q)], pv, 0.0, True, LIM_ESTATICO)
    return replace(res, empuje_kn_m=pa_s + pa_q, h_empuje_m=h)


def verificar_estabilidad_sismica(g: GeometriaMuro, r: Relleno, s: SueloApoyo, a_max_g: float, *, ratio_kst: float = 0.80,
                                  gamma_concreto: float = GAMMA_CONCRETO_KN_M3) -> ResultadoEstabilidad:
    """Seudoestático: K_ST = ratio_kst·a_max (H.5.2.5/H.6.8; 0,80 mínimo para suelos sin análisis de amplificación), empuje de Mononobe-Okabe con
    incremento dinámico a 0,6 h (Seed y Whitman), inercia kh·W de concreto y relleno del talón. Sin sobrecarga viva simultánea (HIPÓTESIS)."""
    _validar_datos(g, r, s, gamma_concreto=gamma_concreto, a_max_g=a_max_g, ratio_kst=ratio_kst)
    kh = ratio_kst * a_max_g
    ka, h, pa_s, _, br_s, _ = _empuje_estatico(g, r)
    kae = coeficiente_activo_mononobe_okabe(r.phi_deg, r.beta_deg, kh)
    if math.isinf(kae):
        return ResultadoEstabilidad(False, ("Mononobe-Okabe sin solución (φ - θ - β < 0)",), ka, math.inf, h, 0.0, 0.0, math.inf, math.inf, 0.0, 0.0, 0.0, 0.0, 0.0, kh)
    pae = 0.5 * kae * r.gamma * h * h
    d_pae = max(pae - pa_s, 0.0)
    beta = math.radians(r.beta_deg)
    pesos = _piezas(g, r, gamma_concreto)
    pv = pae * math.sin(beta)
    res = _resolver(g, r, s, gamma_concreto, pesos, [(pa_s * math.cos(beta), br_s), (d_pae * math.cos(beta), 0.6 * h)], pv, kh, False, LIM_SISMICO)
    return replace(res, empuje_kn_m=pae, h_empuje_m=h, empuje_dinamico_kn_m=d_pae)
