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


# ───────── F2: integración numérica y espectro ─────────
from . import espectro as _espectro, integracion as _integracion  # noqa: E402
from .schemas_f2 import ResultadoEspectro, ResultadoIntegracion, SolicitudEspectro, SolicitudIntegracion  # noqa: E402


def integracion_contrato(s: SolicitudIntegracion) -> ResultadoIntegracion:
    v = _integracion.integrar(s)
    adv = []
    if v.estabilidad.paso_sobre_tn > 0.1:
        adv.append(f"Δt/Tn = {v.estabilidad.paso_sobre_tn:.3g} > 0,1: el método es estable pero poco preciso "
                   f"(error contra la referencia {100 * v.error_relativo_contra_referencia:.3g} %).")
    if v.error_relativo_contra_referencia > 0.05:
        adv.append("El error de discretización supera el 5 % del máximo: reduzca Δt.")
    if s.excitacion == "aceleracion_base":
        adv.append(f"Acelerograma de «{s.acelerograma.fuente}»: u, u̇ y ü son relativos a la base.")
    return ResultadoIntegracion(valor=v, unidad_si="u en m, u̇ en m/s, ü en m/s², t en s",
                                ecuacion="m·ü + c·u̇ + k·u = p(t) (o −m·ag(t)); Newmark γ = 1/2, β = 1/4 o 1/6; "
                                         "diferencia central",
                                referencia_normativa=_REF, supuestos=_SUP + ["Carga lineal entre puntos y nula fuera de ellos."],
                                en_borde_dominio=False, advertencias=adv)


def espectro_contrato(s: SolicitudEspectro) -> ResultadoEspectro:
    v = _espectro.espectro(s)
    adv = ["Sd se toma durante el registro; con periodos largos el máximo puede ocurrir después de que termina.",
           "PSv y PSa son pseudoespectros (ωn·Sd y ωn²·Sd), no la velocidad relativa ni la aceleración absoluta máximas."]
    if s.acelerograma.paso_s > 0.1 * s.periodos_s[0]:
        adv.append("El paso del registro es mayor que T/10 en los periodos cortos: la recurrencia es exacta para la "
                   "excitación interpolada, pero el registro puede no representar bien esas frecuencias.")
    return ResultadoEspectro(valor=v, unidad_si="Sd en m, PSv en m/s, PSa en m/s² y en g, T en s",
                             ecuacion="ü + 2ξωn·u̇ + ωn²·u = −ag(t); Sd = max|u|; PSa = ωn²·Sd",
                             referencia_normativa="NSR-10 A.2.6 (ecuaciones A.2.6-1 a A.2.6-6) para la comparación; "
                                                  "espectro de respuesta elástico de 1 GDL",
                             supuestos=["Sistemas lineales elásticos de 1 GDL; el registro lo declara quien llama con su "
                                        "fuente y unidad."], en_borde_dominio=False, advertencias=adv)
