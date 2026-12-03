"""Salida con contrato uniforme de motor-estructural (#357).

Se agrega a las respuestas de /estructural como campo aparte (`resultados` en analizar-nudo, `resultados_contrato` en
inspeccion-estribos, que ya tenía un campo `resultados`), sin quitar ni cambiar los campos de siempre ni sus números.

Lo que el contrato deja escrito y la respuesta vieja no decía (cotejado con el texto oficial de la NSR-10):
  - la «demanda» es la suma de cargas de gravedad tributarias y de las fuerzas sísmicas de piso de una columna
    (combinación 1.2D + 1.0E + 1.0L), no el cortante del nudo de C.21.7.2.1, que sale de 1.25·fy·As de las vigas que
    llegan al nudo menos el cortante de la columna;
  - la «capacidad» es φ·min(Vc + Vs, 1.7·√f'c·b·h) con φ = 0.75. La resistencia del nudo de C.21.7.4.1 es solo
    γ·√f'c·Aj, con γ = 1.7, 1.2 o 1.0 según el confinamiento, y C.9.3.4(c) da φ = 0.85 para nudos en DMO y DES;
    Vc + Vs es la resistencia a cortante de un elemento (C.11), no la de un nudo;
  - la amenaza sísmica es la de una sola zona fija (Atlántico, Aa = 0.15, Av = 0.20, un solo perfil de suelo);
  - en la inspección de estribos, el límite es la separación de diseño que da el usuario: el motor no calcula el límite
    normativo de la zona confinada.
Por eso el «cumple» del nudo se publica como indicativo y con advertencias; no es la verificación de C.21.7.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Iterable

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

_REF_ESPECTRO = ("NSR-10 A.2.6 (espectro elástico de diseño), A.4.2 (periodo aproximado), "
                 "A.4.3 (fuerza horizontal equivalente)")
_REF_NUDO = "NSR-10 C.21.7.2.1 (fuerzas en el nudo), C.21.7.4.1 (resistencia del nudo), C.9.3.4(c) (φ en nudos)"
_ADV_C217 = ("No es la verificación de C.21.7: la demanda no sale de 1.25·fy·As de las vigas (C.21.7.2.1) y la "
             "capacidad combina Vc + Vs de C.11 con φ = 0.75, cuando C.21.7.4.1 usa solo γ·√f'c·Aj y C.9.3.4(c) da "
             "φ = 0.85 en nudos.")
_ADV_CONFINAMIENTO = ("El coeficiente 1.7 de C.21.7.4.1 vale solo para nudos confinados en las cuatro caras; con tres "
                      "caras o dos opuestas es 1.2, y en otros casos 1.0.")
_ADV_ZONA = ("Amenaza sísmica fija del Atlántico (Aa = 0.15, Av = 0.20) y un solo perfil de suelo: no use este "
             "resultado en otro municipio ni sin el estudio de suelos.")


def _r(x: float, n: int = 2) -> float:
    return round(float(x), n)


def resultados_nudo(demanda: dict, chequeo: dict, props: dict, num_pisos: int) -> dict[str, ResultadoMotor]:
    """Contrato de /estructural/analizar-nudo a partir de la salida de calcular_demanda_cortante_nudo y
    chequeo_nsr10_nudo (los mismos números que la respuesta de siempre)."""
    esp = demanda["espectro"]
    xi = demanda["xi_pct"]
    base = [f"{num_pisos} piso(s) con cargas de gravedad de plantilla (losa, muerta adicional, viva, área tributaria)",
            "zona sísmica fija: Atlántico (Aa = 0.15, Av = 0.20, Fa = 1.20, Fv = 1.80, I = 1.00, R = 5.0)",
            "distribución vertical lineal (k = 1) con pesos iguales por piso"]
    adv_xi = []
    if xi != 5.0:
        base.append(f"amortiguamiento ξ = {xi:g} % ajustado con el método «{demanda['metodo_amortiguamiento']}» "
                    "(NSR-10 A.2.6 supone 5 %)")
        adv_xi = ["Amortiguamiento distinto de 5 %: solo con un estudio de aislamiento o disipación que lo respalde."]

    out: dict[str, ResultadoMotor] = {}
    out["aceleracion_espectral"] = ResultadoMotor(
        valor={"Sa_g": _r(demanda["Sa"], 4), "T_s": _r(demanda["T_seg"], 4), "Tc_s": _r(esp["Ts"], 4),
               "TL_s": _r(esp["TL"], 4)},
        unidad_si="g (Sa) y s (periodos)",
        ecuacion="T = Ct·h^α; Sa = 2.5·Aa·Fa·I si T ≤ Tc; 1.2·Av·Fv·I/T si Tc < T ≤ TL; 1.2·Av·Fv·TL·I/T² si T > TL",
        referencia_normativa=_REF_ESPECTRO, supuestos=base, en_borde_dominio=False,
        advertencias=[_ADV_ZONA] + adv_xi)
    out["demanda_cortante"] = ResultadoMotor(
        valor={"Vu_kN": _r(demanda["Vu_diseno_N"] / 1e3), "Vu_gravedad_kN": _r(demanda["Vu_gravedad_N"] / 1e3),
               "Vu_sismo_kN": _r(demanda["Vu_sismo_N"] / 1e3), "Vs_basal_kN": _r(demanda["Vs_basal_N"] / 1e3),
               "combinacion": demanda["combinacion_governa"]},
        unidad_si="kN",
        ecuacion="Vs = (Sa/R)·W; Vu = max(1.2D + 1.6L, 1.2D + 1.0E + 1.0L) con E = Σ fuerzas de piso",
        referencia_normativa="NSR-10 B.2.4 (combinaciones de carga), A.4.3 (fuerza horizontal equivalente)",
        supuestos=base, en_borde_dominio=False, advertencias=[_ADV_C217, _ADV_ZONA] + adv_xi)
    margen = float(chequeo["margen_pct"])
    out["verificacion_cortante_nudo"] = ResultadoMotor(
        valor={"Vu_kN": chequeo["Vu_diseno_kN"], "phi_Vn_kN": chequeo["phi_Vn_kN"], "Vc_kN": chequeo["Vc_kN"],
               "Vs_kN": chequeo["Vs_kN"], "Vn_max_kN": chequeo["Vn_max_kN"], "margen_pct": margen,
               "cumple_indicativo": bool(chequeo["cumple"])},
        unidad_si="kN",
        ecuacion="Vc = 0.17·√f'c·b·d; Vs = Av·fy·d/s; Vn,max = 1.7·√f'c·b·h; φVn = 0.75·min(Vc + Vs, Vn,max)",
        referencia_normativa=_REF_NUDO,
        supuestos=[f"f'c = {props['fc']:g} MPa, fy = {props['fy']:g} MPa, sección {props['b']:g} × {props['h']:g} mm, "
                   f"d = {props['d']:g} mm",
                   f"estribos Av = {props['Av']:g} mm² cada {props['s']:g} mm",
                   "Aj tomado como b·h de la sección dada",
                   "concreto de peso normal"],
        en_borde_dominio=bool(math.isfinite(margen) and abs(margen) <= 10.0),
        advertencias=[_ADV_C217, _ADV_CONFINAMIENTO,
                      "«cumple_indicativo» no acepta el nudo: el diseño del nudo lo hace y lo firma el ingeniero "
                      "con C.21.7."])
    return out


def resultados_estribos(separaciones: Iterable, s_max_diseno_mm: float, escala_mm_por_px: float
                        ) -> dict[str, ResultadoMotor]:
    """Contrato de /estructural/inspeccion-estribos a partir de las separaciones del sensor."""
    seps = list(separaciones)
    medidas = [float(s.separacion_mm) for s in seps]
    fallos = sum(1 for s in seps if not s.cumple_nsr10)
    s_medida = max(medidas) if medidas else None
    return {"separacion_estribos": ResultadoMotor(
        valor={"separacion_max_mm": _r(s_medida, 1) if s_medida is not None else None,
               "s_max_diseno_mm": _r(s_max_diseno_mm, 1), "pares_medidos": len(seps), "fallos": fallos,
               "cumple": bool(seps) and fallos == 0},
        unidad_si="mm",
        ecuacion="s_i = |y(i+1) − y(i)|·escala; cumple si s_i ≤ s_max de diseño",
        referencia_normativa="NSR-10 Título C, zona de confinamiento (separación de estribos según el diseño)",
        supuestos=[f"escala {escala_mm_por_px:g} mm/px dada por el usuario, sin corrección de perspectiva",
                   "posiciones de estribos dadas o detectadas en la imagen, ordenadas en vertical",
                   "límite = separación de diseño del modelo, no el límite normativo calculado"],
        en_borde_dominio=bool(s_medida is not None and s_max_diseno_mm > 0
                              and 0.9 <= s_medida / s_max_diseno_mm <= 1.1),
        advertencias=["El motor no calcula el límite normativo de separación en la zona confinada: compare además "
                      "con el diseño firmado.",
                      "Una foto no mide la separación con precisión de obra: confirme con cinta las separaciones "
                      "cercanas al límite."])}
