"""Salida con contrato uniforme de motor-dinamica (#1241 F1). Lo consume apps/api/routers/dinamica.py."""
from __future__ import annotations

from . import un_gdl
from .schemas import (ResultadoArmonica, ResultadoCargaGeneral, ResultadoVibracionLibre, SolicitudArmonica,
                      SolicitudCargaGeneral, SolicitudVibracionLibre)

_REF = ("Dinámica estructural de 1 GDL (vibración libre, régimen armónico, integral de Duhamel); fundamento del "
        "espectro y del análisis modal, sin norma propia (épica #1237)")
_SUP = ["Sistema lineal elástico de 1 GDL con amortiguamiento viscoso; m, k y ξ los declara quien llama.",
        "Unidades SI: kg, N/m, N, m, s."]


def vibracion_libre_contrato(s: SolicitudVibracionLibre) -> ResultadoVibracionLibre:
    v = un_gdl.vibracion_libre(s)
    adv = []
    if s.sistema.razon_amortiguamiento > 0.2:
        adv.append("ξ > 0,2 es poco común en estructuras (2–7 % es lo usual): verifique el valor declarado.")
    return ResultadoVibracionLibre(valor=v, unidad_si="u en m, t en s, ω en rad/s", ecuacion="m·ü + c·u̇ + k·u = 0",
                                   referencia_normativa=_REF, supuestos=_SUP, en_borde_dominio=False, advertencias=adv)


def armonica_contrato(s: SolicitudArmonica) -> ResultadoArmonica:
    v = un_gdl.armonica(s)
    adv = ["Respuesta estacionaria: no incluye el transitorio inicial, que se amortigua con e^(−ξωn t)."]
    if 0.8 <= v.razon_frecuencias <= 1.2:
        adv.append(f"r = {v.razon_frecuencias:.3g} está en la zona de resonancia: la amplitud depende fuertemente de ξ.")
    return ResultadoArmonica(valor=v, unidad_si="u en m, fuerzas en N, fase en rad y grados",
                             ecuacion="m·ü + c·u̇ + k·u = p0·sin ωt; Rd = 1/√((1−r²)² + (2ξr)²)",
                             referencia_normativa=_REF, supuestos=_SUP, en_borde_dominio=False, advertencias=adv)


def carga_general_contrato(s: SolicitudCargaGeneral) -> ResultadoCargaGeneral:
    v = un_gdl.carga_general(s)
    adv = ["El máximo se toma en los puntos de salida: con pocos puntos puede quedar por debajo del pico real."]
    return ResultadoCargaGeneral(valor=v, unidad_si="u en m, t en s, cargas en N",
                                 ecuacion="m·ü + c·u̇ + k·u = p(t); u(t) = ∫ p(τ)·h(t − τ) dτ (Duhamel)",
                                 referencia_normativa=_REF, supuestos=_SUP + ["Condiciones iniciales nulas."],
                                 en_borde_dominio=False, advertencias=adv)
