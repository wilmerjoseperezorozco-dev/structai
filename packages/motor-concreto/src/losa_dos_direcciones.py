"""Losa maciza en dos direcciones: placa plana por el método de diseño directo (#445 F3b).

Métodos fijados en el preregistro del issue #445 antes de escribir el código. Valores verificados en el PDF oficial
de la NSR-10:
- Límites del método: C.13.6.1.1 a C.13.6.1.5.
- Espesor mínimo: C.9.5.3.2 y tabla C.9.5(c); nunca menos de 125 mm (losas sin ábacos).
- Momento estático: C.13-4, con ℓn ≥ 0,65ℓ1 (C.13.6.2.5) y ℓ2 según C.13.6.2.3 y C.13.6.2.4.
- Reparto: C.13.6.3.2 (0,65/0,35) y C.13.6.3.3 columna (3), losa sin vigas y sin viga de borde (0,70/0,52/0,26).
- Franjas: C.13.2.1; fracciones de C.13.6.4.1, C.13.6.4.2 y C.13.6.4.4 con αf = 0 y βt = 0.
- Refuerzo: As mínima de C.7.12.2.1 (C.13.3.1), separación ≤ 2h (C.13.3.2) y ≤ 450 mm.
- Punzonamiento: C.11.11.1.2, C.11-31 a C.11-33, C.13-1, C.11-37 y C.11.11.7.2. Momentos transferidos: C.13-7
  (C.13.6.9.2) y 0,3·Mo en el borde (C.13.6.3.6).
- Jc no está en el texto de la NSR-10; se calcula por segmentos de la sección crítica, igual que el comentario
  ACI R11.11.7.2.

- Flecha con espesor bajo la tabla: C.9.5.3.4, por franjas del pórtico equivalente (`flecha_placa_plana.py`, #713).

Alcance v1: placa plana sin vigas, sin viga de borde y sin ábacos. Un optimizador propone; el ingeniero firma.
"""
from __future__ import annotations

import math
from typing import Annotated, Dict, List, Literal, Optional, Tuple

from pydantic import ConfigDict, Field

from . import flecha_placa_plana as fp
from . import schemas_salida as sal
from .losa_maciza import (GAMMA_CONCRETO_KN_M3, PHI_CORTANTE, _diseno_seccion, _Entrada, cuantia_retraccion)
from .viga import DIAMETRO_MM

H_MIN_ABSOLUTO_MM = 125.0                       # C.9.5.3.2 (a), losas sin ábacos
RAZON_PANEL_MAX = 2.0                           # C.13.6.1.2
DIFERENCIA_LUCES_MAX = 1 / 3                    # C.13.6.1.3
VIVA_SOBRE_MUERTA_MAX = 2.0                     # C.13.6.1.5
SEPARACION_MAX_MM = 450.0                       # C.7.12.2.2
# Tabla C.9.5(c), losas sin ábacos: denominador de ℓn para paneles exteriores sin viga de borde e interiores
_FY_TABLA = (280.0, 420.0, 520.0)
_DEN_EXTERIOR = (33.0, 30.0, 28.0)
_DEN_INTERIOR = (36.0, 33.0, 31.0)
# C.13.6.3.2 y C.13.6.3.3 (columna 3: losa sin vigas entre los apoyos interiores, sin viga de borde)
COEF_FINAL = {"negativo_exterior": 0.26, "positivo": 0.52, "negativo_interior": 0.70}
COEF_INTERIOR = {"negativo": 0.65, "positivo": 0.35}
# C.13.6.4 con αf = 0 y βt = 0
FRACCION_COLUMNA = {"negativo_interior": 0.75, "negativo_exterior": 1.00, "positivo": 0.60}
ALFA_S = {"interior": 40.0, "borde": 30.0, "esquina": 20.0}    # C.11-32
LIMITE_SISMICO = ("Solo carga vertical. Una placa sin vigas que además resista el sismo es un pórtico losa-columna: la NSR-10 no lo permite en "
                  "amenaza alta y limita su altura en intermedia y baja (Tabla A.3-3). Con otro sistema sísmico, revise la conexión con la "
                  "deriva (C.21.13.6).")
BARRA_PUNZONAMIENTO_DEFECTO = "4"
UNIDADES = "mm, m, kN, kN·m, kN·m/m, mm²/m, MPa"
ECUACION = ("Mo = qu·ℓ2·ℓn²/8 (C.13-4); vu = Vu/(bo·d) + γv·Mu·c/Jc ≤ φ·mín(C.11-31, C.11-32, C.11-33)")
REFERENCIA = ("NSR-10 C.7.12.2, C.9.5.3, C.11.11.1, C.11.11.2, C.11.11.3, C.11.11.7, C.13.2.1, C.13.3, C.13.3.8.5, "
              "C.13.5.3, C.13.6")

Luz = Annotated[float, Field(ge=1.5, le=12, allow_inf_nan=False)]


class SolicitudLosaDosDirecciones(_Entrada):
    model_config = ConfigDict(allow_inf_nan=False)
    luces_x_m: List[Luz] = Field(..., min_length=1, max_length=15,
                                 description="Luces centro a centro de columnas en X, de izquierda a derecha (m)")
    luces_y_m: List[Luz] = Field(..., min_length=1, max_length=15,
                                 description="Luces centro a centro de columnas en Y, de abajo hacia arriba (m)")
    columna_c1_mm: float = Field(..., ge=200, le=1500, allow_inf_nan=False, description="Lado de la columna en X")
    columna_c2_mm: float = Field(..., ge=200, le=1500, allow_inf_nan=False, description="Lado de la columna en Y")
    espesor_mm: Optional[float] = Field(None, ge=100, le=500, allow_inf_nan=False,
                                        description="Si se omite, el mínimo de la tabla C.9.5(c) redondeado a 10 mm")
    carga_muerta_adicional_kn_m2: float = Field(..., ge=0, le=50, allow_inf_nan=False,
                                                description="Sin el peso propio, que lo calcula el motor")
    carga_viva_kn_m2: float = Field(..., gt=0, le=50, allow_inf_nan=False)
    fc_mpa: float = Field(..., ge=17, le=56, allow_inf_nan=False)
    fy_mpa: float = Field(..., ge=280, le=520, allow_inf_nan=False, description="Rango de la tabla C.9.5(c)")
    recubrimiento_mm: float = Field(20, ge=15, le=75, allow_inf_nan=False)
    barra: Optional[Literal["3", "4", "5", "6"]] = Field(None, description="Si se omite, la menor con s ≥ 100 mm")
    gamma_f_unitario_en_bordes: bool = Field(
        True, description="C.13.5.3.3 (a): γf = 1,0 para el momento alrededor de un eje paralelo al borde si "
                          "Vu ≤ 0,75φVc (borde) o ≤ 0,5φVc (esquina). False usa γf de C.13-1 (más conservador).")
    # #574 F1 y F4: apagados por defecto. La API los rechaza hasta reproducir un ejemplo publicado independiente
    # dentro del 2 % (criterio preregistrado en #574).
    refuerzo_punzonamiento: Literal["ninguno", "estribos"] = Field(
        "ninguno", description="#574 F1: 'estribos' diseña estribos de C.11.11.3 en las columnas donde el concreto no basta")
    barra_estribo_punzonamiento: Literal["3", "4"] = Field("3", description="C.11.11.3: d ≥ 150 mm y d ≥ 16·db")
    fyt_estribo_mpa: float = Field(420, ge=280, le=420, allow_inf_nan=False,
                                   description="fyt de los estribos; C.11.4.2 lo limita a 420 MPa")
    verificar_integridad: bool = Field(False, description="#574 F4: barras inferiores de integridad (C.13.3.8.5)")
    nucleo_columna_mm: float = Field(
        60, ge=30, le=150, allow_inf_nan=False,
        description="Cara de la columna al centro de sus barras longitudinales; define la región de C.13.3.8.5")
    deflexiones: Optional[fp.DatosDeflexion] = Field(
        None, description="Datos para calcular la flecha (C.9.5.3.4). Sin ellos, con un espesor bajo la tabla C.9.5(c) la flecha queda "
                          "pendiente y la losa no sale factible")


def _interp_fy(fy: float, valores: Tuple[float, float, float]) -> float:
    if fy <= _FY_TABLA[1]:
        t = (fy - _FY_TABLA[0]) / (_FY_TABLA[1] - _FY_TABLA[0])
        return valores[0] + t * (valores[1] - valores[0])
    t = (fy - _FY_TABLA[1]) / (_FY_TABLA[2] - _FY_TABLA[1])
    return valores[1] + t * (valores[2] - valores[1])


def espesor_minimo_mm(lx: List[float], ly: List[float], c1: float, c2: float, fy: float) -> float:
    """Tabla C.9.5(c): el mayor ℓn largo / denominador entre todos los paneles, nunca menos de 125 mm."""
    nx, ny = len(lx), len(ly)
    den_ext, den_int = _interp_fy(fy, _DEN_EXTERIOR), _interp_fy(fy, _DEN_INTERIOR)
    h = 0.0
    for a in range(nx):
        for b in range(ny):
            ln_largo = max(lx[a] * 1000 - c1, ly[b] * 1000 - c2)
            exterior = a in (0, nx - 1) or b in (0, ny - 1)
            h = max(h, ln_largo / (den_ext if exterior else den_int))
    return max(h, H_MIN_ABSOLUTO_MM)


def _fuera_de_dominio(lx: List[float], ly: List[float], d_kn: float, l_kn: float) -> Optional[str]:
    for nombre, luces in (("X", lx), ("Y", ly)):
        if len(luces) < 3:
            return (f"C.13.6.1.1: el método de diseño directo exige al menos tres vanos continuos en cada dirección; "
                    f"en {nombre} hay {len(luces)}.")
    for a, la in enumerate(lx):
        for b, lb in enumerate(ly):
            r = max(la, lb) / min(la, lb)
            if r > RAZON_PANEL_MAX + 1e-9:
                return (f"C.13.6.1.2: el panel ({a + 1}, {b + 1}) tiene relación luz mayor/menor {r:.2f} > 2; "
                        "trabaja en una dirección o requiere otro método.")
    for nombre, luces in (("X", lx), ("Y", ly)):
        for k in range(len(luces) - 1):
            mayor = max(luces[k], luces[k + 1])
            if abs(luces[k] - luces[k + 1]) > DIFERENCIA_LUCES_MAX * mayor + 1e-9:
                return (f"C.13.6.1.3: en {nombre} los vanos {k + 1} y {k + 2} ({luces[k]:g} m y {luces[k + 1]:g} m) "
                        "difieren en más de un tercio de la luz mayor.")
    if l_kn > VIVA_SOBRE_MUERTA_MAX * d_kn + 1e-9:
        return (f"C.13.6.1.5: la carga viva ({l_kn:.2f} kN/m²) excede 2 veces la muerta ({d_kn:.2f} kN/m², con peso "
                "propio); use el método del pórtico equivalente (C.13.7).")
    return None


# ---------------------------------------------------------------- sección crítica y Jc
Segmento = Tuple[Tuple[float, float], Tuple[float, float]]


def seccion_critica(c1: float, c2: float, d: float, borde_izq: bool, borde_der: bool, borde_inf: bool,
                    borde_sup: bool, desplazamiento: Optional[float] = None) -> Tuple[List[Segmento], float, float]:
    """Lados de la sección crítica a d/2 (C.11.11.1.2) con el origen en el centro de la columna.

    Un lado sobre un borde libre de la losa no existe (la losa termina al ras de la cara exterior de la columna).
    `desplazamiento` (mm desde la cara) reemplaza d/2: sirve para las líneas de estribos y para la sección exterior
    de C.11.11.7.2 (b), que son geométricamente similares al perímetro de la columna (C.11.11.3.1).
    Devuelve (segmentos, b1 en X, b2 en Y).
    """
    a = d / 2 if desplazamiento is None else desplazamiento
    xa = -c1 / 2 if borde_izq else -c1 / 2 - a
    xb = c1 / 2 if borde_der else c1 / 2 + a
    ya = -c2 / 2 if borde_inf else -c2 / 2 - a
    yb = c2 / 2 if borde_sup else c2 / 2 + a
    seg: List[Segmento] = []
    if not borde_izq:
        seg.append(((xa, ya), (xa, yb)))
    if not borde_der:
        seg.append(((xb, ya), (xb, yb)))
    if not borde_inf:
        seg.append(((xa, ya), (xb, ya)))
    if not borde_sup:
        seg.append(((xa, yb), (xb, yb)))
    return seg, xb - xa, yb - ya


def _largo(s: Segmento) -> float:
    return math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1])


def centroide(seg: List[Segmento]) -> Tuple[float, float]:
    bo = sum(_largo(s) for s in seg)
    cx = sum(_largo(s) * (s[0][0] + s[1][0]) / 2 for s in seg) / bo
    cy = sum(_largo(s) * (s[0][1] + s[1][1]) / 2 for s in seg) / bo
    return cx, cy


def jc_segmentos(seg: List[Segmento], d: float, eje: Literal["x", "y"]) -> float:
    """Análogo del momento polar de la sección crítica para el momento que flexiona en la dirección `eje`.

    Lado paralelo a `eje` (de u1 a u2): d·∫(u−ū)²du + L·d³/12. Lado perpendicular en u = us: L·d·(us−ū)².
    """
    cx, cy = centroide(seg)
    k, c = (0, cx) if eje == "x" else (1, cy)
    j = 0.0
    for p, q in seg:
        u1, u2 = p[k] - c, q[k] - c
        largo = _largo((p, q))
        if abs(u2 - u1) > 1e-12:  # paralelo a la dirección del momento
            j += d * abs(u2 ** 3 - u1 ** 3) / 3 + largo * d ** 3 / 12
        else:
            j += largo * d * u1 ** 2
    return j


def gamma_v(b1: float, b2: float) -> float:
    """C.11-37 con γf de C.13-1 (el aumento de C.13.5.3.3 (a) se aplica aparte). b1 es el lado de la sección crítica en la dirección
    del momento."""
    return 1 - 1 / (1 + (2 / 3) * math.sqrt(b1 / b2))


def vc_punzonamiento_mpa(fc: float, c1: float, c2: float, bo: float, d: float, tipo: str) -> Tuple[float, str]:
    """C.11.11.2.1: el menor entre C.11-31, C.11-32 y C.11-33, como esfuerzo (MPa), λ = 1."""
    beta = max(c1, c2) / min(c1, c2)
    raiz = math.sqrt(fc)
    cands = {"C.11-31": 0.17 * (1 + 2 / beta) * raiz,
             "C.11-32": 0.083 * (ALFA_S[tipo] * d / bo + 2) * raiz,
             "C.11-33": 0.33 * raiz}
    ec = min(cands, key=cands.get)
    return cands[ec], ec


# ---------------------------------------------------------------- #574 F1: estribos (C.11.11.3)
# (wu de la combinación kN/m², Mx kN·m, My kN·m, signo x, signo y, γv,x = 0 por C.13.5.3.3 (a), γv,y = 0)
CasoTransferencia = Tuple[float, float, float, int, int, bool, bool]
VC_MAX_CON_REFUERZO = 0.17      # C.11.11.3.1: Vc ≤ 0,17·λ·√f'c·bo·d
VN_MAX_CON_REFUERZO = 0.5       # C.11.11.3.2: Vn ≤ 0,5·√f'c·bo·d
V_SECCION_EXTERIOR = 0.17       # C.11.11.7.2 (b): ≤ φ·0,17·λ·√f'c a d/2 de la última línea
D_MIN_ESTRIBOS_MM = 150.0       # C.11.11.3
DB_VECES_D = 16.0               # C.11.11.3: d ≥ 16·db del estribo


def esfuerzo_max_seccion(seg: List[Segmento], b1: float, b2: float, d: float, area_aferente_m2: float,
                         casos: List[CasoTransferencia]) -> float:
    """vu máximo (MPa) de C.11.11.7.2 en una sección rectangular cualquiera alrededor de la columna.

    Vu = wu·(área aferente − área encerrada por la sección); γv de C.11-37 con los lados de ESA sección y Jc por
    segmentos. Con la sección a d/2 reproduce el cálculo del punzonamiento sin refuerzo.
    """
    bo = sum(_largo(t) for t in seg)
    cx, cy = centroide(seg)
    jx, jy = jc_segmentos(seg, d, "x"), jc_segmentos(seg, d, "y")
    gvx, gvy = gamma_v(b1, b2), gamma_v(b2, b1)
    puntos = {pt for t in seg for pt in t}
    peor = -math.inf
    for wu_c, mx, my, sx, sy, cero_x, cero_y in casos:
        vu = wu_c * (area_aferente_m2 - b1 * b2 / 1e6)
        gx, gy = (0.0 if cero_x else gvx), (0.0 if cero_y else gvy)
        v_dir = vu * 1000 / (bo * d)
        for px, py in puntos:
            ux = sx * (px - cx) if sx else abs(px - cx)
            uy = sy * (py - cy) if sy else abs(py - cy)
            peor = max(peor, v_dir + gx * mx * 1e6 * ux / jx + gy * my * 1e6 * uy / jy)
    return peor


def disenar_estribos(fc: float, fyt: float, d: float, c1: float, c2: float, bordes: Tuple[bool, bool, bool, bool],
                     vc_mpa: float, vu_max_mpa: float, barra: str, medias_m: Tuple[float, float, float, float],
                     casos: List[CasoTransferencia]) -> sal.RefuerzoPunzonamiento:
    """Estribos cerrados en líneas periféricas similares al perímetro de la columna (C.11.11.3, C.11.11.7.2 (b)).

    - Vc ≤ 0,17√f'c (C.11.11.3.1); Vs = Av·fyt·d/s con Av de todas las ramas de una línea (C.11-15).
    - φ(Vc + Vs)/(bo·d) ≥ vu máx en la sección a d/2 (C.11-39) y Vn ≤ 0,5√f'c·bo·d (C.11.11.3.2).
    - s0 = s = d/2 redondeado hacia abajo a 10 mm; ramas a ≤ 2d en la primera línea (C.11.11.3.3).
    - Se agregan líneas hasta que la sección a d/2 de la última cumple ≤ φ·0,17√f'c (C.11.11.7.2 (b)).
    `medias_m` son las distancias del eje de la columna a los límites del área aferente (izq., der., abajo, arriba).
    """
    raiz = math.sqrt(fc)
    db = DIAMETRO_MM[barra]
    ab = math.pi / 4 * db ** 2
    vc_s = min(vc_mpa, VC_MAX_CON_REFUERZO * raiz)
    phi_max = PHI_CORTANTE * VN_MAX_CON_REFUERZO * raiz
    phi_ext = PHI_CORTANTE * V_SECCION_EXTERIOR * raiz
    s = math.floor(d / 2 / 10) * 10
    s0 = s
    bi, bd, bb, bs = bordes
    seg_d2, _, _ = seccion_critica(c1, c2, d, *bordes)
    bo = sum(_largo(t) for t in seg_d2)
    base = dict(barra=barra, d_mm=d, vc_mpa=vc_s, phi_vn_max_mpa=phi_max, s0_mm=s0, s_mm=s,
                separacion_ramas_max_mm=2 * d, phi_v_exterior_mpa=phi_ext)

    def _falla(motivo: str) -> sal.RefuerzoPunzonamiento:
        return sal.RefuerzoPunzonamiento(**base, vs_mpa=0.0, phi_vn_mpa=PHI_CORTANTE * vc_s, ramas_por_linea=0,
                                         av_mm2=0.0, n_lineas=0, extension_mm=0.0, bo_exterior_mm=0.0,
                                         vu_exterior_mpa=0.0, cumple=False, motivo=motivo)

    if d < D_MIN_ESTRIBOS_MM or d < DB_VECES_D * db:
        return _falla(f"C.11.11.3 exige d ≥ 150 mm y d ≥ 16·db = {DB_VECES_D * db:.0f} mm con estribos No. {barra}; "
                      f"d = {d:.0f} mm: aumente el espesor.")
    if vu_max_mpa > phi_max + 1e-12:
        return _falla(f"vu = {vu_max_mpa:.2f} MPa > φ·0,5·√f'c = {phi_max:.2f} MPa (C.11.11.3.2): los estribos no "
                      "bastan; aumente el espesor o la columna, o use ábaco.")
    vs_req = max(vu_max_mpa / PHI_CORTANTE - vc_s, 0.0)
    av_req = vs_req * bo * s / fyt
    seg1, _, _ = seccion_critica(c1, c2, d, *bordes, desplazamiento=s0)
    per1 = sum(_largo(t) for t in seg1)
    cerrada = not any(bordes)
    n_min = math.ceil(per1 / (2 * d) - 1e-9) + (0 if cerrada else 1)
    n_ramas = max(math.ceil(av_req / ab - 1e-9), n_min)
    av = n_ramas * ab
    vs = av * fyt / (bo * s)
    phi_vn = min(PHI_CORTANTE * (vc_s + vs), phi_max)
    izq, der, aba, arr = (m * 1000 for m in medias_m)
    holgura = min([v for v, libre in ((izq - c1 / 2, bi), (der - c1 / 2, bd), (aba - c2 / 2, bb), (arr - c2 / 2, bs))
                   if not libre] or [math.inf])
    area = (izq + der) * (aba + arr) / 1e6
    n, v_ext, bo_ext = 0, 0.0, 0.0
    while True:
        n += 1
        a = s0 + (n - 1) * s + d / 2
        if a >= holgura:
            return sal.RefuerzoPunzonamiento(
                **base, vs_mpa=vs, phi_vn_mpa=phi_vn, ramas_por_linea=n_ramas, av_mm2=av, n_lineas=n - 1,
                extension_mm=max(s0 + (n - 2) * s, 0.0), bo_exterior_mm=bo_ext, vu_exterior_mpa=v_ext, cumple=False,
                motivo="La sección exterior de C.11.11.7.2 (b) llega a la mitad del panel sin bajar de φ·0,17·√f'c: "
                       "los estribos no bastan; aumente el espesor o la columna, o use ábaco.")
        seg_e, b1e, b2e = seccion_critica(c1, c2, d, *bordes, desplazamiento=a)
        bo_ext = sum(_largo(t) for t in seg_e)
        v_ext = esfuerzo_max_seccion(seg_e, b1e, b2e, d, area, casos)
        if v_ext <= phi_ext + 1e-12:
            break
    return sal.RefuerzoPunzonamiento(
        **base, vs_mpa=vs, phi_vn_mpa=phi_vn, ramas_por_linea=n_ramas, av_mm2=av, n_lineas=n,
        extension_mm=s0 + (n - 1) * s, bo_exterior_mm=bo_ext, vu_exterior_mpa=v_ext,
        cumple=phi_vn >= vu_max_mpa - 1e-12, motivo=None)


# ---------------------------------------------------------------- #574 F4: integridad (C.13.3.8.5)
def integridad_c13385(direccion: Literal["X", "Y"], lado_perpendicular_mm: float, nucleo_mm: float,
                      franjas: List[Tuple[Optional[str], Optional[float]]]) -> sal.IntegridadC13385:
    """Barras inferiores de la franja de columna que pasan por la región de las barras longitudinales de la columna.

    Con barras a separación s colocadas sin coordinar con la columna, en un ancho w caben al menos piso(w/s); se toma
    la franja positiva adyacente de mayor separación. Si son menos de 2, se informan las barras adicionales.
    """
    ancho = max(lado_perpendicular_mm - 2 * nucleo_mm, 0.0)
    validas = [(b, sp) for b, sp in franjas if b and sp]
    if not validas:
        return sal.IntegridadC13385(direccion=direccion, ancho_nucleo_mm=ancho)
    barra, sep = max(validas, key=lambda x: x[1])
    n = math.floor(ancho / sep + 1e-9)
    return sal.IntegridadC13385(direccion=direccion, barra=barra, separacion_mm=sep, ancho_nucleo_mm=ancho,
                                barras_garantizadas=n, barras_adicionales=max(0, 2 - n), cumple_con_separacion=n >= 2)


# ---------------------------------------------------------------- pórticos
def _momento_c13_7(q_du: float, q_lu: float, l2: float, ln_a: float, ln_b: float) -> float:
    """C.13-7 con ℓ2' = ℓ2 (mismo pórtico); ℓn' es la luz libre más corta de las dos adyacentes."""
    largo, corto = max(ln_a, ln_b), min(ln_a, ln_b)
    return max(0.07 * ((q_du + 0.5 * q_lu) * l2 * largo ** 2 - q_du * l2 * corto ** 2), 0.0)


def _anchos_franja(l1: float, lados: List[Optional[float]], c2_m: float) -> Tuple[float, float]:
    """C.13.2.1: franja de columna = 0,25·mín(ℓ1, ℓ2 del lado) a cada lado; en el borde, solo c2/2 hasta el borde."""
    col = 0.0
    total = 0.0
    for l2_lado in lados:
        if l2_lado is None:
            col += c2_m / 2
            total += c2_m / 2
        else:
            col += 0.25 * min(l1, l2_lado)
            total += l2_lado / 2
    return col, total - col


def _secciones_portico(luces: List[float], c1_m: float, l2: float, qu: float) -> Tuple[List[Tuple[float, float]],
                                                                                         List[Tuple[str, str, float, float, int]]]:
    """Devuelve vanos [(ℓn, Mo)] y secciones [(ubicación, clave de fracción, coeficiente, M total, vano de ℓ1)]."""
    n = len(luces)
    vanos = []
    for l1 in luces:
        ln = max(l1 - c1_m, 0.65 * l1)
        vanos.append((ln, qu * l2 * ln ** 2 / 8))
    secc = []
    for k in range(n + 1):
        if k in (0, n):
            i = 0 if k == 0 else n - 1
            mo = vanos[i][1]
            secc.append((f"apoyo {k + 1} (exterior), negativo", "negativo_exterior", COEF_FINAL["negativo_exterior"],
                         COEF_FINAL["negativo_exterior"] * mo, i))
            continue
        # #559 lote 2b (L-04): se guardan las dos caras; la que gobierna se elige por franja DESPUÉS de dividir por el
        # ancho de la franja de cada vano (antes se elegía por momento total y la otra cara podía exceder φMn).
        for i in (k - 1, k):
            coef = COEF_FINAL["negativo_interior"] if i in (0, n - 1) else COEF_INTERIOR["negativo"]
            secc.append((f"apoyo {k + 1} (interior), negativo", "negativo_interior", coef, coef * vanos[i][1], i))
    for i in range(n):
        coef = COEF_FINAL["positivo"] if i in (0, n - 1) else COEF_INTERIOR["positivo"]
        secc.append((f"vano {i + 1}, positivo", "positivo", coef, coef * vanos[i][1], i))
    return vanos, secc


def _no_calcula(motivo: str, h: float, h_tabla: float, d_kn: float, l_kn: float, wu: float, capa: str,
                supuestos: List[str], avisos: List[str]) -> sal.ResultadoLosaDosDirecciones:
    return sal.ResultadoLosaDosDirecciones(
        valor=sal.ValorLosaDosDirecciones(
            espesor_mm=h, espesor_minimo_tabla_mm=h_tabla, carga_muerta_kn_m2=d_kn, carga_viva_kn_m2=l_kn,
            wu_kn_m2=wu, metodo="no aplica", factible=False, motivo_no_factible=motivo,
            direccion_capa_exterior=capa, porticos=[], punzonamiento=[]),
        unidad_si=UNIDADES, ecuacion="—", referencia_normativa=REFERENCIA,
        supuestos=supuestos, advertencias=avisos + [motivo], en_borde_dominio=True)


_SUPUESTOS_FLECHA = [
    "Flecha: pórtico equivalente con columna equivalente (C.13.7) y franjas; en el centro del panel se suman la franja de columna de una dirección "
    "y la central de la otra. Aproximación usual, no un análisis fisurado de placa; no cuenta el alivio de los vanos vecinos.",
    "Flecha: viva en el panel estudiado y en los alternos; Ie = promedio de centro y apoyos interiores (C.9.5.2.4); ρ′ = 0. Se compara con la "
    "luz menor del panel (criterio propio, del lado seguro).",
    "Flecha: columnas con el mismo concreto de la losa, sin fisurar y empotradas en el extremo lejano.",
]


def _flecha(s: SolicitudLosaDosDirecciones, h: float, d_kn: float, l_kn: float,
            armado: Dict[Tuple[str, int, str, str], Tuple[float, float, float]]) -> Optional[sal.DeflexionPlacaPlana]:
    """C.9.5.3.4 con el armado colocado; None si a alguna franja con ancho le falta armado."""
    ec = 4700 * math.sqrt(s.fc_mpa)
    n_col = 2 if s.deflexiones.columnas_siguen_arriba else 1

    def porticos(direc, luces, trans, c1, c2):
        n, nt, out = len(luces), len(trans), []
        for j in range(nt + 1):
            lados = [trans[j - 1] if j else None, trans[j] if j < nt else None]
            l2 = sum(v / 2 if v is not None else c2 / 2000 for v in lados)

            def icr(ubic):
                return fp.inercia_fisurada_franjas([armado[(direc, j, ubic, f)] for f in ("columna", "central")], h, ec)
            kec = fp.rigidez_columna_equivalente(ec, ec, h, c1, c2, lados, s.deflexiones.altura_entrepiso_m, n_col)
            ext, inte, pos = (FRACCION_COLUMNA[k] for k in ("negativo_exterior", "negativo_interior", "positivo"))
            out.append(fp.Portico(
                luces=tuple(luces), l2=l2, anchos_columna=tuple(_anchos_franja(l1, lados, c2 / 1000)[0] for l1 in luces),
                ldf_columna=tuple(((ext if i in (0, n - 1) else inte) + inte) / 4 + pos / 2 for i in range(n)),
                icr_pos=tuple(icr(f"vano {i + 1}") for i in range(n)), icr_neg=tuple(icr(f"apoyo {k + 1}") for k in range(n + 1)),
                kec=(kec,) * (n + 1)))
        return out
    try:
        px = porticos("X", s.luces_x_m, s.luces_y_m, s.columna_c1_mm, s.columna_c2_mm)
        py = porticos("Y", s.luces_y_m, s.luces_x_m, s.columna_c2_mm, s.columna_c1_mm)
    except KeyError:
        return None
    return fp.deflexion_placa(s.deflexiones, px, py, h, s.fc_mpa, d_kn, l_kn)


def losa_dos_direcciones(s: SolicitudLosaDosDirecciones) -> sal.ResultadoLosaDosDirecciones:
    lx, ly = s.luces_x_m, s.luces_y_m
    nx, ny = len(lx), len(ly)
    c1, c2 = s.columna_c1_mm, s.columna_c2_mm
    c1_m, c2_m = c1 / 1000, c2 / 1000
    avisos: List[str] = []
    supuestos = [
        "Placa plana maciza sin vigas, sin viga de borde y sin ábacos; el borde de la losa queda al ras de la cara "
        "exterior de las columnas.",
        "Columnas rectangulares alineadas en retícula regular (C.13.6.1.4 se cumple por construcción).",
        "Solo cargas gravitacionales uniformes (C.13.6.1.5); las fuerzas sísmicas no se incluyen.",
        "La dirección de luces mayores va en la capa exterior: d = h − cc − db/2; la otra, d = h − cc − 1,5·db.",
        "Punzonamiento con d promedio de las dos capas y Vu por área aferente hasta los ejes de los paneles, sin "
        "factor de continuidad.",
        ("γf = 1,0 por C.13.5.3.3 (a) en bordes y esquinas cuando Vu lo permite; si no, γf de C.13-1. No se usa el "
         "aumento de C.13.5.3.3 (b). Mu sin reducir por la excentricidad del centroide (conservador)."
         if s.gamma_f_unitario_en_bordes else
         "γf de C.13-1 sin el aumento de C.13.5.3.3; Mu sin reducir por la excentricidad del centroide (conservador)."),
        "El 0,3·Mo de borde aumenta el esfuerzo en la cara interior de la sección crítica y lo reduce en la del borde; "
        "el momento de C.13-7 puede ir en cualquier sentido y se toma con |c|. |Mux| y |Muy| se combinan a la vez "
        "en el vértice crítico de bo (tablero en damero, C.13.7.6.2; combinación sísmica 100 % + 30 %).",
        "Jc calculado por segmentos de la sección crítica (comentario ACI R11.11.7.2; la NSR-10 no lo da).",
        "Pendientes en v1: cortante en una dirección, ábacos, pernos con cabeza. "
        "Las aberturas van en /concreto/losa-abertura (regla rápida) o /concreto/losa-placa (análisis).",
    ]
    if s.refuerzo_punzonamiento == "estribos":
        supuestos.append(
            "#574 F1: estribos cerrados en líneas periféricas similares al perímetro de la columna (C.11.11.3.1), "
            "solo donde el concreto no basta; s0 = s = d/2 redondeado a 10 mm; Vc ≤ 0,17√f'c; la sección exterior a "
            "d/2 de la última línea es rectangular (sin esquinas redondeadas) y usa γv con sus propios lados. Las "
            "ramas deben amarrar el refuerzo de flexión y anclarse según C.12.13 (C.11.11.3.4). Fase sin validar "
            "contra un ejemplo publicado independiente.")
    if s.verificar_integridad:
        supuestos.append(
            "#574 F4 (C.13.3.8.5): todas las barras inferiores de la franja de columna van continuas o con empalme "
            "clase B, mecánico o soldado (C.12.14.3) ubicado según la figura C.13.3.8; al menos dos pasan por la "
            "región de las barras longitudinales de la columna y se anclan en los apoyos exteriores. Con barras sin "
            f"coordinar con la columna caben piso(ancho/s); núcleo a {s.nucleo_columna_mm:.0f} mm de cada cara.")
    h_tabla = espesor_minimo_mm(lx, ly, c1, c2, s.fy_mpa)
    h = s.espesor_mm if s.espesor_mm is not None else math.ceil(h_tabla / 10 - 1e-9) * 10
    deflexion = "cumple_por_espesor_minimo"
    if s.espesor_mm is not None and s.espesor_mm < h_tabla - 1e-9:
        deflexion = "pendiente"
        avisos.append(f"El espesor dado ({s.espesor_mm:.0f} mm) es menor que el mínimo de la tabla C.9.5(c) "
                      f"({h_tabla:.0f} mm): solo se admite si las deflexiones calculadas cumplen la tabla C.9.5(b) "
                      "(C.9.5.3.4)." + ("" if s.deflexiones else " Dé los datos de `deflexiones` para calcularlas."))
    d_kn = GAMMA_CONCRETO_KN_M3 * h / 1000 + s.carga_muerta_adicional_kn_m2
    l_kn = s.carga_viva_kn_m2
    if 1.4 * d_kn >= 1.2 * d_kn + 1.6 * l_kn:
        q_du, q_lu = 1.4 * d_kn, 0.0
    else:
        q_du, q_lu = 1.2 * d_kn, 1.6 * l_kn
    wu = q_du + q_lu
    capa_ext = "X" if sum(lx) / nx >= sum(ly) / ny else "Y"
    motivo = _fuera_de_dominio(lx, ly, d_kn, l_kn)
    if motivo:
        return _no_calcula(motivo, h, h_tabla, d_kn, l_kn, wu, capa_ext, supuestos, avisos)

    as_min = cuantia_retraccion(s.fy_mpa) * 1000 * h
    s_max = min(2 * h, SEPARACION_MAX_MM)
    motivos: List[str] = []
    porticos: List[sal.PorticoDDM] = []
    mo_final: Dict[Tuple[str, int, int], float] = {}   # (dirección, eje, extremo 0/1) → Mo del vano final
    l2_de: Dict[Tuple[str, int], float] = {}
    db_ext_max = 0.0                         # mayor barra de la capa exterior (L-02) y de cada capa (L-01)
    db_int_max = 0.0
    positivo_col: Dict[Tuple[str, int, int], Tuple[Optional[str], Optional[float]]] = {}  # (dir., eje, vano) → barra, s
    armado: Dict[Tuple[str, int, str, str], Tuple[float, float, float]] = {}   # (dir., eje, ubicación, franja) → ancho m, As/m, d
    orden = (("X", lx, ly, c1_m, c2_m), ("Y", ly, lx, c2_m, c1_m))
    if capa_ext == "Y":
        orden = orden[::-1]                  # la capa exterior se diseña primero: su barra fija el d de la interior
    for direc, luces, trans, cc_m, ct_m in orden:
        nt = len(trans)
        for j in range(nt + 1):
            lado_a = trans[j - 1] if j > 0 else None
            lado_b = trans[j] if j < nt else None
            l2 = sum(v / 2 if v is not None else ct_m / 2 for v in (lado_a, lado_b))  # C.13.6.2.3 y C.13.6.2.4
            l2_de[(direc, j)] = l2
            vanos, secc = _secciones_portico(luces, cc_m, l2, wu)
            mo_final[(direc, j, 0)] = vanos[0][1]
            mo_final[(direc, j, 1)] = vanos[-1][1]
            secciones: List[sal.SeccionFranjaDDM] = []
            interior = direc != capa_ext
            por_ubic: Dict[str, list] = {}
            for ubic, clave, coef, m_total, i in secc:
                por_ubic.setdefault(ubic, []).append((clave, coef, m_total, i))
            for ubic, caras in por_ubic.items():
                clave = caras[0][0]
                frac = FRACCION_COLUMNA[clave]
                for franja, idx_f in (("columna", 0), ("central", 1)):
                    f = frac if idx_f == 0 else 1 - frac
                    # la cara que gobierna es la de mayor momento POR METRO de franja (L-04)
                    mu, coef, m_total, ancho = max(
                        (f * mt / _anchos_franja(luces[i], [lado_a, lado_b], ct_m)[idx_f], cf, mt,
                         _anchos_franja(luces[i], [lado_a, lado_b], ct_m)[idx_f]) for _, cf, mt, i in caras)
                    b, dd, as_req, sep, as_prov, phi_mn, mot = _diseno_seccion(
                        mu, h, s, as_min, s_max, capa_interior=interior,
                        db_exterior=(db_ext_max or None) if interior else None)
                    if b and not mot:
                        if interior:
                            db_int_max = max(db_int_max, DIAMETRO_MM[b])
                        else:
                            db_ext_max = max(db_ext_max, DIAMETRO_MM[b])
                    if mot:
                        motivos.append(f"Pórtico {direc}{j + 1}, {ubic}, franja {franja}: {mot}")
                    if as_prov is not None and dd is not None:
                        armado[(direc, j, ubic.split(",")[0].split(" (")[0], franja)] = (ancho, as_prov, dd)
                    if clave == "positivo" and idx_f == 0:
                        positivo_col[(direc, j, caras[0][3])] = (None, None) if mot else (b, sep)
                    secciones.append(sal.SeccionFranjaDDM(
                        ubicacion=ubic, franja=franja, coeficiente=coef, fraccion_franja=f, ancho_franja_m=ancho,
                        mu_total_kn_m=m_total, mu_kn_m_por_m=mu, barra=b, d_mm=dd, as_requerida_mm2_m=as_req,
                        as_minima_mm2_m=as_min, separacion_mm=sep, as_provista_mm2_m=as_prov,
                        phi_mn_kn_m_por_m=phi_mn))
            porticos.append(sal.PorticoDDM(
                direccion=direc, eje=j + 1, tipo="borde" if j in (0, nt) else "interior", l2_m=l2,
                capa="exterior" if direc == capa_ext else "interior",
                vanos=[sal.VanoDDM(vano=i + 1, l1_m=luces[i], ln_m=v[0], mo_kn_m=v[1],
                                   tipo="final" if i in (0, len(luces) - 1) else "interior")
                       for i, v in enumerate(vanos)],
                secciones=secciones))

    # ------------------------------------------------------------ punzonamiento
    # d promedio de las dos capas con las barras realmente colocadas (la mayor de cada capa, lado seguro):
    # d_ext = h − cc − db_e/2 ; d_int = h − cc − db_e − db_i/2 ⇒ d = h − cc − 0,75·db_e − 0,25·db_i.
    # #559 lote 2b (L-01): antes se suponía #4 aunque el armado automático colocara #5 en la columna.
    db_def = DIAMETRO_MM[s.barra or BARRA_PUNZONAMIENTO_DEFECTO]
    db_e, db_i = (db_ext_max or db_def), (db_int_max or db_def)
    d = h - s.recubrimiento_mm - 0.75 * db_e - 0.25 * db_i
    if d <= 0:
        motivos.append("La losa no tiene peralte efectivo para punzonamiento (d ≤ 0): aumente el espesor.")
        d = float("nan")
    # #559 lote 2b (L-03): el momento transferido de C.13-7 depende de la carga viva no balanceada; se evalúan las dos
    # combinaciones de B.2.4 (1,4D y 1,2D + 1,6L) y gobierna la más desfavorable, no solo la de mayor wu.
    combos = [(1.4 * d_kn, 0.0, "1,4D"), (1.2 * d_kn, 1.6 * l_kn, "1,2D + 1,6L")]
    punz: List[sal.PunzonamientoColumna] = []
    for i in (range(nx + 1) if d > 0 else ()):
        for j in range(ny + 1):
            bi, bd, bb, bs = i == 0, i == nx, j == 0, j == ny
            n_bordes = sum((bi or bd, bb or bs))
            tipo = ("interior", "borde", "esquina")[n_bordes]
            seg, b1, b2 = seccion_critica(c1, c2, d, bi, bd, bb, bs)
            bo = sum(_largo(t) for t in seg)
            cx, cy = centroide(seg)
            jx, jy = jc_segmentos(seg, d, "x"), jc_segmentos(seg, d, "y")
            gvx, gvy = gamma_v(b1, b2), gamma_v(b2, b1)
            izq = c1_m / 2 if bi else lx[i - 1] / 2
            der = c1_m / 2 if bd else lx[i] / 2
            aba = c2_m / 2 if bb else ly[j - 1] / 2
            arr = c2_m / 2 if bs else ly[j] / 2
            area_neta = (izq + der) * (aba + arr) - b1 * b2 / 1e6
            if not area_neta > 0:
                # #559 lote 2b (L-06): la sección crítica cubre todo el panel aferente; antes Vu < 0 y "cumple"
                motivos.append(f"Columna ({i + 1}, {j + 1}): la sección crítica de punzonamiento abarca todo el área "
                               "aferente (luces casi iguales a la columna): geometría fuera del dominio del diseño directo.")
                continue
            # momentos transferidos (kN·m)
            # signo: +1/−1 cuando el momento es el negativo exterior (la losa carga hacia el interior y el esfuerzo
            # crece en la cara interior); 0 cuando puede ir en cualquier sentido (C.13-7) y se toma |c|.
            vc, ec = vc_punzonamiento_mpa(s.fc_mpa, c1, c2, bo, d, tipo)
            phi_v = PHI_CORTANTE * vc
            puntos = {pt for t in seg for pt in t}
            peor = None
            aumentado = False
            gvx0, gvy0 = gvx, gvy
            casos_f1: List[CasoTransferencia] = []
            for q_du_c, q_lu_c, nombre_c in combos:
                wu_c = q_du_c + q_lu_c
                vu_c = wu_c * area_neta
                if bi or bd:                         # Mo es proporcional a wu: se escala el del diseño
                    mx, ox, sx = (0.3 * mo_final[("X", j, 0 if bi else 1)] * wu_c / wu, "0,3·Mo (C.13.6.3.6)",
                                  (1 if bi else -1))
                else:
                    ln_a, ln_b = max(lx[i - 1] - c1_m, 0.65 * lx[i - 1]), max(lx[i] - c1_m, 0.65 * lx[i])
                    mx, ox, sx = _momento_c13_7(q_du_c, q_lu_c, l2_de[("X", j)], ln_a, ln_b), "C.13-7", 0
                if bb or bs:
                    my, oy, sy = (0.3 * mo_final[("Y", i, 0 if bb else 1)] * wu_c / wu, "0,3·Mo (C.13.6.3.6)",
                                  (1 if bb else -1))
                else:
                    ln_a, ln_b = max(ly[j - 1] - c2_m, 0.65 * ly[j - 1]), max(ly[j] - c2_m, 0.65 * ly[j])
                    my, oy, sy = _momento_c13_7(q_du_c, q_lu_c, l2_de[("Y", i)], ln_a, ln_b), "C.13-7", 0
                # #559 P-02 (decisión de Wilmer, 2026-12-07): en la práctica los dos momentos transferidos actúan a la
                # vez sobre la esquina crítica de bo (tablero en damero, C.13.7.6.2, o combinación sísmica 100 % + 30 %).
                # Antes, en columnas interiores y de borde, se evaluaban por separado y el máximo podía quedar del lado
                # inseguro (Codex: 1,211 frente a 1,335 MPa en una columna interior).
                casos = [(mx, my, f"{nombre_c}: Mx {ox} y My {oy} a la vez")]
                gx, gy, aum = gvx0, gvy0, False
                if s.gamma_f_unitario_en_bordes and tipo != "interior":
                    limite_kn = (0.75 if tipo == "borde" else 0.5) * phi_v * bo * d / 1000   # C.13.5.3.3 (a)
                    if vu_c <= limite_kn:
                        aum = True
                        gx = 0.0 if sx else gx
                        gy = 0.0 if sy else gy
                v_dir = vu_c * 1000 / (bo * d)  # MPa
                casos_f1.append((wu_c, mx, my, sx, sy, aum and bool(sx), aum and bool(sy)))
                for mx_c, my_c, desc in casos:
                    for (px, py) in puntos:
                        ux = sx * (px - cx) if sx else abs(px - cx)
                        uy = sy * (py - cy) if sy else abs(py - cy)
                        v = v_dir + gx * mx_c * 1e6 * ux / jx + gy * my_c * 1e6 * uy / jy
                        if peor is None or v > peor[0]:
                            peor = (v, mx_c, my_c, desc, vu_c)
                            gvx, gvy, aumentado = gx, gy, aum
            vu = peor[4]
            cumple = peor[0] <= phi_v + 1e-12
            refuerzo = None
            if not cumple and s.refuerzo_punzonamiento == "estribos":
                refuerzo = disenar_estribos(s.fc_mpa, s.fyt_estribo_mpa, d, c1, c2, (bi, bd, bb, bs), vc, peor[0],
                                            s.barra_estribo_punzonamiento, (izq, der, aba, arr), casos_f1)
                cumple = refuerzo.cumple
            if not cumple:
                if refuerzo is not None:
                    motivos.append(f"Punzonamiento en la columna ({i + 1}, {j + 1}), {tipo}: vu = {peor[0]:.2f} MPa > "
                                   f"φvc = {phi_v:.2f} MPa y {refuerzo.motivo}")
                else:
                    motivos.append(f"Punzonamiento en la columna ({i + 1}, {j + 1}), {tipo}: vu = {peor[0]:.2f} MPa > "
                                   f"φvn = {phi_v:.2f} MPa. Aumente el espesor o la columna, o use ábaco o refuerzo "
                                   "para cortante (estribos de C.11.11.3 con refuerzo_punzonamiento='estribos').")
            integridad = None
            if s.verificar_integridad:
                integridad = [
                    integridad_c13385("X", c2, s.nucleo_columna_mm,
                                      [positivo_col.get(("X", j, k), (None, None)) for k in (i - 1, i) if 0 <= k < nx]),
                    integridad_c13385("Y", c1, s.nucleo_columna_mm,
                                      [positivo_col.get(("Y", i, k), (None, None)) for k in (j - 1, j) if 0 <= k < ny])]
            punz.append(sal.PunzonamientoColumna(
                eje_x=i + 1, eje_y=j + 1, tipo=tipo, d_mm=d, bo_mm=bo, b1_mm=b1, b2_mm=b2, vu_kn=vu,
                caso_momento=peor[3], mu_x_kn_m=peor[1], mu_y_kn_m=peor[2], gamma_v_x=gvx, gamma_v_y=gvy,
                gamma_f_aumentado=aumentado, jc_x_mm4=jx, jc_y_mm4=jy, vu_max_mpa=peor[0], phi_vc_mpa=phi_v, ecuacion_vc=ec,
                relacion_capacidad=phi_v / peor[0], cumple=cumple, refuerzo=refuerzo, integridad=integridad))

    factible_resistencia = not motivos
    flecha = None
    if s.deflexiones is not None:
        flecha = _flecha(s, h, d_kn, l_kn, armado)
        if flecha is None:
            avisos.append("La flecha no se calculó: alguna franja se quedó sin armado que cumpla.")
        else:
            supuestos += _SUPUESTOS_FLECHA
            if deflexion == "pendiente":
                deflexion = "cumple_calculada" if flecha.cumple else "no_cumple_calculada"
            elif not flecha.cumple:
                avisos.append("El espesor cumple la tabla C.9.5(c), que basta para la norma, pero la flecha calculada pasa del límite de la "
                              f"tabla C.9.5(b) en el panel ({flecha.panel_critico_x}, {flecha.panel_critico_y}): revísela si hay acabados delicados.")
            if flecha.cumple and not flecha.cumple_con_fisuracion_temprana:
                avisos.append("La flecha cumple con la fisuración de la NSR-10, pero no si la losa se fisura antes, con 2/3 del momento de fisuración "
                              "(criterio de ACI 318-19). La carga de los puntales y la retracción suelen fisurarla en obra: considere más espesor.")
    if deflexion == "pendiente":                                # #713: no hay factible global con deflexión pendiente
        motivos.append("Deflexión pendiente: espesor bajo la tabla C.9.5(c); dé los datos de `deflexiones` para calcular C.9.5.3.4."
                       if s.deflexiones is None else "Deflexión pendiente: sin armado completo no se puede calcular C.9.5.3.4.")
    elif deflexion == "no_cumple_calculada":
        motivos.append(f"Deflexión: no cumple la tabla C.9.5(b) en el panel ({flecha.panel_critico_x}, {flecha.panel_critico_y}).")
    factible = not motivos
    return sal.ResultadoLosaDosDirecciones(
        valor=sal.ValorLosaDosDirecciones(
            espesor_mm=h, espesor_minimo_tabla_mm=h_tabla, carga_muerta_kn_m2=d_kn, carga_viva_kn_m2=l_kn,
            wu_kn_m2=wu, metodo="diseño directo C.13.6", factible=factible,
            factible_resistencia=factible_resistencia, estado_deflexion=deflexion, deflexiones=flecha,
            motivo_no_factible=None if factible else " | ".join(motivos[:5]) + (
                f" | y {len(motivos) - 5} más" if len(motivos) > 5 else ""),
            direccion_capa_exterior=capa_ext, porticos=porticos, punzonamiento=punz),
        unidad_si=UNIDADES, ecuacion=ECUACION, referencia_normativa=REFERENCIA,
        supuestos=supuestos + [LIMITE_SISMICO], advertencias=avisos, en_borde_dominio=bool(avisos))
