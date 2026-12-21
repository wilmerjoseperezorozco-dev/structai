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


# ───────── F2: empujes ─────────
from .empujes import ResultadoCoulomb, ResultadoRankine, SolicitudCoulomb, SolicitudRankine  # noqa: E402
from .empujes import resolver_coulomb, resolver_rankine  # noqa: E402

_REF_EMPUJE = ("Rankine (1857), Coulomb (1776), Jaky (1944), Mayne y Kulhawy (1982) para K0 con OCR; Mononobe-Okabe "
               "con coeficientes sísmicos declarados; sin norma")


class ResultadoRankineMotor(ResultadoMotor):
    valor: ResultadoRankine


class ResultadoCoulombMotor(ResultadoMotor):
    valor: ResultadoCoulomb


def rankine_contrato(s: SolicitudRankine) -> ResultadoRankineMotor:
    v = resolver_rankine(s)
    adv = []
    if v.profundidad_grieta_m is not None:
        adv.append(f"Grieta de tracción hasta {v.profundidad_grieta_m:.3g} m: se anularon las tracciones. Si la grieta "
                   "puede llenarse de agua, su empuje hidrostático no está incluido.")
    if s.estado == "pasivo":
        adv.append("El empuje pasivo exige desplazamientos grandes; suele afectarse con un factor de seguridad o "
                   "despreciarse cerca de la superficie.")
    return ResultadoRankineMotor(
        valor=v, unidad_si="esfuerzos en kPa, empujes en kN/m, brazos en m",
        ecuacion="Ka = tan²(45 − φ′/2); Kp = tan²(45 + φ′/2); K0 = (1 − sin φ′)·OCR^sin φ′; σh′ = K·σv′ ∓ 2c′√K",
        referencia_normativa=_REF_EMPUJE,
        supuestos=["Trasdós vertical y liso, relleno horizontal (Rankine); u hidrostática bajo el freático.",
                   "Parámetros efectivos (φ′, c′) declarados por estrato con su fuente."],
        en_borde_dominio=False, advertencias=adv)


def coulomb_contrato(s: SolicitudCoulomb) -> ResultadoCoulombMotor:
    v = resolver_coulomb(s)
    adv = []
    if s.estado == "pasivo" and s.friccion_muro_grados > s.angulo_friccion_grados / 3:
        adv.append("Coulomb pasivo con δ > φ′/3 sobrestima Kp (la superficie real de falla es curva): del lado "
                   "inseguro. Use una solución de espiral logarítmica para diseñar.")
    if s.kh:
        adv.append("kh y kv son datos declarados (no se derivan del espectro de NSR-10 aquí); Mononobe-Okabe supone "
                   "un relleno granular seco y un muro que se desplaza lo suficiente para el estado activo.")
    return ResultadoCoulombMotor(
        valor=v, unidad_si="empujes en kN/m, ángulos en grados",
        ecuacion="P = ½γH²(1 − kv)K + qHK·cos θ/cos(θ − α); K de Coulomb o de Mononobe-Okabe; cuña de prueba",
        referencia_normativa=_REF_EMPUJE,
        supuestos=["Suelo granular homogéneo y seco (c′ = 0); plano de falla recto.",
                   "θ desde la vertical, positivo si la parte alta del trasdós se aleja del relleno."],
        en_borde_dominio=False, advertencias=adv)
