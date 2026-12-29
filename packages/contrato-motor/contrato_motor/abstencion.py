"""Reglas de abstención aprendidas de las hipótesis de StructAI (DVT + RVI).

Una hipótesis que falló (o que solo vale en un ámbito) no se descarta: se convierte en una regla que le dice al
sistema cuándo NO dar un resultado, cuándo describir sin pronosticar y cuándo advertir. Las reglas se generan desde
el registro central (docs/hipotesis/registro_hipotesis.json) con scripts/inventario/registro_hipotesis.py; este
módulo solo las lee. No se editan a mano.

Uso:
    from contrato_motor.abstencion import reglas_aplicables, debe_abstenerse
    reglas_aplicables({"tema": "nivel_freatico_por_relieve", "ubicacion": "cabecera"})
    # → [ReglaAbstencion(id="AB-DVT-H8-273", accion="ABSTENERSE", ...)]

Una regla aplica si TODAS las claves de su `cuando` están en el contexto y el valor del contexto está en la lista
permitida (sin distinguir mayúsculas ni tildes en los textos). Un contexto que no menciona una clave no activa la
regla: la ausencia de dato no se interpreta como coincidencia.
"""
from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, Mapping, Optional

from pydantic import BaseModel, ConfigDict

ARCHIVO_REGLAS = Path(__file__).with_name("reglas_abstencion.json")
Accion = Literal["ABSTENERSE", "NO_PREDECIR", "ADVERTIR"]
PRIORIDAD: dict[str, int] = {"ABSTENERSE": 0, "NO_PREDECIR": 1, "ADVERTIR": 2}


class ReglaAbstencion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    hipotesis: str
    accion: Accion
    cuando: dict[str, list[Any]]
    mensaje: str
    veredicto: str
    evidencia: str
    fuente: str
    issue: Optional[int] = None


def _norm(v: Any) -> Any:
    if isinstance(v, bool):
        return ("bool", v)          # en Python 1 == True, y una regla para True se aplicaba a un 1 (#593)
    if isinstance(v, str):
        sin_tildes = unicodedata.normalize("NFKD", v).encode("ascii", "ignore").decode("ascii")
        return sin_tildes.strip().lower()
    return v


@lru_cache(maxsize=1)
def cargar_reglas() -> tuple[ReglaAbstencion, ...]:
    datos = json.loads(ARCHIVO_REGLAS.read_text(encoding="utf-8"))
    return tuple(ReglaAbstencion(**r) for r in datos["reglas"])


def _aplica(regla: ReglaAbstencion, contexto: Mapping[str, Any]) -> bool:
    for clave, permitidos in regla.cuando.items():
        if clave not in contexto:
            return False
        valores = contexto[clave] if isinstance(contexto[clave], (list, tuple, set)) else [contexto[clave]]
        if any(isinstance(v, (Mapping, list, tuple, set)) for v in valores):
            raise ValueError(f"Contexto no válido en «{clave}»: se espera un valor simple o una lista de valores simples")
        permitidos_n = {_norm(p) for p in permitidos}
        if not any(_norm(v) in permitidos_n for v in valores):
            return False
    return True


def reglas_aplicables(contexto: Mapping[str, Any]) -> list[ReglaAbstencion]:
    """Reglas que aplican al contexto, ordenadas de la más fuerte (ABSTENERSE) a la más débil (ADVERTIR)."""
    return sorted((r for r in cargar_reglas() if _aplica(r, contexto)), key=lambda r: (PRIORIDAD[r.accion], r.id))


def debe_abstenerse(contexto: Mapping[str, Any]) -> Optional[ReglaAbstencion]:
    """La primera regla ABSTENERSE que aplique, o None."""
    return next((r for r in reglas_aplicables(contexto) if r.accion == "ABSTENERSE"), None)


def advertencias(contexto: Mapping[str, Any]) -> list[str]:
    """Mensajes de todas las reglas que aplican, listos para `ResultadoMotor.advertencias`."""
    return [f"{r.mensaje} [{r.id}]" for r in reglas_aplicables(contexto)]
