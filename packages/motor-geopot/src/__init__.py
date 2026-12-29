from .schemas import (
    ZonaSismicaRequest,
    CilindroInput, SlumpInput, ConcretoRequest,
    USCSRequest, AASHTORequest, ProctorRequest, CBRRequest, GranulometriaRequest,
    AgregadoGruesoRequest, AgregadoFinoRequest, MezclaACIRequest,
)
from .schemas_salida import (  # noqa: F401  (esquemas de salida declarados, #356)
    SaludGeoPot, ZonaSismicaResponse, ResumenZonasResponse, ConcretoResponse, USCSResponse, AASHTOResponse,
    ProctorResponse, CBRResponse, GranulometriaResponse, AgregadoGruesoResponse, AgregadoFinoResponse,
    MezclaACIResponse,
)
from .sismica import zona_sismica, listar_zonas
from .espectro import EspectroRequest, EspectroResponse, espectro_diseno  # noqa: F401  (#135)
from .contrato_api import sismica_con_contrato
from contrato_motor.procedencia import declara_no_evaluados  # noqa: E402
from .lab_concreto import CilindroConcreto, EnsayoSlump, AnalisisConcreto
from .lab_suelos import ClasificadorUSCS, LimitesAtterberg, EnsayoProctor, EnsayoCBR, GranulometriaAgregado
from .lab_agregados import AgregadoGrueso, AgregadoFino, DisenoMezclaACI
from .resistencia_corte import (  # noqa: F401  (#447)
    ProbetaCorteDirecto, SolicitudCorteDirecto, EnsayoTriaxial, SolicitudTriaxial, corte_directo, triaxial,
)
from .schemas_salida import ResultadoCorteDirecto, ResultadoTriaxial, ResultadoConsolidacion  # noqa: F401
from .consolidacion import SolicitudConsolidacion, consolidacion  # noqa: F401  (#447 F3)
from .schemas_salida import ResultadoEstadosVolumetricos  # noqa: F401
from .estados_volumetricos import SolicitudEstadosVolumetricos, estados_volumetricos  # noqa: F401  (#1460)


def consultar_zona_sismica(req: ZonaSismicaRequest) -> dict:
    r = zona_sismica(req.departamento, req.municipio, req.codigo_dane)
    if "error" not in r:
        r["resultados"] = {k: v.model_dump() for k, v in sismica_con_contrato(r).items()}
    return r


def resumen_zonas_sismicas() -> dict:
    return listar_zonas()


def analizar_concreto(req: ConcretoRequest) -> dict:
    analisis = AnalisisConcreto(
        fc_diseno_MPa=req.fc_diseno_MPa,
        zona_sismica=req.zona_sismica,
        proyecto=req.proyecto,
        elemento=req.elemento,
        capacidad_disipacion=req.capacidad_disipacion,
        muros_carga_hasta_3_pisos=req.muros_carga_hasta_3_pisos,
    )
    for c in req.cilindros:
        analisis.agregar_cilindro(CilindroConcreto(**c.model_dump()))
    for s in req.slumps:
        analisis.agregar_slump(EnsayoSlump(**s.model_dump()))
    return analisis.informe_completo()


def clasificar_suelo_uscs(req: USCSRequest) -> dict:
    return ClasificadorUSCS.clasificar(
        pasa_200_pct=req.pasa_200_pct, pasa_4_pct=req.pasa_4_pct,
        d10=req.d10, d30=req.d30, d60=req.d60, ll=req.ll, ip=req.ip,
        ll_secado_horno=req.ll_secado_horno,
    )


def clasificar_suelo_aashto(req: AASHTORequest) -> dict:
    return ClasificadorUSCS.aashto(ll=req.ll, ip=req.ip, pasa_200_pct=req.pasa_200_pct,
                                   pasa_10_pct=req.pasa_10_pct, pasa_40_pct=req.pasa_40_pct)


def analizar_proctor(req: ProctorRequest) -> dict:
    proctor = EnsayoProctor(id_muestra=req.id_muestra, tipo=req.tipo, puntos=req.puntos)
    resultado = proctor.resumen()
    if req.densidad_campo_gcm3 is not None:
        resultado["verificacion_campo"] = proctor.verificar_compactacion(
            req.densidad_campo_gcm3, req.porcentaje_minimo
        )
    return resultado


def analizar_cbr(req: CBRRequest) -> dict:
    cbr = EnsayoCBR(
        id_muestra=req.id_muestra, carga_254_kN=req.carga_254_kN, carga_508_kN=req.carga_508_kN,
        densidad_seca=req.densidad_seca, humedad_pct=req.humedad_pct, condicion=req.condicion,
        carga_254_repeticion_kN=req.carga_254_repeticion_kN, carga_508_repeticion_kN=req.carga_508_repeticion_kN,
    )
    return cbr.resumen()   # #1006: sin espesor de pavimento; ese diseño está en /vias/pavimentos


def analizar_granulometria(req: GranulometriaRequest) -> dict:
    return GranulometriaAgregado(id_muestra=req.id_muestra, tamices=req.tamices).resumen()


@declara_no_evaluados("particulas_alargadas_pct")
def verificar_agregado_grueso(req: AgregadoGruesoRequest) -> dict:
    agregado = AgregadoGrueso(
        id_muestra=req.id_muestra, origen=req.origen,
        masa_sss_g=req.masa_sss_g, masa_seca_g=req.masa_seca_g, masa_sumergida_g=req.masa_sumergida_g,
        perdida_LA_pct=req.perdida_LA_pct,
        particulas_planas_pct=req.particulas_planas_pct, particulas_alargadas_pct=req.particulas_alargadas_pct,
    )
    return agregado.verificar_ntc174(req.uso)


def verificar_agregado_fino(req: AgregadoFinoRequest) -> dict:
    agregado = AgregadoFino(
        id_muestra=req.id_muestra, masa_sss_g=req.masa_sss_g, masa_seca_g=req.masa_seca_g,
        masa_frasco_agua=req.masa_frasco_agua, masa_frasco_agua_muestra=req.masa_frasco_agua_muestra,
        modulo_finura=req.modulo_finura, impurezas_organicas=req.impurezas_organicas,
    )
    resultado = agregado.verificar_ntc174()
    resultado["clasificacion_mf"] = agregado.clasificacion_mf()
    return resultado


def disenar_mezcla_aci(req: MezclaACIRequest) -> dict:
    diseno = DisenoMezclaACI(
        fc_MPa=req.fc_MPa, tamaño_max_agregado_mm=req.tamaño_max_agregado_mm,
        asentamiento_mm=req.asentamiento_mm, zona_sismica=req.zona_sismica,
        capacidad_disipacion=req.capacidad_disipacion, muros_carga_hasta_3_pisos=req.muros_carga_hasta_3_pisos,
    )
    return diseno.calcular(densidad_fino=req.densidad_fino, densidad_grueso=req.densidad_grueso, modulo_finura=req.modulo_finura,
                           masa_varillada_grueso_kgm3=req.masa_varillada_grueso_kgm3)


__all__ = [
    "ZonaSismicaRequest", "CilindroInput", "SlumpInput", "ConcretoRequest",
    "USCSRequest", "AASHTORequest", "ProctorRequest", "CBRRequest", "GranulometriaRequest",
    "AgregadoGruesoRequest", "AgregadoFinoRequest", "MezclaACIRequest",
    "consultar_zona_sismica", "resumen_zonas_sismicas", "analizar_concreto",
    "clasificar_suelo_uscs", "clasificar_suelo_aashto", "analizar_proctor", "analizar_cbr",
    "analizar_granulometria", "verificar_agregado_grueso", "verificar_agregado_fino", "disenar_mezcla_aci",
    "SolicitudCorteDirecto", "SolicitudTriaxial", "corte_directo", "triaxial",
    "ResultadoCorteDirecto", "ResultadoTriaxial", "SolicitudConsolidacion", "consolidacion", "ResultadoConsolidacion",
    "SolicitudEstadosVolumetricos", "estados_volumetricos", "ResultadoEstadosVolumetricos",
]
