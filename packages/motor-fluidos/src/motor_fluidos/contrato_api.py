"""Contrato HTTP de motor-fluidos (#1242 F1): solicitudes tipadas y resultados ResultadoMotor con valor tipado.

Lo consume apps/api/routers/fluidos.py. Cada resultado trae su verificación independiente (#1245).
"""
from __future__ import annotations

import sys
from pathlib import Path

from pydantic import Field

from .calculos import (CAUDAL_MAX, DENSIDAD_MAX, ELEVACION_MAX, FUERZA_MAX, PRESION_MAX, VELOCIDAD_MAX, Continuidad,
                       Entrada, EstadoHidrostatico, FuerzaHidrostatica, PropiedadesFluido, ResultadoEnergia,
                       ResultadoFuerzaHidrostatica, ResultadoHidrostatico, ResultadoMomento, energia_entre_secciones,
                       fuerza_sobre_plano_vertical, momento_lineal_1d, presion_a_profundidad)

_RUTA = str(Path(__file__).resolve().parents[3] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.procedencia import con_procedencia  # noqa: E402

_REF = "Mecánica de fluidos elemental (OpenStax University Physics 1, §14.1–14.6); sin norma de diseño"


class SolicitudEnergia(Entrada):
    propiedades: PropiedadesFluido
    continuidad: Continuidad
    presion_1_pa_abs: float = Field(gt=0, le=PRESION_MAX)
    elevacion_1_m: float = Field(ge=-ELEVACION_MAX, le=ELEVACION_MAX)
    elevacion_2_m: float = Field(ge=-ELEVACION_MAX, le=ELEVACION_MAX)
    perdida_carga_m: float = Field(ge=0, le=ELEVACION_MAX, description="h_L declarada; el motor no supone pérdidas")


class SolicitudMomento(Entrada):
    densidad_kg_m3: float = Field(gt=0, le=DENSIDAD_MAX)
    caudal_m3_s: float = Field(gt=0, le=CAUDAL_MAX)
    velocidad_1_m_s: float = Field(ge=-VELOCIDAD_MAX, le=VELOCIDAD_MAX, description="Media en la entrada, +x")
    velocidad_2_m_s: float = Field(ge=-VELOCIDAD_MAX, le=VELOCIDAD_MAX, description="Media en la salida, +x")
    fuerzas_no_pared_x_n: float = Field(ge=-FUERZA_MAX, le=FUERZA_MAX,
                                        description="Suma de presiones en las secciones y peso en x (todo salvo la pared)")


class ResultadoPresionMotor(ResultadoMotor):
    valor: ResultadoHidrostatico


class ResultadoCompuertaMotor(ResultadoMotor):
    valor: ResultadoFuerzaHidrostatica


class ResultadoEnergiaMotor(ResultadoMotor):
    valor: ResultadoEnergia


class ResultadoMomentoMotor(ResultadoMotor):
    valor: ResultadoMomento


def _envolver(cls, v, unidad: str, adv: list[str] | None = None):
    return cls(valor=v, unidad_si=unidad, ecuacion=v.ecuacion, referencia_normativa=_REF, supuestos=list(v.supuestos),
               en_borde_dominio=False, advertencias=adv or [])


@con_procedencia
def presion_contrato(s: EstadoHidrostatico) -> ResultadoPresionMotor:
    return _envolver(ResultadoPresionMotor, presion_a_profundidad(s), "presiones en Pa, profundidad en m")


@con_procedencia
def compuerta_contrato(s: FuerzaHidrostatica) -> ResultadoCompuertaMotor:
    return _envolver(ResultadoCompuertaMotor, fuerza_sobre_plano_vertical(s), "fuerzas en N, longitudes en m")


PV_AVISO_PA = 7_400.0      # presión de vapor del agua a 40 °C (IAPWS SR1-86, `agua.py`)


@con_procedencia
def energia_contrato(s: SolicitudEnergia) -> ResultadoEnergiaMotor:
    v = energia_entre_secciones(s.propiedades, s.continuidad, s.presion_1_pa_abs, s.elevacion_1_m, s.elevacion_2_m,
                                s.perdida_carga_m)
    adv = [] if s.perdida_carga_m > 0 else ["h_L = 0: Bernoulli ideal; en tuberías reales declare la pérdida."]
    if v.presion_2_pa_abs < PV_AVISO_PA:
        adv.append(f"p₂ = {v.presion_2_pa_abs:.4g} Pa absolutos: muy baja. El balance supone líquido y no comprueba la presión de vapor "
                   "(agua a 20 °C: 2.339 Pa; a 40 °C: 7.385 Pa). Si p₂ no la supera hay cavitación y el resultado no vale.")
    return _envolver(ResultadoEnergiaMotor, v, "presiones en Pa, cargas en m, velocidades en m/s", adv)


@con_procedencia
def momento_contrato(s: SolicitudMomento) -> ResultadoMomentoMotor:
    v = momento_lineal_1d(s.densidad_kg_m3, s.caudal_m3_s, s.velocidad_1_m_s, s.velocidad_2_m_s, s.fuerzas_no_pared_x_n)
    return _envolver(ResultadoMomentoMotor, v, "fuerzas en N, gasto másico en kg/s")


# ───────── F1 (resto): hidrostática completa y codo ─────────
from .hidrostatica import (ResultadoAceleracion, ResultadoCodo, ResultadoFlotacion, ResultadoManometro,  # noqa: E402
                           ResultadoPlanoInclinado, ResultadoSuperficieCurva, SolicitudAceleracion, SolicitudCodo,
                           SolicitudFlotacion, SolicitudManometro, SolicitudPlanoInclinado, SolicitudSuperficieCurva,
                           resolver_aceleracion, resolver_codo, resolver_flotacion, resolver_manometro,
                           resolver_plano_inclinado, resolver_superficie_curva)

_REF_H = "Hidrostática y cantidad de movimiento elementales (Pascal, Arquímedes, Bouguer, Newton); sin norma de diseño"


class ResultadoManometroMotor(ResultadoMotor):
    valor: ResultadoManometro


class ResultadoPlanoInclinadoMotor(ResultadoMotor):
    valor: ResultadoPlanoInclinado


class ResultadoSuperficieCurvaMotor(ResultadoMotor):
    valor: ResultadoSuperficieCurva


class ResultadoFlotacionMotor(ResultadoMotor):
    valor: ResultadoFlotacion


class ResultadoAceleracionMotor(ResultadoMotor):
    valor: ResultadoAceleracion


class ResultadoCodoMotor(ResultadoMotor):
    valor: ResultadoCodo


def _env(cls, v, unidad, ecuacion, supuestos, adv=None):
    return cls(valor=v, unidad_si=unidad, ecuacion=ecuacion, referencia_normativa=_REF_H, supuestos=supuestos,
               en_borde_dominio=False, advertencias=adv or [])


@con_procedencia
def manometro_contrato(s: SolicitudManometro) -> ResultadoManometroMotor:
    return _env(ResultadoManometroMotor, resolver_manometro(s), "presiones en Pa", "p_B = p_A − Σ ρᵢ g Δzᵢ",
                ["Fluidos en reposo de densidad uniforme por tramo; tubos sin capilaridad."])


@con_procedencia
def plano_inclinado_contrato(s: SolicitudPlanoInclinado) -> ResultadoPlanoInclinadoMotor:
    return _env(ResultadoPlanoInclinadoMotor, resolver_plano_inclinado(s), "fuerzas en N, longitudes en m",
                "F = (p0 + γ·yc·sen θ)·A; yp = yc + γ sen θ·I/F",
                ["Placa plana sumergida por completo; distancias medidas sobre el plano desde la superficie libre."])


@con_procedencia
def superficie_curva_contrato(s: SolicitudSuperficieCurva) -> ResultadoSuperficieCurvaMotor:
    return _env(ResultadoSuperficieCurvaMotor, resolver_superficie_curva(s), "fuerzas en N",
                "Fh = γ·b∫h dz; Fv = γ·b∫h dx (volumen sobre el arco)",
                ["Arco circular sumergido de ancho constante; solo el líquido de un lado (presión manométrica)."])


@con_procedencia
def flotacion_contrato(s: SolicitudFlotacion) -> ResultadoFlotacionMotor:
    v = resolver_flotacion(s)
    adv = [] if v.gm_m > 0 else ["GM ≤ 0: el cajón es inestable y se escora hasta otra posición de equilibrio."]
    if 0 < v.gm_m < 0.15:
        adv.append("GM pequeño: estabilidad inicial escasa; revise la estabilidad a grandes ángulos.")
    return _env(ResultadoFlotacionMotor, v, "longitudes en m", "GM = KB + BM − KG; BM = I/V = B²/(12d)",
                ["Cajón prismático de costados verticales, agua en calma, estabilidad inicial (ángulos pequeños) "
                 "alrededor del eje longitudinal."], adv)


@con_procedencia
def aceleracion_contrato(s: SolicitudAceleracion) -> ResultadoAceleracionMotor:
    v = resolver_aceleracion(s)
    adv = ["El líquido derrama: el nivel máximo supera la altura del tanque."] if v.derrama else []
    return _env(ResultadoAceleracionMotor, v, "niveles en m, presiones en Pa",
                "Lineal: tan θ = ax/(g + az); rotación: z = z0 + ω²r²/(2g)",
                ["Movimiento de cuerpo rígido ya establecido (sin oleaje transitorio)."], adv)


@con_procedencia
def codo_contrato(s: SolicitudCodo) -> ResultadoCodoMotor:
    v = resolver_codo(s)
    adv = ["Codo en plano vertical: el peso del fluido y del codo va declarado."] if s.peso_fluido_y_codo_n else []
    if s.perdida_carga_m == 0:
        adv.append("h_L = 0: p2 por Bernoulli ideal; declare la pérdida del codo si la conoce.")
    return _env(ResultadoCodoMotor, v, "fuerzas en N, presiones en Pa, velocidades en m/s",
                "ΣF = ṁ(V2 − V1): R = ṁ(V2e2 − V1e1) − p1A1e1 + p2A2e2 − W",
                ["Flujo permanente incompresible, velocidades uniformes en las secciones (β = 1)."], adv)


# ───────── F2: tuberías y medidores ─────────
from .medidores import (ResultadoCompuertaFondo, ResultadoMedidorPresion, ResultadoOrificio,  # noqa: E402
                        ResultadoVertedero, SolicitudCompuertaFondo, SolicitudMedidorPresion, SolicitudOrificio,
                        SolicitudVertedero, resolver_compuerta_fondo, resolver_medidor_presion, resolver_orificio,
                        resolver_vertedero)
from .tuberias import ResultadoTuberia, SolicitudTuberia, resolver_tuberia  # noqa: E402

_REF_T = ("Darcy-Weisbach, Hagen-Poiseuille, Colebrook-White (1939), Swamee-Jain (1976) y Hazen-Williams (solo "
          "comparación); sin norma de diseño")
_REF_M = "Bernoulli, Torricelli, Poleni, Francis y Cipolletti, con coeficiente declarado; sin norma de medición"


class ResultadoTuberiaMotor(ResultadoMotor):
    valor: ResultadoTuberia


class ResultadoMedidorPresionMotor(ResultadoMotor):
    valor: ResultadoMedidorPresion


class ResultadoOrificioMotor(ResultadoMotor):
    valor: ResultadoOrificio


class ResultadoVertederoMotor(ResultadoMotor):
    valor: ResultadoVertedero


class ResultadoCompuertaFondoMotor(ResultadoMotor):
    valor: ResultadoCompuertaFondo


def _env2(cls, v, ref, unidad, ecuacion, supuestos, adv, borde=False):
    return cls(valor=v, unidad_si=unidad, ecuacion=ecuacion, referencia_normativa=ref, supuestos=supuestos,
               en_borde_dominio=borde, advertencias=adv)


@con_procedencia
def tuberia_contrato(s: SolicitudTuberia) -> ResultadoTuberiaMotor:
    v = resolver_tuberia(s)
    adv = []
    if v.regimen == "transicion":
        adv.append(f"Re = {v.reynolds:.0f} está en transición (2000–4000): f no está definido. Se usa Colebrook, que da "
                   f"más pérdida; con flujo laminar sería f = {v.factor_friccion_laminar_en_transicion:.4g}.")
    if not s.perdidas_menores:
        adv.append("Sin pérdidas menores declaradas: si hay accesorios, la pérdida total es mayor.")
    if v.diferencia_hazen_williams is not None:
        nu = s.propiedades.viscosidad_dinamica_pa_s / s.propiedades.densidad_kg_m3
        if not 0.7e-6 <= nu <= 1.5e-6 or v.regimen != "turbulento":
            adv.append("Hazen-Williams solo vale para agua a temperatura ambiente en flujo turbulento; la comparación "
                       "no es representativa.")
        elif abs(v.diferencia_hazen_williams) > 0.1:
            adv.append(f"Hazen-Williams difiere {100 * v.diferencia_hazen_williams:+.0f} % de Darcy-Weisbach; el C "
                       f"equivalente en este punto es {v.c_hazen_williams_equivalente:.0f}.")
    if s.incognita == "diametro":
        adv.append("El diámetro es el teórico interior: elija el comercial siguiente y recalcule la pérdida.")
    return _env2(ResultadoTuberiaMotor, v, _REF_T, "longitudes y cargas en m, caudal en m³/s, presión en Pa, potencia en W",
                 "h = (f·L/D + ΣK)·V²/2g; f = 64/Re o 1/√f = −2·log₁₀(ε/3,7D + 2,51/(Re√f))",
                 ["Tubería circular llena, flujo permanente desarrollado, fluido newtoniano e incompresible.",
                  "ε y K los declara el usuario; ε aumenta con la edad de la tubería."], adv,
                 borde=v.regimen == "transicion")


@con_procedencia
def medidor_presion_contrato(s: SolicitudMedidorPresion) -> ResultadoMedidorPresionMotor:
    v = resolver_medidor_presion(s)
    adv = []
    if not 0.2 <= v.beta <= 0.75:
        adv.append(f"β = {v.beta:.2f} fuera de 0,2–0,75: confirme que la fuente del coeficiente cubre esa relación.")
    if v.reynolds_tuberia < 1e4:
        adv.append(f"Re = {v.reynolds_tuberia:.0f} bajo: el coeficiente depende de Re y puede no ser constante.")
    return _env2(ResultadoMedidorPresionMotor, v, _REF_M, "caudal en m³/s, presión en Pa",
                 "Q = C·A₂·√(2Δp/(ρ(1 − β⁴)))",
                 [f"Medidor declarado: {s.tipo.replace('_', ' ')}. El tipo no cambia la ecuación: su efecto entra solo por C.",
                  "Líquido incompresible; C declarado sin incluir 1/√(1 − β⁴); tramos rectos suficientes antes del "
                  "medidor."], adv)


@con_procedencia
def orificio_contrato(s: SolicitudOrificio) -> ResultadoOrificioMotor:
    v = resolver_orificio(s)
    adv = []
    if v.diferencia_relativa > 0.01:
        adv.append(f"La carga es baja para la altura del orificio: la fórmula se aparta {100 * v.diferencia_relativa:.1f} % "
                   "de la integral.")
    return _env2(ResultadoOrificioMotor, v, _REF_M, "caudal en m³/s", "Q = C·A·√(2gh)",
                 ["Nivel constante, velocidad de aproximación despreciable, descarga a la atmósfera o sumergida."], adv)


@con_procedencia
def vertedero_contrato(s: SolicitudVertedero) -> ResultadoVertederoMotor:
    v = resolver_vertedero(s)
    adv = []
    if v.carga_velocidad_m > 0.01 * s.carga_m:
        adv.append("La velocidad de aproximación supera el 1 % de H y no está incluida: el caudal real es algo mayor.")
    if s.carga_m < 0.03:
        adv.append("H menor que 3 cm: la tensión superficial y la adherencia de la lámina alteran el caudal.")
    if s.tipo == "rectangular" and s.contracciones_laterales == 0 and s.ancho_cresta_m < 0.99 * s.ancho_canal_m:
        adv.append("Sin contracciones, la cresta debería ocupar todo el ancho del canal.")
    return _env2(ResultadoVertederoMotor, v, _REF_M, "caudal en m³/s, longitudes en m",
                 "Rectangular: (2/3)C√(2g)(b − 0,1nH)H^1,5; triangular: (8/15)C√(2g)tan(θ/2)H^2,5; Cipolletti: "
                 "(2/3)C√(2g)bH^1,5",
                 ["Pared delgada, lámina aireada y descarga libre."], adv)


@con_procedencia
def compuerta_fondo_contrato(s: SolicitudCompuertaFondo) -> ResultadoCompuertaFondoMotor:
    v = resolver_compuerta_fondo(s)
    adv = []
    if s.apertura_m > 0.5 * s.profundidad_aguas_arriba_m:
        adv.append("a/y₁ mayor que 0,5: el coeficiente de contracción deja de ser casi constante.")
    return _env2(ResultadoCompuertaFondoMotor, v, _REF_M, "caudal en m³/s, longitudes en m, fuerzas en N",
                 "q = y₁y₂√(2g/(y₁ + y₂)), y₂ = Cc·a", ["Canal rectangular horizontal, compuerta plana vertical, sin pérdida "
                                                        "entre y₁ y la vena contraída."], adv)


# ───────── propiedades del agua y F3: análisis dimensional y similitud ─────────
from .agua import FUENTE, ResultadoAgua, SolicitudAgua, resolver_agua  # noqa: E402
from .similitud import (ResultadoBuckingham, ResultadoSimilitud, SolicitudBuckingham, SolicitudSimilitud,  # noqa: E402
                        resolver_buckingham, resolver_similitud)


class ResultadoAguaMotor(ResultadoMotor):
    valor: ResultadoAgua


class ResultadoBuckinghamMotor(ResultadoMotor):
    valor: ResultadoBuckingham


class ResultadoSimilitudMotor(ResultadoMotor):
    valor: ResultadoSimilitud


@con_procedencia
def agua_contrato(s: SolicitudAgua) -> ResultadoAguaMotor:
    return _env2(ResultadoAguaMotor, resolver_agua(s), FUENTE,
                 "densidad en kg/m³, viscosidad en Pa·s y m²/s, presión en Pa, tensión en N/m",
                 "ρ y μ a 0,1 MPa (SR6-08); pv (SR1-86); σ = 235,8·τ^1,256·(1 − 0,625τ) mN/m (R1-76)",
                 ["Agua pura a 0,1 MPa: el agua de mar, residual o con sedimentos tiene otra densidad y viscosidad.",
                  "La tensión superficial es la de la interfaz agua–vapor."], [])


@con_procedencia
def buckingham_contrato(s: SolicitudBuckingham) -> ResultadoBuckinghamMotor:
    v = resolver_buckingham(s)
    adv = ["El teorema π no dice si faltan o sobran variables: eso depende de la física del problema."]
    if v.variables_sin_grupo:
        adv.append(f"{', '.join(v.variables_sin_grupo)} no entra en ningún grupo: no influye, o falta otra variable con "
                   "la misma dimensión.")
    if s.variables_repetidas is None:
        adv.append("Las variables repetidas las eligió el motor por orden; otra elección da grupos equivalentes.")
    return _env2(ResultadoBuckinghamMotor, v, "Teorema π de Buckingham (1914); sin norma", "adimensional",
                 "Número de grupos = n − rango de la matriz dimensional", ["Dimensiones base M, L, T y Θ."], adv)


@con_procedencia
def similitud_contrato(s: SolicitudSimilitud) -> ResultadoSimilitudMotor:
    v = resolver_similitud(s)
    adv = []
    if s.criterio == "froude":
        if v.efectos_viscosos != "a_escala":
            adv.append(f"Froude y Reynolds no se cumplen a la vez: el Re del modelo ({v.reynolds_modelo:.3g}) es "
                       f"{100 * v.razon_reynolds:.2g} % del prototipo ({v.reynolds_prototipo:.3g}); la fricción no queda a escala.")
        if v.efectos_viscosos == "no_evaluados":
            adv.append("No se declaró un criterio de Reynolds mínimo para este ensayo: la similitud es solo geométrica y de "
                       "Froude, y no demuestra que los efectos viscosos sean despreciables.")
        elif v.efectos_viscosos == "criterio_declarado_no_cumple":
            adv.append(f"DISTORSIÓN VISCOSA: no se alcanza el Re mínimo declarado ({s.reynolds_minimo_modelo:.3g}, "
                       f"{s.fuente_reynolds_minimo}). No transfiera pérdidas ni fuerzas de fricción al prototipo.")
        if v.weber_modelo is None:
            adv.append("Sin tensión superficial no se evaluó Weber: con láminas delgadas el modelo puede no ser representativo.")
        elif v.weber_modelo < 0.99 * v.weber_prototipo:
            adv.append(f"Weber no queda a escala ({v.weber_modelo:.3g} en el modelo, {v.weber_prototipo:.3g} en el prototipo): "
                       "compruebe que la tensión superficial no influya en el ensayo.")
        if not s.superficie_libre:
            adv.append("Sin superficie libre suele gobernar Reynolds, no Froude.")
    elif v.velocidad_modelo_m_s > 10 * s.velocidad_prototipo_m_s:
        adv.append(f"El modelo exige {v.velocidad_modelo_m_s:.3g} m/s: revise que sea realizable y que no cavite.")
    return _env2(ResultadoSimilitudMotor, v, "Similitud de Froude y Reynolds; sin norma",
                 "escalas prototipo/modelo, velocidades en m/s, longitudes en m",
                 "Froude: λv = √(λg·λ); Reynolds: λv = λν/λ", ["Similitud geométrica completa, sin distorsión vertical, incluida la rugosidad.",
                  "La igualdad del número que gobierna es una condición necesaria, no una prueba de similitud física completa."],
                 adv)


# ───────── chorros sobre placas y álabes (#1324) ─────────
from .chorros import ResultadoChorro, SolicitudChorro, resolver_chorro  # noqa: E402


class ResultadoChorroMotor(ResultadoMotor):
    valor: ResultadoChorro


@con_procedencia
def chorro_contrato(s: SolicitudChorro) -> ResultadoChorroMotor:
    adv = []
    if s.relacion_velocidad_salida == 1:
        adv.append("k = 1: álabe sin fricción; el real tiene k < 1 y recibe algo menos de fuerza y potencia.")
    if s.serie:
        adv.append("Serie ideal: supone que siempre hay un álabe recibiendo todo el chorro.")
    return _env2(ResultadoChorroMotor, resolver_chorro(s), "Cantidad de movimiento en volumen de control (Newton); sin norma",
                 "fuerzas en N, velocidades en m/s, potencia en W", "ΣF = ṁ(w_salida − w_entrada), con w = V − u",
                 ["Chorro libre a presión atmosférica, flujo permanente respecto al sólido, sin gravedad ni salpicadura.",
                  "El sólido se mueve en la dirección del chorro; la placa es lisa."], adv)
