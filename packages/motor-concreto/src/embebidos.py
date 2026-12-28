"""Tuberías y conductos dentro de losas, vigas, muros y columnas: NSR-10 C.6.3 y C.8.13.7.

Agua, sanitarias y eléctricas comparten la misma regla: diámetro EXTERIOR frente al espesor, separación entre ejes, concreto a
cada cara y refuerzo que las cruza. En columnas manda el área (4 %).
"""
from __future__ import annotations

import math
from typing import Annotated, List, Literal, Optional, Union

from pydantic import Field

from . import losas_comunes as lc
from . import schemas_salida as sal

FRACCION_ESPESOR = 1 / 3          # C.6.3.5.1
SEPARACION_DIAMETROS = 3.0        # C.6.3.5.2
RECUB_INTERIOR_MM, RECUB_EXPUESTO_MM = 20.0, 40.0      # C.6.3.10
CUANTIA_NORMAL = 0.002            # C.6.3.11
FRACCION_COLUMNA = 0.04           # C.6.3.4
HOLGURA_LOSETA_MM = 25.0          # C.8.13.7
BAJO_DUCTO_MM = 5.0               # los 25 mm se reparten 20 arriba (C.6.3.10) y 5 abajo


class _Placa(lc.Entrada):
    expuesto: bool = Field(..., description="Superficie a la intemperie o en contacto con el suelo")


class LosaMacizaE(_Placa):
    tipo: Literal["losa_maciza"]
    espesor_mm: float = Field(..., ge=50, le=1000)


class LosaNervadaE(_Placa):
    tipo: Literal["losa_nervada"]
    altura_total_mm: float = Field(..., ge=100, le=1000)
    loseta_superior_mm: float = Field(..., ge=30, le=300)


class LosaColaboranteE(_Placa):
    tipo: Literal["losa_colaborante"]
    concreto_sobre_cresta_mm: float = Field(..., ge=30, le=300)


class MuroE(_Placa):
    tipo: Literal["muro"]
    espesor_mm: float = Field(..., ge=80, le=1000)


class VigaE(_Placa):
    tipo: Literal["viga"]
    ancho_mm: float = Field(..., ge=100, le=2000)
    altura_mm: float = Field(..., ge=150, le=3000)


class ColumnaE(_Placa):
    tipo: Literal["columna"]
    lado_1_mm: float = Field(..., ge=200, le=3000)
    lado_2_mm: float = Field(..., ge=200, le=3000)


class Tuberia(lc.Entrada):
    uso: Literal["agua", "sanitaria", "electrica", "gas", "otra"]
    diametro_exterior_mm: float = Field(..., gt=0, le=600, description="Exterior, no el nominal: un PVC sanitario de 4 pulgadas mide 114 mm")
    cantidad: int = Field(1, ge=1, le=50)
    separacion_ejes_mm: float = Field(..., gt=0, le=20000, description="Al ducto vecino más cercano, entre ejes; si va solo, la distancia "
                                                                       "a la que esté el siguiente")
    material: Literal["pvc", "acero", "cobre", "aluminio"]


class SolicitudEmbebidos(lc.Entrada):
    elemento: Annotated[Union[LosaMacizaE, LosaNervadaE, LosaColaboranteE, MuroE, VigaE, ColumnaE], Field(discriminator="tipo")]
    tuberias: List[Tuberia] = Field(..., min_length=1, max_length=50)


class RevisionTuberia(sal._Valor):
    uso: str
    diametro_exterior_mm: float
    comprobaciones: List[lc.Comprobacion]
    cumple: bool
    recomendacion: str


class ValorEmbebidos(sal._Valor):
    cumple: bool
    elemento: str
    diametro_maximo_mm: float = Field(description="Mayor diámetro exterior de un ducto que cumple en este elemento")
    refuerzo_normal_mm2_m: Optional[float] = Field(None, description="C.6.3.11: 0,002 veces el área de concreto, cruzando el ducto; "
                                                                     "nulo en columnas")
    area_ocupada_porcentaje: Optional[float] = Field(None, description="Solo columnas")
    tuberias: List[RevisionTuberia]


class ResultadoEmbebidos(sal.ResultadoMotor):
    valor: ValorEmbebidos


def _espesor(e) -> float:
    """Espesor del que se toma el tercio. En vigas, la menor dimensión (la norma habla de «espesor total»: HIPÓTESIS)."""
    if e.tipo == "viga":
        return min(e.ancho_mm, e.altura_mm)
    return e.concreto_sobre_cresta_mm if e.tipo == "losa_colaborante" else (e.altura_total_mm if e.tipo == "losa_nervada" else e.espesor_mm)


def _zona(e) -> float:
    """Espesor de concreto donde físicamente va el ducto (la loseta en una nervada)."""
    return e.loseta_superior_mm if e.tipo == "losa_nervada" else _espesor(e)


def _holgura(rec: float) -> float:
    """Lo que la loseta debe exceder al ducto: C.8.13.7, o más si la cara superior pide 40 mm de recubrimiento."""
    return max(HOLGURA_LOSETA_MM, rec + BAJO_DUCTO_MM)


def diametro_maximo(e) -> float:
    if e.tipo == "columna":
        return math.sqrt(4 * FRACCION_COLUMNA * e.lado_1_mm * e.lado_2_mm / math.pi)
    rec = RECUB_EXPUESTO_MM if e.expuesto else RECUB_INTERIOR_MM
    hueco = e.loseta_superior_mm - _holgura(rec) if e.tipo == "losa_nervada" else _zona(e) - 2 * rec
    return max(0.0, min(_espesor(e) * FRACCION_ESPESOR, hueco))


def revisar_embebidos(s: SolicitudEmbebidos) -> ResultadoEmbebidos:
    e, avisos = s.elemento, []
    if e.tipo == "losa_nervada" and e.loseta_superior_mm >= e.altura_total_mm:
        raise ValueError("La loseta debe ser más delgada que la altura total de la losa.")
    dmax = diametro_maximo(e)
    rec = RECUB_EXPUESTO_MM if e.expuesto else RECUB_INTERIOR_MM
    ocup = None
    if e.tipo == "columna":
        ocup = 100 * sum(t.cantidad * math.pi * t.diametro_exterior_mm ** 2 / 4 for t in s.tuberias) / (e.lado_1_mm * e.lado_2_mm)
    filas = []
    for t in s.tuberias:
        D = t.diametro_exterior_mm
        if e.tipo == "columna":
            comp = [lc.maximo("Área de todos los ductos", ocup, 100 * FRACCION_COLUMNA, "% de la sección", "C.6.3.4")]
        else:
            comp = [lc.maximo("Diámetro exterior", D, _espesor(e) * FRACCION_ESPESOR, "mm", "C.6.3.5.1")]
            if e.tipo == "losa_nervada":
                comp.append(lc.minimo("Espesor de la loseta", e.loseta_superior_mm, D + _holgura(rec), "mm", "C.8.13.7, C.6.3.10"))
            else:
                comp.append(lc.minimo("Concreto a cada cara, con el ducto centrado", (_zona(e) - D) / 2, rec, "mm", "C.6.3.10"))
            comp.append(lc.minimo("Separación entre ejes", t.separacion_ejes_mm, SEPARACION_DIAMETROS * D, "mm", "C.6.3.5.2"))
        ok = all(c.cumple for c in comp)
        cabe = e.tipo == "columna" or all(c.cumple for c in comp[:-1])
        if ok:
            rec_txt = "Cumple. No corte, doble ni mueva el refuerzo para pasarla (C.6.3.12)."
        elif e.tipo == "columna":
            rec_txt = "Saque la tubería de la columna y llévela por un buitrón o ducto vertical."
        elif cabe:
            rec_txt = f"Cabe, pero sepárela al menos {SEPARACION_DIAMETROS * D:.0f} mm entre ejes de la vecina."
        elif e.tipo == "losa_nervada":
            rec_txt = "No cabe en la loseta: llévela entre nervios, paralela a ellos, o colgada bajo la losa; no corte nervios."
        elif e.tipo == "losa_colaborante":
            rec_txt = "No cabe sobre la lámina: llévela colgada bajo la losa. No la acueste en los valles: quita sección al concreto."
        elif e.tipo == "viga":
            rec_txt = "Pásela por debajo de la viga o con un pase diseñado por el ingeniero, lejos de los nudos."
        else:
            rec_txt = "No la embeba: llévela colgada, por un buitrón o por un muro no estructural."
        filas.append(RevisionTuberia(uso=t.uso, diametro_exterior_mm=D, comprobaciones=comp, cumple=ok, recomendacion=rec_txt))
        if t.material == "aluminio":
            avisos.append("Aluminio en contacto con concreto: exige recubrimiento o protección (C.6.3.2).")
        if t.uso in ("agua", "gas"):
            avisos.append("Pruebe la tubería antes de vaciar; hasta que el concreto alcance su resistencia solo admite agua a no más de "
                          "32 °C y 0,35 MPa (C.6.3.8).")
    if e.tipo == "losa_colaborante":
        avisos.append("La NSR-10 (F.4.7) no da regla propia para ductos en losa colaborante: se aplica C.6.3 al concreto sobre la cresta "
                      "(HIPÓTESIS conservadora). Los ductos también pueden cambiar la resistencia al fuego del sistema.")
    if e.tipo == "losa_nervada":
        avisos.append(f"Deje al menos {rec:.0f} mm de concreto ENCIMA del ducto: C.8.13.7 solo pide 25 mm en total y C.6.3.10 pide "
                      f"{rec:.0f} en la cara (HIPÓTESIS: se cumplen las dos con el ducto pegado abajo).")
    if e.tipo in ("viga", "columna"):
        avisos.append("No pase tuberías por el nudo viga-columna ni por las zonas de confinamiento sin un diseño específico.")
    cumple = all(f.cumple for f in filas)
    avisos = list(dict.fromkeys(avisos))
    return ResultadoEmbebidos(
        valor=ValorEmbebidos(cumple=cumple, elemento=e.tipo, diametro_maximo_mm=dmax,
                             refuerzo_normal_mm2_m=None if e.tipo == "columna" else CUANTIA_NORMAL * 1000 * _zona(e),
                             area_ocupada_porcentaje=ocup, tuberias=filas),
        unidad_si="mm, mm²/m, %",
        ecuacion="D ≤ t/3; separación ≥ 3D; (t − D)/2 ≥ recubrimiento; en nervadas, loseta ≥ D + 25 mm; ΣA ≤ 4 % en columnas",
        referencia_normativa="NSR-10 C.6.3.2 a C.6.3.12 y C.8.13.7",
        supuestos=["Ductos embebidos a lo largo del elemento y centrados en su espesor. Los que solo lo atraviesan se rigen por C.6.3.3 "
                   "(no debilitar la resistencia) y necesitan revisión aparte.",
                   "Cruces de ductos: la altura ocupada es la suma de los dos diámetros; introdúzcala como un solo ducto.",
                   "El ingeniero puede aprobar en planos una excepción a los límites de tamaño y separación (C.6.3.5).",
                   lc.FIRMA],
        en_borde_dominio=not cumple, advertencias=avisos)
