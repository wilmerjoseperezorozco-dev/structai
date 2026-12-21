"""Contrato HTTP de motor-suelos (#1243 F1): ResultadoMotor con valor tipado. Lo consume apps/api/routers/suelos.py."""
from __future__ import annotations

import sys
from pathlib import Path

from .fases import EntradaFases, ResultadoFases, resolver_fases
from .perfil import ResultadoPerfil, SolicitudPerfil, resolver_perfil

_RUTA = str(Path(__file__).resolve().parents[3] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

_REF = "Mecánica de suelos elemental (Terzaghi, Peck & Mesri, Soil Mechanics in Engineering Practice, 3.ª ed.); sin norma"


class ResultadoFasesMotor(ResultadoMotor):
    valor: ResultadoFases


class ResultadoPerfilMotor(ResultadoMotor):
    valor: ResultadoPerfil


def fases_contrato(s: EntradaFases) -> ResultadoFasesMotor:
    v = resolver_fases(s)
    adv = []
    if not 2.4 <= s.gravedad_especifica_solidos <= 3.0:
        adv.append(f"Gs = {s.gravedad_especifica_solidos:g} fuera de 2,4–3,0 (minerales comunes): verifique el ensayo o "
                   "si hay materia orgánica o minerales pesados.")
    return ResultadoFasesMotor(valor=v, unidad_si="pesos unitarios en kN/m³, volúmenes en m³, pesos en kN",
                               ecuacion="; ".join(v.ecuaciones), referencia_normativa=_REF, supuestos=list(v.supuestos),
                               en_borde_dominio=False, advertencias=adv)


def perfil_contrato(s: SolicitudPerfil) -> ResultadoPerfilMotor:
    v = resolver_perfil(s)
    return ResultadoPerfilMotor(valor=v, unidad_si="esfuerzos en kPa (kN/m²), profundidades en m",
                                ecuacion="σv = q₀ + ∫γ dz; u = γw·max(z − zw, 0); σ′ = σv − u",
                                referencia_normativa=_REF, supuestos=list(v.supuestos), en_borde_dominio=False,
                                advertencias=["Condición hidrostática sin flujo ni capilaridad: con filtración, u no es "
                                              "γw(z − zw)."])


# ───────── F2: flujo ─────────
from .flujo import (ResultadoFiltracion, ResultadoPermeametro, SolicitudFiltracion, SolicitudPermeametro,  # noqa: E402
                    resolver_filtracion, resolver_permeametro)
from .red_flujo import ResultadoRedFlujo, SolicitudRedFlujo, resolver_red_flujo  # noqa: E402

_REF_FLUJO = ("Darcy (1856); permeámetros de carga constante y variable; ecuación de Laplace para flujo estacionario y "
              "levantamiento de Terzaghi (Terzaghi, Peck & Mesri, 3.ª ed.); sin norma")


class ResultadoPermeametroMotor(ResultadoMotor):
    valor: ResultadoPermeametro


class ResultadoFiltracionMotor(ResultadoMotor):
    valor: ResultadoFiltracion


class ResultadoRedFlujoMotor(ResultadoMotor):
    valor: ResultadoRedFlujo


def permeametro_contrato(s: SolicitudPermeametro) -> ResultadoPermeametroMotor:
    v = resolver_permeametro(s)
    return ResultadoPermeametroMotor(
        valor=v, unidad_si="k en m/s, caudal en m³/s",
        ecuacion="k = V·L/(A·h·t) (constante); k = a·L/(A·t)·ln(h1/h2) (variable)", referencia_normativa=_REF_FLUJO,
        supuestos=["Flujo laminar (Darcy) y muestra saturada; k a la temperatura del ensayo, sin corrección por viscosidad."],
        en_borde_dominio=False, advertencias=[])


def filtracion_contrato(s: SolicitudFiltracion) -> ResultadoFiltracionMotor:
    v = resolver_filtracion(s)
    adv = []
    if v.sifonamiento:
        adv.append("Sifonamiento: el esfuerzo efectivo se anula con el flujo ascendente; el suelo pierde resistencia.")
    elif any(e.factor_seguridad_sifonamiento is not None and e.factor_seguridad_sifonamiento < 2 for e in v.estratos):
        adv.append("FS al sifonamiento menor que 2 en algún estrato (valor habitual de diseño entre 2 y 4).")
    return ResultadoFiltracionMotor(
        valor=v, unidad_si="k en m/s, cargas en m, esfuerzos en kPa",
        ecuacion="kv = H/Σ(hᵢ/kᵢ); kh = Σkᵢhᵢ/H; v = kv·Δh/H; u = γw(h − elevación); σ′ = σ − u; ic = γ′/γw",
        referencia_normativa=_REF_FLUJO,
        supuestos=["Flujo vertical 1D estacionario en estratos saturados; Darcy en cada estrato.",
                   "Cargas totales medidas desde la base del perfil; la superficie está bajo la lámina de agua declarada."],
        en_borde_dominio=False, advertencias=adv)


def red_flujo_contrato(s: SolicitudRedFlujo) -> ResultadoRedFlujoMotor:
    v = resolver_red_flujo(s)
    adv = list(v.advertencias)
    if v.factor_seguridad_sifonamiento < 2 or v.factor_seguridad_levantamiento < 1.5:
        adv.append("Factores de seguridad bajos frente a los valores habituales (sifonamiento ≥ 2–3, levantamiento ≥ 1,5).")
    return ResultadoRedFlujoMotor(
        valor=v, unidad_si="q en m³/s por metro de ancho, cargas en m",
        ecuacion="kx·∂²h/∂x² + kz·∂²h/∂z² = 0; FS_sif = (γ′/γw)/i_salida; FS_lev = γ′·d/(γw·ha)",
        referencia_normativa=_REF_FLUJO,
        supuestos=["Estrato homogéneo (anisotropía kx, kz) sobre base impermeable; tablestaca delgada e impermeable.",
                   "Bordes laterales impermeables a la distancia declarada; flujo estacionario."],
        en_borde_dominio=False, advertencias=adv)
