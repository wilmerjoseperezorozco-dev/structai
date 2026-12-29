"""El territorio como datos del expediente (EXPERIMENTAL, etapa C2, #1516).

Un municipio se convierte en datos con fuente: código DANE, nombre, y Aa, Av y zona del Apéndice A-4 de la NSR-10. Reglas:
  - El municipio entra sin confirmar. Aa y Av dependen de él: si el usuario lo corrige, se retiran solos.
  - Si la ubicación toca varios municipios, no se escoge ninguno.
  - Lo que el territorio NO da se dice: el perfil de suelo, la capacidad y el nivel freático salen del estudio de suelos.

Aa y Av se leen de la tabla local con los decretos modificatorios, no de la capa del SGC ni de un modelo. No calcula.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any, Mapping, Optional

from pydantic import BaseModel, ConfigDict, Field

from contrato_motor.abstencion import advertencias as advertencias_de
from contrato_motor.expediente import Dato, Expediente

_RUTA_A4 = Path(__file__).resolve().parents[1] / "motor-geopot" / "src" / "a4.py"
CODIGO = "municipio_codigo_dane"
NO_LO_DA_EL_TERRITORIO = ("perfil_suelo_clase", "q_adm_kpa", "nivel_freatico_m", "modulo_balasto_kn_m3")


def _cargar_a4() -> ModuleType:
    spec = importlib.util.spec_from_file_location("a4_territorio", _RUTA_A4)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


a4 = _cargar_a4()


class MunicipioCandidato(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    codigo_municipio: str
    municipio: Optional[str]
    departamento: Optional[str]


class Territorio(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    datos: tuple[Dato, ...]
    candidatos: tuple[MunicipioCandidato, ...] = Field(..., description="Si hay más de uno, el usuario escoge; mientras tanto no hay datos")
    advertencias: tuple[str, ...]
    no_incluye: tuple[str, ...] = Field(..., description="Magnitudes que el territorio no puede dar: salen del estudio de suelos")


def datos_de_municipio(codigo: str, *, confirmado: bool, prueba: str, aa_sgc: Any = None, av_sgc: Any = None) -> Territorio:
    """Datos del municipio. Lanza `a4.MunicipioNoEncontrado` si el código no está en el Apéndice A-4: no se estima."""
    fila = a4.buscar(codigo=codigo)
    clave = f"proyecto/{CODIGO}"
    base = {"unidad": "-", "confirmado": confirmado}
    de_norma = {**base, "origen": "norma", "depende_de": (clave,), "prueba": f"NSR-10, Apéndice A-4, código DANE {codigo}. {fila['vigencia']}"}
    datos = (
        Dato(magnitud=CODIGO, valor=codigo, origen="territorio", prueba=prueba, **base),
        Dato(magnitud="municipio", valor=fila["municipio"], **{**de_norma, "origen": "territorio"}),
        Dato(magnitud="departamento", valor=fila["departamento"], **{**de_norma, "origen": "territorio"}),
        Dato(magnitud="coef_aceleracion_aa", valor=float(fila["aa"]), **de_norma),
        Dato(magnitud="coef_velocidad_av", valor=float(fila["av"]), **de_norma),
        Dato(magnitud="zona_amenaza_sismica", valor=fila["zona_calculada"], **{**de_norma, "prueba": "NSR-10 A.2.3, a partir de Aa y Av"}),
    )
    difiere = any(isinstance(v, (int, float)) and abs(v - fila[k]) > 1e-9 for v, k in ((aa_sgc, "aa"), (av_sgc, "av")))
    avisos = advertencias_de({"tema": "aa_municipal", "discrepancia_a4_sgc": difiere})
    return Territorio(datos=datos, candidatos=(), advertencias=tuple(avisos), no_incluye=NO_LO_DA_EL_TERRITORIO)


def desde_ficha(ficha: Mapping[str, Any], *, confirmado: bool = False) -> Territorio:
    """Convierte la respuesta de `/sitio`. Nunca escribe la coordenada en la prueba (Ley 1581)."""
    m = ficha.get("municipio")
    if not m:
        return Territorio(datos=(), candidatos=tuple(MunicipioCandidato(**c) for c in ficha.get("municipios_candidatos") or ()),
                          advertencias=(), no_incluye=NO_LO_DA_EL_TERRITORIO)
    codigo = m["codigo_municipio"]
    prueba = (f"Mapa de municipios del SGC, con la ubicación redondeada a 0,01°: {codigo}" if ficha.get("punto")
              else f"Código DANE {codigo} escogido por el usuario")
    return datos_de_municipio(codigo, confirmado=confirmado, prueba=prueba, aa_sgc=m.get("aa_sgc"), av_sgc=m.get("av_sgc"))


def incorporar(exp: Expediente, t: Territorio) -> tuple[Expediente, list[str]]:
    """Agrega el territorio al expediente. Devuelve también los resultados que se retiraron por depender del municipio anterior."""
    retirados: set[str] = set()
    for d in t.datos:
        exp, vencidas = exp.con(d)
        retirados |= set(vencidas)
    return exp, sorted(retirados - {d.clave for d in t.datos})
