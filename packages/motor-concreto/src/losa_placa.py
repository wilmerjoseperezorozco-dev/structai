"""Losa maciza con aberturas, sobre vigas, muros o columnas: análisis de C.13.4.1 por elementos finitos y regla rápida de C.13.4.2.

La regla rápida solo vale sin vigas y con aberturas pequeñas; en lo demás la norma pide un análisis, y eso hace `losa_placa`.
Refs #1591, #1593.
"""
from __future__ import annotations

import itertools
import math
from typing import List, Literal, Optional, Tuple

import numpy as np
from pydantic import Field, model_validator

from . import flecha_losa as fl
from . import losas_comunes as lc
from . import placa_mef as pm
from . import schemas_salida as sal
from .losa_dos_direcciones import Segmento, _largo, centroide, gamma_v, jc_segmentos, vc_punzonamiento_mpa
from .losa_maciza import cuantia_retraccion

ANCHO_PROMEDIO_M = 1.0             # los picos de una esquina o una columna se reparten en 1 m (criterio del motor)
MALLA = 45                         # elementos en el lado mayor


class ApoyoLineal(lc.Entrada):
    x0_m: float = Field(..., ge=0, le=60)
    y0_m: float = Field(..., ge=0, le=60)
    x1_m: float = Field(..., ge=0, le=60)
    y1_m: float = Field(..., ge=0, le=60)

    @model_validator(mode="after")
    def _paralelo(self):
        dx, dy = self.x1_m - self.x0_m, self.y1_m - self.y0_m
        if min(dx, dy) != 0 or max(dx, dy) <= 0:
            raise ValueError("Cada viga o muro va paralelo a x o a y, del punto menor al mayor.")
        return self


class ColumnaPlaca(lc.Entrada):
    x_m: float = Field(..., ge=0, le=60, description="Centro")
    y_m: float = Field(..., ge=0, le=60)
    lado_x_mm: float = Field(..., ge=200, le=2000)
    lado_y_mm: float = Field(..., ge=200, le=2000)


class Abertura(lc.Entrada):
    x0_m: float = Field(..., ge=0, le=60)
    y0_m: float = Field(..., ge=0, le=60)
    ancho_x_m: float = Field(..., ge=0.05, le=20)
    ancho_y_m: float = Field(..., ge=0.05, le=20)


class SolicitudLosaPlaca(lc.Entrada):
    largo_x_m: float = Field(..., ge=1, le=60)
    largo_y_m: float = Field(..., ge=1, le=60)
    espesor_mm: float = Field(..., ge=80, le=600)
    apoyos: List[ApoyoLineal] = Field(..., max_length=40, description="Vigas rígidas o muros; lista vacía si la losa va solo sobre columnas")
    columnas: List[ColumnaPlaca] = Field(..., max_length=40, description="Columnas sin viga; lista vacía si no hay")
    altura_columnas_m: float = Field(..., ge=1, le=12, description="Entrepiso; sin columnas no influye")
    aberturas: List[Abertura] = Field(..., max_length=20)
    carga_muerta_kn_m2: float = Field(..., gt=0, le=60, description="De servicio, CON el peso propio")
    carga_viva_kn_m2: float = Field(..., gt=0, le=50)
    fraccion_viva_permanente: float = Field(..., ge=0, le=1)
    elementos_apoyados: Literal["no_fragiles", "fragiles"] = Field(..., description="Tabiques y acabados sobre la losa")
    luz_para_flecha_m: float = Field(..., ge=1, le=20, description="Luz con la que se compara la flecha: la del paño mayor")
    fc_mpa: float = Field(..., ge=21, le=56)
    fy_mpa: float = Field(..., ge=240, le=550)
    recubrimiento_a_centro_barra_mm: float = Field(..., ge=15, le=100, description="Hasta el centro de la capa más metida: las barras van cruzadas")

    @model_validator(mode="after")
    def _coherencia(self):
        if not self.apoyos and len(self.columnas) < 3:
            raise ValueError("Hacen falta apoyos lineales o al menos 3 columnas.")
        if self.recubrimiento_a_centro_barra_mm > 0.4 * self.espesor_mm:
            raise ValueError("El centro de la barra queda muy adentro para este espesor: revise el recubrimiento.")
        pp = lc.GAMMA * self.espesor_mm / 1000
        if self.carga_muerta_kn_m2 < pp - 1e-6:
            raise ValueError(f"La carga muerta es menor que el peso propio de la losa ({pp:.2f} kN/m²).")
        lx, ly, t = self.largo_x_m, self.largo_y_m, 1e-9
        for a in self.apoyos:
            if a.x1_m > lx + t or a.y1_m > ly + t:
                raise ValueError("Un apoyo se sale de la losa.")
        cols, huecos = _rect_columnas(self), _rect_aberturas(self)
        for c in cols:
            if c[0] < -t or c[1] < -t or c[2] > lx + t or c[3] > ly + t:
                raise ValueError("Una columna se sale de la losa: en el borde, su cara coincide con él.")
        for r in huecos:
            if r[2] > lx + t or r[3] > ly + t:
                raise ValueError("Una abertura se sale de la losa.")
            if any(_cruza(r, c) for c in cols):
                raise ValueError("Una abertura corta una columna.")
        for a, b in itertools.combinations(huecos, 2):
            if _cruza(a, b):
                raise ValueError("Dos aberturas se superponen: declárelas como una.")
        for a in self.apoyos:
            medio = ((a.x0_m + a.x1_m) / 2, (a.y0_m + a.y1_m) / 2)
            if any(max(a.x0_m, r[0]) < min(a.x1_m, r[2]) - t and r[1] + t < medio[1] < r[3] - t
                   or max(a.y0_m, r[1]) < min(a.y1_m, r[3]) - t and r[0] + t < medio[0] < r[2] - t for r in huecos):
                raise ValueError("Una abertura corta una viga o muro: parta el apoyo en dos.")
        if sum((r[2] - r[0]) * (r[3] - r[1]) for r in huecos) > 0.5 * lx * ly:
            raise ValueError("Las aberturas ocupan más de la mitad de la losa: modele por separado las franjas que quedan.")
        return self


class RefuerzoZona(sal._Valor):
    cara: Literal["abajo", "arriba"]
    barras_paralelas_a: Literal["x", "y"]
    mu_kn_m_m: float = Field(description="Con la torsión incluida (Wood–Armer), promedio en 1 m")
    x_m: float
    y_m: float
    as_mm2_m: Optional[float] = Field(None, description="Nulo si el espesor no alcanza")
    gobierna_minimo: bool


class BordeAbertura(sal._Valor):
    abertura: int
    as_interrumpida_x_mm2: float = Field(description="Barras paralelas a x que corta la abertura, abajo, con el refuerzo máximo de la losa")
    as_interrumpida_y_mm2: float
    a_cada_lado_x_mm2: float = Field(description="Mitad arriba y mitad abajo de la abertura, paralelas a x")
    a_cada_lado_y_mm2: float
    momento_maximo_junto_al_borde_kn_m_m: float


class Punzonamiento(sal._Valor):
    columna: int
    reaccion_kn: float
    perimetro_mm: float
    perimetro_efectivo_mm: float = Field(description="Sin la parte que tapan las aberturas vistas desde la columna (C.11.11.6.1)")
    vu_mpa: float = Field(description="Con el momento que pasa a la columna")
    phi_vc_mpa: float
    cumple: bool


class ValorLosaPlaca(sal._Valor):
    factible_resistencia: bool = Field(description="Flexión y punzonamiento; no incluye la flecha ni el cortante en una dirección")
    motivos_no_factible: List[str]
    estado_flecha: Literal["cumple", "no_cumple", "pendiente"]
    flecha_sin_fisurar_mm: float = Field(description="Inmediata, D + L")
    flecha_despues_de_tabiques_min_mm: float = Field(description="Diferida más viva, sección sin fisurar")
    flecha_despues_de_tabiques_max_mm: float = Field(description="Diferida más viva, toda la losa tan fisurada como la sección más cargada; igual a la mínima si ninguna se fisura")
    limite_flecha_mm: float
    refuerzo: List[RefuerzoZona]
    aumento_por_aberturas: float = Field(description="Momento máximo abajo con aberturas entre el de la misma losa sin ellas")
    bordes: List[BordeAbertura]
    punzonamiento: List[Punzonamiento]
    reaccion_apoyos_kn: List[float]
    cambio_al_refinar_porcentaje: float = Field(description="Diferencia de la flecha entre dos mallas: error numérico")
    elementos: int


class ResultadoLosaPlaca(sal.ResultadoMotor):
    valor: ValorLosaPlaca


def _rect_columnas(s) -> List[pm.Rect]:
    return [(c.x_m - c.lado_x_mm / 2000, c.y_m - c.lado_y_mm / 2000, c.x_m + c.lado_x_mm / 2000, c.y_m + c.lado_y_mm / 2000) for c in s.columnas]


def _rect_aberturas(s) -> List[pm.Rect]:
    return [(a.x0_m, a.y0_m, a.x0_m + a.ancho_x_m, a.y0_m + a.ancho_y_m) for a in s.aberturas]


def _cruza(a: pm.Rect, b: pm.Rect) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > 1e-9 and min(a[3], b[3]) - max(a[1], b[1]) > 1e-9


def quitar_sombra(seg: List[Segmento], huecos_mm: List[pm.Rect], n: int = 2000) -> List[Segmento]:
    """C.11.11.6.1: quita del perímetro lo que queda entre las tangentes trazadas desde el centro de la columna (0, 0) a cada abertura."""
    sectores = []
    for x0, y0, x1, y1 in huecos_mm:
        eje = math.atan2((y0 + y1) / 2, (x0 + x1) / 2)
        dif = [math.remainder(math.atan2(y, x) - eje, math.tau) for x in (x0, x1) for y in (y0, y1)]
        sectores.append((eje, min(dif), max(dif)))
    out: List[Segmento] = []
    for (ax, ay), (bx, by) in seg:
        t = np.linspace(0, 1, n + 1)
        ang = np.arctan2(ay + (by - ay) * (t[1:] + t[:-1]) / 2, ax + (bx - ax) * (t[1:] + t[:-1]) / 2)
        ok = np.ones(n, bool)
        for eje, lo, hi in sectores:
            r = np.remainder(ang - eje + math.pi, math.tau) - math.pi
            ok &= (r < lo) | (r > hi)
        i = 0
        while i < n:
            if ok[i]:
                j = i
                while j < n and ok[j]:
                    j += 1
                out.append(((ax + (bx - ax) * float(t[i]), ay + (by - ay) * float(t[i])), (ax + (bx - ax) * float(t[j]), ay + (by - ay) * float(t[j]))))
                i = j
            else:
                i += 1
    return out


def _perimetros(c1: float, c2: float, d: float, dist: Tuple[float, float, float, float]):
    """Secciones críticas posibles a d/2, en mm desde el centro: cerrada o abierta hacia los bordes libres. dist: izq, der, inf, sup."""
    hx, hy = (c1 + d) / 2, (c2 + d) / 2
    op = [((False,) if dist[k] > hh + 4 * d else (True,) if dist[k] <= hh else (False, True)) for k, hh in enumerate((hx, hx, hy, hy))]
    for ab in itertools.product(*op):
        x0, x1 = -(dist[0] if ab[0] else hx), dist[1] if ab[1] else hx
        y0, y1 = -(dist[2] if ab[2] else hy), dist[3] if ab[3] else hy
        lados = [((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)), ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))]
        seg = [q for q, a in zip(lados, ab) if not a]
        if seg:
            yield seg, sum(ab), (x0, y0, x1, y1)


def punzonar(c1: float, c2: float, d: float, fc: float, n_kn: float, mx: float, my: float, qu: float, dist, huecos_mm) -> Tuple[float, float, float, float]:
    """(bo, bo efectivo, vu, φvc) del perímetro más exigido. mx, my: momentos ∫p·x y ∫p·y que toma la columna (kN·m)."""
    peor = None
    for seg, abiertos, caja in _perimetros(c1, c2, d, dist):
        bo = sum(map(_largo, seg))
        ef = quitar_sombra(seg, huecos_mm)
        be = sum(map(_largo, ef))
        if be < 0.05 * bo:
            return bo, be, math.inf, 0.0
        v = max(n_kn - qu * (caja[2] - caja[0]) * (caja[3] - caja[1]) / 1e6, 0.0)
        gx, gy = centroide(ef)
        jx, jy = jc_segmentos(ef, d, "x"), jc_segmentos(ef, d, "y")
        b1, b2 = caja[2] - caja[0], caja[3] - caja[1]
        ux, uy = gamma_v(b1, b2) * (mx * 1e6 - v * 1e3 * gx), gamma_v(b2, b1) * (my * 1e6 - v * 1e3 * gy)
        vu = max(v * 1e3 / (be * d) + ux * (x - gx) / jx + uy * (y - gy) / jy for t in ef for x, y in t)
        tipo = ("interior", "borde", "esquina")[min(abiertos, 2)]
        phi = lc.PHI_CORTANTE * vc_punzonamiento_mpa(fc, c1, c2, be, d, tipo)[0]
        if peor is None or vu / phi > peor[2] / peor[3]:
            peor = (bo, be, vu, phi)
    if peor is None:
        raise ValueError("Una columna no tiene losa alrededor.")
    return peor


def losa_placa(s: SolicitudLosaPlaca) -> ResultadoLosaPlaca:
    h = s.espesor_mm / 1000
    ec = 4700 * math.sqrt(s.fc_mpa)
    D, nu = ec * 1000 * h ** 3 / 12 / (1 - 0.2 ** 2), 0.2
    cols, huecos = _rect_columnas(s), _rect_aberturas(s)
    apo = [(a.x0_m, a.y0_m, a.x1_m, a.y1_m) for a in s.apoyos]
    k = ec * 1000 / s.altura_columnas_m
    qu = max(1.4 * s.carga_muerta_kn_m2, 1.2 * s.carga_muerta_kn_m2 + 1.6 * s.carga_viva_kn_m2)
    paso = max(s.largo_x_m, s.largo_y_m) / MALLA

    def modelo(aber, tam):
        return pm.resolver(s.largo_x_m, s.largo_y_m, D, nu, 1.0, apo, cols, k, aber, tam)       # lineal: carga unitaria
    try:
        r, grueso = modelo(huecos, paso), modelo(huecos, 2 * paso)
        base = modelo([], paso) if huecos else r
    except RuntimeError as e:                                    # matriz singular
        raise ValueError("La losa no está bien apoyada: puede girar o caer. Agregue apoyos.") from e
    wmax = float(np.nanmax(np.abs(r.w)))
    if r.residuo > 1e-6 or wmax > 1:                              # 1 m por kN/m²: mecanismo
        raise ValueError("La losa no está bien apoyada: puede girar o caer. Agregue apoyos.")
    cambio = 100 * abs(float(np.nanmax(np.abs(grueso.w))) / wmax - 1)
    CX, CY = np.meshgrid((r.xs[1:] + r.xs[:-1]) / 2, (r.ys[1:] + r.ys[:-1]) / 2, indexing="ij")
    fuera = ~np.isnan(r.m[0])
    for c in cols:                                               # la sección crítica es la cara de la columna
        fuera &= ~((CX > c[0]) & (CX < c[2]) & (CY > c[1]) & (CY < c[3]))

    def campos(res):
        bx, by, tx, ty = pm.wood_armer(res.m)
        return [("abajo", "x", pm.promedio_en_franja(bx, res.ys, ANCHO_PROMEDIO_M)), ("abajo", "y", pm.promedio_en_franja(by.T, res.xs, ANCHO_PROMEDIO_M).T),
                ("arriba", "x", pm.promedio_en_franja(tx, res.ys, ANCHO_PROMEDIO_M)), ("arriba", "y", pm.promedio_en_franja(ty.T, res.xs, ANCHO_PROMEDIO_M).T)]
    cs = campos(r)
    motivos: List[str] = []
    refuerzo: List[RefuerzoZona] = []
    d_min = s.espesor_mm - s.recubrimiento_a_centro_barra_mm
    as_min = cuantia_retraccion(s.fy_mpa) * 1000 * s.espesor_mm
    for cara, eje, m in cs:
        z = np.where(fuera, m, -1.0)
        i, j = np.unravel_index(int(np.argmax(z)), z.shape)
        mu = qu * float(z[i, j])
        req = lc.as_requerida(mu, d_min, 1000, s.espesor_mm, 1000, s.fc_mpa, s.fy_mpa) if mu > 0 else 0.0
        if req is None:
            motivos.append(f"Flexión {cara}, barras en {eje}: el espesor no alcanza para {mu:.1f} kN·m/m.")
        refuerzo.append(RefuerzoZona(cara=cara, barras_paralelas_a=eje, mu_kn_m_m=mu, x_m=float(CX[i, j]), y_m=float(CY[i, j]),
                                     as_mm2_m=None if req is None else max(req, as_min), gobierna_minimo=req is not None and req < as_min))
    ab = {z.barras_paralelas_a: z.as_mm2_m or 0.0 for z in refuerzo if z.cara == "abajo"}
    bordes = []
    for n, o in enumerate(huecos):
        cerca = fuera & (CX > o[0] - 0.5) & (CX < o[2] + 0.5) & (CY > o[1] - 0.5) & (CY < o[3] + 0.5)
        ix, iy = ab["x"] * (o[3] - o[1]), ab["y"] * (o[2] - o[0])
        bordes.append(BordeAbertura(abertura=n + 1, as_interrumpida_x_mm2=ix, as_interrumpida_y_mm2=iy, a_cada_lado_x_mm2=ix / 2, a_cada_lado_y_mm2=iy / 2,
                                    momento_maximo_junto_al_borde_kn_m_m=qu * max(float(m[cerca].max()) for _, _, m in cs) if cerca.any() else 0.0))
    maximo_abajo = [max(float(np.nanmax(m)) for c, _, m in campos(x) if c == "abajo") for x in (r, base)]
    punz = []
    for n, (c, (N, mx, my)) in enumerate(zip(cols, r.columnas)):
        xc, yc = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        if any(a[0] - 1e-9 <= c[2] and a[2] + 1e-9 >= c[0] and a[1] - 1e-9 <= c[3] and a[3] + 1e-9 >= c[1] for a in apo):
            continue                                             # sobre una viga o muro: no punzona la losa sola
        rel = [((o[0] - xc) * 1000, (o[1] - yc) * 1000, (o[2] - xc) * 1000, (o[3] - yc) * 1000) for o in huecos]
        dist = (xc * 1000, (s.largo_x_m - xc) * 1000, yc * 1000, (s.largo_y_m - yc) * 1000)
        bo, be, vu, phi = punzonar((c[2] - c[0]) * 1000, (c[3] - c[1]) * 1000, d_min, s.fc_mpa, qu * N, qu * mx, qu * my, qu, dist, rel)
        if not math.isfinite(vu):
            raise ValueError(f"Columna {n + 1}: las aberturas la rodean y no queda perímetro para el cortante.")
        ok = vu <= phi + 1e-9
        punz.append(Punzonamiento(columna=n + 1, reaccion_kn=qu * N, perimetro_mm=bo, perimetro_efectivo_mm=be, vu_mpa=vu, phi_vc_mpa=phi, cumple=ok))
        if not ok:
            motivos.append(f"Columna {n + 1}: punzonamiento {vu:.2f} MPa, mayor que {phi:.2f} MPa. Aleje la abertura, engrose la losa o use capitel.")
    # Flecha entre dos cotas: toda la losa sin fisurar, y toda con la inercia efectiva (C.9-8) del momento de servicio más alto
    as_pos = min((z.as_mm2_m for z in refuerzo if z.as_mm2_m), default=as_min)
    ig = 1000 * s.espesor_mm ** 3 / 12
    icr = fl.inercia_fisurada(as_pos, d_min, 1000, s.espesor_mm, 1000, fl.ES / ec)
    ma = max(z.mu_kn_m_m for z in refuerzo) / qu * (s.carga_muerta_kn_m2 + s.carga_viva_kn_m2)
    mcr = 0.62 * math.sqrt(s.fc_mpa) * ig / (s.espesor_mm / 2) / 1e6
    perm = s.carga_muerta_kn_m2 + s.fraccion_viva_permanente * s.carga_viva_kn_m2
    f_min = 1000 * wmax * (fl.XI_FINAL * perm + s.carga_viva_kn_m2)
    f_max = f_min * ig / fl.inercia_efectiva(ma, mcr, ig, icr)
    lim = 1000 * s.luz_para_flecha_m / (480 if s.elementos_apoyados == "fragiles" else 240)
    estado = "cumple" if f_max <= lim else "no_cumple" if f_min > lim else "pendiente"
    avisos: List[str] = []
    if estado == "pendiente":
        avisos.append(f"Flecha sin definir: entre {f_min:.0f} y {f_max:.0f} mm según cuánto se fisure la losa; el límite es {lim:.0f} mm. Haga un análisis fisurado "
                      "o aumente el espesor.")
    elif estado == "no_cumple":
        avisos.append(f"La flecha no cumple ni sin fisuras: {f_min:.0f} mm frente a {lim:.0f} mm.")
    if s.carga_viva_kn_m2 > 0.75 * s.carga_muerta_kn_m2:
        avisos.append("La viva pasa de 0,75 veces la muerta: en losas de varios paños hay que probar además la viva en paños alternos (C.13.7.6). "
                      "Aquí se cargó toda la losa a la vez.")
    if cambio > 5:
        avisos.append(f"La flecha cambia {cambio:.0f} % al refinar la malla: tome el resultado como preliminar.")
    if huecos:
        avisos.append("En las esquinas de cada abertura nacen fisuras a 45°: además del refuerzo de borde, ponga barras diagonales. Las barras de borde deben pasar "
                      "la abertura al menos su longitud de desarrollo.")
        avisos.append("La abertura se calculó vacía y sin carga en sus bordes. Una escalera, un muro o una tapa apoyados ahí suben los momentos: no están incluidos.")
    return ResultadoLosaPlaca(
        valor=ValorLosaPlaca(factible_resistencia=not motivos, motivos_no_factible=motivos, estado_flecha=estado,
                             flecha_sin_fisurar_mm=1000 * wmax * (s.carga_muerta_kn_m2 + s.carga_viva_kn_m2), flecha_despues_de_tabiques_min_mm=f_min,
                             flecha_despues_de_tabiques_max_mm=f_max, limite_flecha_mm=lim, refuerzo=refuerzo,
                             aumento_por_aberturas=maximo_abajo[0] / maximo_abajo[1] if maximo_abajo[1] > 0 else 1.0, bordes=bordes, punzonamiento=punz,
                             reaccion_apoyos_kn=[qu * v for v in r.reaccion_apoyos_kn], cambio_al_refinar_porcentaje=cambio,
                             elementos=int(np.sum(~np.isnan(r.m[0])))),
        unidad_si="kN·m/m, mm²/m, MPa, mm", ecuacion="∇⁴w = q/D por elementos finitos; Wood–Armer: m* = m ± |mxy|; vu = Vu/(bo·d) + γv·M·c/Jc",
        referencia_normativa="NSR-10 C.13.4.1, C.11.11.6.1, C.11.11.7, C.7.12.2.1 y Tabla C.9.5(b)",
        supuestos=["Losa maciza de espesor constante, elástica. Vigas y muros no bajan y dejan girar la losa; una viga flexible aumenta los momentos.",
                   f"Los picos de momento se promedian en {ANCHO_PROMEDIO_M:g} m de ancho (criterio de StructAI, no de la norma).",
                   "Toda abertura descuenta perímetro de punzonamiento, esté a la distancia que esté (más exigente que C.11.11.6).",
                   "Sin sismo y sin cortante en una dirección.", lc.FIRMA],
        en_borde_dominio=estado == "pendiente" or cambio > 5, advertencias=avisos)


# ------------------------------------------------------------------------------------------------ regla rápida C.13.4.2
class SolicitudAberturaRapida(lc.Entrada):
    sistema: Literal["sin_vigas", "con_vigas", "una_direccion"]
    luz_x_m: float = Field(..., ge=2, le=15, description="Paño entre ejes de columnas; una columna en cada esquina, la primera en (0, 0)")
    luz_y_m: float = Field(..., ge=2, le=15)
    abertura: Abertura
    as_x_mm2_m: float = Field(..., ge=0, le=20000, description="Refuerzo paralelo a x donde va la abertura, en una cara")
    as_y_mm2_m: float = Field(..., ge=0, le=20000)

    @model_validator(mode="after")
    def _cabe(self):
        a = self.abertura
        if a.x0_m + a.ancho_x_m > self.luz_x_m or a.y0_m + a.ancho_y_m > self.luz_y_m:
            raise ValueError("La abertura se sale del paño.")
        return self


class ZonaAbertura(sal._Valor):
    zona: Literal["dos_franjas_centrales", "dos_franjas_de_columna", "franja_de_columna_y_central"]
    norma: str
    comprobaciones: List[lc.Comprobacion]


class ValorAberturaRapida(sal._Valor):
    permitida_sin_analisis: bool
    explicacion: str
    zonas: List[ZonaAbertura]
    agregar_a_cada_lado_x_mm2: float = Field(description="Barras paralelas a x: la mitad de lo cortado, a cada lado, en esa cara")
    agregar_a_cada_lado_y_mm2: float


class ResultadoAberturaRapida(sal.ResultadoMotor):
    valor: ValorAberturaRapida


def abertura_rapida(s: SolicitudAberturaRapida) -> ResultadoAberturaRapida:
    a = s.abertura
    x0, y0, x1, y1 = a.x0_m, a.y0_m, a.x0_m + a.ancho_x_m, a.y0_m + a.ancho_y_m
    m = min(s.luz_x_m, s.luz_y_m) / 4                            # media franja de columna a cada lado del eje (C.13.2.1)
    ancho = 2 * m

    def partes(p0, p1, luz):
        """Largo de la abertura en cada franja: (columna izquierda, central, columna derecha)."""
        def s_(u, v):
            return max(0.0, min(p1, v) - max(p0, u))
        return s_(0, m), s_(m, luz - m), s_(luz - m, luz)
    px, py = partes(x0, x1, s.luz_x_m), partes(y0, y1, s.luz_y_m)
    colx, coly = max(px[0], px[2]), max(py[0], py[2])
    zonas: List[ZonaAbertura] = []
    if s.sistema == "sin_vigas":
        if colx > 0 and coly > 0:
            zonas.append(ZonaAbertura(zona="dos_franjas_de_columna", norma="C.13.4.2.2", comprobaciones=[
                lc.maximo(f"Ancho en {e} junto a la columna", 1000 * v, 1000 * ancho / 8, "mm", "C.13.4.2.2") for e, v in (("x", a.ancho_x_m), ("y", a.ancho_y_m))]))
        cruces = []
        for corta_col, corta_cen, luz_cen, ec_, en in ((colx, py[1], s.luz_y_m - ancho, "x", "y"), (coly, px[1], s.luz_x_m - ancho, "y", "x")):
            if corta_col > 0 and corta_cen > 0:
                cruces += [lc.maximo(f"Parte cortada de la franja de columna, medida en {ec_}", corta_col / ancho, 0.25, "-", "C.13.4.2.3"),
                           lc.maximo(f"Parte cortada de la franja central, medida en {en}", corta_cen / luz_cen, 0.25, "-", "C.13.4.2.3")]
        if cruces:
            zonas.append(ZonaAbertura(zona="franja_de_columna_y_central", norma="C.13.4.2.3", comprobaciones=cruces))
        if px[1] > 0 and py[1] > 0:
            zonas.append(ZonaAbertura(zona="dos_franjas_centrales", norma="C.13.4.2.1", comprobaciones=[]))
    ok = s.sistema == "sin_vigas" and all(c.cumple for z in zonas for c in z.comprobaciones)
    if s.sistema != "sin_vigas":
        ex = "La regla rápida de C.13.4.2 es solo para losas sin vigas. Aquí la norma pide un análisis (C.13.4.1): use /concreto/losa-placa."
    elif ok:
        ex = "Permitida sin análisis especial, si agrega el refuerzo cortado a los lados y revisa el punzonamiento (C.13.4.2.4)."
    else:
        ex = "Pasa los límites de C.13.4.2: haga el análisis de C.13.4.1 con /concreto/losa-placa."
    return ResultadoAberturaRapida(
        valor=ValorAberturaRapida(permitida_sin_analisis=ok, explicacion=ex, zonas=zonas, agregar_a_cada_lado_x_mm2=s.as_x_mm2_m * a.ancho_y_m / 2,
                                  agregar_a_cada_lado_y_mm2=s.as_y_mm2_m * a.ancho_x_m / 2),
        unidad_si="mm, mm²", ecuacion="Franja de columna = 0,25·mín(ℓ1, ℓ2) a cada lado del eje; límites 1/8 y 1/4",
        referencia_normativa="NSR-10 C.13.2.1, C.13.4.1 y C.13.4.2",
        supuestos=["Refuerzo repartido por igual en cada franja: cortar 1/4 del ancho es cortar 1/4 del acero.",
                   "Una sola abertura en el paño; con varias, sume lo que corta cada franja.", lc.FIRMA],
        en_borde_dominio=not ok, advertencias=["Repita el refuerzo de borde en cada cara (arriba y abajo) que tenga acero cortado."])
