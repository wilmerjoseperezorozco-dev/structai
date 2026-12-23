"""Muro de contención en voladizo por la API: entrada acotada y salida tipada campo por campo.

El cálculo es el de `muro_optimizador.optimizar` (#18), sin cambios: busca las dimensiones que cumplen estabilidad externa (Tabla H.6.9-1),
flexión y cortante, con el menor costo a los precios de referencia del proyecto. Aquí solo se valida la entrada y se ordena la salida.
Se ofrecen las tipologías estándar y con dentellón; contrafuertes, bandeja y tirantes siguen sin entrada propia.
"""
from __future__ import annotations

import math
import sys
from dataclasses import replace
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from . import muro_optimizador as mo  # noqa: E402
from .muro_contencion import LIM_ESTATICO, LIM_SISMICO, Relleno, ResultadoEstabilidad, SueloApoyo  # noqa: E402
from .muro_contencion_estructural import SUPUESTOS  # noqa: E402
from .muro_exportar import contorno  # noqa: E402
from .muro_refuerzo import COBERTURA_SUELO_MM, Franja  # noqa: E402
from .viga import DIAMETRO_MM, Materiales  # noqa: E402


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SolicitudMuro(_Modelo):
    altura_pantalla_m: float = Field(ge=1.0, le=8.0, description="Altura de la pantalla sobre la cara superior de la zapata")
    tipologia: Literal["estandar", "dentellon"] = "estandar"
    gamma_relleno_kn_m3: float = Field(ge=10.0, le=25.0)
    phi_relleno_deg: float = Field(ge=20.0, le=45.0, description="Ángulo de fricción efectivo del relleno, drenado")
    beta_deg: float = Field(0.0, ge=0.0, le=40.0, description="Inclinación de la superficie del relleno; menor que φ")
    sobrecarga_kpa: float = Field(ge=0.0, le=100.0, description="Sobrecarga viva sobre el relleno; 0 = sin sobrecarga")
    phi_apoyo_deg: float = Field(ge=0.0, le=45.0, description="Fricción del suelo de apoyo (estudio geotécnico)")
    c_apoyo_kpa: float = Field(0.0, ge=0.0, le=200.0, description="Adherencia en la base; 0 = no se cuenta")
    mu_base: Optional[float] = Field(None, gt=0.0, le=0.8, description="Rozamiento de la base; null = tan(2φ/3) (HIPÓTESIS)")
    q_adm_kpa: float = Field(ge=20.0, le=2000.0, description="Capacidad admisible del estudio geotécnico (NSR-10 H.4.2.3)")
    a_max_g: Optional[float] = Field(description="Aceleración máxima del terreno en g; null = sismo NO revisado (queda declarado)", ge=0.0, le=0.6)
    fc_mpa: float = Field(ge=21.0, le=42.0)
    fy_mpa: float = Field(ge=240.0, le=420.0)

    @model_validator(mode="after")
    def _talud(self):
        if self.beta_deg >= self.phi_relleno_deg:
            raise ValueError("beta_deg debe ser menor que phi_relleno_deg: un relleno más inclinado que su fricción no se sostiene")
        return self


class GeometriaMuroOut(_Modelo):
    altura_pantalla_m: float
    espesor_zapata_m: float
    ancho_base_m: float
    puntera_m: float
    talon_m: float
    espesor_corona_m: float
    espesor_base_m: float
    dentellon_profundidad_m: float = Field(description="0 = sin dentellón")
    dentellon_ancho_m: float
    desplante_m: float = Field(description="Terreno supuesto frente al muro sobre la cara inferior de la zapata")
    desnivel_m: float = Field(description="Diferencia entre el terreno de atrás y el de adelante")
    contorno: List[List[float]] = Field(description="Vértices [x, y] de la sección en m, desde la punta de la puntera")


class VerificacionMuro(_Modelo):
    condicion: Literal["estatica", "sismica"]
    nombre: str
    norma: str
    valor: float
    limite: float
    sentido: Literal["minimo", "maximo"]
    unidad: str
    cumple: bool


class RefuerzoMuro(_Modelo):
    elemento: Literal["pantalla", "puntera", "talon", "dentellon"]
    cara: str
    barra: str
    separacion_mm: float
    as_requerido_mm2_m: float
    as_provisto_mm2_m: float
    as_minimo_mm2_m: float
    mu_knm_m: float
    vu_kn_m: float
    phi_vc_kn_m: float
    cumple: bool


class CantidadesMuro(_Modelo):
    concreto_m3_m: float
    acero_kg_m: float
    encofrado_m2_m: float


class ValorMuro(_Modelo):
    cumple: bool
    tipologia: Literal["estandar", "dentellon"]
    sismo_revisado: bool
    geometria: GeometriaMuroOut
    ka: float
    mu_base: float
    kh: Optional[float]
    empuje_kn_m: float
    verificaciones: List[VerificacionMuro]
    refuerzo: List[RefuerzoMuro]
    acero_horizontal_pantalla: str
    acero_vertical_frontal_pantalla: str
    cantidades: CantidadesMuro = Field(description="Por metro lineal de muro")


class ResultadoMuro(ResultadoMotor):
    valor: ValorMuro


def _verificaciones(e: ResultadoEstabilidad, b: float, q_adm: float, lim: dict, cond: Literal["estatica", "sismica"]) -> List[VerificacionMuro]:
    filas = [
        ("Volcamiento", "Tabla H.6.9-1", e.fs_volcamiento, lim["vol"], "minimo", "FS"),
        ("Deslizamiento", "Tabla H.6.9-1", e.fs_deslizamiento, lim["des"], "minimo", "FS"),
        ("Excentricidad de la resultante", "Tabla H.6.9-1", abs(e.excentricidad_m), lim["exc"] * b, "maximo", "m"),
        ("Presión máxima en el suelo", "H.4.2.3" if cond == "estatica" else "H.4.2.3 · 2·q_adm (HIPÓTESIS)", e.q_max_kpa, lim["q"] * q_adm, "maximo", "kPa"),
    ]
    return [VerificacionMuro(condicion=cond, nombre=n, norma=r, valor=float(v), limite=float(t), sentido=s, unidad=u,
                             cumple=bool(v >= t if s == "minimo" else v <= t)) for n, r, v, t, s, u in filas]


# Cara del refuerzo principal: la pantalla se tracciona del lado del relleno; la puntera, por debajo;
# el dentellón, del lado de la puntera, donde el suelo lo empuja.
_CARAS = {"pantalla": "vertical, cara del relleno", "puntera": "inferior", "dentellon": "vertical, cara de la puntera"}


def _refuerzo(f: Franja, elemento: str, cara: str) -> RefuerzoMuro:
    return RefuerzoMuro(elemento=elemento, cara=cara, barra=f"#{f.dia}", separacion_mm=float(f.sep_mm), as_requerido_mm2_m=float(f.as_req_mm2_m),
                        as_provisto_mm2_m=float(f.as_prov_mm2_m), as_minimo_mm2_m=float(f.as_min_mm2_m), mu_knm_m=float(f.mu_knm_m),
                        vu_kn_m=float(f.vu_kn_m), phi_vc_kn_m=float(f.phi_vc_kn_m), cumple=bool(f.cumple))


def _d_contra_suelo(f: Franja) -> float:
    return f.h_mm - COBERTURA_SUELO_MM - DIAMETRO_MM[f.dia] / 2.0


def _por_que_no(caso: mo.CasoMuro, tipologia: str) -> str:
    """Motivos con las dimensiones máximas de la búsqueda: dice qué verificación no se deja resolver agrandando el muro."""
    lim = mo.LIMITES
    g = replace(mo._inicial(caso, tipologia, "lineal"), b_talon=lim["b_talon"][1], h_zapata=lim["h_zapata"][1], t_base=lim["t_base"][1])
    d = mo._evaluar(g, caso)
    return "" if d is None or not d.motivos else " Con la base más grande que se prueba sigue sin cumplir: " + "; ".join(d.motivos) + "."


def muro_contrato(s: SolicitudMuro) -> ResultadoMuro:
    caso = mo.CasoMuro(
        altura=s.altura_pantalla_m,
        relleno=Relleno(s.gamma_relleno_kn_m3, s.phi_relleno_deg, s.beta_deg, s.sobrecarga_kpa),
        apoyo=SueloApoyo(phi_deg=s.phi_apoyo_deg, q_adm_kpa=s.q_adm_kpa, c_kpa=s.c_apoyo_kpa, mu_base=s.mu_base),
        materiales=Materiales(fc=s.fc_mpa, fy=s.fy_mpa, fyt=s.fy_mpa), a_max_g=s.a_max_g)
    sol = mo.optimizar(caso, s.tipologia)
    if sol is None:
        raise ValueError(f"Ningún muro en voladizo con talón ≤ {mo.LIMITES['b_talon'][1]:g} m, zapata ≤ {mo.LIMITES['h_zapata'][1]:g} m y pantalla ≤ "
                         f"{mo.LIMITES['t_base'][1]:g} m cumple las verificaciones de NSR-10 (H.6.9-1 y Título C)." + _por_que_no(caso, s.tipologia))
    g, d = sol.geometria, sol.diseno
    est, sis = d.estabilidad, d.estabilidad_sismica
    verifs = _verificaciones(est, g.ancho_base, s.q_adm_kpa, LIM_ESTATICO, "estatica")
    if sis is not None:
        verifs += _verificaciones(sis, g.ancho_base, s.q_adm_kpa, LIM_SISMICO, "sismica")
    # Mismo criterio de recubrimiento que usa el diseño: con 75 mm el talón se arma abajo; con 40/50 mm, arriba.
    talon_abajo = math.isclose(d.talon.d_mm, _d_contra_suelo(d.talon), abs_tol=0.5)
    ref = [_refuerzo(d.pantalla, "pantalla", _CARAS["pantalla"]), _refuerzo(d.puntera, "puntera", _CARAS["puntera"]),
           _refuerzo(d.talon, "talon", "inferior" if talon_abajo else "superior")]
    if d.dentellon is not None:
        ref.append(_refuerzo(d.dentellon, "dentellon", _CARAS["dentellon"]))
    adv = ["Relleno drenado: no se incluye empuje de agua. Exige drenaje detrás del muro (H.6.5)."]
    if sis is None:
        adv.append("Sismo NO revisado: no se entregó a_max_g (H.6.8).")
    if sol.variables_en_limite:
        adv.append("Dimensiones en el máximo de la búsqueda: " + ", ".join(sol.variables_en_limite) + ".")
    supuestos = [x for x in SUPUESTOS if not x.startswith(("Bandeja", "Contrafuertes", "Anclajes") + (() if g.tiene_dentellon else ("Dentellón",)))]
    supuestos += [
        "Empuje activo de Rankine en el plano vertical del extremo del talón (HIPÓTESIS); con sismo, Mononobe-Okabe con el incremento a 0,6 h (H.6.8, HIPÓTESIS).",
        f"Desplante supuesto de {g.desplante:g} m (mínimo de H.6.7); el suelo delante del muro no se cuenta como resistencia.",
        "Rozamiento de la base: " + ("valor entregado." if s.mu_base is not None else "tan(2φ/3) (HIPÓTESIS)."),
        "Dimensiones por búsqueda local en pasos de 50 mm con precios de referencia del proyecto: es una solución que cumple, no el óptimo global.",
        f"Espesor de corona fijo de {g.t_corona:g} m por construcción.",
    ]
    return ResultadoMuro(
        valor=ValorMuro(
            cumple=bool(d.cumple), tipologia=s.tipologia, sismo_revisado=sis is not None,
            geometria=GeometriaMuroOut(
                altura_pantalla_m=g.h_pantalla, espesor_zapata_m=g.h_zapata, ancho_base_m=round(g.ancho_base, 4), puntera_m=g.b_puntera, talon_m=round(g.b_talon, 4),
                espesor_corona_m=g.t_corona, espesor_base_m=g.t_base, dentellon_profundidad_m=g.dentellon_prof,
                dentellon_ancho_m=g.dentellon_ancho if g.tiene_dentellon else 0.0, desplante_m=g.desplante,
                desnivel_m=round(g.h_pantalla + g.h_zapata - g.desplante, 4), contorno=[[round(float(x), 4), round(float(y), 4)] for x, y in contorno(g)]),
            ka=float(est.ka), mu_base=float(est.mu_usado), kh=None if sis is None else float(sis.kh), empuje_kn_m=float(est.empuje_kn_m),
            verificaciones=verifs, refuerzo=ref, acero_horizontal_pantalla=d.acero_horizontal_pantalla,
            acero_vertical_frontal_pantalla=d.acero_vertical_frontal_pantalla,
            cantidades=CantidadesMuro(concreto_m3_m=float(d.concreto_m3_m), acero_kg_m=float(d.acero_kg_m), encofrado_m2_m=float(d.encofrado_m2_m))),
        unidad_si="Dimensiones en m; fuerzas en kN/m; momentos en kN·m/m; presiones en kPa; acero en mm²/m; cantidades por metro de muro",
        ecuacion="Ka de Rankine; FS volcamiento = ΣM estabilizante/ΣM volcante; FS deslizamiento = (ΣV·μ + c·B)/ΣH; q = ΣV/B·(1 ± 6e/B); "
                 "flexión y cortante por franja de 1 m con 1,2D + 1,6H + 1,6L",
        referencia_normativa="NSR-10 H.6.5, H.6.7, H.6.8, Tabla H.6.9-1, B.2.4.2, C.7.7.1, C.10.5.1, C.11.2.1.1, C.14.3",
        supuestos=supuestos, en_borde_dominio=bool(sol.variables_en_limite), advertencias=adv)
