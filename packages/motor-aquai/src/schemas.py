"""
AquaAI — Schemas Pydantic
Motor de cálculo Res. 0330/2017 (RAS 2000 solo como método histórico) · Colombia

Cada endpoint recibe un Request y devuelve un Response tipado.
El LLM extrae los parámetros del texto del usuario y llama al endpoint correcto.
NUNCA se le pide al LLM que calcule — solo que interprete y rutee.
"""

from __future__ import annotations
from enum import Enum
from typing import List, Literal, Optional, get_args
from pydantic import BaseModel, ConfigDict, Field, model_validator


# ─── Enumeraciones RAS 2000 ───────────────────────────────────────────────────

class NivelComplejidad(str, Enum):
    BAJO       = "bajo"
    MEDIO      = "medio"
    MEDIO_ALTO = "medio_alto"
    ALTO       = "alto"


class ClimaRegion(str, Enum):
    """
    Regiones climáticas de Colombia relevantes para dotación y diseño.
    Temperatura media del municipio como proxy de clima.
    """
    FRIO       = "frio"        # T < 12°C   — Altiplano, páramos (> 2500 msnm)
    TEMPLADO   = "templado"    # 12–24°C    — Zona cafetera, valles andinos
    CALIDO     = "calido"      # T > 24°C   — Costa Caribe, Llanos, Amazonia, valles bajos


class ZonaIncendio(str, Enum):
    """
    Tipo de zona servida, para determinar el número de hidrantes en uso
    simultáneo exigido por el Art. 70 de la Res. 0330/2017.
    """
    UNIFAMILIAR = "unifamiliar"
    DENSA_MULTIFAMILIAR_COMERCIAL_INDUSTRIAL = "densa_multifamiliar_comercial_industrial"


class MetodoPoblacion(str, Enum):
    ARITMETICO   = "aritmetico"
    GEOMETRICO   = "geometrico"
    EXPONENCIAL  = "exponencial"


class VariableHidro(str, Enum):
    PRECIPITACION = "precipitacion"
    CAUDAL        = "caudal"
    NIVEL         = "nivel"
    TEMPERATURA   = "temperatura"


# ─── Proyección de población ──────────────────────────────────────────────────

class EntradaSinBooleanos(BaseModel):
    """Base de las solicitudes: rechaza `true`/`false` en un campo numérico; Pydantic los convierte en 1 y 0 (#1224)."""
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _rechazar_booleanos(cls, datos):
        if isinstance(datos, dict):
            for nombre, campo in cls.model_fields.items():
                tipos = get_args(campo.annotation) or (campo.annotation,)
                if isinstance(datos.get(nombre), bool) and bool not in tipos:
                    raise ValueError(f"{nombre}: se esperaba un número o un texto, no verdadero/falso")
        return datos


class PoblacionRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    poblacion_censal: int = Field(..., gt=0, description="Población del último censo disponible")
    anio_censo: int       = Field(..., ge=1900, le=2100)
    anio_diseno: int      = Field(..., ge=1900, le=2100)
    tasa_crecimiento: Optional[float] = Field(
        None, gt=-1.0, le=1.0, allow_inf_nan=False,          # #993: con r ≤ −1 el geométrico da cero o signo alternante
        description="Tasa anual decimal (ej. 0.025 = 2.5%; negativa = descenso, > −1). Si no se provee, se estima por nivel de complejidad."
    )
    nivel_complejidad: NivelComplejidad
    metodo: MetodoPoblacion = MetodoPoblacion.GEOMETRICO

    @model_validator(mode="after")
    def validar_anios(self) -> "PoblacionRequest":
        if self.anio_diseno <= self.anio_censo:
            raise ValueError("anio_diseno debe ser mayor que anio_censo")
        return self


class PoblacionResponse(BaseModel):
    poblacion_diseno: int = Field(..., gt=0)
    periodo_diseno: int
    tasa_usada: float
    metodo: str
    formula: str
    notas: str


# ─── Dotación y caudales ──────────────────────────────────────────────────────

class CaudalesRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    poblacion_diseno: int          = Field(..., gt=0)
    altura_msnm: float = Field(
        ..., ge=0, le=6000,
        description="Altura sobre el nivel del mar de la zona atendida (m). Determina el tope de dotación neta — Res. 0330/2017 Art. 43, Tabla 1."
    )
    zona_incendio: ZonaIncendio = Field(
        default=ZonaIncendio.UNIFAMILIAR,
        description="Tipo de zona servida. Determina el número de hidrantes en uso simultáneo exigido — Res. 0330/2017 Art. 70."
    )
    dotacion_manual: Optional[float] = Field(
        None, gt=0, allow_inf_nan=False,          # #1087: 0, negativa o no finita daría caudales nulos o negativos
        description="L/hab/día. Si se provee, omite la tabla normativa y usa este valor directamente (debe sustentarse en datos históricos reales de consumo — Art. 43)."
    )
    perdidas_pct: float = Field(
        default=25.0, ge=0, le=25,
        description="% de pérdidas técnicas máximas para diseño — tope legal 25% (Res. 0330/2017 Art. 44, Parágrafo)"
    )
    factor_k1: Optional[float] = Field(None, ge=1, le=5, allow_inf_nan=False,
                                       description="Día máximo / día promedio, de macromedición o justificado (Art. 47, #1222)")
    factor_k2: Optional[float] = Field(None, ge=1, le=5, allow_inf_nan=False,
                                       description="Hora máxima / promedio del día máximo, de macromedición o justificado")
    origen_factores: Optional[Literal["macromedicion", "seleccion_justificada"]] = Field(
        None, description="Obligatorio con factor_k1 y factor_k2")
    respaldo_factores: Optional[str] = Field(
        None, min_length=15, max_length=600,
        description="Macromedición: período, cobertura y método. Selección: por qué no hay registros y de dónde sale el valor")

    @model_validator(mode="after")
    def _factores(self):
        dados = [x is not None for x in (self.factor_k1, self.factor_k2, self.origen_factores, self.respaldo_factores)]
        if any(dados) and not all(dados):
            raise ValueError("factor_k1, factor_k2, origen_factores y respaldo_factores van juntos (Art. 47, parágrafo 2)")
        return self

class CaudalesResponse(BaseModel):
    dotacion_lhd: float            = Field(description="Dotación neta L/hab/día (Res. 0330/2017 Art. 43, Tabla 1)")
    dotacion_bruta_lhd: float      = Field(description="Dotación bruta incluyendo pérdidas")
    dotacion_maxima_lhd: float     = Field(description="Máximo de la Tabla 1 del Art. 43 para la altura dada")
    cumple_dotacion_maxima: bool   = Field(description="false: la dotación neta supera el Art. 43 y los caudales no sirven para diseño (#691)")
    cumple_factores_maximos: bool  = Field(description="false: K1 o K2 supera el máximo del Art. 47, parágrafo 2")
    apto_para_diseno: bool         = Field(description="Dotación y factores dentro de los máximos de los Art. 43 y 47. false: no lleve estos "
                                                       "caudales al diseño de otra obra. No certifica el resto del proyecto")
    Qp_ls: float                   = Field(description="Caudal promedio diario (L/s)")
    Qmd_ls: float                  = Field(description="Caudal máximo diario (L/s)")
    Qmh_ls: float                  = Field(description="Caudal máximo horario (L/s)")
    Qci_ls: float                  = Field(description="Caudal mínimo contra incendio (L/s) — Res. 0330/2017 Art. 70")
    fmd: float                     = Field(description="Factor día máximo K1 usado — Res. 0330/2017 Art. 47")
    fmh: float                     = Field(description="Factor hora máxima K2 usado — Res. 0330/2017 Art. 47")
    norma_ref: str                 = Field(description="Referencia normativa aplicada")
    origen_factores: Literal["tope_normativo", "macromedicion", "seleccion_justificada"] = Field(
        description="De dónde salieron K1 y K2. tope_normativo: escenario preliminar (#1222)")
    respaldo_factores: Optional[str] = Field(default=None, description="El que declaró el usuario")
    origen_dotacion: Literal["tope_normativo", "dato_del_usuario"] = Field(
        description="De dónde salió la dotación neta: el tope de la Tabla 1 del Art. 43 (valor por defecto cuando no se "
                    "da `dotacion_manual`) o el valor que dio el usuario (#435)")
    advertencias: List[str] = Field(
                                    description="Advertencias que el diseñador debe leer antes de usar los caudales")


# ─── Hidráulica de tuberías ───────────────────────────────────────────────────

class HazenWilliamsRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    caudal_ls: float        = Field(..., gt=0, description="Caudal de diseño (L/s)")
    longitud_m: float       = Field(..., gt=0, description="Longitud del tramo (m)")
    diametro_mm: Optional[float] = Field(
        None, gt=0,
        description="Diámetro nominal en mm. Si se omite, el motor calcula el mínimo que cumple velocidad y presión. "
                    "Un nominal mayor que el catálogo se rechaza: nunca se sustituye por uno menor (#721)."
    )
    diametro_interior_mm: Optional[float] = Field(
        None, gt=0, allow_inf_nan=False,
        description="Diámetro interior real (mm) de la tubería del nominal dado (según material y clase/SDR del "
                    "fabricante). Hazen-Williams usa el diámetro interior; sin él el cálculo con el nominal es "
                    "PRELIMINAR (#721). Requiere diametro_mm y no puede superarlo."
    )
    cota_inicio_m: Optional[float] = Field(
        default=None, ge=-500, le=9000, allow_inf_nan=False,
        description="Cota piezométrica aguas arriba (m), con el mismo datum que la cota del nodo. Sin ella no se calcula carga "
                    "ni presión: cero es una cota, no la ausencia del dato (#842)")
    # #842: la presión es carga piezométrica − cota del punto; sin la cota del nodo no se calcula presión
    cota_nodo_salida_m: Optional[float] = Field(
        None, allow_inf_nan=False,
        description="Cota de la tubería en el punto de entrega (m; en aducción/conducción, cota clave). Sin ella solo "
                    "se reporta la carga piezométrica de salida y la presión no se verifica (#842)")
    cota_estatica_m: Optional[float] = Field(
        None, allow_inf_nan=False,
        description="Nivel piezométrico sin flujo (p. ej. lámina del tanque, m). Con cota_nodo_salida_m permite verificar "
                    "la presión estática máxima de 50 m.c.a. en distribución (Res. 0330/2017 Art. 62, mod. Res. 799/2021)")
    componente: Literal["distribucion", "aduccion_conduccion"] = Field(
        "distribucion", description="Define la presión dinámica mínima normativa: Art. 61 (distribución) o Art. 56 "
                                    "(aducción/conducción, 5 m en los puntos más altos)")
    poblacion_diseno_hab: Optional[int] = Field(
        None, gt=0, description="Población de diseño; en distribución fija el mínimo de Art. 61: 10 m.c.a. hasta "
                                "12.500 hab., 15 m.c.a. por encima")
    presion_minima_mca: Optional[float] = Field(
        default=None, gt=0, allow_inf_nan=False,
        description="Criterio del proyecto (m.c.a.); nunca baja el mínimo normativo cuando este se conoce")
    presion_maxima_mca: Optional[float] = Field(
        default=None, gt=0, allow_inf_nan=False,
        description="Criterio del proyecto para la presión DINÁMICA (m.c.a.). No es el límite de Art. 62, que es estático")
    material: str = Field(
        default="PVC",
        description="Material tubería: PVC, HDPE, ACERO, AC, CONCRETO — define coeficiente C de Hazen-Williams"
    )

    @model_validator(mode="after")
    def _interior_con_nominal(self):
        if self.diametro_interior_mm is not None:
            if self.diametro_mm is None:
                raise ValueError("diametro_interior_mm requiere diametro_mm: es el interior de ESE nominal")
            if self.diametro_interior_mm > self.diametro_mm:
                raise ValueError("diametro_interior_mm no puede superar el nominal diametro_mm")
        return self


class HazenWilliamsResponse(BaseModel):
    diametro_calculado_mm: float
    diametro_nominal_mm: float
    diametro_hidraulico_mm: float = Field(description="Diámetro con el que se calcularon velocidad y pérdidas (mm)")
    estado_diametro: Literal["interior_declarado", "preliminar_nominal_como_interior"] = Field(
        description="interior_declarado: cálculo con el diámetro interior real dado. preliminar_nominal_como_interior: "
                    "se usó el nominal como si fuera el interior; subestima velocidad y pérdidas si el interior es menor")
    velocidad_ms: float
    perdida_unitaria_mm: float     = Field(description="Pérdida de carga por metro (mm/m)")
    perdida_total_mca: float
    carga_piezometrica_salida_m: Optional[float] = Field(
        description="Cota piezométrica aguas arriba − pérdidas (m); None sin cota_inicio_m (#842)")
    presion_salida_mca: Optional[float] = Field(
        description="Presión dinámica en la entrega = carga piezométrica − cota del nodo; None si falta cota_inicio_m o cota_nodo_salida_m (#842)")
    presion_estatica_mca: Optional[float] = Field(None, description="cota_estatica_m − cota_nodo_salida_m, si se dieron")
    presion_minima_aplicada_mca: Optional[float] = Field(None, description="Mínimo usado en la verificación")
    fuente_presion_minima: str = Field("", description="De dónde sale el mínimo aplicado")
    estado_presion: Literal["verificada", "sin_carga_inicial", "sin_cota_nodo", "sin_minimo_normativo"] = Field(
        description="verificada: presión calculada y comparada; sin_carga_inicial: falta cota_inicio_m; sin_cota_nodo: no hay presión, solo carga piezométrica; "
                    "sin_minimo_normativo: distribución sin población ni criterio declarado")
    coeficiente_C: int
    esfuerzo_cortante_pa: float    = Field(description="Esfuerzo cortante en la pared, τ = γ·(D/4)·(hf/L)")
    cumple_velocidad: bool         = Field(description="Aducción o conducción: V ≥ 0,5 m/s o τ ≥ 1,50 Pa (Res. 0330 Art. 56, mod. Res. 799/2021). "
                                                       "Distribución: V ≥ 0,45 m/s del RAS 2000 derogado, como referencia. Ambas con V ≤ 5 m/s")
    cumple_presion: Optional[bool] = Field(description="None si la presión no se pudo verificar (ver estado_presion)")
    advertencias: list[str]
    norma_ref: str


# ─── Hidrología — caudal de diseño ───────────────────────────────────────────

class MetodoConcentracion(str, Enum):
    KIRPICH = "kirpich"
    TEMEZ   = "temez"
    BRANSBY = "bransby_williams"


class CurvaIDFEstacion(EntradaSinBooleanos):
    """Curva IDF de una estación con su procedencia (#1198): I = C1/(D + X0)^C2, D en minutos e I en mm/h."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    c1: float = Field(gt=0, le=1e6)
    x0: float = Field(ge=0, le=500, description="min")
    c2: float = Field(gt=0, le=3)
    periodo_retorno_anos: int = Field(ge=2, le=1000, description="Al que corresponden C1, X0 y C2")
    duracion_min_min: float = Field(gt=0, le=1440, description="Menor duración con la que se ajustó la curva")
    duracion_max_min: float = Field(gt=0, le=1440)
    estacion: str = Field(min_length=3, max_length=120, description="Nombre y código de la estación")
    periodo_datos: str = Field(min_length=4, max_length=60, description="P. ej. 1985-2015")
    metodo_ajuste: str = Field(min_length=3, max_length=160, description="P. ej. Gumbel, regresión por mínimos cuadrados")
    fuente: str = Field(min_length=5, max_length=240, description="Documento o entidad, con versión o fecha")

    @model_validator(mode="after")
    def _rango(self):
        if self.duracion_max_min <= self.duracion_min_min:
            raise ValueError("duracion_max_min debe ser mayor que duracion_min_min")
        return self


class HidrologiaRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    area_cuenca_ha: float       = Field(..., gt=0, description="Área de la cuenca en hectáreas")
    longitud_cauce_m: float     = Field(..., gt=0, description="Longitud del cauce principal (m)")
    pendiente_media: float      = Field(..., gt=0, le=1.0, description="Pendiente media del cauce (m/m)")
    periodo_retorno: int        = Field(default=25, ge=2, description="Período de retorno en años (TR). Mínimo tabulado 2 años "
                                        "(#1088); un TR intermedio se redondea al siguiente tabulado; por encima de 100 es error")
    acepta_idf_referencial: bool = Field(
        default=False,
        description="Las curvas IDF embebidas son de referencia/ilustrativas (sin cita IDEAM verificable). Debe ponerse en True para reconocerlo; si no, el cálculo se rechaza.",
    )
    coeficiente_escorrentia: float = Field(
        ..., ge=0.05, le=1.0,
        description="Coeficiente C de escorrentía. Ver tabla RAS D.3 según uso del suelo."
    )
    curva_idf: Optional[CurvaIDFEstacion] = Field(
        default=None, description="Curva de la estación representativa, con su procedencia. Reemplaza a region_idf (#1198)")
    region_idf: Optional[str]   = Field(
        default=None,
        description="Solo sin curva_idf: curva ilustrativa, no dimensionable. Región IDF Colombia: 'caribe', 'andina_norte', 'andina_sur', 'pacifico', 'orinoquia', 'amazonia'"
    )
    metodo_tc: MetodoConcentracion = Field(
        default=MetodoConcentracion.KIRPICH,
        description="Método para calcular tiempo de concentración"
    )
    tipo_tramo: Optional[str]   = Field(
        default=None,
        description="Opcional. Tipo de tramo de la Tabla 16 (Res. 0330/2017, Art. 135) para verificar el período de retorno mínimo."
    )


class VerificacionRes0330Request(EntradaSinBooleanos):
    """Verificación independiente de requisitos de la Res. 0330/2017. Solo se evalúa lo que se informe."""
    model_config = ConfigDict(allow_inf_nan=False)
    desnivel_caida_m: Optional[float] = Field(None, le=200, ge=0, description="Diferencia de cotas batea en una estructura de conexión (Art. 155).")
    diametro_entrada_mm: Optional[float] = Field(None, le=15_000, gt=0, description="Diámetro interno real de la tubería de entrada (Tabla 20).")
    reduccion_pico_suds_pct: Optional[float] = Field(None, ge=0, le=100, description="Reducción del caudal pico lograda con SUDS (Art. 153).")
    suds_viable: Optional[bool] = Field(None, description="Resultado documentado de la evaluación de viabilidad de SUDS.")


class VerificacionRes0330Response(BaseModel):
    verificaciones_normativas: list["VerificacionNormativa"]
    vigencia: dict
    no_verificado: list[str]


class VerificacionNormativa(BaseModel):
    """Resultado de una regla de la Resolución 0330/2017. 'requiere_criterio' = la norma habilita una excepción que decide el diseñador."""
    regla: str
    fuente: str
    estado: str = Field(description="cumple | no_cumple | requiere_criterio | no_evaluado (falta el dato para aplicar la regla)")
    detalle: str


class HidrologiaResponse(BaseModel):
    tiempo_concentracion_min: float = Field(description="Tc ADOPTADO (min) con el que se leyó la IDF; igual a tiempo_concentracion_adoptado_min")
    tiempo_concentracion_calculado_min: Optional[float] = Field(default=None, description="Tc que da el método elegido, antes de cualquier mínimo (#1091)")
    tiempo_concentracion_adoptado_min: Optional[float] = Field(default=None, description="Tc usado en la IDF (#1091)")
    criterio_tc_adoptado: Optional[str] = Field(default=None, description="Por qué Tc adoptado difiere del calculado (#1091)")
    advertencias_tc: list[str] = Field(default_factory=list, description="Extrapolación del método de Tc fuera de su rango de calibración (#1090)")
    intensidad_mm_h: float          = Field(description="Intensidad de diseño I (mm/h) con la curva del TR APLICADO")
    periodo_retorno_solicitado_anos: Optional[int] = Field(default=None, description="TR pedido por el usuario (#843)")
    conformidad_periodo_retorno: Literal["cumple", "no_cumple", "no_evaluada"] = Field(
        default="no_evaluada", description="Tabla 16 (Res. 0330 Art. 135): no_evaluada si no se dio tipo_tramo o no corresponde al área (#742)")
    periodo_retorno_aplicado_anos: Optional[int] = Field(default=None, description="TR de la curva IDF realmente usada: el tabulado igual o inmediato superior (#843)")
    criterio_periodo_retorno: Optional[str] = Field(default=None, description="Regla de selección cuando el TR aplicado difiere del solicitado (#843)")
    estado_idf: Literal["NO_DIMENSIONABLE", "FUENTE_DECLARADA"] = Field(
        description="NO_DIMENSIONABLE: curva ilustrativa sin fuente verificable; el caudal no sirve para diseñar. "
                    "FUENTE_DECLARADA: curva de estación con procedencia completa, declarada por el usuario (#1198)")
    estado_diseno: Literal["NO_APTO", "INCOMPLETO", "APTO_CONDICIONADO"] = Field(
        description="Si el caudal sirve para diseñar (#1613). NO_APTO: curva ilustrativa, área fuera del método racional o período de retorno bajo "
                    "el mínimo. INCOMPLETO: falta tipo_tramo o no corresponde al área. APTO_CONDICIONADO: pasa esas reglas, sujeto a comprobar la curva declarada")
    razones_estado_diseno: list[str] = Field(description="Por qué el caudal quedó en ese estado")
    fuente_idf: str = Field(description="Procedencia de la curva usada")
    advertencias: list[str] = Field(description="Todas las que el diseñador debe leer antes de usar el caudal")
    caudal_diseno_m3s: float        = Field(description="Caudal de diseño Q (m³/s) — Método Racional")
    caudal_diseno_ls: float
    metodo_tc_usado: str
    parametros_idf: dict            = Field(description="Coeficientes a, b, n de la curva IDF regional usada")
    formula_racional: str
    notas_region: str
    verificaciones_normativas: list[VerificacionNormativa] = Field(default_factory=list, description="Verificación frente a la Res. 0330/2017 (Art. 135)")
    sensibilidad_tc: dict = Field(default_factory=dict, description="Caudal con Tc mínimo de 3 y de 10 min (Art. 135); el caudal principal no cambia")
