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
from contrato_motor.procedencia import con_procedencia  # noqa: E402

_REF = "Mecánica de suelos elemental (Terzaghi, Peck & Mesri, Soil Mechanics in Engineering Practice, 3.ª ed.); sin norma"


class ResultadoFasesMotor(ResultadoMotor):
    valor: ResultadoFases


class ResultadoPerfilMotor(ResultadoMotor):
    valor: ResultadoPerfil


@con_procedencia
def fases_contrato(s: EntradaFases) -> ResultadoFasesMotor:
    v = resolver_fases(s)
    adv = []
    if not 2.4 <= s.gravedad_especifica_solidos <= 3.0:
        adv.append(f"Gs = {s.gravedad_especifica_solidos:g} fuera de 2,4–3,0 (minerales comunes): verifique el ensayo o "
                   "si hay materia orgánica o minerales pesados.")
    return ResultadoFasesMotor(valor=v, unidad_si="pesos unitarios en kN/m³, volúmenes en m³, pesos en kN",
                               ecuacion="; ".join(v.ecuaciones), referencia_normativa=_REF, supuestos=list(v.supuestos),
                               en_borde_dominio=False, advertencias=adv)


@con_procedencia
def perfil_contrato(s: SolicitudPerfil) -> ResultadoPerfilMotor:
    v = resolver_perfil(s)
    return ResultadoPerfilMotor(valor=v, unidad_si="esfuerzos en kPa (kN/m²), profundidades en m",
                                ecuacion="σv = q₀ + ∫γ dz; u = γw·max(z − zw, 0)" + ("; en la franja capilar, sobre el freático, "
                                         "u = −γw·(zw − z)" if s.altura_capilar_m else "") + "; σ′ = σv − u",
                                referencia_normativa=_REF, supuestos=list(v.supuestos), en_borde_dominio=False,
                                advertencias=["Condición hidrostática sin flujo: con filtración, u no es γw(z − zw); "
                                              "use /suelos/filtracion."]
                                + (["La succión capilar aumenta σ′ sobre el freático; puede perderse si el suelo se "
                                    "humedece o se seca."] if s.altura_capilar_m else []))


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


@con_procedencia
def permeametro_contrato(s: SolicitudPermeametro) -> ResultadoPermeametroMotor:
    v = resolver_permeametro(s)
    return ResultadoPermeametroMotor(
        valor=v, unidad_si="k en m/s, caudal en m³/s",
        ecuacion="k = V·L/(A·h·t) (constante); k = a·L/(A·t)·ln(h1/h2) (variable)", referencia_normativa=_REF_FLUJO,
        supuestos=["Flujo laminar (Darcy) y muestra saturada; k a la temperatura del ensayo, sin corrección por viscosidad."],
        en_borde_dominio=False, advertencias=[])


@con_procedencia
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


@con_procedencia
def red_flujo_contrato(s: SolicitudRedFlujo) -> ResultadoRedFlujoMotor:
    v = resolver_red_flujo(s)
    adv = list(v.advertencias)
    if v.factor_seguridad_sifonamiento < 2 or (v.factor_seguridad_levantamiento is not None and v.factor_seguridad_levantamiento < 1.5):
        adv.append("Factores de seguridad bajos frente a los valores habituales (sifonamiento ≥ 2–3, levantamiento ≥ 1,5).")
    return ResultadoRedFlujoMotor(
        valor=v, unidad_si="q en m³/s por metro de ancho, cargas en m",
        ecuacion="kx·∂²h/∂x² + kz·∂²h/∂z² = 0; FS_sif = (γ′/γw)/i_salida; FS_lev = γ′·d/(γw·ha)",
        referencia_normativa=_REF_FLUJO,
        supuestos=["Estrato homogéneo (anisotropía kx, kz) sobre base impermeable; tablestaca delgada e impermeable.",
                   "Bordes laterales impermeables a la distancia declarada; flujo estacionario."],
        en_borde_dominio=v.factor_seguridad_levantamiento is None, advertencias=adv)


# ───────── F2: empujes ─────────
from .empujes import ResultadoCoulomb, ResultadoRankine, SolicitudCoulomb, SolicitudRankine  # noqa: E402
from .empujes import resolver_coulomb, resolver_rankine  # noqa: E402

_REF_EMPUJE = ("Rankine (1857), Coulomb (1776), Jaky (1944), Mayne y Kulhawy (1982) para K0 con OCR; Mononobe-Okabe "
               "con coeficientes sísmicos declarados; sin norma")


class ResultadoRankineMotor(ResultadoMotor):
    valor: ResultadoRankine


class ResultadoCoulombMotor(ResultadoMotor):
    valor: ResultadoCoulomb


@con_procedencia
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


@con_procedencia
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


# ───────── F3: consolidación y resistencia ─────────
from .consolidacion import ResultadoConsolidacion, SolicitudConsolidacion, resolver_consolidacion  # noqa: E402
from .trayectorias import (ResultadoEnvolvente, ResultadoTrayectoria, SolicitudEnvolvente,  # noqa: E402
                           SolicitudTrayectoria, resolver_envolvente, resolver_trayectoria)

_REF_F3 = ("Terzaghi (1925) consolidación 1D; curva e–log σ′ con Cc, Cr y σ′p; Skempton (1954) A y B; trayectorias "
           "s′–t (Lambe) y p′–q (Cambridge); Mohr-Coulomb; sin norma")


class ResultadoConsolidacionMotor(ResultadoMotor):
    valor: ResultadoConsolidacion


class ResultadoTrayectoriaMotor(ResultadoMotor):
    valor: ResultadoTrayectoria


class ResultadoEnvolventeMotor(ResultadoMotor):
    valor: ResultadoEnvolvente


@con_procedencia
def consolidacion_contrato(s: SolicitudConsolidacion) -> ResultadoConsolidacionMotor:
    v = resolver_consolidacion(s)
    adv = []
    if s.subcapas < 4 and s.peso_especifico_sumergido_kn_m3 > 0:
        adv.append("Con pocas subcapas el asentamiento se evalúa en pocos puntos; compruebe con más subcapas.")
    if v.asentamiento_primario_m > 0.1 * s.espesor_m:
        adv.append("El asentamiento supera el 10 % del espesor: la teoría de pequeñas deformaciones pierde precisión.")
    return ResultadoConsolidacionMotor(
        valor=v, unidad_si="esfuerzos en kPa, asentamientos en m, tiempos en s",
        ecuacion="s = H/(1 + e0)·[Cr log(σ′p/σ′0) + Cc log(σ′f/σ′p)]; U(Tv) = 1 − Σ2/M²·e^(−M²Tv); "
                 "s_s = Cα·H/(1 + e0)·log(t/t95)",
        referencia_normativa=_REF_F3,
        supuestos=["Consolidación 1D, cv constante, exceso de presión inicial uniforme en el espesor.",
                   "Curva e–log σ′ bilineal; la secundaria empieza en t95 de la primaria."],
        en_borde_dominio=False, advertencias=adv)


@con_procedencia
def trayectoria_contrato(s: SolicitudTrayectoria) -> ResultadoTrayectoriaMotor:
    v = resolver_trayectoria(s)
    adv = []
    if s.condicion == "no_drenado":
        adv.append("A de Skempton se supone constante durante el corte; en suelos reales A varía con la deformación "
                   "(declare el A en la falla).")
    return ResultadoTrayectoriaMotor(
        valor=v, unidad_si="esfuerzos en kPa",
        ecuacion="s′ = (σ′1 + σ′3)/2; t = (σ1 − σ3)/2; p′ = (σ′1 + 2σ′3)/3; q = σ1 − σ3; Δu = B[Δσ3 + A(Δσ1 − Δσ3)]",
        referencia_normativa=_REF_F3,
        supuestos=["Triaxial de compresión con σ3 constante tras consolidación isotrópica; contrapresión como cero."],
        en_borde_dominio=False, advertencias=adv)


DESAJUSTE_TANGENCIA = 0.05          # criterio propio: residuo mayor que el 5 % del radio del círculo


def _cohesion_nula_no_encaja(s: SolicitudEnvolvente, v: ResultadoEnvolvente) -> str | None:
    """c′ = 0 es una restricción que declara el ingeniero: si los círculos la contradicen se dice, con el ajuste libre al lado (#1243)."""
    if not s.cohesion_nula_declarada or len(s.ensayos) < 2:
        return None
    peor = max(abs(r) / ((e.sigma1_efectivo_kn_m2 - e.sigma3_efectivo_kn_m2) / 2) for r, e in zip(v.residuos_tangencia_kn_m2, s.ensayos))
    if peor <= DESAJUSTE_TANGENCIA:
        return None
    texto = (f"Los ensayos no encajan con c′ = 0: la envolvente se separa de un círculo hasta el {peor:.0%} de su radio "
             f"(φ′ = {v.angulo_friccion_grados:.1f}°).")
    try:
        libre = resolver_envolvente(s.model_copy(update={"cohesion_nula_declarada": False}))
        texto += (f" Sin esa restricción los mismos ensayos dan c′ = {libre.cohesion_kn_m2:.3g} kPa y φ′ = "
                  f"{libre.angulo_friccion_grados:.1f}°. Justifique c′ = 0 o quite la declaración.")
    except ValueError:
        texto += " Tampoco hay un ajuste libre válido: revise los ensayos."
    return texto


@con_procedencia
def envolvente_contrato(s: SolicitudEnvolvente) -> ResultadoEnvolventeMotor:
    v = resolver_envolvente(s)
    adv = []
    if len(s.ensayos) == 1:
        adv.append("φ′ desde un solo ensayo con c′ = 0 declarado: sin redundancia para comprobar la envolvente.")
    elif len(s.ensayos) == 2:
        adv.append("Con dos ensayos la recta pasa exactamente por ambos: no hay grado de libertad para detectar un "
                   "ensayo anómalo (lo usual son tres).")
    if len(s.ensayos) >= 3 and v.coeficiente_determinacion is None:
        adv.append("R² no definido: el radio de los círculos no cambia entre ensayos. Mire los residuos de tangencia.")
    fuera = _cohesion_nula_no_encaja(s, v)
    if fuera:
        adv.append(fuera)
    elif v.coeficiente_determinacion is not None and v.coeficiente_determinacion < 0.95:
        adv.append(f"R² = {v.coeficiente_determinacion:.3f}: los ensayos se apartan de una envolvente recta.")
    return ResultadoEnvolventeMotor(
        valor=v, unidad_si="esfuerzos en kPa, ángulos en grados",
        ecuacion="t = a + s′·tan α; φ′ = asin(tan α); c′ = a/cos φ′", referencia_normativa=_REF_F3,
        supuestos=["Envolvente recta de Mohr-Coulomb en el rango de esfuerzos ensayado."],
        en_borde_dominio=False, advertencias=adv)
