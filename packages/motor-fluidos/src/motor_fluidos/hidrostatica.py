"""Hidrostática y cantidad de movimiento, completando F1 (#1242): manómetros, superficies inclinadas y curvas,
flotación con metacentro, aceleración de cuerpo rígido y fuerza en codos 2D.

Verificaciones independientes (#1245), una por cálculo:
- manómetro: el recorrido inverso (de B a A) debe devolver p_A;
- superficie plana inclinada: fórmula cerrada F = (p0 + γ·hc)·A, yp = yc + I/(yc·A) contra la integral de la presión
  por franjas (Gauss–Legendre en el ancho variable de la figura);
- superficie curva circular: la integral numérica de p·n·dA contra las proyecciones en forma cerrada (Fh por la
  proyección vertical, Fv por el volumen de líquido sobre el arco, con la primitiva exacta del arco);
- flotación: GM = KB + BM − KG contra el brazo adrizante GZ de la sección escorada 1° (polígono sumergido exacto con
  el mismo volumen), que en un casco de costados verticales vale GZ = sen φ·(GM + ½·BM·tan²φ);
- aceleración rígida: el volumen de líquido después de inclinarse o girar debe ser el inicial (integral numérica);
- codo 2D: el balance de cantidad de movimiento resuelto en ejes girados al bisector, y comprobación de energía
  (p2 se obtiene de la energía con la pérdida declarada).
"""
from __future__ import annotations

import math
from typing import Literal, Optional

import numpy as np
from pydantic import Field, model_validator

from .calculos import DENSIDAD_MAX, PRESION_MAX, Entrada, PropiedadesFluido

TOL = 1e-9
PRESION_ATM_MAX = 1.1e5     # Pa: cota de la presión atmosférica; ningún vacío manométrico la supera


def _gl(n: int = 40):
    x, w = np.polynomial.legendre.leggauss(n)
    return x, w


# ───────── manómetro ─────────
class TramoManometro(Entrada):
    densidad_kg_m3: float = Field(gt=0, le=DENSIDAD_MAX)
    cambio_elevacion_m: float = Field(ge=-1000, le=1000, description="Δz del tramo al recorrer de A hacia B (+ sube)")
    descripcion: str = Field(min_length=1, max_length=80)


class SolicitudManometro(Entrada):
    referencia: Literal["absoluta", "manometrica"] = Field(
        description="De presion_a_pa y de todos los resultados. Absoluta: desde el vacío, nunca negativa (#1340)")
    presion_a_pa: float = Field(ge=-1.1e5, le=PRESION_MAX)
    tramos: tuple[TramoManometro, ...] = Field(min_length=1, max_length=20)
    gravedad_m_s2: float = Field(ge=9.7, le=9.9)
    fuente_propiedades: str = Field(min_length=3, max_length=240)


class ResultadoManometro(Entrada):
    referencia: Literal["absoluta", "manometrica"]
    presiones_pa: tuple[float, ...] = Field(description="En A y al final de cada tramo")
    presion_b_pa: float
    presion_a_recalculada_pa: float
    residuo_pa: float
    pasos: tuple[str, ...]


def resolver_manometro(s: SolicitudManometro) -> ResultadoManometro:
    g, p = s.gravedad_m_s2, s.presion_a_pa
    ps, pasos = [p], [f"Presiones {'absolutas' if s.referencia == 'absoluta' else 'manométricas'}: p_A = {p:.6g} Pa"]

    def exigir(valor: float, donde: str) -> None:
        if s.referencia == "absoluta" and valor < 0:
            raise ValueError(f"Abstención: la presión absoluta {donde} da {valor:.4g} Pa; no puede ser negativa. Revise los "
                             "datos, o declare referencia = manometrica si p_A está medida desde la atmósfera")
        if s.referencia == "manometrica" and valor < -PRESION_ATM_MAX:
            raise ValueError(f"Abstención: la presión manométrica {donde} da {valor:.4g} Pa, por debajo del vacío total")

    exigir(p, "en A")
    for t in s.tramos:
        p -= t.densidad_kg_m3 * g * t.cambio_elevacion_m
        exigir(p, f"al final de «{t.descripcion}»")
        ps.append(p)
        pasos.append(f"{t.descripcion}: p −= ρgΔz = {t.densidad_kg_m3:g}·{g:g}·{t.cambio_elevacion_m:g} → {p:.6g} Pa")
    vuelta = p
    for t in reversed(s.tramos):
        vuelta += t.densidad_kg_m3 * g * t.cambio_elevacion_m
    res = abs(vuelta - s.presion_a_pa)
    if res > TOL * max(abs(s.presion_a_pa), max(map(abs, ps)), 1.0):
        raise ValueError(f"Abstención: el recorrido inverso del manómetro no devuelve p_A ({res:.2e} Pa)")
    return ResultadoManometro(referencia=s.referencia, presiones_pa=tuple(ps), presion_b_pa=p, presion_a_recalculada_pa=vuelta, residuo_pa=res,
                              pasos=tuple(pasos))


# ───────── superficie plana inclinada ─────────
class SolicitudPlanoInclinado(Entrada):
    propiedades: PropiedadesFluido
    forma: Literal["rectangulo", "circulo", "triangulo_vertice_arriba", "triangulo_vertice_abajo"]
    ancho_m: float = Field(gt=0, le=500, description="Rectángulo y triángulo: base; círculo: diámetro")
    alto_m: Optional[float] = Field(None, gt=0, le=500, description="Rectángulo y triángulo, medido sobre el plano")
    angulo_con_horizontal_grados: float = Field(gt=0, le=90)
    distancia_borde_superior_m: float = Field(ge=0, le=5000, description="Desde la superficie libre a lo largo del plano")
    presion_superficie_pa: float = Field(ge=0, le=PRESION_MAX, description="Manométrica sobre la superficie libre")

    @model_validator(mode="after")
    def _alto(self):
        if (self.forma == "circulo") != (self.alto_m is None):
            raise ValueError("El círculo usa solo ancho_m (diámetro); las otras formas exigen alto_m")
        return self


class ResultadoPlanoInclinado(Entrada):
    area_m2: float
    distancia_centroide_m: float = Field(description="A lo largo del plano desde la superficie libre")
    profundidad_centroide_m: float
    inercia_centroidal_m4: float
    fuerza_n: float
    distancia_centro_presion_m: float
    profundidad_centro_presion_m: float
    fuerza_integrada_n: float
    distancia_centro_presion_integrada_m: float
    residuo_relativo: float
    pasos: tuple[str, ...]


def resolver_plano_inclinado(s: SolicitudPlanoInclinado) -> ResultadoPlanoInclinado:
    rho, g = s.propiedades.densidad_kg_m3, s.propiedades.gravedad_m_s2
    sen = math.sin(math.radians(s.angulo_con_horizontal_grados))
    b, y0, p0 = s.ancho_m, s.distancia_borde_superior_m, s.presion_superficie_pa
    if s.forma == "rectangulo":
        a = s.alto_m
        A, yc, I = b * a, y0 + a / 2, b * a ** 3 / 12
        ancho = lambda y: b  # noqa: E731
        L = a
    elif s.forma == "circulo":
        R = b / 2
        A, yc, I = math.pi * R * R, y0 + R, math.pi * R ** 4 / 4
        ancho = lambda y: 2 * math.sqrt(max(R * R - (y - y0 - R) ** 2, 0.0))  # noqa: E731
        L = b
    else:
        a = s.alto_m
        A, I = b * a / 2, b * a ** 3 / 36
        if s.forma == "triangulo_vertice_arriba":
            yc = y0 + 2 * a / 3
            ancho = lambda y: b * (y - y0) / a  # noqa: E731
        else:
            yc = y0 + a / 3
            ancho = lambda y: b * (1 - (y - y0) / a)  # noqa: E731
        L = a
    hc = yc * sen
    F = (p0 + rho * g * hc) * A
    yp = yc + rho * g * sen * I / F
    x, w = _gl(200 if s.forma == "circulo" else 40)
    ys = y0 + L / 2 * (x + 1)
    pr = np.array([(p0 + rho * g * y * sen) * ancho(float(y)) for y in ys]) * L / 2
    Fi = float((w * pr).sum())
    yi = float((w * pr * ys).sum()) / Fi
    res = max(abs(F - Fi) / F, abs(yp - yi) / yp)
    tol = 1e-5 if s.forma == "circulo" else 1e-9      # el ancho del círculo tiene raíz en los bordes
    if res > tol:
        raise ValueError(f"Abstención: la integral de la presión no cierra con la fórmula ({res:.2e})")
    pasos = (f"A = {A:.6g} m², yc = {yc:.6g} m (hc = yc·sen θ = {hc:.6g} m), I = {I:.6g} m⁴",
             f"F = (p0 + γhc)·A = {F:.6g} N; yp = yc + γ sen θ·I/F = {yp:.6g} m (con p0 = 0: yc + I/(yc·A))",
             f"Integral por franjas: F = {Fi:.6g} N, yp = {yi:.6g} m (residuo {res:.1e})")
    return ResultadoPlanoInclinado(area_m2=A, distancia_centroide_m=yc, profundidad_centroide_m=hc,
                                   inercia_centroidal_m4=I, fuerza_n=F, distancia_centro_presion_m=yp,
                                   profundidad_centro_presion_m=yp * sen, fuerza_integrada_n=Fi,
                                   distancia_centro_presion_integrada_m=yi, residuo_relativo=res, pasos=pasos)


# ───────── superficie curva circular ─────────
class SolicitudSuperficieCurva(Entrada):
    propiedades: PropiedadesFluido
    radio_m: float = Field(gt=0, le=200)
    ancho_m: float = Field(gt=0, le=500)
    centro_x_m: float = Field(ge=-1000, le=1000)
    centro_z_m: float = Field(ge=-1000, le=1000)
    angulo_inicial_grados: float = Field(ge=-360, le=360, description="Desde +x, antihorario")
    angulo_final_grados: float = Field(ge=-360, le=360)
    elevacion_superficie_libre_m: float = Field(ge=-1000, le=1000)
    lado_fluido: Literal["concavo", "convexo"] = Field(description="concavo: el fluido está del lado del centro")

    @model_validator(mode="after")
    def _arco(self):
        if not 0 < self.angulo_final_grados - self.angulo_inicial_grados <= 360:
            raise ValueError("El arco va de angulo_inicial a angulo_final en sentido antihorario (0 < Δ ≤ 360°)")
        top = self.centro_z_m + self.radio_m * max(math.sin(math.radians(a)) for a in np.linspace(
            self.angulo_inicial_grados, self.angulo_final_grados, 721))
        if top > self.elevacion_superficie_libre_m + 1e-9:
            raise ValueError("Parte del arco queda sobre la superficie libre: el motor exige el arco sumergido")
        return self


class ResultadoSuperficieCurva(Entrada):
    fuerza_horizontal_n: float = Field(description="+x: sobre la superficie")
    fuerza_vertical_n: float = Field(description="+z hacia arriba")
    fuerza_resultante_n: float
    angulo_resultante_grados: float
    fuerza_horizontal_proyeccion_n: float = Field(description="γ·hc·A de la proyección vertical")
    fuerza_vertical_volumen_n: float = Field(description="γ·volumen entre el arco y la superficie libre (con signo)")
    momento_respecto_centro_nm: float = Field(description="~0: la presión es radial y la resultante pasa por el centro")
    residuo_relativo: float
    pasos: tuple[str, ...]


def resolver_superficie_curva(s: SolicitudSuperficieCurva) -> ResultadoSuperficieCurva:
    rho, g = s.propiedades.densidad_kg_m3, s.propiedades.gravedad_m_s2
    R, b = s.radio_m, s.ancho_m
    a0, a1 = math.radians(s.angulo_inicial_grados), math.radians(s.angulo_final_grados)
    x, w = _gl(80)
    ts = (a1 - a0) / 2 * (x + 1) + a0
    jac = (a1 - a0) / 2 * R
    signo = 1.0 if s.lado_fluido == "concavo" else -1.0      # fuerza sobre la superficie: hacia fuera del fluido
    Fx = Fz = Mc = 0.0
    for t, wi in zip(ts, w):
        px, pz = s.centro_x_m + R * math.cos(t), s.centro_z_m + R * math.sin(t)
        p = rho * g * (s.elevacion_superficie_libre_m - pz)
        n = np.array([math.cos(t), math.sin(t)]) * signo          # empuja hacia fuera del centro si es cóncavo
        dF = p * n * b * jac * wi
        Fx += dF[0]; Fz += dF[1]
        Mc += (px - s.centro_x_m) * dF[1] - (pz - s.centro_z_m) * dF[0]
    # Camino independiente, en forma cerrada: Fh = ±γb∫h dz (proyección vertical), Fv = ∓γb∫h dx (volumen sobre el arco)
    zs, cx, cz = s.elevacion_superficie_libre_m, s.centro_x_m, s.centro_z_m
    za, zb = cz + R * math.sin(a0), cz + R * math.sin(a1)
    xa, xb = cx + R * math.cos(a0), cx + R * math.cos(a1)
    int_h_dz = zs * (zb - za) - (zb * zb - za * za) / 2
    prim = lambda th: cz * R * math.cos(th) - R * R * (th / 2 - math.sin(2 * th) / 4)  # noqa: E731  ∫z dx
    int_h_dx = zs * (xb - xa) - (prim(a1) - prim(a0))
    Fh = signo * rho * g * b * int_h_dz
    Fv = -signo * rho * g * b * int_h_dx
    escala = max(math.hypot(Fx, Fz), 1e-9)
    res = max(abs(Fh - Fx) / escala, abs(Fv - Fz) / escala)
    if res > 1e-9:
        raise ValueError(f"Abstención: la integral de la presión no cierra con las proyecciones en forma cerrada ({res:.2e})")
    F = math.hypot(Fx, Fz)
    pasos = (f"Integral de p·n·dA sobre el arco: Fx = {Fx:.6g} N, Fz = {Fz:.6g} N, |F| = {F:.6g} N",
             f"Forma cerrada: Fh = γb∫h dz = {Fh:.6g} N (proyección vertical), Fv = γb∫h dx = {Fv:.6g} N (volumen "
             f"sobre el arco); residuo {res:.1e}",
             "La resultante pasa por el centro del arco (presión radial).")
    return ResultadoSuperficieCurva(fuerza_horizontal_n=Fx, fuerza_vertical_n=Fz, fuerza_resultante_n=F,
                                    angulo_resultante_grados=math.degrees(math.atan2(Fz, Fx)),
                                    fuerza_horizontal_proyeccion_n=Fh, fuerza_vertical_volumen_n=Fv,
                                    momento_respecto_centro_nm=Mc, residuo_relativo=res, pasos=pasos)


# ───────── flotación y estabilidad ─────────
class SolicitudFlotacion(Entrada):
    propiedades: PropiedadesFluido
    eslora_m: float = Field(gt=0, le=500, description="Longitud del cajón (perpendicular a la sección escorada)")
    manga_m: float = Field(gt=0, le=200, description="Ancho de la sección que se escora")
    puntal_m: float = Field(gt=0, le=100, description="Altura del cajón")
    peso_n: float = Field(gt=0, le=1e10)
    altura_centro_gravedad_m: float = Field(ge=0, le=200, description="KG: obligatoria (sin ella no hay estabilidad)")


class ResultadoFlotacion(Entrada):
    calado_m: float
    francobordo_m: float
    kb_m: float
    bm_m: float
    gm_m: float
    estable: bool
    brazo_adrizante_1grado_m: float = Field(description="GZ de la sección escorada 1°, geometría exacta")
    gm_desde_gz_m: float = Field(description="GZ/sen 1° − ½·BM·tan² 1° (costados verticales)")
    residuo_relativo: float
    pasos: tuple[str, ...]


def _sumergido(B: float, H: float, d0: float, phi: float):
    """Polígono de la sección rectangular (−B/2..B/2, 0..H) bajo la flotación girada φ con el mismo área B·d0.
    Devuelve el centroide (x, z) en ejes del casco."""
    rect = [(-B / 2, 0.0), (B / 2, 0.0), (B / 2, H), (-B / 2, H)]
    t = math.tan(phi)

    def recorte(c):
        out = []
        f = lambda p: p[1] - (c + p[0] * t)  # noqa: E731   ≤ 0 sumergido
        for i in range(len(rect)):
            p, q = rect[i], rect[(i + 1) % len(rect)]
            fp, fq = f(p), f(q)
            if fp <= 0:
                out.append(p)
            if fp * fq < 0:
                s = fp / (fp - fq)
                out.append((p[0] + s * (q[0] - p[0]), p[1] + s * (q[1] - p[1])))
        return out

    def area_cent(poly):
        A = cx = cz = 0.0
        for i in range(len(poly)):
            (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % len(poly)]
            cr = x1 * z2 - x2 * z1
            A += cr; cx += (x1 + x2) * cr; cz += (z1 + z2) * cr
        A /= 2
        return A, cx / (6 * A), cz / (6 * A)

    lo, hi = -H - B, H + B
    for _ in range(200):
        c = (lo + hi) / 2
        A, _, _ = area_cent(recorte(c)) if len(recorte(c)) >= 3 else (0.0, 0, 0)
        if A < B * d0:
            lo = c
        else:
            hi = c
    return area_cent(recorte((lo + hi) / 2))[1:]


def resolver_flotacion(s: SolicitudFlotacion) -> ResultadoFlotacion:
    gamma = s.propiedades.densidad_kg_m3 * s.propiedades.gravedad_m_s2
    L, B, H = s.eslora_m, s.manga_m, s.puntal_m
    d = s.peso_n / (gamma * L * B)
    if d >= H:
        raise ValueError(f"Abstención: el cajón se hunde (calado {d:.4g} m ≥ puntal {H:g} m)")
    KB, BM = d / 2, B * B / (12 * d)
    GM = KB + BM - s.altura_centro_gravedad_m
    phi = math.radians(1.0)
    if d + B / 2 * math.tan(phi) >= H or d - B / 2 * math.tan(phi) <= 0:
        raise ValueError("Abstención: con 1° de escora la cubierta o el fondo cortan la flotación; la fórmula de "
                         "estabilidad inicial no aplica")
    bx, bz = _sumergido(B, H, d, phi)
    # GZ: brazo horizontal (en ejes de la Tierra) entre el empuje y el peso; G en (0, KG) del casco
    gx, gz = 0.0, s.altura_centro_gravedad_m
    c, sn = math.cos(phi), math.sin(phi)
    GZ = (bx - gx) * c + (bz - gz) * sn
    gm_gz = GZ / sn - BM * math.tan(phi) ** 2 / 2          # costados verticales: GZ = sen φ (GM + ½ BM tan² φ)
    res = abs(gm_gz - GM) / max(abs(GM), BM, 1e-9)
    if res > 1e-8:
        raise ValueError(f"Abstención: GM por fórmula no coincide con el brazo adrizante a 1° ({res:.2e})")
    pasos = (f"Calado d = W/(γ·L·B) = {d:.5g} m; KB = d/2 = {KB:.5g} m",
             f"BM = I/V = B²/(12d) = {BM:.5g} m; GM = KB + BM − KG = {GM:.5g} m → {'estable' if GM > 0 else 'INESTABLE'}",
             f"Escora de 1° con la sección exacta: GZ = {GZ:.5g} m; GZ/sen φ − ½BM tan²φ = {gm_gz:.5g} m (residuo {res:.1e})")
    return ResultadoFlotacion(calado_m=d, francobordo_m=H - d, kb_m=KB, bm_m=BM, gm_m=GM, estable=GM > 0,
                              brazo_adrizante_1grado_m=GZ, gm_desde_gz_m=gm_gz, residuo_relativo=res, pasos=pasos)


# ───────── aceleración de cuerpo rígido ─────────
class SolicitudAceleracion(Entrada):
    propiedades: PropiedadesFluido
    tipo: Literal["lineal", "rotacion"]
    profundidad_inicial_m: float = Field(gt=0, le=100)
    altura_tanque_m: float = Field(gt=0, le=200)
    largo_m: Optional[float] = Field(None, gt=0, le=200, description="Lineal: longitud en la dirección de ax")
    aceleracion_horizontal_m_s2: Optional[float] = Field(None, ge=-50, le=50)
    aceleracion_vertical_m_s2: Optional[float] = Field(None, ge=-9, le=50, description="+ hacia arriba")
    radio_m: Optional[float] = Field(None, gt=0, le=100, description="Rotación: tanque cilíndrico")
    velocidad_angular_rad_s: Optional[float] = Field(None, gt=0, le=500)

    @model_validator(mode="after")
    def _datos(self):
        lin = (self.largo_m, self.aceleracion_horizontal_m_s2, self.aceleracion_vertical_m_s2)
        rot = (self.radio_m, self.velocidad_angular_rad_s)
        if self.tipo == "lineal" and (None in lin or any(x is not None for x in rot)):
            raise ValueError("Lineal: largo_m, aceleracion_horizontal y aceleracion_vertical, sin datos de rotación")
        if self.tipo == "rotacion" and (None in rot or any(x is not None for x in lin)):
            raise ValueError("Rotación: radio_m y velocidad_angular, sin datos de aceleración lineal")
        if self.profundidad_inicial_m >= self.altura_tanque_m:
            raise ValueError("La profundidad inicial debe ser menor que la altura del tanque")
        return self


class ResultadoAceleracion(Entrada):
    pendiente_superficie: Optional[float] = Field(None, description="Lineal: dz/dx = −ax/(g + az)")
    nivel_maximo_m: float
    nivel_minimo_m: float
    presion_maxima_fondo_pa: float
    derrama: bool
    fondo_descubierto: bool
    volumen_inicial_m3_por_m: float = Field(description="Por metro de ancho (lineal) o volumen total (rotación)")
    volumen_final_m3_por_m: float
    residuo_volumen: float
    pasos: tuple[str, ...]


def resolver_aceleracion(s: SolicitudAceleracion) -> ResultadoAceleracion:
    rho, g = s.propiedades.densidad_kg_m3, s.propiedades.gravedad_m_s2
    h0, Ht = s.profundidad_inicial_m, s.altura_tanque_m
    x, w = _gl(60)
    if s.tipo == "lineal":
        L, ax, az = s.largo_m, s.aceleracion_horizontal_m_s2, s.aceleracion_vertical_m_s2
        m = -ax / (g + az)
        nivel = lambda xx: h0 + m * (xx - L / 2)  # noqa: E731   gira alrededor del centro
        hmax, hmin = max(nivel(0), nivel(L)), min(nivel(0), nivel(L))
        if hmin < 0:
            raise ValueError("Abstención: el fondo se descubre; la superficie libre ya no gira alrededor del centro "
                             "(caso no modelado)")
        xs = L / 2 * (x + 1)
        v0, v1 = h0 * L, float((w * np.array([nivel(float(q)) for q in xs])).sum() * L / 2)
        pmax = rho * (g + az) * hmax
        pasos = (f"tan θ = ax/(g + az) = {abs(m):.5g}; la superficie gira alrededor del centro del tanque",
                 f"Niveles {hmin:.5g} y {hmax:.5g} m; p_fondo,máx = ρ(g + az)·h_máx = {pmax:.6g} Pa")
        pend = m
    else:
        R, om = s.radio_m, s.velocidad_angular_rad_s
        ele = om * om * R * R / (2 * g)                   # z(R) − z(0)
        z0 = h0 - ele / 2                                  # vértice del paraboloide (volumen conservado)
        hmax, hmin = z0 + ele, z0
        if hmin < 0:
            raise ValueError("Abstención: el vértice del paraboloide toca el fondo (caso no modelado)")
        rs = R / 2 * (x + 1)
        v0 = math.pi * R * R * h0
        v1 = float((w * np.array([2 * math.pi * r * (z0 + om * om * r * r / (2 * g)) for r in rs])).sum() * R / 2)
        pmax = rho * g * hmax
        pasos = (f"z(r) = z0 + ω²r²/(2g); subida en el borde − centro = ω²R²/(2g) = {ele:.5g} m",
                 f"Vértice z0 = h0 − ω²R²/(4g) = {z0:.5g} m; borde {hmax:.5g} m; p_fondo,borde = {pmax:.6g} Pa")
        pend = None
    res = abs(v1 - v0) / v0
    if res > 1e-9:
        raise ValueError(f"Abstención: el volumen no se conserva ({res:.2e})")
    pasos = pasos + (f"Volumen inicial {v0:.6g}, final {v1:.6g} (residuo {res:.1e})",)
    return ResultadoAceleracion(pendiente_superficie=pend, nivel_maximo_m=hmax, nivel_minimo_m=hmin,
                                presion_maxima_fondo_pa=pmax, derrama=hmax > Ht, fondo_descubierto=False,
                                volumen_inicial_m3_por_m=v0, volumen_final_m3_por_m=v1, residuo_volumen=res,
                                pasos=pasos)


# ───────── codo 2D ─────────
class SolicitudCodo(Entrada):
    propiedades: PropiedadesFluido
    caudal_m3_s: float = Field(gt=0, le=1000)
    diametro_entrada_m: float = Field(gt=0, le=20)
    diametro_salida_m: float = Field(gt=0, le=20)
    presion_entrada_pa: float = Field(ge=-1e5, le=PRESION_MAX, description="Manométrica")
    angulo_desvio_grados: float = Field(ge=0, le=180, description="Del flujo entre entrada (+x) y salida")
    perdida_carga_m: float = Field(ge=0, le=100, description="h_L del codo, declarada")
    diferencia_elevacion_m: float = Field(0, ge=-20, le=20, description="z2 − z1 (codo en plano vertical); 0 en planta")
    peso_fluido_y_codo_n: float = Field(0, ge=0, le=1e9, description="Solo si el codo está en un plano vertical")


class ResultadoCodo(Entrada):
    velocidad_entrada_m_s: float
    velocidad_salida_m_s: float
    presion_salida_pa: float
    fuerza_anclaje_x_n: float = Field(description="Del anclaje sobre el codo")
    fuerza_anclaje_y_n: float
    fuerza_anclaje_n: float
    residuo_ejes_girados: float
    pasos: tuple[str, ...]


def resolver_codo(s: SolicitudCodo) -> ResultadoCodo:
    rho, g = s.propiedades.densidad_kg_m3, s.propiedades.gravedad_m_s2
    Q = s.caudal_m3_s
    A1, A2 = math.pi * s.diametro_entrada_m ** 2 / 4, math.pi * s.diametro_salida_m ** 2 / 4
    V1, V2 = Q / A1, Q / A2
    p1 = s.presion_entrada_pa
    p2 = p1 + rho * (V1 * V1 - V2 * V2) / 2 - rho * g * (s.diferencia_elevacion_m + s.perdida_carga_m)
    th = math.radians(s.angulo_desvio_grados)
    e1, e2 = np.array([1.0, 0.0]), np.array([math.cos(th), math.sin(th)])
    m = rho * Q
    W = np.array([0.0, -s.peso_fluido_y_codo_n])

    # ΣF = ṁ(V2 − V1): p1A1·e1 − p2A2·e2 + W + R = ṁ(V2e2 − V1e1)
    R = m * (V2 * e2 - V1 * e1) - p1 * A1 * e1 + p2 * A2 * e2 - W
    # ejes girados al bisector: rotar todo, resolver, rotar de vuelta
    b = th / 2
    Rm = np.array([[math.cos(b), math.sin(b)], [-math.sin(b), math.cos(b)]])
    e1r, e2r, Wr = Rm @ e1, Rm @ e2, Rm @ W
    Rr = m * (V2 * e2r - V1 * e1r) - p1 * A1 * e1r + p2 * A2 * e2r - Wr
    R2 = Rm.T @ Rr
    res = float(np.abs(R2 - R).max()) / max(float(np.abs(R).max()), 1.0)
    if res > 1e-9:
        raise ValueError(f"Abstención: el balance de cantidad de movimiento no cierra en ejes girados ({res:.2e})")
    pasos = (f"V1 = Q/A1 = {V1:.5g} m/s, V2 = Q/A2 = {V2:.5g} m/s",
             f"Energía: p2 = p1 + ρ(V1² − V2²)/2 − ρg(Δz + hL) = {p2:.6g} Pa",
             f"ΣF = ṁ(V2 − V1): Rx = {R[0]:.6g} N, Ry = {R[1]:.6g} N, |R| = {math.hypot(*R):.6g} N",
             f"Mismo balance en ejes girados {math.degrees(b):.4g}°: residuo {res:.1e}")
    return ResultadoCodo(velocidad_entrada_m_s=V1, velocidad_salida_m_s=V2, presion_salida_pa=p2,
                         fuerza_anclaje_x_n=float(R[0]), fuerza_anclaje_y_n=float(R[1]),
                         fuerza_anclaje_n=float(math.hypot(*R)), residuo_ejes_girados=res, pasos=pasos)
