"""
GeoPot — Schemas Pydantic de entrada.
Las salidas están declaradas en schemas_salida.py (#356), campo por campo igual a lo que devuelven las funciones de
__init__.py; apps/api/tests/test_router_geopot_salida.py verifica que no se pierda ni se agregue ninguno.
"""
from __future__ import annotations
from datetime import date
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .lab_agregados import AgregadoFino, AgregadoGrueso
from .lab_concreto import CilindroConcreto
from .sismica import contradiccion

_DESC_CAPACIDAD = ("Capacidad de disipación del sistema (#1008). DMO/DES → f'c ≥ 21 MPa (C.21.1.4.2); DMI → 17 MPa "
                   "(C.5.1.1). null = la mínima que la zona permite al concreto (Tabla A.3-3), queda declarado")
_DESC_EXCEPCION = "Estructura hasta de 3 pisos con muros de carga: exenta de los 21 MPa de C.21.1.4.2 (#1008)"


class ZonaSismicaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    departamento: Optional[str] = Field(None, description="Departamento (o, por compatibilidad, el nombre de un municipio)")
    municipio: Optional[str] = Field(None, description="Municipio tal como aparece en el Apéndice A-4 (tildes opcionales)")
    codigo_dane: Optional[str] = Field(None, pattern=r"^\d{5}$", description="Código DANE de 5 dígitos del municipio")

    @model_validator(mode="after")
    def _identificadores_coherentes(self):
        motivo = contradiccion(self.departamento, self.municipio, self.codigo_dane)   # #357
        if motivo:
            raise ValueError(motivo)
        return self


class CilindroInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id_cilindro: str
    edad_dias: int = Field(..., ge=1, le=3650, description="3, 7, 14 o 28 días")
    diametro_mm: float = Field(..., gt=0, le=1000, description="Diámetro del cilindro (mm)")
    carga_kN: float = Field(..., gt=0, le=20000, description="Carga máxima de rotura (kN)")
    fecha_colada: date
    fecha_ensayo: date
    observaciones: str = ""
    muestra: Optional[str] = Field(None, description="Muestra de concreto de la que sale el cilindro (C.5.6.2.4). Sin ella se agrupa por fecha de colada")
    secuencia: Optional[int] = Field(None, ge=1, le=10000, description=(
        "Orden en que se tomó la muestra dentro del día de colada (1, 2, 3…). C.5.6.3.3(a) promedia ensayos consecutivos"))

    @model_validator(mode="after")
    def _edad_y_fechas(self):
        CilindroConcreto(**self.model_dump())     # #1007: la regla vive en el motor
        return self


class SlumpInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id_muestra: str
    slump_mm: float = Field(..., ge=0, le=300, description="Asentamiento medido con el cono de 300 mm (mm)")   # #1009
    temperatura_C: float = Field(..., ge=-5, le=60, description="Temperatura del concreto fresco (°C)")
    hora_toma: str = Field(..., pattern=r"^([01]?\d|2[0-3]):[0-5]\d(\s?[aApP]\.?\s?[mM]\.?)?$|^N/A$", description="Hora de la toma, HH:MM; N/A si no se anotó")
    observaciones: str = ""


class ConcretoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    fc_diseno_MPa: float = Field(..., le=150, gt=0, allow_inf_nan=False, description="f'c de diseño, MPa (> 0, finito; #710)")
    zona_sismica: str = Field(..., description="BAJA | INTERMEDIA | ALTA (obligatoria: NSR-10 A.2.3)")
    capacidad_disipacion: Optional[Literal["DMI", "DMO", "DES"]] = Field(None, description=_DESC_CAPACIDAD)
    muros_carga_hasta_3_pisos: bool = Field(False, description=_DESC_EXCEPCION)
    proyecto: str = ""
    elemento: str = ""
    cilindros: list[CilindroInput] = Field(default_factory=list, max_length=2000)
    slumps: list[SlumpInput] = Field(default_factory=list, max_length=2000)

    @model_validator(mode="after")
    def _cilindros_distintos(self):
        vistos = set()
        for c in self.cilindros:                  # #524
            clave = (c.id_cilindro, c.muestra, c.fecha_colada)
            if clave in vistos:
                raise ValueError(f"cilindro {c.id_cilindro} repetido en la misma muestra: cada cilindro se ensaya una sola vez")
            vistos.add(clave)
        return self


_PCT = dict(ge=0, le=100, allow_inf_nan=False)
_POS = dict(gt=0, allow_inf_nan=False)


class USCSRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    pasa_200_pct: float = Field(..., **_PCT, description="% que pasa el tamiz N.º 200")
    pasa_4_pct: float = Field(..., **_PCT, description="% que pasa el tamiz N.º 4 (≥ el del N.º 200)")
    d10: Optional[float] = Field(None, le=75, **_POS, description="mm; obligatorio si los finos son ≤ 12 %")
    d30: Optional[float] = Field(None, le=75, **_POS, description="mm; obligatorio si los finos son ≤ 12 %")
    d60: Optional[float] = Field(None, le=75, **_POS, description="mm; obligatorio si los finos son ≤ 12 %")
    ll: Optional[float] = Field(None, le=1000, ge=0, allow_inf_nan=False, description="%; obligatorio si los finos son ≥ 5 %")
    ip: Optional[float] = Field(None, ge=0, allow_inf_nan=False, description="%; obligatorio si los finos son ≥ 5 %")
    ll_secado_horno: Optional[float] = Field(None, le=1000, ge=0, allow_inf_nan=False,
                                             description="LL tras secado al horno (%); con él se evalúa si es orgánico")

    @model_validator(mode="after")
    def _coherencia(self):
        if self.pasa_4_pct < self.pasa_200_pct:
            raise ValueError("El % que pasa el N.º 4 no puede ser menor que el que pasa el N.º 200.")
        if self.ll is not None and self.ip is not None and self.ip > self.ll:
            raise ValueError("El índice de plasticidad no puede ser mayor que el límite líquido.")
        ds = [d for d in (self.d10, self.d30, self.d60) if d is not None]
        if ds and (len(ds) < 3 or not (self.d10 <= self.d30 <= self.d60)):
            raise ValueError("D10, D30 y D60 van juntos y en orden: D10 ≤ D30 ≤ D60.")
        for n, d in zip((10, 30, 60), ds):        # #790: los diámetros y los tamices salen de la misma curva (1 punto y 5 % de holgura)
            for tamiz, abertura, pasa in (("200", 0.075, self.pasa_200_pct), ("4", 4.75, self.pasa_4_pct)):
                if (pasa > n + 1 and d > 1.05 * abertura) or (pasa < n - 1 and d < 0.95 * abertura):
                    raise ValueError(f"D{n} = {d:g} mm contradice que pase el {pasa:g} % por el tamiz N.º {tamiz} ({abertura:g} mm): "
                                     f"D{n} es el diámetro por el que pasa el {n} %.")
        return self


class AASHTORequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    ll: float = Field(..., ge=0, allow_inf_nan=False, description="Límite líquido (%)")
    ip: float = Field(..., ge=0, allow_inf_nan=False, description="Índice de plasticidad (%); 0 si es no plástico")
    pasa_200_pct: float = Field(..., **_PCT, description="% que pasa el tamiz N.º 200")
    pasa_40_pct: Optional[float] = Field(None, **_PCT, description="% que pasa el N.º 40; necesario si puede ser A-1 o A-3")
    pasa_10_pct: Optional[float] = Field(None, **_PCT, description="% que pasa el N.º 10; necesario para A-1-a")

    @model_validator(mode="after")
    def _coherencia(self):
        if self.ip > self.ll:
            raise ValueError("El índice de plasticidad no puede ser mayor que el límite líquido.")
        return self


class ProctorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id_muestra: str
    tipo: Literal["ESTANDAR", "MODIFICADO"] = Field(default="MODIFICADO", description="ESTANDAR | MODIFICADO")
    # Sin cotas, un punto de 1e308 daba 500 en el ajuste cuadrático
    puntos: list[tuple[Annotated[float, Field(ge=0, le=500)], Annotated[float, Field(gt=0, le=5)]]] = Field(..., min_length=3, max_length=100, description="[(humedad_%, densidad_seca_g_cm3), ...], mínimo 3 puntos")
    densidad_campo_gcm3: Optional[float] = Field(None, gt=0, le=5, description="Si se provee, verifica compactación de campo")
    porcentaje_minimo: Optional[float] = Field(None, gt=0, le=100, allow_inf_nan=False, description=(
        "Grado de compactación que exige la especificación del proyecto (%). Sin él se informa el porcentaje, sin veredicto (#1460)"))

    @model_validator(mode="after")
    def _humedades_distintas(self) -> "ProctorRequest":
        if len({w for w, _ in self.puntos}) < 3:
            raise ValueError("puntos: hacen falta al menos 3 humedades distintas para ajustar la curva")
        return self


class CBRRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id_muestra: str
    carga_254_kN: float = Field(..., le=100, gt=0, allow_inf_nan=False, description="Carga corregida a 2,54 mm [kN]")
    carga_508_kN: float = Field(..., le=100, gt=0, allow_inf_nan=False, description="Carga corregida a 5,08 mm [kN]")
    densidad_seca: float = Field(..., gt=0, le=5, allow_inf_nan=False)
    humedad_pct: float = Field(..., le=2000, ge=0, allow_inf_nan=False)  # la humedad gravimétrica puede pasar de 100 %
    condicion: str = "SATURADO"
    carga_254_repeticion_kN: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description=(
        "Ensayo repetido (INV E-148-13 §9.2), solo si CBR(5,08) > CBR(2,54): carga a 2,54 mm [kN] (#791)"))
    carga_508_repeticion_kN: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description=(
        "Ensayo repetido: carga a 5,08 mm [kN]; con la de 2,54 mm decide si se adopta el CBR a 5,08 mm (#791)"))


class GranulometriaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id_muestra: str
    tamices: list[tuple[Annotated[float, Field(gt=0, le=1000)], Annotated[float, Field(ge=0, le=100)]]] = Field(..., min_length=2, max_length=100, description="[(abertura_mm, %_que_pasa), ...]")


class AgregadoGruesoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id_muestra: str
    origen: str = Field(default="Triturado", description="Triturado | Rodado | Mixto")
    masa_sss_g: float = Field(..., gt=0, le=100_000, allow_inf_nan=False)
    masa_seca_g: float = Field(..., gt=0, le=100_000, allow_inf_nan=False)
    masa_sumergida_g: float = Field(..., gt=0, le=100_000, allow_inf_nan=False)
    perdida_LA_pct: Optional[float] = Field(None, ge=0, le=100, allow_inf_nan=False, description=(
        "Desgaste en la máquina de Los Ángeles (%); sin él no se declara el cumplimiento"))
    particulas_planas_pct: Optional[float] = Field(None, ge=0, le=100, allow_inf_nan=False)
    particulas_alargadas_pct: Optional[float] = Field(None, ge=0, le=100, allow_inf_nan=False)
    uso: str = Field(default="CONCRETO", description="CONCRETO | ASFALTO | BASE_GRANULAR")

    @model_validator(mode="after")
    def _masas(self):
        AgregadoGrueso(**self.model_dump(exclude={"uso"}))       # la regla vive en el motor (#559)
        return self


class AgregadoFinoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id_muestra: str
    masa_sss_g: float = Field(..., gt=0, le=50_000, allow_inf_nan=False)
    masa_seca_g: float = Field(..., gt=0, le=50_000, allow_inf_nan=False)
    masa_frasco_agua: float = Field(..., gt=0, le=50_000, allow_inf_nan=False)
    masa_frasco_agua_muestra: float = Field(..., gt=0, le=50_000, allow_inf_nan=False)
    modulo_finura: float = Field(..., ge=0, le=10, allow_inf_nan=False)
    impurezas_organicas: str = Field(default="CLARO", description="CLARO | MÁS CLARO | OSCURO")

    @model_validator(mode="after")
    def _masas(self):
        AgregadoFino(**self.model_dump())
        return self


class MezclaACIRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    fc_MPa: float = Field(..., gt=0, allow_inf_nan=False, description="f'c especificado, MPa (> 0, finito; #710)")
    tamaño_max_agregado_mm: float = Field(19.0, gt=0, le=150, allow_inf_nan=False)
    asentamiento_mm: float = Field(75.0, ge=0, le=300, allow_inf_nan=False)
    zona_sismica: str = Field(..., description="BAJA | INTERMEDIA | ALTA (obligatoria: NSR-10 A.2.3)")
    capacidad_disipacion: Optional[Literal["DMI", "DMO", "DES"]] = Field(None, description=_DESC_CAPACIDAD)
    muros_carga_hasta_3_pisos: bool = Field(False, description=_DESC_EXCEPCION)
    densidad_fino: float = Field(2.65, ge=1, le=5, description="Densidad de las partículas de la arena (g/cm³)")
    densidad_grueso: float = Field(2.70, ge=1, le=5, description="Densidad de las partículas de la grava (g/cm³)")
    modulo_finura: Optional[float] = Field(None, ge=2.3, le=3.1, description="Módulo de finura de la arena; sin él se supone 2,8 y se avisa")
    masa_varillada_grueso_kgm3: Optional[float] = Field(
        None, ge=500, le=3000, description="Masa unitaria seca y varillada de la grava (kg/m³); sin ella se supone 1 600 y se avisa")
