"""Entrada del avalúo de cargas (#444). Todo modelo prohíbe claves extra y valores no finitos."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated, List, Literal, Optional, Union

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor.entradas import EnteroEstricto, MagnitudFinita  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


# ── Losa ────────────────────────────────────────────────────────────────────

class LosaMaciza(_Base):
    tipo: Literal["maciza"]
    espesor_mm: MagnitudFinita = Field(..., gt=0, le=600, description="Espesor total de la losa maciza")


class LosaAligerada(_Base):
    tipo: Literal["aligerada"]
    direcciones: EnteroEstricto = Field(..., ge=1, le=2, description="1: viguetas en una dirección; 2: reticular (nervios en dos)")
    loseta_superior_mm: MagnitudFinita = Field(..., gt=0, le=200)
    loseta_inferior_mm: MagnitudFinita = Field(0.0, ge=0, le=200, description="0 si no lleva loseta inferior")
    alto_nervio_mm: MagnitudFinita = Field(..., gt=0, le=1000, description="Altura del nervio entre losetas")
    ancho_nervio_mm: MagnitudFinita = Field(..., gt=0, le=500)
    separacion_nervios_mm: MagnitudFinita = Field(..., gt=0, le=2000, description="Separación eje a eje de los nervios")
    aligerante_kn_m2: MagnitudFinita = Field(..., ge=0, le=5,
                                    description="Peso del aligerante por m² en planta (0 si el casetón se retira)")
    fuente_aligerante: str = Field(..., min_length=3, description="De dónde sale el peso del aligerante")

    @model_validator(mode="after")
    def _geometria(self):
        if self.ancho_nervio_mm >= self.separacion_nervios_mm:
            raise ValueError("El ancho del nervio debe ser menor que la separación eje a eje de los nervios.")
        return self


class LosaDeclarada(_Base):
    tipo: Literal["declarada"]
    peso_kn_m2: MagnitudFinita = Field(..., gt=0, le=30)
    fuente: str = Field(..., min_length=3, description="Catálogo del fabricante, ensayo o cálculo que lo respalda")


Losa = Annotated[Union[LosaMaciza, LosaAligerada, LosaDeclarada], Field(discriminator="tipo")]


# ── Elementos no estructurales ──────────────────────────────────────────────

class ElementoTabla(_Base):
    componente: str = Field(..., description="Clave de las tablas B.3.4.1-1 a B.3.4.1-4 (GET /cargas/tablas)")
    espesor_mm: Optional[MagnitudFinita] = Field(None, gt=0, le=500, description="Obligatorio si el valor es por mm")


class ElementoDeclarado(_Base):
    descripcion: str = Field(..., min_length=3)
    carga_kn_m2: MagnitudFinita = Field(..., gt=0, le=50)
    fuente: str = Field(..., min_length=3)


class ElementoVertical(_Base):
    componente: str = Field(..., description="Clave de las tablas B.3.4.2-1 a B.3.4.2-5 (muro., particion., ...)")
    espesor_mm: Optional[EnteroEstricto] = Field(None, gt=0, le=500,
                                      description="Muros: espesor nominal tabulado; por mm: espesor de la capa")
    longitud_m: MagnitudFinita = Field(..., gt=0, le=10_000)
    altura_m: MagnitudFinita = Field(..., gt=0, le=20)
    caras: EnteroEstricto = Field(1, ge=1, le=2, description="Recubrimientos y enchapes: 2 si van en las dos caras")


class NoEstructuralesMinimos(_Base):
    modo: Literal["minimos_alternativos"]
    ocupacion: str = Field(..., description="Clave de la Tabla B.3.4.3-1")
    altura_entre_pisos_m: MagnitudFinita = Field(..., gt=0, le=10, description="Altura entre pisos terminados")


class NoEstructuralesDetallado(_Base):
    modo: Literal["detallado"]
    area_planta_m2: MagnitudFinita = Field(..., gt=0, le=1_000_000, description="Área en planta sobre la que se reparten")
    verticales: List[ElementoVertical] = Field(..., min_length=1, max_length=200)


NoEstructurales = Annotated[Union[NoEstructuralesMinimos, NoEstructuralesDetallado], Field(discriminator="modo")]


# ── Carga viva ──────────────────────────────────────────────────────────────

class ReduccionArea(_Base):
    area_influencia_m2: MagnitudFinita = Field(..., gt=0, le=1_000_000,
                                      description="Aᵢ (B.4.5.1.2): paneles que tocan el elemento, SUMADOS en todos los pisos que soporta")
    pisos_soportados: EnteroEstricto = Field(..., ge=1, le=200, description="Solo define el tope inferior (50 % o 40 %); no multiplica Aᵢ")


class CubiertaViva(_Base):
    tipo: Literal["azotea_o_terraza", "jardin_o_reuniones", "inclinada_mas_15_grados_liviana",
                  "inclinada_hasta_15_grados_liviana"]
    usos_resto_edificacion: List[str] = Field(..., min_length=1, max_length=50,
                                              description="Usos (Tabla B.4.2.1-1) del resto de la edificación")
    estructura: Optional[Literal["metalica", "madera", "otra"]] = Field(
        None, description="Material de la estructura de la cubierta; las cubiertas livianas solo aplican a metálica o madera")
    imposibilidad_fisica_declarada: bool = Field(
        False, description="El ingeniero declara que la cubierta no puede verse sometida a cargas mayores que las de la tabla")

    @model_validator(mode="after")
    def _liviana_con_sus_condiciones(self):
        # L2c-09 (#559): Tabla B.4.2.1-2 (pág. 235) concede 0,35 o 0,50 kN/m² solo a cubiertas en estructura metálica o de
        # madera con imposibilidad física de verse sometidas a cargas superiores.
        if self.tipo.endswith("_liviana") and (self.estructura not in ("metalica", "madera")
                                                 or not self.imposibilidad_fisica_declarada):
            raise ValueError("La carga viva reducida de cubierta liviana (Tabla B.4.2.1-2) exige estructura metálica o de "
                             "madera y declarar la imposibilidad física de cargas mayores (estructura, "
                             "imposibilidad_fisica_declarada). Si no se cumple, use azotea_o_terraza.")
        return self


class SolicitudAvaluo(_Base):
    losa: Losa
    elementos: List[Union[ElementoTabla, ElementoDeclarado]] = Field(
        default_factory=list, max_length=200, description="Pisos, rellenos, cielo raso, cubierta (tabla) o declarados con fuente")
    no_estructurales: Optional[NoEstructurales] = None
    equipos_fijos: List[ElementoDeclarado] = Field(default_factory=list, max_length=200, description="B.3.5, repartidos por m²")
    uso: str = Field(..., description="Uso del piso (Tabla B.4.2.1-1)")
    carga_viva_esperada_kn_m2: Optional[MagnitudFinita] = Field(
        None, gt=0, le=50, description="Máxima carga viva esperada por el uso real; nunca rige por debajo del mínimo")
    reduccion: Optional[ReduccionArea] = None
    cubierta: Optional[CubiertaViva] = None
    pisos_edificio: Optional[EnteroEstricto] = Field(None, ge=1, le=200,
                                          description="Si son 5 o más, se dan los coeficientes r de B.4.5.2")
