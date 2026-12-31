"""
AquaAI — Schemas Pydantic: Hidráulica Avanzada
  - Manning: alcantarillado a gravedad (Res. 0330/2017; método histórico RAS 2000 Título D)
  - Golpe de ariete: transitorio hidráulico (método histórico RAS 2000 Título B)
  - Estación de bombeo: curva sistema, TDH, potencia, NPSH (método histórico RAS 2000 Tít. B §B.8)
"""
from __future__ import annotations
from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .schemas import EntradaSinBooleanos, VerificacionNormativa


# ─── Enumeraciones ────────────────────────────────────────────────────────────

class MaterialTuberia(str, Enum):
    PVC       = "PVC"
    HDPE      = "HDPE"
    CONCRETO  = "concreto"
    CONCRETO_REFORZADO = "concreto_reforzado"
    ACERO     = "acero"
    GRP       = "grp"          # Fibra de vidrio (alcantarillado)
    GRES      = "gres"         # Vitrificado

class TipoBomba(str, Enum):
    CENTRIFUGA        = "centrifuga"
    CENTRIFUGA_MULTI  = "centrifuga_multietapa"
    AXIAL             = "axial"
    SUMERGIBLE        = "sumergible"

class TipoFluidoBombeo(str, Enum):
    AGUA_POTABLE  = "agua_potable"
    AGUA_CRUDA    = "agua_cruda"
    AGUA_RESIDUAL = "agua_residual"   # Ajusta eficiencia y NPSH


# ─── Manning ──────────────────────────────────────────────────────────────────

class ManningRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    caudal_diseno_ls: float     = Field(..., gt=0, strict=True, allow_inf_nan=False, description="Caudal de diseño (L/s)")
    pendiente_m_m: float        = Field(..., gt=0, le=0.30, strict=True, allow_inf_nan=False,
                                        description="Pendiente longitudinal (m/m), ej. 0.005 = 5‰")
    material: MaterialTuberia   = MaterialTuberia.PVC
    diametro_nominal_mm: Optional[float] = Field(
        None, gt=0, strict=True, allow_inf_nan=False,
        description="Si se provee, verifica ese diámetro. Si no, el motor selecciona el mínimo."
    )
    diametro_interior_mm: Optional[float] = Field(
        None, gt=0, strict=True, allow_inf_nan=False,
        description=("Diámetro interior real (mm) de la ficha técnica del tubo (producto y clase/SDR). El cálculo usa "
                     "exactamente este valor. Requiere diametro_nominal_mm. Sin él, el interior se estima con un factor "
                     "por material y el resultado es PRELIMINAR (#1143)")
    )
    referencia_diametro_interior: Optional[str] = Field(
        None, min_length=1, max_length=200,
        description="De dónde sale diametro_interior_mm: fabricante, producto, norma, clase/SDR y edición de la ficha"
    )
    relacion_tirante_max: float = Field(
        default=0.75, gt=0, lt=1.0, strict=True, allow_inf_nan=False,
        description=("Relación máxima d/D de lámina, en (0, 1). Por defecto 0.75 para saneamiento ("
                     "criterio de diseño heredado del RAS 2000 D.3.4 (Res. 1096/2000, derogada por la Res. 0330/2017 Art. 258), no norma vigente); "
                     "un valor mayor queda advertido en la salida, no se acepta en silencio (#1022)")
    )
    pendiente_terreno_m_m: Optional[float] = Field(
        None, le=5, ge=0, strict=True, allow_inf_nan=False,
        description="Pendiente del terreno (m/m). Si supera 0.30, la Res. 0330/2017 Art. 142 permite velocidades > 5 m/s con disipación de energía."
    )
    tipo_sistema: Optional[Literal["sanitario", "pluvial", "combinado"]] = Field(
        None, description=("Define el esfuerzo cortante mínimo de autolimpieza de la Res. 0330/2017: 1 Pa en sanitario (Art. 141), 2 Pa en "
                           "pluvial y combinado (Art. 149), y el diámetro interior mínimo: 170 mm (Art. 140) o 260 mm (Art. 148). Sin él "
                           "se informan los valores, sin veredicto (#139)"))


    @model_validator(mode="after")
    def _interior_con_nominal(self):
        if self.diametro_interior_mm is None:
            if self.referencia_diametro_interior is not None:
                raise ValueError("referencia_diametro_interior requiere diametro_interior_mm: es la fuente de ESE valor")
            return self
        if self.diametro_nominal_mm is None:
            raise ValueError("diametro_interior_mm requiere diametro_nominal_mm: es el interior de ESE nominal")
        # Hay tubos que se nombran por su interior (concreto, algunas líneas de PVC) y pueden pasarlo un poco. El 10 % es un
        # criterio propio contra errores de digitación, no una tolerancia de norma.
        if self.diametro_interior_mm > 1.10 * self.diametro_nominal_mm:
            raise ValueError("diametro_interior_mm supera en más de 10 % el nominal: revise las unidades o el nominal")
        return self


class SensibilidadDiametro(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variacion_pct: float                = Field(description="Cambio supuesto del diámetro interior (%). No es una tolerancia de fábrica")
    diametro_interno_mm: float
    caudal_llena_seccion_ls: float
    relacion_q_qf: float
    relacion_tirante_d_D: float         = Field(description="1.0 si el caudal no cabe (tubo lleno)")
    velocidad_real_ms: float
    cumple_capacidad_y_tirante: bool


class ManningResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    diametro_nominal_mm: float
    diametro_interno_mm: float          = Field(description="Diámetro interior usado en el cálculo; vea estado_diametro")
    estado_diametro: Literal["interior_declarado", "preliminar_factor_material"] = Field(
        description="Si el interior lo dio el usuario o se estimó con un factor por material (#1143)")
    factor_diametro_interior: Optional[float] = Field(
        None, description="Factor interior/nominal supuesto por material; nulo si el interior fue declarado")
    referencia_diametro_interior: Optional[str] = Field(None, description="Fuente declarada por el usuario; el motor no la comprueba")
    sensibilidad_diametro: list[SensibilidadDiametro] = Field(
        description="El mismo tubo con el interior 5 % menor y 5 % mayor")
    caudal_llena_seccion_ls: float      = Field(description="Qf — caudal a sección llena (L/s)")
    velocidad_llena_seccion_ms: float   = Field(description="Vf a sección llena (m/s)")
    relacion_q_qf: float                = Field(description="Q/Qf — fracción de la sección utilizada")
    relacion_tirante_d_D: float         = Field(description="d/D — relación de tirante real")
    velocidad_real_ms: float            = Field(description="Velocidad real en el tubo (m/s)")
    cumple_velocidad_min: bool          = Field(description=("V ≥ 0.45 m/s, criterio del RAS 2000 derogado: se conserva como referencia. "
                                                             "La autolimpieza vigente es cumple_autolimpieza (#139)"))
    esfuerzo_cortante_pa: float         = Field(description="τ = γ·R·S con el radio hidráulico real y γ = 9 810 N/m³ (Pa)")
    cumple_autolimpieza: Optional[bool] = Field(description=("τ ≥ mínimo de la Res. 0330/2017 para el tipo_sistema y el caudal dados; "
                                                             "null si no se declaró tipo_sistema"))
    cumple_velocidad_max: bool          = Field(description="V ≤ límite del material del motor Y ≤ máximo de la Res. 0330/2017 Art. 142 (5 m/s, o la excepción acreditada hasta el tope absoluto); coherente con verificaciones_normativas (#1058)")
    cumple_tirante: bool                = Field(description="d/D ≤ relacion_tirante_max")
    estado_seleccion: Literal["cumple_capacidad_y_tirante", "sin_diametro_que_cumpla_tirante",
                              "capacidad_insuficiente"] = Field(
        description=("Por qué se eligió el diámetro: cumple ambos; hay capacidad pero ningún diámetro evaluado cumple "
                     "d/D ≤ relacion_tirante_max; o el caudal supera Qf del diámetro evaluado (#1022)"))
    pendiente_minima_m_m: float         = Field(description=("Pendiente que da V = 0.45 m/s a sección LLENA con este diámetro (criterio "
                                                             "histórico). No es la mínima para el caudal dado (#139)"))
    coeficiente_manning_n: float
    normas_aplicadas: list[str]
    advertencias: list[str]
    verificaciones_normativas: list[VerificacionNormativa] = Field(default_factory=list, description="Verificación frente a la Res. 0330/2017 (Arts. 140, 141, 142, 148 y 149)")


# ─── Golpe de ariete ──────────────────────────────────────────────────────────

class ArieteRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    caudal_ls: float            = Field(..., gt=0, description="Caudal circulante (L/s)")
    diametro_interno_mm: float  = Field(..., le=15_000, gt=0, description="Diámetro interno de la tubería (mm)")
    longitud_m: float           = Field(..., le=500_000, gt=0, description="Longitud de la línea (m)")
    velocidad_cierre_s: float   = Field(
        ..., gt=0,
        description="Tiempo de cierre de la válvula o paro de bomba (s)"
    )
    material: MaterialTuberia   = MaterialTuberia.PVC
    espesor_pared_mm: float     = Field(..., le=1000, gt=0, description="Espesor de pared de la tubería (mm)")
    presion_estatica_m: float   = Field(
        ..., le=3000, gt=0,
        description="Presión estática de trabajo (m.c.a.) — necesaria para verificar clase de tubería"
    )
    temperatura_agua_c: float   = Field(default=20.0, ge=0, le=40.0)
    altitud_msnm: Optional[float] = Field(
        None, ge=0, le=6000, allow_inf_nan=False,
        description="Altitud del punto de presión mínima (msnm). Sin ella la cavitación NO se evalúa (#755): el "
                    "límite depende de la presión atmosférica local y de la presión de vapor a la temperatura dada.")


class ArieteResponse(BaseModel):
    velocidad_flujo_ms: float
    celeridad_onda_ms: float        = Field(description="a — velocidad de propagación de la onda (m/s)")
    tiempo_critico_s: float         = Field(description="Tc = 2L/a — tiempo crítico de reflexión (s)")
    cierre_rapido: bool             = Field(description="True si T_cierre < Tc (golpe severo)")
    sobrepresion_maxima_m: float    = Field(description="ΔH = a·ΔV/g (m.c.a.) — Joukowski")
    presion_maxima_total_m: float   = Field(description="H_max = H_estatica + ΔH (m.c.a.)")
    presion_minima_m: float         = Field(
        description="H_min = H_estatica − ΔH, manométrica (m.c.a.), si el agua siguiera líquida. Por debajo de "
                    "carga_vapor_manometrica_m es un valor teórico, no una presión que se alcance (#755)")
    presion_minima_fisica_m: Optional[float] = Field(
        description="máx(H_min, carga de vapor), manométrica (m.c.a.): al llegar al vapor se forma una cavidad y la "
                    "presión deja de bajar. null si no se dio la altitud. No se simula el cierre de la cavidad ni su pico")
    carga_vapor_manometrica_m: Optional[float] = Field(
        description="(p_vapor(T) − p_atm(altitud))/(ρg): carga manométrica a la que el agua llega a la presión de "
                    "vapor; null si no se dio la altitud")
    estado_cavitacion: Literal["no_evaluable_sin_altitud", "presion_llega_a_vapor", "sobre_presion_de_vapor"] = Field(
        description="Separación de columna potencial si la presión absoluta mínima llega a la de vapor (#755). "
                    "No verifica colapso de la tubería por vacío: eso exige material, geometría y apoyo")
    riesgo_cavitacion: Optional[bool] = Field(
        description="True si p_abs,min ≤ p_vapor(T); null si no es evaluable (sin altitud)")
    clase_presion_recomendada: str  = Field(description="PVC y HDPE: la menor PN del catálogo que cubre la presión máxima. En los demás materiales, o por encima de PN-25, no se asigna clase: se da la presión que debe garantizar el fabricante (#755)")
    medidas_mitigacion: list[str]
    advertencias: list[str] = Field(description="Límites del cálculo que afectan este resultado")
    normas_aplicadas: list[str]


# ─── Estación de bombeo ───────────────────────────────────────────────────────

class BombeoRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    caudal_diseno_ls: float     = Field(..., gt=0)
    altura_geometrica_m: float  = Field(..., description="Hg — diferencia de cotas succión-descarga (m)")
    longitud_succion_m: float   = Field(default=10.0, ge=0, description="Longitud línea de succión (m)")
    longitud_descarga_m: float  = Field(..., gt=0, description="Longitud línea de impulsión (m)")
    diametro_succion_mm: float  = Field(..., le=15_000, gt=0, description="Diámetro interno tubería succión (mm)")
    diametro_descarga_mm: float = Field(..., le=15_000, gt=0, description="Diámetro interno tubería impulsión (mm)")
    material_succion: MaterialTuberia  = MaterialTuberia.HDPE
    material_descarga: MaterialTuberia = MaterialTuberia.HDPE
    n_accesorios_codos: int     = Field(default=2, ge=0, description="Codos de 90° en la impulsión (K = 0,9 c/u)")
    n_accesorios_valvulas: int  = Field(default=2, ge=0,
                                        description="Juegos cheque + compuerta en la impulsión (K = 2,5 + 0,3 c/u)")
    suma_k_succion: Optional[float] = Field(
        None, ge=0, le=100, allow_inf_nan=False,
        description="ΣK de las pérdidas locales de la succión con su velocidad: entrada, codos, válvula de pie, "
                    "colador, reducciones (#1059). Sin él la cavitación NO se evalúa y en la TDH se usa solo la "
                    "entrada (K = 0,5). 0 = sin accesorios (también sin entrada).")
    altitud_msnm: Optional[float] = Field(
        None, ge=0, le=6000, allow_inf_nan=False,
        description="Altitud de la estación (msnm): fija la presión atmosférica del NPSH. Sin ella la cavitación NO se evalúa (#722).")
    tipo_fluido: TipoFluidoBombeo = TipoFluidoBombeo.AGUA_POTABLE
    eficiencia_bomba_pct: float  = Field(default=75.0, ge=40.0, le=95.0,
                                         description="Eficiencia hidráulica de la bomba (%)")
    eficiencia_motor_pct: float  = Field(default=92.0, ge=70.0, le=97.0,
                                         description="Eficiencia del motor eléctrico (%)")
    n_bombas_paralelo: int       = Field(default=1, ge=1, le=6,
                                         description="Número de bombas en paralelo (una bomba de reserva recomendada)")
    tramo_succion: Optional[Literal["ramal_por_bomba", "colector_comun"]] = Field(
        None, description="Obligatorio con 2 o más bombas (#756): ramal_por_bomba = la tubería de succión dada lleva el "
                          "caudal de una bomba (Q/n); colector_comun = lleva el caudal total.")
    tramo_descarga: Optional[Literal["ramal_por_bomba", "colector_comun"]] = Field(
        None, description="Igual que tramo_succion para la impulsión y sus accesorios (#756).")
    npshr_fabricante_m: Optional[float] = Field(
        None, gt=0, le=50, allow_inf_nan=False,
        description="NPSH requerido por el fabricante de la bomba elegida en su punto de operación (m). Sin él la "
                    "cavitación NO se evalúa (#722).")
    altura_eje_sobre_agua_min_m: Optional[float] = Field(
        None, ge=-50, le=15, allow_inf_nan=False,
        description="Cota del eje de la bomba menos el nivel mínimo del agua en el pozo o tanque (m); positiva si la "
                    "bomba aspira desde abajo, negativa si está ahogada. Sin ella la cavitación NO se evalúa (#722).")
    temperatura_agua_c: Optional[float] = Field(
        None, ge=0, le=40, allow_inf_nan=False,
        description="Temperatura de diseño del agua (°C), para la presión de vapor. Sin ella la cavitación NO se evalúa.")
    margen_npsh_m: float = Field(
        default=0.0, ge=0, le=10, allow_inf_nan=False,
        description="Margen sobre NPSHr que adopta el ingeniero (m). 0 = solo NPSHa > NPSHr; el margen recomendado "
                    "depende de la aplicación (ANSI/HI 9.6.1) y no se impone aquí.")

    @model_validator(mode="after")
    def _topologia_si_hay_paralelo(self):
        if self.n_bombas_paralelo > 1 and (self.tramo_succion is None or self.tramo_descarga is None):
            raise ValueError("Con bombas en paralelo declare tramo_succion y tramo_descarga (ramal_por_bomba o "
                             "colector_comun): el caudal de cada tubería no se infiere (#756)")
        return self


class BombeoResponse(BaseModel):
    caudal_por_bomba_ls: float
    # Curva del sistema
    perdidas_friccion_succion_m: float
    perdidas_locales_succion_m: float = Field(
        description="ΣK_succión·V_succión²/2g (m); con ΣK sin declarar, solo la entrada (K = 0,5) (#1059)")
    perdidas_friccion_descarga_m: float
    perdidas_menores_m: float = Field(description="Accesorios de la impulsión y salida (K = 1), con su velocidad (m)")
    perdidas_totales_m: float
    tdh_m: float                = Field(description="TDH — Altura Dinámica Total (m)")
    # Potencia
    potencia_hidraulica_kw: float
    potencia_al_freno_kw: float = Field(description="Potencia en el eje de la bomba (kW)")
    potencia_instalada_kw: float= Field(description="Potencia nominal mínima del motor, la de su placa (salida en el eje): 1,15·P_freno (kW). La eléctrica que toma de la red es P_freno / η_motor (#724)")
    consumo_kwh_mes: float      = Field(description="Consumo eléctrico en el punto de operación, P_freno / η_motor, sin el margen del motor; supone 20 h/día y 30 días (#724)")
    caudal_succion_ls: float    = Field(description="Caudal con el que se calcularon las pérdidas de succión (L/s)")
    caudal_descarga_ls: float   = Field(description="Caudal con el que se calcularon las pérdidas de impulsión y accesorios (L/s)")
    # NPSH
    npsh_disponible_m: Optional[float] = Field(
        description="NPSHa = (p_atm − p_vapor)/γ − (z_eje − z_agua,mín) − hf_succión − ΣK·V²/2g (m); null si falta "
                    "geometría, temperatura o ΣK de la succión (#1059)")
    npsh_recomendado_min_m: Optional[float] = Field(
        description="NPSHr del fabricante + margen adoptado (m); null si no se dio NPSHr")
    estado_cavitacion: Literal["no_evaluable", "riesgo_cavitacion", "margen_suficiente"] = Field(
        description="no_evaluable si falta NPSHr del fabricante, la cota del eje sobre el agua, la temperatura, la altitud (#722) "
                    "o la ΣK de la succión (#1059)")
    alerta_cavitacion: Optional[bool] = Field(description="True si NPSHa < NPSHr + margen; null si no es evaluable")
    # Configuración
    n_bombas_operacion: int
    n_bombas_reserva: int
    configuracion: str
    normas_aplicadas: list[str]
    advertencias: list[str]
