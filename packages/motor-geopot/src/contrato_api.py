"""Salida con contrato uniforme de motor-geopot (#357) para /geopot/sismica (Apéndice A-4)."""
from __future__ import annotations

import sys
from pathlib import Path

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

_ZONA = "A.2.3: Baja si Aa y Av ≤ 0,10; Alta si Aa o Av > 0,20; Intermedia el resto"


def sismica_con_contrato(r: dict) -> dict[str, ResultadoMotor]:
    if r["tipo"] == "municipio":
        sup = [f"{r['municipio']} ({r['departamento']}), código DANE {r['codigo_dane']}", f"vigencia: {r['vigencia']}"]
        adv = ["Los coeficientes no incluyen el efecto del suelo (Fa, Fv): dependen del perfil del sitio (A.2.4)."]
        if r.get("modificado_por"):
            adv.append(f"Valor modificado por {r['modificado_por']}.")
        return {
            "coeficientes": ResultadoMotor(
                valor={"aa": r["aa"], "av": r["av"], "ae": r["ae"], "ad": r["ad"]}, unidad_si="g",
                ecuacion="Lectura directa del Apéndice A-4 por municipio", referencia_normativa=r["fuente"],
                supuestos=sup, en_borde_dominio=False, advertencias=adv),
            "zona_amenaza": ResultadoMotor(
                valor={"zona": r["zona"], "capacidad_minima_disipacion": r["capacidad_minima"]},
                unidad_si="adimensional", ecuacion=_ZONA,
                referencia_normativa="NSR-10 A.2.3; capacidad mínima de disipación por zona (Título A)",
                supuestos=sup, en_borde_dominio=False,
                advertencias=["La capacidad de disipación exigida depende también del sistema estructural y del "
                              "grupo de uso: confírmela con la tabla del material."]),
        }
    sup = [f"departamento {r['departamento']}: {r['municipios']} municipios"]
    return {"rango_departamento": ResultadoMotor(
        valor={"aa_min": r["aa_min"], "aa_max": r["aa_max"], "av_min": r["av_min"], "av_max": r["av_max"],
               "municipios_por_zona": r["municipios_por_zona"]},
        unidad_si="g", ecuacion="Mínimo y máximo de los municipios del departamento en el Apéndice A-4",
        referencia_normativa=r["fuente"], supuestos=sup, en_borde_dominio=bool(r["requiere_municipio"]),
        advertencias=["Rango informativo: la NSR-10 no asigna coeficientes por departamento. Indique el municipio."])}
