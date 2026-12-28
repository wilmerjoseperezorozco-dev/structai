"""Piezas comunes de las losas con nervios y de las losas sobre vigas (auditoría de losas, refs #122 y #445)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field

from . import schemas_salida as sal
from .viga import AREA_MM2, DIAMETRO_MM, GAMMA_CONCRETO_REFORZADO_KN_M3, cuantia_minima_retraccion

GAMMA = GAMMA_CONCRETO_REFORZADO_KN_M3
PHI_FLEXION, PHI_CORTANTE = 0.90, 0.75       # C.9.3.2.1 y C.9.3.2.3
EPS_T_MIN = 0.005
FACTOR_VC_NERVIO = 1.10                      # C.8.13.8
ANCHO_MIN_NERVIO_MM = 100.0                  # C.8.13.2 (arriba; el promedio puede bajar a 80)
ESBELTEZ_MAX_NERVIO = 5.0                    # C.8.13.2
SEP_MAX = {1: (2.5, 1200.0), 2: (3.5, 1500.0)}   # C.8.13.3: (veces el espesor total, mm)
ESPESOR_MIN_DIAFRAGMA_MM = 50.0              # C.21.11.6
BARRAS_NERVIO = ("3", "4", "5", "6", "7", "8")
DIAMETROS_MALLA_MM = (4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0)
PASO_MALLA_MM = 150.0
FIRMA = "Un optimizador propone; el ingeniero firma."


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Comprobacion(sal._Valor):
    nombre: str
    valor: float
    limite: float
    unidad: str
    sentido: str = Field(description="«min»: el valor debe ser al menos el límite; «max»: a lo sumo el límite")
    cumple: bool
    norma: str


class RefuerzoNervio(sal._Valor):
    ubicacion: str
    mu_kn_m: float = Field(description="Por nervio")
    n_barras: Optional[int] = None
    barra: Optional[str] = None
    d_mm: Optional[float] = None
    as_requerida_mm2: Optional[float] = None
    as_minima_mm2: Optional[float] = None
    as_provista_mm2: Optional[float] = None
    phi_mn_kn_m: Optional[float] = None
    motivo_no_factible: Optional[str] = None


class CortanteNervio(sal._Valor):
    ubicacion: str
    vu_kn: float = Field(description="Por nervio, a la distancia d de la cara del apoyo (C.11.1.3)")
    phi_vc_kn: float
    cumple_sin_estribos: bool
    estribo_3_dos_ramas_cada_mm: Optional[float] = Field(None, description="Separación si hacen falta estribos #3; nulo si no")
    cumple: bool


class RefuerzoLoseta(sal._Valor):
    mu_kn_m_por_m: float = Field(description="Flexión de la loseta entre nervios, wu·c²/12")
    as_requerida_mm2_m: float
    malla_diametro_mm: Optional[float] = Field(None, description="Malla cuadrada de alambres cada 150 mm; nulo si ninguna alcanza")
    malla_as_mm2_m: Optional[float] = None
    gobierna: str


def minimo(nombre, valor, limite, unidad, norma) -> Comprobacion:
    return Comprobacion(nombre=nombre, valor=valor, limite=limite, unidad=unidad, sentido="min",
                        cumple=valor >= limite - 1e-9, norma=norma)


def maximo(nombre, valor, limite, unidad, norma) -> Comprobacion:
    return Comprobacion(nombre=nombre, valor=valor, limite=limite, unidad=unidad, sentido="max",
                        cumple=valor <= limite + 1e-9, norma=norma)


def comprobaciones_nervadas(direcciones: int, h: float, loseta: float, bw: float, s: float, permanente: bool) -> List[Comprobacion]:
    """Geometría de C.8.13. `permanente`: el aligeramiento queda en la losa y cumple C.8.13.5 (arcilla o concreto)."""
    k, tope = SEP_MAX[direcciones]
    libre = s - bw
    t_min = max(45.0, libre / 20) if permanente else max(50.0, libre / 12)
    return [
        minimo("Ancho del nervio", bw, ANCHO_MIN_NERVIO_MM, "mm", "C.8.13.2"),
        maximo("Altura del nervio bajo la loseta", h - loseta, ESBELTEZ_MAX_NERVIO * bw, "mm", "C.8.13.2"),
        maximo("Separación entre ejes de nervios", s, min(k * h, tope), "mm", "C.8.13.3"),
        minimo("Espesor de la loseta superior", loseta, t_min, "mm", "C.8.13.5.2" if permanente else "C.8.13.6.1"),
        minimo("Loseta como diafragma sísmico", loseta, ESPESOR_MIN_DIAFRAGMA_MM, "mm", "C.21.11.6"),
    ]


def inercia_t(bf: float, hf: float, bw: float, h: float) -> Tuple[float, float]:
    """(I bruta, distancia del centroide a la cara superior) de una sección T, en mm⁴ y mm."""
    a1, a2 = bf * hf, bw * (h - hf)
    y = (a1 * hf / 2 + a2 * (hf + h) / 2) / (a1 + a2)
    return (bf * hf ** 3 / 12 + a1 * (y - hf / 2) ** 2 + bw * (h - hf) ** 3 / 12 + a2 * ((hf + h) / 2 - y) ** 2, y)


def resistencia_t(As: float, d: float, bf: float, hf: float, bw: float, fc: float, fy: float) -> Tuple[float, float]:
    """(Mn en kN·m, εt) con bloque de Whitney; bf = bw para sección rectangular."""
    t = As * fy
    a = t / (0.85 * fc * bf)
    if a <= hf or bf <= bw:
        mn = t * (d - a / 2)
    else:
        cf = 0.85 * fc * (bf - bw) * hf
        a = (t - cf) / (0.85 * fc * bw)
        mn = cf * (d - hf / 2) + (t - cf) * (d - a / 2)
    beta1 = min(0.85, max(0.65, 0.85 - 0.05 * (fc - 28) / 7))
    c = a / beta1
    return mn / 1e6, 0.003 * (d - c) / c


def as_requerida(mu: float, d: float, bf: float, hf: float, bw: float, fc: float, fy: float) -> Optional[float]:
    """As (mm²) tal que φMn = Mu por bisección sobre la rama controlada por tracción; None si no alcanza."""
    lo, hi = 0.0, 0.85 * fc * (bw * d + (bf - bw) * min(hf, d)) / fy
    for _ in range(60):                                       # mayor As con εt ≥ 0,005
        m = (lo + hi) / 2
        lo, hi = (m, hi) if resistencia_t(m, d, bf, hf, bw, fc, fy)[1] >= EPS_T_MIN else (lo, m)
    tope = lo
    if PHI_FLEXION * resistencia_t(tope, d, bf, hf, bw, fc, fy)[0] < mu:
        return None
    lo, hi = 0.0, tope
    for _ in range(60):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if m == 0 or PHI_FLEXION * resistencia_t(m, d, bf, hf, bw, fc, fy)[0] < mu else (lo, m)
    return hi


@dataclass(frozen=True)
class Nervio:
    bf: float
    hf: float
    bw: float
    h: float
    fc: float
    fy: float
    recubrimiento: float          # libre hasta la barra longitudinal


def disenar_nervio(ubicacion: str, mu: float, n: Nervio, negativo: bool, capa_mm: float = 0.0) -> RefuerzoNervio:
    """Menor área de 1 a 3 barras iguales en una capa. En negativo comprime el alma (bw); en positivo, la loseta (T).

    `capa_mm`: lo que baja el peralte por quedar en la segunda capa (nervios que se cruzan).
    """
    bf = n.bw if negativo else n.bf
    motivo, mejor = "El momento excede la capacidad del nervio: aumente la altura o el ancho.", None
    for barra in BARRAS_NERVIO:
        db = DIAMETRO_MM[barra]
        d = n.h - n.recubrimiento - capa_mm - db / 2
        if d <= n.hf:
            continue
        req = as_requerida(mu, d, bf, n.hf, n.bw, n.fc, n.fy)
        if req is None:
            continue
        # C.10.5.1; C.10.5.3 permite 4/3 de lo requerido
        as_min = min(max(0.25 * math.sqrt(n.fc), 1.4) * n.bw * d / n.fy, 4 / 3 * req)
        for k in (1, 2, 3):
            As = k * AREA_MM2[barra]
            if As < max(req, as_min):
                continue
            # C.7.6.1. El acero negativo puede repartirse en la loseta (C.10.6.6); el positivo debe caber en el nervio.
            if not negativo and 2 * n.recubrimiento + k * db + (k - 1) * max(25.0, db) > n.bw:
                motivo = "Las barras no caben en una capa del nervio (C.7.6.1): aumente el ancho o la altura."
                continue
            mn, eps = resistencia_t(As, d, bf, n.hf, n.bw, n.fc, n.fy)
            if eps < EPS_T_MIN:
                motivo = "La sección no queda controlada por tracción (εt < 0,005): aumente la altura o el ancho."
                continue
            if mejor is None or As < mejor.as_provista_mm2 - 1e-9:
                mejor = RefuerzoNervio(ubicacion=ubicacion, mu_kn_m=mu, n_barras=k, barra=barra, d_mm=d, as_requerida_mm2=req,
                                       as_minima_mm2=as_min, as_provista_mm2=As, phi_mn_kn_m=PHI_FLEXION * mn)
            break
    return mejor or RefuerzoNervio(ubicacion=ubicacion, mu_kn_m=mu, motivo_no_factible=motivo)


def cortante_nervio(ubicacion: str, vu: float, d: float, n: Nervio, factor_vc: float = FACTOR_VC_NERVIO) -> CortanteNervio:
    """C.11-3 con el 10 % de C.8.13.8. Si falta, estribos #3 de dos ramas (C.11.4.5 y C.11.4.7)."""
    raiz = math.sqrt(n.fc)
    vc = factor_vc * 0.17 * raiz * n.bw * d / 1000
    ok = vu <= PHI_CORTANTE * vc + 1e-9
    sep, cumple = None, ok
    if not ok:
        vs = vu / PHI_CORTANTE - vc
        # Dos ramas #3 con recubrimiento y dobladillo: por debajo de 120 mm de ancho no hay espacio razonable
        if n.bw >= 120 and vs <= 0.66 * raiz * n.bw * d / 1000:
            tope = min(d / 2, 600.0) if vs <= 0.33 * raiz * n.bw * d / 1000 else min(d / 4, 300.0)
            fyt = min(n.fy, 420.0)
            av = 2 * AREA_MM2["3"]
            s_av_min = av * fyt / (max(0.062 * raiz, 0.35) * n.bw)
            sep = math.floor(min(tope, av * fyt * d / 1000 / vs, s_av_min) / 10) * 10
            cumple = sep >= 50
            sep = float(sep) if cumple else None
    return CortanteNervio(ubicacion=ubicacion, vu_kn=vu, phi_vc_kn=PHI_CORTANTE * vc, cumple_sin_estribos=ok,
                          estribo_3_dos_ramas_cada_mm=sep, cumple=cumple)


def refuerzo_loseta(loseta: float, libre_mm: float, wu: float, fc: float, fy: float) -> RefuerzoLoseta:
    """Malla de la loseta: el mayor de C.7.12 y la flexión entre nervios, con la malla a media altura (d = t/2)."""
    mu = wu * (libre_mm / 1000) ** 2 / 12
    d = loseta / 2
    temp = cuantia_minima_retraccion(fy) * 1000 * loseta
    flex = as_requerida(mu, d, 1000.0, loseta, 1000.0, fc, fy)
    if flex is None:
        return RefuerzoLoseta(mu_kn_m_por_m=mu, as_requerida_mm2_m=temp, gobierna="la loseta no resiste la flexión entre nervios")
    req = max(temp, flex)
    paso = min(PASO_MALLA_MM, 5 * loseta)
    for dm in DIAMETROS_MALLA_MM:
        As = math.pi * dm * dm / 4 * 1000 / paso
        if As >= req - 1e-9:
            return RefuerzoLoseta(mu_kn_m_por_m=mu, as_requerida_mm2_m=req, malla_diametro_mm=dm, malla_as_mm2_m=As,
                                  gobierna="retracción y temperatura (C.7.12)" if temp >= flex else "flexión entre nervios")
    return RefuerzoLoseta(mu_kn_m_por_m=mu, as_requerida_mm2_m=req, gobierna="ninguna malla de hasta 8 mm cada 150 mm alcanza")
