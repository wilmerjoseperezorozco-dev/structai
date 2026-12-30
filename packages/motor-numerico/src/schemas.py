"""Entradas y salida tipada de motor-numerico. Todo prohíbe claves extra y valores no finitos."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

Familia = Literal["elementos_finitos", "volumenes_finitos", "diferencias_finitas", "elementos_discretos", "elementos_contorno", "sin_malla",
                  "lattice_boltzmann"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    @model_validator(mode="before")
    @classmethod
    def _sin_booleanos(cls, datos):
        """Pydantic convierte verdadero/falso en 1 y 0: un nivel `false` se leía como lecho seco (#559)."""
        if isinstance(datos, dict):
            for nombre, campo in cls.model_fields.items():
                if campo.annotation is float and isinstance(datos.get(nombre), bool):
                    raise ValueError(f"{nombre}: se esperaba un número, no verdadero/falso")
        return datos


class PlacaSobreSuelo(_Base):
    familia: Literal["elementos_finitos"]
    luz_x_m: float = Field(..., ge=0.5, le=20)
    luz_y_m: float = Field(..., ge=0.5, le=20)
    espesor_mm: float = Field(..., ge=50, le=1000)
    modulo_elasticidad_mpa: float = Field(..., ge=5000, le=250000)
    poisson: float = Field(..., ge=0, le=0.45)
    carga_kn_m2: float = Field(..., gt=0, le=500)
    balasto_kn_m3: float = Field(..., ge=0, le=200000, description="Módulo de reacción del suelo bajo la placa; 0 si es un entrepiso")

    @model_validator(mode="after")
    def _delgada(self):
        c, g = min(self.luz_x_m, self.luz_y_m), max(self.luz_x_m, self.luz_y_m)
        if self.espesor_mm / 1000 > c / 10:
            raise ValueError("La placa es gruesa (espesor > luz corta/10): la teoría de placa delgada subestima la flecha.")
        if g / c > 5:
            raise ValueError("Relación de luces mayor que 5: es una franja en una dirección, no hace falta una placa.")
        return self


class _Presa(_Base):
    nivel_aguas_arriba_m: float = Field(..., ge=0.1, le=50)
    nivel_aguas_abajo_m: float = Field(..., ge=0, le=50, description="0 si el lecho está seco")
    longitud_canal_m: float = Field(..., ge=1, le=20000, description="La presa queda en el centro")
    tiempo_s: float = Field(..., gt=0, le=7200)

    @model_validator(mode="after")
    def _dominio(self):
        hl, hr = self.nivel_aguas_arriba_m, self.nivel_aguas_abajo_m
        if hr >= hl:
            raise ValueError("El nivel aguas arriba debe ser mayor que el de aguas abajo.")
        if 0 < hr < 0.2 * hl:
            raise ValueError("Use lecho seco (0) o un nivel aguas abajo de al menos 20 % del de arriba: entre los dos no se midió el error.")
        if 2 * (9.80665 * hl) ** 0.5 * self.tiempo_s > 0.35 * self.longitud_canal_m:
            raise ValueError("La onda llegaría cerca del extremo del canal: alargue el canal o reduzca el tiempo.")
        return self


class RoturaPresaVolumenes(_Presa):
    familia: Literal["volumenes_finitos"]


class RoturaPresaParticulas(_Presa):
    familia: Literal["sin_malla"]


class Consolidacion(_Base):
    familia: Literal["diferencias_finitas"]
    espesor_m: float = Field(..., gt=0, le=100)
    cv_m2_ano: float = Field(..., gt=0, le=1000)
    drenaje: Literal["una_cara", "dos_caras"]
    tiempo_anos: float = Field(..., gt=0, le=500)
    exceso_inicial_kpa: float = Field(..., gt=0, le=2000)
    numero_difusion: float = Field(..., ge=0.1, le=2, description="r = cv·Δt/Δz². Con más de 0,5 el cálculo explota: pruébelo para verlo")


class CaidaRoca(_Base):
    familia: Literal["elementos_discretos"]
    pendiente_grados: float = Field(..., ge=5, le=80)
    friccion: float = Field(..., ge=0.05, le=1.5, description="Coeficiente μ entre roca y ladera")
    radio_m: float = Field(..., ge=0.05, le=5)
    recorrido_m: float = Field(..., ge=1, le=200)


class PilaPuente(_Base):
    familia: Literal["elementos_contorno"]
    largo_paralelo_al_flujo_m: float = Field(..., gt=0, le=50)
    ancho_transversal_m: float = Field(..., gt=0, le=50)
    velocidad_m_s: float = Field(..., gt=0, le=10)

    @model_validator(mode="after")
    def _forma(self):
        r = self.ancho_transversal_m / self.largo_paralelo_al_flujo_m
        if not 0.2 <= r <= 5:
            raise ValueError("Relación ancho/largo fuera de 0,2 a 5: los paneles no resuelven la punta.")
        return self


class MedioPoroso(_Base):
    familia: Literal["lattice_boltzmann"]
    fraccion_solida: float = Field(..., ge=0.05, le=0.2, description="Parte del área ocupada por los cilindros; la porosidad es 1 menos esto")
    diametro_m: float = Field(..., ge=1e-6, le=1e-2, description="Diámetro de los cilindros (granos, fibras o raíces)")


class SolicitudModeloNumerico(_Base):
    problema: Annotated[Union[PlacaSobreSuelo, RoturaPresaVolumenes, RoturaPresaParticulas, Consolidacion, CaidaRoca, PilaPuente, MedioPoroso],
                        Field(discriminator="familia")]


class Magnitud(_Base):
    nombre: str
    unidad: str
    calculado: float
    referencia: float = Field(description="Solución exacta o publicada, obtenida sin este método")
    error_porcentaje: float = Field(description="Respecto a la referencia; en momentos, respecto al mayor de los dos")
    fiable: bool = Field(description="Su propio error no pasa de la tolerancia y no hubo inestabilidad")


class NivelMalla(_Base):
    divisiones: int
    que_se_divide: str
    error_porcentaje: Optional[float] = Field(description="Nulo si el cálculo se volvió inestable")


class PuntoPerfil(_Base):
    posicion: float
    calculado: float
    referencia: float


class Perfil(_Base):
    eje: str
    magnitud: str
    puntos: List[PuntoPerfil]


class ValorModeloNumerico(_Base):
    familia: Familia
    problema: str
    fiable: bool = Field(description="Ni el error de la división más fina ni el de ningún resultado pasa de la tolerancia, y no hubo inestabilidad")
    tolerancia_porcentaje: float
    resultados: List[Magnitud]
    convergencia: List[NivelMalla]
    perfil: Perfil
    referencia: str
    lectura: str = Field(description="Qué le dice el resultado al ingeniero")


class ResultadoModeloNumerico(ResultadoMotor):
    valor: ValorModeloNumerico


class FichaFamilia(_Base):
    familia: Familia
    sigla: str
    nombre: str
    idea: str
    se_divide: str
    fuerte_en: List[str]
    no_conviene_en: List[str]
    vigilar: str = Field(description="La señal de que el resultado no vale")
    costo_relativo: Literal["bajo", "medio", "alto"]
    caso_resuelto: str
    ya_en_structai: List[str] = Field(description="Cálculos de StructAI que ya usan esta familia")
    falta_en_structai: List[str]


class Decision(_Base):
    problema: str
    primera_opcion: Familia
    alternativa: Optional[Familia]
    por_que: str


class CatalogoNumerico(_Base):
    familias: List[FichaFamilia]
    decisiones: List[Decision]
    advertencia: str
