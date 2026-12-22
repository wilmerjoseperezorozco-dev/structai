"""Factores de emisión (kg CO₂e por kg, A1–A3) leídos del registro único `data/factores_emision/` (#1381).

Ningún módulo escribe un factor a mano: lo pide aquí por `material`. Cada resultado con CO₂ lleva `procedencia(...)`: qué edición del
registro se usó (con huella), qué material respalda cada factor y con qué nivel de verificación. Un factor NO_VERIFICADA no se entrega
salvo que quien llama lo acepte de forma explícita; si alguien escribe su valor a mano en `Economia`, la procedencia lo advierte.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, Optional

RUTA = Path(__file__).resolve().parents[3] / "data" / "factores_emision" / "factores_emision_2026-11.json"
NIVELES = ("PRIMARIA_VERIFICADA", "SECUNDARIA_ARBITRADA", "NO_VERIFICADA")
CEMENTO, CEMENTO_BAJO, ACERO = "cemento_portland_tipo_I_II", "cemento_promedio_colombia", "acero_largo_colombia"
MEZCLA = {"ceniza": "ceniza_volante", "grueso": "agregado_grueso", "fino": "agregado_fino", "agua": "agua", "aditivo": "aditivo_superplastificante"}


class RegistroInvalido(ValueError):
    pass


class FactorNoVerificado(ValueError):
    pass


@dataclass(frozen=True)
class Factor:
    material: str
    valor: float                       # kg CO2e / kg
    nivel: str
    fuente: str
    geografia: Optional[str]           # None = el registro no la declara
    metodo_gwp: Optional[str]          # None = el registro no lo declara


@dataclass(frozen=True)
class Registro:
    edicion: str
    huella: str                        # SHA-256 del contenido (no del archivo: no depende de saltos de línea)
    unidad: str
    frontera: str
    factores: Mapping[str, Factor]

    def factor(self, material: str, *, aceptar_no_verificado: bool = False) -> Factor:
        if material not in self.factores:
            raise RegistroInvalido(f"El registro {self.edicion} no tiene el factor «{material}»")
        f = self.factores[material]
        if f.nivel == "NO_VERIFICADA" and not aceptar_no_verificado:
            raise FactorNoVerificado(f"«{material}» está NO_VERIFICADA en el registro {self.edicion}: {f.fuente}")
        return f


def leer(ruta: Path = RUTA) -> Registro:
    d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if d["unidad"] != "kg CO2e/kg" or d["frontera"] != "A1-A3":
        raise RegistroInvalido(f"Se esperaba kg CO2e/kg en A1-A3 y el registro declara {d['unidad']} en {d['frontera']}")
    factores: dict[str, Factor] = {}
    for x in d["factores"]:
        v = x["valor"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise RegistroInvalido(f"Factor inválido en «{x['material']}»: {v!r}")
        if x["nivel"] not in NIVELES or not x["fuente"].strip() or x["material"] in factores:
            raise RegistroInvalido(f"«{x['material']}»: nivel desconocido, sin fuente o repetido")
        factores[x["material"]] = Factor(x["material"], float(v), x["nivel"], x["fuente"], x["geografia"], x["metodo_gwp"])
    canonico = json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return Registro(d["fecha_verificacion"], hashlib.sha256(canonico.encode("utf-8")).hexdigest(), d["unidad"], d["frontera"],
                    MappingProxyType(factores))


@lru_cache(maxsize=1)
def registro() -> Registro:
    return leer()


def _respaldo(reg: Registro, valor: float, candidatos: tuple[str, ...]) -> Optional[Factor]:
    return next((reg.factores[m] for m in candidatos if m in reg.factores and reg.factores[m].valor == valor), None)


def procedencia(fe_cemento: float, fe_acero: float, *, ceniza: bool = False, reg: Optional[Registro] = None) -> dict:
    """Con qué factores se calculó un CO₂e: edición y huella del registro, y material, valor y nivel de cada uno.

    Cemento y acero son editables en `Economia`: si el valor no es de ningún material del registro queda `material: None`,
    «declarado por quien llama». La ceniza solo se lista si la mezcla la usa."""
    reg = reg or registro()
    usados = {"cemento": (fe_cemento, _respaldo(reg, fe_cemento, (CEMENTO, CEMENTO_BAJO))),
              "acero": (fe_acero, _respaldo(reg, fe_acero, (ACERO, "barra_corrugada_paz_del_rio")))}
    for rol, material in MEZCLA.items():
        if rol != "ceniza" or ceniza:
            usados[rol] = (reg.factor(material).valor, reg.factor(material))
    filas, advertencias = [], []
    for rol, (valor, f) in usados.items():
        filas.append({"rol": rol, "valor": valor, "material": f.material if f else None, "nivel": f.nivel if f else None,
                      "fuente": f.fuente if f else "declarado por quien llama; no es un valor del registro"})
        if f is None:
            advertencias.append(f"El factor de {rol} ({valor:g} kg CO₂e/kg) no sale del registro: lo declaró quien llama.")
        elif f.nivel == "NO_VERIFICADA":
            advertencias.append(f"El factor de {rol} ({valor:g} kg CO₂e/kg) coincide con «{f.material}», NO VERIFICADA: no usar para comparar ni reportar.")
    return {"edicion": reg.edicion, "huella": reg.huella, "unidad": reg.unidad, "frontera": reg.frontera,
            "factores": filas, "advertencias": advertencias}
