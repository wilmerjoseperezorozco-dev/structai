from .schemas import (
    NivelComplejidad, ClimaRegion, MetodoPoblacion,
    PoblacionRequest, PoblacionResponse,
    CaudalesRequest, CaudalesResponse,
    HazenWilliamsRequest, HazenWilliamsResponse,
    CurvaIDFEstacion, HidrologiaRequest, HidrologiaResponse, MetodoConcentracion,
    VerificacionNormativa,
    VerificacionRes0330Request, VerificacionRes0330Response,
)
from .schemas_hidraulica_avanzada import (
    MaterialTuberia, TipoFluidoBombeo,
    ManningRequest, ManningResponse,
    ArieteRequest, ArieteResponse,
    BombeoRequest, BombeoResponse,
)
from .schemas_saneamiento import (
    CoagulanteType, TecnologiaPTAR, TipoCuerpoReceptor,
    PTAPRequest, PTAPResponse,
    PTARRequest, PTARResponse, BalanceLodos,
)
from .schemas_tarifario import (
    TipoPrestador, Estrato, ServicioTarifario,
    TarifaRequest, TarifaResponse,
    ReporteSUIRequest, ReporteSUIResponse,
)

from .poblacion import proyectar_poblacion
from .caudales import calcular_caudales
from .hidraulica import calcular_hazen_williams
from .hidrologia import calcular_hidrologia
from .caudal_regional import SolicitudCaudalRegional, CaudalRegional, AbstencionCaudal, caudal_regional
from .caudal_minimo import SolicitudCaudalMinimo, CaudalMinimo, caudal_minimo
from .manning import calcular_manning
from .verificador_res0330 import verificar_res0330
from .ariete import calcular_ariete
from .bombeo import calcular_bombeo
from .ptap import calcular_ptap
from .ptar import calcular_ptar
from .lagunas import SolicitudLagunas, disenar_lagunas
from .contrato_saneamiento import ptap_contrato, ptar_contrato, lagunas_contrato
from .tarifario import calcular_tarifa
from .sui_reporte import generar_reporte_sui
from .memoria import SolicitudMemoria, calcular_modulos

__all__ = [
    "SolicitudCaudalRegional", "CaudalRegional", "AbstencionCaudal", "caudal_regional",
    "SolicitudCaudalMinimo", "CaudalMinimo", "caudal_minimo",
    "NivelComplejidad", "ClimaRegion", "MetodoPoblacion",
    "PoblacionRequest", "PoblacionResponse",
    "CaudalesRequest", "CaudalesResponse",
    "HazenWilliamsRequest", "HazenWilliamsResponse",
    "CurvaIDFEstacion", "HidrologiaRequest", "HidrologiaResponse", "MetodoConcentracion",
    "VerificacionNormativa",
    "VerificacionRes0330Request", "VerificacionRes0330Response", "verificar_res0330",
    "MaterialTuberia", "TipoFluidoBombeo",
    "ManningRequest", "ManningResponse",
    "ArieteRequest", "ArieteResponse",
    "BombeoRequest", "BombeoResponse",
    "CoagulanteType", "TecnologiaPTAR", "TipoCuerpoReceptor",
    "PTAPRequest", "PTAPResponse",
    "PTARRequest", "PTARResponse", "BalanceLodos",
    "TipoPrestador", "Estrato", "ServicioTarifario",
    "TarifaRequest", "TarifaResponse",
    "ReporteSUIRequest", "ReporteSUIResponse",
    "proyectar_poblacion", "calcular_caudales", "calcular_hazen_williams",
    "calcular_hidrologia", "calcular_manning", "calcular_ariete",
    "calcular_bombeo", "calcular_ptap", "calcular_ptar",
    "calcular_tarifa", "generar_reporte_sui", "SolicitudMemoria", "calcular_modulos",
    "SolicitudLagunas", "disenar_lagunas", "ptap_contrato", "ptar_contrato", "lagunas_contrato",
]
