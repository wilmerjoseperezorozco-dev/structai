"""Paquete de evidencia de un motor (#613): el criterio único de publicación.

Ningún motor responde como VIGENTE si su paquete no existe, no verifica contra el código publicado o no tiene revisión
humana registrada. El paquete versiona con hashes el código, los datos, la configuración publicada y el informe de
evaluación; enlaza la hipótesis de origen (docs/hipotesis/registro_hipotesis.json) y la comparación con la línea base.

Los hashes los calcula scripts/inventario/paquete_evidencia.py. La revisión humana NO la escribe un agente: la agrega
el revisor (enlace al comentario o PR donde aprobó).
"""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Estado = Literal["BORRADOR", "CANDIDATA", "VIGENTE", "SUSPENDIDA", "RETIRADA"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


_Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]      # #613: un campo en blanco no es evidencia


class ArchivoHash(_Base):
    ruta: str = Field(description="Ruta relativa a la raíz del repositorio")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ConfigHash(_Base):
    objeto: str = Field(description="'<archivo relativo>:<atributo>', p. ej. packages/motor-aquai/src/caudal_regional.py:COEFICIENTES")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class NormaCitada(_Base):
    norma: str
    numeral: str
    pagina: Optional[int] = Field(default=None, description="Página del PDF local; nunca el texto de la norma")


class Evaluacion(_Base):
    informe: ArchivoHash
    metrica: _Texto
    valor: _Texto = Field(description="Valor con su intervalo, tal como lo reporta el informe")
    linea_base: _Texto = Field(description="Qué línea base se comparó (regla 3 de PROTOCOLO_GRADUACION.md)")
    comparacion: _Texto = Field(description="Diferencia frente a la línea base con su intervalo, o por qué no aplica")


class RevisionHumana(_Base):
    revisor: _Texto
    fecha: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    enlace: str = Field(pattern=r"^https://github\.com/.+")
    alcance: _Texto = Field(description="Qué revisó (ecuaciones, casos a mano, informe, ámbito)")

    @field_validator("fecha")
    @classmethod
    def _fecha_real(cls, v: str) -> str:
        date.fromisoformat(v)                                # rechaza 2026-12-99
        return v


class PaqueteEvidencia(_Base):
    motor: str = Field(description="Identificador '<paquete>/<módulo>', p. ej. motor-aquai/caudal_regional")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    estado: Estado
    hipotesis: str = Field(description="id en docs/hipotesis/registro_hipotesis.json")
    codigo: list[ArchivoHash] = Field(min_length=1)
    datos: list[ArchivoHash] = Field(default_factory=list)
    config: list[ConfigHash] = Field(default_factory=list)
    norma: list[NormaCitada] = Field(default_factory=list)
    norma_nota: str = Field(default="", description="Obligatoria si `norma` está vacía: por qué no hay numeral normativo")
    evaluacion: Evaluacion
    ambito: dict[_Texto, _Texto] = Field(min_length=1, description="Región, escala, rango de entradas, periodo")
    revision_humana: Optional[RevisionHumana] = None
    git_ref: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{7,40}$",
                                   description="Commit donde la evidencia es válida; obligatorio en RETIRADA (evidencia congelada)")
    sustituye: Optional[str] = None
    sustituido_por: Optional[str] = None
    notas: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _reglas(self) -> "PaqueteEvidencia":
        if not self.norma and not self.norma_nota.strip():
            raise ValueError("sin numerales de norma hay que explicar por qué en norma_nota")
        if self.estado == "VIGENTE" and self.revision_humana is None:
            raise ValueError("un paquete VIGENTE exige revisión humana enlazada (#613)")
        if self.estado == "RETIRADA" and not (self.sustituido_por or self.notas):
            raise ValueError("un paquete RETIRADA dice qué lo sustituye o por qué se retiró")
        if self.estado == "RETIRADA" and not self.git_ref:
            raise ValueError("un paquete RETIRADA congela su evidencia en un commit (git_ref)")
        # Con git_ref se compara un commit viejo y no el código publicado (#613): solo vale si el paquete ya no respalda al motor
        if self.git_ref and self.estado != "RETIRADA" and not (self.estado == "SUSPENDIDA" and self.sustituido_por):
            raise ValueError(f"git_ref es solo para RETIRADA o para SUSPENDIDA con reemplazo: un paquete {self.estado} se verifica contra los archivos actuales")
        return self
