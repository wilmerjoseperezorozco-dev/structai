"""Salida con contrato uniforme de motor-existentes (#549 F1)."""
from __future__ import annotations

from . import norma as N
from .evaluacion import evaluar
from .schemas import ResultadoEvaluacionExistente, SolicitudEvaluacionExistente, ValorEvaluacionExistente

AVISO_EXISTENTES = ("Los índices no dicen que una edificación sea segura ni habitable. La evaluación y la memoria las "
                    "firma un ingeniero matriculado (A.10.1.5); calidad, estado, resistencias y demandas son declaraciones "
                    "suyas, no inferencias del motor.")

_SUPUESTOS = [
    "Calidad del diseño y la construcción y estado actual (A.10.2.2) los califica el ingeniero; el motor solo aplica "
    "la Tabla A.10.4-1.",
    "La resistencia existente Nex de cada elemento la determina el ingeniero con los modelos del Reglamento (A.10.4.3.3).",
    "Su = parte no sísmica + Fs/R′ con valores absolutos de la combinación que gobierna cada efecto (conservador si los "
    "signos difieren): cada combinación de B.2 que importe debe entrar como su propia fila.",
    "Las fuerzas Fs vienen del método de la fuerza horizontal equivalente (A.4) o del análisis dinámico (A.5) que hizo el "
    "ingeniero (A.10.4.2.5); con seguridad limitada, el Ae lo toma del Apéndice A-4 (no está cargado en el motor).",
    "Resultado condicionado: el motor no sabe con qué espectro, municipio ni método se calcularon Fs y las derivas, ni si son "
    "los del nivel de seguridad declarado (A.10.4.2.1 y A.10.4.2.2). Cambiar el nivel aquí no recalcula las demandas.",
    "El índice de la estructura es el máximo entre los elementos marcados como críticos para la estabilidad general "
    "(A.10.4.3.2); la importancia relativa de cada elemento (A.10.4.3.1 b) la juzga el ingeniero al marcarlos.",
    "No se modelan las metodologías alternas de A.10.4.4 (ASCE 31, ATC-40, FEMA 178), la ampliación (A.10.7, A.10.8) ni "
    "la reparación posterior a un sismo (A.10.10).",
]


def evaluacion_contrato(s: SolicitudEvaluacionExistente) -> ResultadoEvaluacionExistente:
    r = evaluar(s)
    numeral = r.pop("_numeral_criterio")
    valor = ValorEvaluacionExistente(**r)
    adv = [AVISO_EXISTENTES]
    if not valor.nivel_permitido:
        adv.append(f"{numeral}: para esta época y grupo de uso se exige el nivel equivalente al de una edificación nueva "
                   "(A.10.4.2.1); el nivel de seguridad limitada no está permitido.")
    if valor.memorial_notarial_requerido:
        adv.append(f"{numeral}: el nivel de seguridad limitada exige un memorial firmado por el diseñador estructural y el "
                   "propietario, incluido en la solicitud de licencia y protocolizado por escritura pública en notaría.")
    if s.patrimonio_historico and s.grupo_uso in ("I", "II"):
        adv.append("A.10.9.2.5: patrimonio histórico. Un nivel menor de seguridad exige justificación del ingeniero, "
                   "aceptación del propietario y memorial conjunto; el motor no evalúa ese nivel.")
    if valor.indice_sobreesfuerzo_estructura is None:
        adv.append("Ningún elemento está marcado como crítico para la estabilidad: no hay índice de sobreesfuerzo de la "
                   "estructura (A.10.4.3.2).")
    if valor.indice_flexibilidad_derivas is None:
        adv.append("Sin derivas de piso: falta el índice de flexibilidad (A.10.4.3.5); el resultado no es concluyente.")
    if valor.indice_flexibilidad_deflexiones is None:
        adv.append("Sin deflexiones verticales: A.10.4.3.5 (b) pide evaluar el índice de flexibilidad con las deflexiones y con "
                   "las derivas. Mientras falten, el resultado no puede darse por dentro del límite.")
    if valor.indices_dentro_del_limite is False:
        adv.append(f"Índices por encima del límite de {numeral}: la intervención debe llevarlos a "
                   + (f"IS ≤ 1 e IF ≤ {valor.limite_indice_flexibilidad:g}." if valor.limite_flexibilidad_inclusivo
                      else "valores menores que la unidad."))
    en_borde = any(0.9 <= x.indice_sobreesfuerzo <= 1.1 for x in valor.elementos if x.critico_estabilidad) or any(
        0.9 * valor.limite_indice_flexibilidad <= p.indice_flexibilidad <= 1.1 * valor.limite_indice_flexibilidad
        for p in valor.pisos)
    return ResultadoEvaluacionExistente(
        valor=valor,
        unidad_si="Índices adimensionales; demandas y resistencias en la unidad que declara cada fila",
        ecuacion="Nef = φc·φe·Nex (A.10-1); Su = D_no_sísmica + Fs/R′ (A.10.4.2.8); IS = Su/Nef; IF = Δ/Δ_permitida",
        referencia_normativa=f"{N.REFERENCIA}; criterio aplicado: {numeral}",
        supuestos=[f"Sistema estructural declarado: {s.sistema_estructural}, con R = {s.r_sistema_a3:g}. El motor no comprueba que ese R "
                   "corresponda al sistema en A.3.", *_SUPUESTOS],
        en_borde_dominio=en_borde,
        advertencias=adv,
    )
