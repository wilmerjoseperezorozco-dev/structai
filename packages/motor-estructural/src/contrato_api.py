"""Salida con contrato uniforme de motor-estructural (#357).

Se agrega a las respuestas de /estructural como campo aparte (`resultados` en analizar-nudo, `resultados_contrato` en
inspeccion-estribos, que ya tenía un campo `resultados`), sin quitar ni cambiar los campos de siempre ni sus números.

Desde #418 F3c el nudo se verifica con NSR-10 C.21.7 (texto cotejado con el PDF oficial, págs. 489–490):
  - cortante: Vu = 1,25·fy·As de las vigas en las caras del nudo menos Vcol (C.21.7.2.1); φVn = 0,85·γ·√f'c·Aj
    (C.21.7.4.1 y C.9.3.4(c)), con γ = 1,7, 1,2 o 1,0 según las caras confinadas;
  - refuerzo transversal: C.21.7.3 (remite a C.21.6.4.2/.3/.4(b)/.7), mitad de Ash y s ≤ 150 mm con cuatro caras
    confinadas (C.21.7.3.2).
La demanda de plantilla (gravedad tributaria + fuerzas sísmicas de piso de una columna, zona fija del Atlántico) se sigue
publicando, pero no es el Vu del nudo. En la inspección de estribos, el límite es la separación de diseño que da el
usuario: el motor no calcula el límite normativo de la zona confinada.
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
_ADV_DEMANDA = ("Esta demanda de plantilla (cargas tributarias de una columna) no es el cortante del nudo: el nudo se "
                "verifica con 1.25·fy·As de las vigas (C.21.7.2.1).")
_ADV_CONFINAMIENTO = ("γ se clasifica con los anchos de las vigas que usted da: una cara confina solo si la viga cubre al "
                      "menos 3/4 de ella (C.21.7.4.1). Sin vigas ortogonales esas caras cuentan como no confinadas.")
_ADV_CENTRADA = ("Se supuso la viga centrada en la columna. Si su eje queda a un lado, dé x_mm: el ancho efectivo baja a 2·x "
                 "(C.21.7.4.1) y el nudo resiste menos.")
_ADV_FIRMA = "La verificación orienta y no autoriza: el diseño del nudo lo hace y lo firma el ingeniero."
_ADV_ZONA = ("Amenaza sísmica fija del Atlántico (Aa = 0.15, Av = 0.20) y un solo perfil de suelo: no use este "
             "resultado en otro municipio ni sin el estudio de suelos.")


def _r(x: float, n: int = 2) -> float:
    return round(float(x), n)


def resultados_nudo(demanda: dict, chequeo: dict, e, num_pisos: int, altura_piso_mm: float | None = None) -> dict[str, ResultadoMotor]:
    """Contrato de /estructural/analizar-nudo a partir de calcular_demanda_cortante_nudo y de nudo_c217.verificar_nudo
    (los mismos números que la respuesta). e: la EntradaNudo usada."""
    esp = demanda["espectro"]
    xi = demanda["xi_pct"]
    base = [f"{num_pisos} piso(s) con cargas de gravedad de plantilla (losa, muerta adicional, viva, área tributaria)",
            *([f"altura de entrepiso {altura_piso_mm:g} mm dada por el usuario (altura total {num_pisos} × {altura_piso_mm:g} mm para Ta); "
               "no se deriva de la cota del nudo en el IFC (#771)"] if altura_piso_mm is not None else []),
            "zona sísmica fija: Atlántico (Aa = 0.15, Av = 0.20, Fa = 1.20, Fv = 1.80, I = 1.00, R = 5.0)",
            "distribución vertical A.4.3.2 con k según T (1 hasta 0,5 s; 0,75 + 0,5T hasta 2,5 s; 2 después) y pesos iguales por piso; el cortante del nudo es el basal (ΣFx = Vs)"]
    adv_xi = []
    if xi != 5.0:
        base.append(f"amortiguamiento ξ = {xi:g} % ajustado con el método «{demanda['metodo_amortiguamiento']}» "
                    "(NSR-10 A.2.6 supone 5 %)")
        adv_xi = ["Amortiguamiento distinto de 5 %: solo con un estudio de aislamiento o disipación que lo respalde."]
    sup_nudo = [f"f'c = {e.fc:g} MPa (peso normal), fy = {e.fy:g} MPa, fyt = {e.fyt:g} MPa",
                f"columna {e.hc:g} × {e.bc:g} mm (hc paralela a la viga), viga bw = {e.bw:g} mm, h = {e.h_viga:g} mm",
                "vigas por cara (bw, mm): " + ", ".join(
                    f"{n} {'—' if v is None else f'{v:g}'}" for n, v in (("otro lado", e.bw_otro_lado),
                                                                       ("ortogonal 1", e.bw_ortogonal_1),
                                                                       ("ortogonal 2", e.bw_ortogonal_2))),
                "viga centrada en la columna (no se dio x_mm)" if e.x_mm is None else f"eje de la viga a {e.x_mm:g} mm del lado de la columna",
                f"Vcol = {e.vcol_kn:g} kN dado por el usuario" + (" (se adoptó Vcol = 0 kN: no se descuenta cortante de columna)" if e.vcol_kn == 0 else "")]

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
        supuestos=base, en_borde_dominio=False, advertencias=[_ADV_DEMANDA, _ADV_ZONA] + adv_xi)
    if chequeo["nivel"] == "DES":
        u = float(chequeo["utilizacion"])
        out["verificacion_cortante_nudo"] = ResultadoMotor(
            valor={"Vu_kN": chequeo["Vu_nudo_kN"], "phi_Vn_kN": chequeo["phi_Vn_kN"], "gamma": chequeo["gamma"],
                   "bj_mm": chequeo["bj_mm"], "Aj_mm2": chequeo["Aj_mm2"], "utilizacion": u,
                   "cumple": bool(chequeo["cumple_cortante"])},
            unidad_si="kN",
            ecuacion="Vu = 1.25·fy·máx(As⁻izq + As⁺der; As⁻der + As⁺izq) − Vcol; φVn = 0.85·γ·√f'c·hc·bj",
            referencia_normativa=_REF_NUDO, supuestos=sup_nudo,
            en_borde_dominio=bool(0.9 <= u <= 1.1),
            advertencias=[_ADV_CONFINAMIENTO] + ([_ADV_CENTRADA] if e.x_mm is None else []) + [_ADV_FIRMA])
        out["refuerzo_transversal_nudo"] = ResultadoMotor(
            valor={"s_mm": chequeo["s_nudo_mm"], "juegos_en_nudo": chequeo["juegos_en_nudo"],
                   "Ash_req_mm2": chequeo["Ash_req_mm2"], "Ash_prov_mm2": chequeo["Ash_prov_mm2"],
                   "reducido_c21732": bool(chequeo["refuerzo_reducido_c21732"]),
                   "cumple": bool(chequeo["cumple_refuerzo"])},
            unidad_si="mm y mm²",
            ecuacion="Ash ≥ máx(0.3·s·bc·f'c/fyt·(Ag/Ach − 1); 0.09·s·bc·f'c/fyt) (la mitad con cuatro caras confinadas); "
                     "s ≤ mín(c/4; 6·db; so) o 150 mm con cuatro caras; juegos = ⌈h_viga/s⌉",
            referencia_normativa="NSR-10 C.21.7.3.1, C.21.7.3.2, C.21.7.3.3, C.21.6.4.2, C.21.6.4.3, C.21.6.4.4(b), C.21.6.4.7",
            supuestos=[f"estribo #{e.estribo_col} de la columna con una rama en cada una de las {e.n_cara} barras #{e.dia_col} "
                       "por cara", f"recubrimiento libre {e.recubrimiento:g} mm",
                       "la reducción de C.21.7.3.2 se aplica solo si la geometría muestra vigas en las cuatro caras con bw ≥ 3/4 de la columna"],
            en_borde_dominio=False,
            advertencias=["Los juegos se cuentan dentro de la altura de la viga menos alta (criterio que exige más juegos).", _ADV_FIRMA])
    else:
        out["refuerzo_transversal_nudo"] = ResultadoMotor(
            valor={"s_mm": chequeo["s_nudo_mm"], "juegos_en_nudo": chequeo["juegos_en_nudo"],
                   "Av_min_mm2": chequeo["Ash_req_mm2"], "Av_prov_mm2": chequeo["Ash_prov_mm2"],
                   "cumple": bool(chequeo["cumple_refuerzo"])},
            unidad_si="mm y mm²",
            ecuacion="Av ≥ máx(0.062·√f'c; 0.35)·bw·s/fyt con bw = lado mayor de la columna; s ≤ so = mín(8·db; 16·dest; "
                     "c/3; 150); juegos = ⌈h_viga/s⌉",
            referencia_normativa="NSR-10 C.21.3.5.12, C.11.10.2, C.11-13, C.21.3.5.6",
            supuestos=sup_nudo[:2] + [
                f"estribo #{e.estribo_col} de la columna con una rama en cada una de las {e.n_cara} barras #{e.dia_col} por cara",
                "C.11.10 no fija separación: se continúa so del tramo confinado de la columna DMO (supuesto, #516)",
                "el nudo es parte del sistema de resistencia sísmica: la excepción de C.11.10.2 no aplica"],
            en_borde_dominio=False,
            advertencias=["En DMO la NSR-10 no pide chequeo de cortante del nudo (C.21.3.5.12 remite a C.11.10); los "
                          "juegos se cuentan en la altura de la viga más alta.", _ADV_FIRMA])
    if chequeo["ldh_gancho_mm"] is not None:
        des = chequeo["nivel"] == "DES"
        out["anclaje_gancho_nudo"] = ResultadoMotor(
            valor={"ldh_mm": chequeo["ldh_gancho_mm"], "disponible_mm": chequeo["disponible_gancho_mm"],
                   "cumple": bool(chequeo["cumple_anclaje"])},
            unidad_si="mm",
            ecuacion=("ℓdh = máx(8·db; 150; fy·db/(5.4·√f'c))" if des else
                      "ℓdh = máx(8·db; 150; 0.24·fy/√f'c·db)") + " ≤ hc − recubrimiento",
            referencia_normativa="NSR-10 C.21.7.5.1 (C-21-9)" if des else "NSR-10 C.12.5.1, C.12.5.2",
            supuestos=[f"barra #{e.dia_viga} de la viga con gancho estándar de 90° en concreto de peso normal",
                       "nudo exterior (no hay viga en la cara opuesta): las barras terminan en el nudo",
                       f"gancho dentro del núcleo de la columna: disponible = hc − {e.recubrimiento:g} mm"]
                      + ([] if des else ["sin los factores de reducción de C.12.5.3 (se adopta la longitud sin reducir, que es mayor)"]),
            en_borde_dominio=False,
            advertencias=["Barras rectas que terminan en el nudo (C.21.7.5.2/.3) no se verifican.", _ADV_FIRMA])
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
                   "posiciones de estribos MARCADAS por el usuario (procedencia manual), ordenadas en vertical; la imagen "
                   "no se analiza ni hay detección automática (#726)",
                   "límite = separación de diseño del modelo, no el límite normativo calculado"],
        en_borde_dominio=bool(s_medida is not None and s_max_diseno_mm > 0
                              and 0.9 <= s_medida / s_max_diseno_mm <= 1.1),
        advertencias=["Medición manual: el veredicto depende solo de las posiciones y la escala declaradas, no de la foto (#726).",
                      "Una escala única mm/px no corrige una foto oblicua: tome la foto perpendicular al plano de los "
                      "estribos con una referencia de longitud en ese plano.",
                      "El motor no calcula el límite normativo de separación en la zona confinada: compare además "
                      "con el diseño firmado.",
                      "Una foto no mide la separación con precisión de obra: confirme con cinta las separaciones "
                      "cercanas al límite."])}
