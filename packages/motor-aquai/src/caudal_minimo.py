"""Caudal mínimo Q95 de tamizaje en ríos permanentes sin aforo, con su intervalo del 90 % comprobado (#1568, DVT).

    ln Q95 = a + b ln A + c ln P + d ln P3

A: área (km²). P: lluvia media anual de la cuenca (mm). P3: media de los tres meses más secos (mm/mes), que no tienen que ser seguidos.
Q95 es el caudal medio diario que el río supera el 95 % de los días.

Las constantes salen de 288 cuencas de CAMELS-COL (Jimenez y otros, CC BY 4.0, doi:10.5281/zenodo.23598410). Se congelaron antes de leer el caudal de
161 estaciones que no se habían usado, y allí el intervalo cubrió el 90 % (scripts/hidro/RESULTADOS_CAUDAL_MINIMO.md). Se reconstruyen con
scripts/hidro/caudal_minimo.py calibrar.

NO es el caudal ambiental ni el ecológico, no es el 7Q10 y no reemplaza el aforo ni el estudio que exija la autoridad ambiental.
"""
from __future__ import annotations

import math
from typing import Annotated, List, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .caudal_regional import AbstencionCaudal, Region        # también deja contrato-motor en la ruta de importación
from contrato_motor.abstencion import debe_abstenerse  # noqa: E402

COEFICIENTES = (-13.39646642476128, 0.9965154695136941, 0.5982746518989615, 0.9180116619108777)
LIMITES = {"seco": (-2.4729777370372097, 1.448759627763867), "humedo": (-1.606015883657339, 0.8148304527804209)}
CORTE_SECO_MM = 50.0
BANDA_CORTE_MM = (45.0, 55.0)
AREA_KM2 = (24.99, 17008.09)
LLUVIA_ANUAL_MM = (789.0, 8813.0)
LLUVIA_SECA_MM = (13.6, 606.6)
N_CALIBRACION, N_COMPROBACION = 288, 161
COMPROBACION_POR_REGION = {"Andina": 89, "Caribe": 27, "Pacifica": 30, "Orinoquia": 11, "Amazonia": 4}
COBERTURA, COBERTURA_IC95, FACTOR_TIPICO = 0.9006211180124224, (0.8363636363636363, 0.9562055200729928), 1.665820033042778
FALLA_POR_ABAJO = 0.08074534161490683
MM_ANIO = 365.25 * 86400 / 1000                           # 1 m³/s sobre 1 km², en mm/año
AVISO_AUTORIDAD = ("No es el caudal ambiental ni el ecológico, y no reemplaza el aforo ni el estudio que exija la autoridad ambiental para una concesión, "
                   "una captación o un vertimiento.")
REFERENCIA = "StructAI #1568: intervalo comprobado en 161 estaciones no usadas; no es un método normativo (la Res. 0330 de 2017 no lo prevé)"


class SolicitudCaudalMinimo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    area_km2: float = Field(ge=AREA_KM2[0], le=AREA_KM2[1], description="Área de la cuenca hasta el punto, en km². Rango calibrado: 25 a 17 008 km²")
    lluvia_mensual_mm: Annotated[List[Annotated[float, Field(ge=0, le=2000)]], Field(min_length=12, max_length=12)] = Field(
        description="Lluvia media de la CUENCA en cada mes, de enero a diciembre, en mm/mes. Promedio de muchos años, no de un año solo")
    region: Region = Field(description="Región natural de la cuenca")
    se_seca: bool = Field(description="¿El río se seca algún año? Si se seca, el motor se abstiene")
    regulacion_aguas_arriba: Literal["no", "si", "desconocida"] = Field(description="¿Hay embalses, trasvases o captaciones grandes aguas arriba?")

    @model_validator(mode="after")
    def _lluvia_en_dominio(self):
        p, s = lluvias(self.lluvia_mensual_mm)
        for nombre, v, (a, b) in (("lluvia anual", p, LLUVIA_ANUAL_MM), ("media de los tres meses más secos", s, LLUVIA_SECA_MM)):
            if not a <= v <= b:
                raise ValueError(f"La {nombre} es {v:.1f} mm y el método solo está calibrado entre {a:g} y {b:g} mm: no doy un caudal mínimo. Revise que sean mm por mes, o afore el río.")
        return self


class CaudalMinimo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q95_m3s: float = Field(description="Valor central del caudal que se supera el 95 % de los días")
    ic90_inferior_m3s: float
    ic90_superior_m3s: float
    q95_l_s_km2: float
    lluvia_anual_mm: float
    lluvia_tres_meses_secos_mm: float
    meses_secos: List[int] = Field(description="Números de los tres meses más secos (1 = enero)")
    clase_estiaje: Literal["seco", "humedo"]
    limite_superior_recortado: bool = Field(description="El límite superior se bajó a toda la lluvia de la cuenca")
    en_borde_dominio: bool
    factor_error_tipico: float = Field(description="exp(mediana |ln Q̂ − ln Q|) en las estaciones de comprobación")
    cobertura_ic90_comprobada: float
    cobertura_ic95: List[float]
    estaciones_calibracion: int
    estaciones_comprobacion: int
    estaciones_comprobacion_en_region: int
    ecuacion: str
    unidad_si: Literal["m³/s"] = "m³/s"
    referencia: str
    uso: Literal["tamizaje"] = "tamizaje"
    estado_evidencia: Literal["CANDIDATA"] = "CANDIDATA"
    supuestos: List[str]
    advertencias: List[str]


def lluvias(meses) -> tuple[float, float]:
    """(lluvia anual, media de los tres meses más secos)."""
    return math.fsum(meses), math.fsum(sorted(meses)[:3]) / 3


def caudal_minimo(sol: SolicitudCaudalMinimo) -> CaudalMinimo:
    if sol.se_seca:
        regla = debe_abstenerse({"tema": "caudal_minimo_regional", "regimen": "intermitente"})
        raise AbstencionCaudal(f"{regla.mensaje} [{regla.id}]" if regla else "El río se seca y ninguna cuenca de la calibración lo hace: no doy un caudal mínimo.")
    p, s = lluvias(sol.lluvia_mensual_mm)
    a, b, c, d = COEFICIENTES
    central = math.exp(a + b * math.log(sol.area_km2) + c * math.log(p) + d * math.log(s))
    clase = "seco" if s < CORTE_SECO_MM else "humedo"
    inferior, superior = (central * math.exp(r) for r in LIMITES[clase])
    tope = p * sol.area_km2 / MM_ANIO                      # del río no puede salir más agua que la que llueve
    borde = BANDA_CORTE_MM[0] <= s <= BANDA_CORTE_MM[1]
    avisos = [AVISO_AUTORIDAD,
              f"Tamizaje, no caudal de diseño: el error típico es de {FACTOR_TIPICO:.1f} veces. En 8 de cada 100 ríos de la comprobación el caudal real quedó por debajo del límite inferior."
              .replace(".", ",", 1)]
    if sol.regulacion_aguas_arriba != "no":
        avisos.append("Con embalses, trasvases o captaciones aguas arriba el caudal mínimo real puede ser muy distinto." if sol.regulacion_aguas_arriba == "si" else
                      "No se sabe si hay embalses o captaciones aguas arriba: averígüelo antes de usar este valor.")
    n = COMPROBACION_POR_REGION[sol.region]
    if n < 30:
        avisos.append(f"En la región {sol.region} la comprobación tuvo solo {n} estaciones: el intervalo no se pudo confirmar por separado allí.")
    if borde:
        avisos.append("Los meses secos están cerca de 50 mm, donde cambia el ancho del intervalo: un error pequeño en la lluvia cambia los límites.")
    if superior > tope:
        avisos.append("El límite superior se recortó a toda la lluvia que cae en la cuenca.")
    return CaudalMinimo(
        q95_m3s=central, ic90_inferior_m3s=inferior, ic90_superior_m3s=min(superior, tope), q95_l_s_km2=central / sol.area_km2 * 1000, lluvia_anual_mm=p, lluvia_tres_meses_secos_mm=s,
        meses_secos=sorted(sorted(range(1, 13), key=lambda m: (sol.lluvia_mensual_mm[m - 1], m))[:3]), clase_estiaje=clase, limite_superior_recortado=superior > tope, en_borde_dominio=borde,
        factor_error_tipico=FACTOR_TIPICO, cobertura_ic90_comprobada=COBERTURA, cobertura_ic95=list(COBERTURA_IC95), estaciones_calibracion=N_CALIBRACION, estaciones_comprobacion=N_COMPROBACION,
        estaciones_comprobacion_en_region=n, ecuacion=f"Q95 = {math.exp(a):.4g} · A^{b:.3f} · P^{c:.3f} · P3^{d:.3f}", referencia=REFERENCIA,
        supuestos=["El río es permanente: ninguna cuenca de la calibración se seca",
                   "La lluvia es el promedio de varios años sobre toda la cuenca, no la de un pluviómetro ni la de un año",
                   "El clima y el uso del agua se parecen a los del registro histórico",
                   "Caudal medio diario; el mínimo de un instante puede ser menor"],
        advertencias=avisos)
