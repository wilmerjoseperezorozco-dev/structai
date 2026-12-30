"""Salida con contrato uniforme de motor-geotecnia (#136).

Asentamiento primario; asentamiento total a 20 años (inmediato + consolidación + secundario, H.4.8.4 y H.4.9.2);
asentamiento diferencial y giro (Tabla H.4.9-1 y H.4.9.4); consolidación multicapa; Monte Carlo; y capacidad portante
centrada o con excentricidad e inclinación (H.4.10), verificada contra la Tabla H.4.7-1.
Cotejado con la NSR-10 impresa (págs. H-17 a H-19).
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal, Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.datum import DATUM_NIVEL_FREATICO, declarar_nivel_freatico  # noqa: E402
from contrato_motor.entradas import EnteroEstricto, MagnitudFinita  # noqa: E402

from .consolidacion import asentamiento_primario, factor_tiempo, grado_consolidacion, tiempo_para_grado  # noqa: E402
from .esfuerzos import esfuerzo_2a1, esfuerzo_boussinesq_centro_rect  # noqa: E402
from .inmediato import asentamiento_inmediato_flexible, asentamiento_secundario  # noqa: E402
from .montecarlo import simular_asentamiento_primario  # noqa: E402
from .multicapa import MAX_CELDAS_TOTALES, consolidacion_multicapa  # noqa: E402
from .portante import capacidad_portante_excentrica_inclinada, capacidad_portante_general  # noqa: E402

LIMITES_ASENT_TOTAL_MM = {"aislada": 300.0, "medianera": 150.0}   # NSR-10 H.4.9.2 (a 20 años), cotejado con la impresa (H-18)
HORIZONTE_DIAS = 20 * 365.25                                       # H.4.9.2: asentamientos totales calculados a 20 años
# Tabla H.4.9-1 (H-19): Δmax = ℓ / divisor, ℓ = distancia entre apoyos o columnas
DIVISOR_DIFERENCIAL = {
    "muros_acabados_susceptibles": 1000.0,      # (a) muros y acabados susceptibles de dañarse con asentamientos menores
    "muros_de_carga": 500.0,                    # (b) muros de carga en concreto o en mampostería
    "porticos_concreto": 300.0,                 # (c) pórticos en concreto, sin acabados susceptibles
    "estructura_metalica": 160.0,               # (d) estructura metálica, sin acabados susceptibles
}
DIVISOR_GIRO = 250.0                            # H.4.9.4: el giro no puede sobrepasar localmente ℓ/250
# Tabla H.4.7-1 (H-17): factores de seguridad indirectos mínimos para capacidad portante
FS_MINIMO = {"muerta_viva_normal": 3.0, "muerta_viva_maxima": 2.5, "muerta_viva_normal_sismo": 1.5}
GRADO_FIN_PRIMARIA = 0.95                       # tp para el secundario: tiempo al 95 % de consolidación (supuesto)
_UTILIZACION_BORDE = 0.95
_PHI_BORDE_DEG = 40.0
# Banda alrededor de la discontinuidad Df = B de los factores de profundidad (k = Df/B → atan(Df/B)); #617 G2,
# aprobada por Wilmer 2026-12-07: solo aviso informativo, el valor calculado no cambia.
_DF_B_BANDA = (0.95, 1.05)
AVISO_BANDA_DF_B = ("Df/B está entre 0,95 y 1,05, junto al cambio de forma del factor de profundidad (k = Df/B → atan(Df/B)) "
                    "en Df = B: q_ult puede cambiar hasta ~6 % por una diferencia de Df o B que no se distingue en obra "
                    "(tolerancia de excavación). Revise el resultado a ambos lados de Df = B.")


def _en_banda_df_b(df_m: float, b_m: float) -> bool:
    return _DF_B_BANDA[0] <= df_m / b_m <= _DF_B_BANDA[1]


class EstratoArcilla(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    espesor_m: MagnitudFinita = Field(..., le=500, gt=0)
    z_medio_m: MagnitudFinita = Field(..., le=500, gt=0, description="Profundidad del punto medio bajo la base de la zapata")
    sigma0_kpa: MagnitudFinita = Field(..., gt=0, description="Esfuerzo efectivo vertical inicial en el punto medio")
    sigma_p_kpa: MagnitudFinita = Field(..., le=20_000, gt=0, description="Presión de preconsolidación (= σ'0 si es normalmente consolidada)")
    cc: MagnitudFinita = Field(..., le=20, gt=0)
    cr: MagnitudFinita = Field(..., le=5, ge=0)
    e0: MagnitudFinita = Field(..., le=25, gt=0)
    cv_m2_dia: MagnitudFinita = Field(..., gt=0)
    hdr_m: MagnitudFinita = Field(..., gt=0, description="Trayectoria de drenaje (mitad del espesor con doble drenaje)")


class SolicitudAsentamiento(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    q_kpa: MagnitudFinita = Field(..., gt=0, description="Presión neta aplicada por la zapata")
    B_m: MagnitudFinita = Field(..., gt=0)
    L_m: Optional[MagnitudFinita] = Field(..., description="null = corrida (solo método 2a1)")
    estratos: list[EstratoArcilla] = Field(..., min_length=1, max_length=20)
    metodo: Literal["boussinesq", "2a1"]
    tipo_cimentacion: Literal["aislada", "medianera"]


def _validar_estratos(estratos: list[EstratoArcilla]) -> None:
    for e in estratos:
        if e.hdr_m > e.espesor_m:
            raise ValueError(f"Hdr ({e.hdr_m} m) no puede exceder el espesor del estrato ({e.espesor_m} m) (Terzaghi / NSR-10 Título H).")
        if e.z_medio_m < e.espesor_m / 2.0 - 1e-9:
            raise ValueError(f"z_medio ({e.z_medio_m} m) es menor que la mitad del espesor ({e.espesor_m / 2.0} m): el estrato quedaría por encima de la base de la zapata (NSR-10 Título H).")
    orden = sorted(estratos, key=lambda x: x.z_medio_m)
    for a, c in zip(orden, orden[1:]):
        if (a.z_medio_m + a.espesor_m / 2.0) > (c.z_medio_m - c.espesor_m / 2.0) + 1e-9:
            raise ValueError("Los estratos se solapan: revise z_medio y espesor de cada uno (NSR-10 Título H).")


TOL_HUECO_M = 0.05       # diferencias de redondeo entre topes y bases de estratos


def _huecos_m(estratos: list[EstratoArcilla]) -> list[tuple[float, float]]:
    """Tramos entre la base de la zapata y el estrato más hondo que nadie describió (#136)."""
    z, out = 0.0, []
    for e in sorted(estratos, key=lambda x: x.z_medio_m):
        tope = e.z_medio_m - e.espesor_m / 2.0
        if tope - z > TOL_HUECO_M:
            out.append((z, tope))
        z = tope + e.espesor_m
    return out


_SUBCAPAS, _DIF_SUBCAPAS = 16, 0.05


def _delta_sigma(s: "SolicitudAsentamiento | SolicitudAsentamientoTotal", z_m: float) -> float:
    return (esfuerzo_boussinesq_centro_rect(s.q_kpa, s.B_m, s.L_m, z_m) if s.metodo == "boussinesq"
            else esfuerzo_2a1(s.q_kpa, s.B_m, s.L_m, z_m))


def _avisos_espesor(s: "SolicitudAsentamiento | SolicitudAsentamientoTotal", primarios_m: list[float]) -> tuple[list[str], list[float]]:
    """#136: Δσ en el punto medio no representa un estrato grueso cerca de la zapata. Se compara contra repartir Δσ en subcapas con
    σ'0 y σ'p del punto medio; el resultado no se cambia, porque la variación de σ'0 dentro del estrato no se conoce."""
    gruesos, aumentos = [], []
    for i, (e, unico) in enumerate(zip(s.estratos, primarios_m)):
        h = e.espesor_m / _SUBCAPAS
        techo = max(e.z_medio_m - e.espesor_m / 2.0, 0.0)
        fino = sum(asentamiento_primario(cc=e.cc, cr=e.cr, e0=e.e0, espesor_m=h, sigma0_kpa=e.sigma0_kpa, sigma_p_kpa=e.sigma_p_kpa,
                                         delta_kpa=_delta_sigma(s, techo + (j + 0.5) * h)) for j in range(_SUBCAPAS))
        aumentos.append(max(fino - unico, 0.0))
        if abs(fino - unico) > _DIF_SUBCAPAS * max(fino, unico):
            gruesos.append(f"estrato {i}: de {unico * 1e3:.1f} a {fino * 1e3:.1f} mm")
    return [f"Estrato grueso para un solo punto medio ({'; '.join(gruesos)} al repartir Δσ en {_SUBCAPAS} subcapas con el mismo σ'0). "
            "Divídalo en capas, cada una con su σ'0 y su σ'p, y vuelva a calcular."] if gruesos else [], aumentos


def asentamiento_contrato(s: SolicitudAsentamiento) -> ResultadoMotor:
    if s.L_m is None and s.metodo == "boussinesq":
        raise ValueError("Zapata corrida: use el método 2a1; Boussinesq está implementado para áreas rectangulares (NSR-10 Título H, H.4.9).")
    _validar_estratos(s.estratos)
    capas, total_m = [], 0.0
    for e in s.estratos:
        delta = _delta_sigma(s, e.z_medio_m)
        asent = asentamiento_primario(cc=e.cc, cr=e.cr, e0=e.e0, espesor_m=e.espesor_m, sigma0_kpa=e.sigma0_kpa,
                                      delta_kpa=delta, sigma_p_kpa=e.sigma_p_kpa)
        total_m += asent
        capas.append({"delta_sigma_kpa": delta, "asentamiento_mm": asent * 1000.0,
                      "t90_dias": tiempo_para_grado(0.90, cv_m2_dia=e.cv_m2_dia, hdr_m=e.hdr_m)})
    total_mm = total_m * 1000.0
    limite = LIMITES_ASENT_TOTAL_MM[s.tipo_cimentacion]
    utilizacion = total_mm / limite
    return ResultadoMotor(
        valor={"asentamiento_total_mm": total_mm, "limite_total_mm": limite, "utilizacion": utilizacion,
               "cumple_asentamiento_total": None if total_mm <= limite else False, "estratos": capas},
        unidad_si="Asentamientos en mm; esfuerzos en kPa; tiempos en días",
        ecuacion="S = Σ [H/(1+e0)]·[Cr·log10(σ'p/σ'0) + Cc·log10(σ'f/σ'p)] (ramal de recompresión hasta σ'p); "
                 "Δσ por Boussinesq (Newmark) o 2:1; t90 de Terzaghi con U(Tv) = 1 − Σ 2/M²·exp(−M²·Tv)",
        referencia_normativa="NSR-10 Título H (H.4.9, límites de asentamiento) · Terzaghi (1943) · Boussinesq/Newmark",
        supuestos=["La presión q es neta (sobrecarga ya descontada); si se ingresa la presión bruta el asentamiento se sobrestima.",
                   "Solo consolidación primaria unidimensional: no incluye asentamiento inmediato ni consolidación secundaria.",
                   "Δσ en el eje de la zapata, en el punto medio de cada estrato; los estratos se tratan como independientes.",
                   f"Límite total de {limite:.0f} mm para cimentación {s.tipo_cimentacion} (NSR-10 H.4.9.2); el asentamiento diferencial y el giro (H.4.9) NO se verifican.",
                   "H.4.9.2 aplica 'siempre y cuando no se afecte la funcionalidad de conducciones/accesos': esa condición NO se verifica. "
                   "El límite es sobre el asentamiento total a 20 años; el motor solo calcula la consolidación primaria última.",
                   "σ'0 y σ'p provienen del estudio geotécnico; el motor no calcula el perfil geostático ni la historia de esfuerzos."],
        advertencias=([f"La consolidación primaria sola ({total_mm:.1f} mm) no supera el límite de {limite:.0f} mm, pero H.4.9.2 "
                       "limita el total: faltan el inmediato y la secundaria (H.4.8.4). Use /geotecnia/asentamiento-total."]
                      if total_mm <= limite else []) + _avisos_espesor(s, [c["asentamiento_mm"] / 1000.0 for c in capas])[0],
        en_borde_dominio=bool(utilizacion >= _UTILIZACION_BORDE),
    )


class SolicitudPortante(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    c_kpa: MagnitudFinita = Field(..., le=1000, ge=0)
    phi_deg: MagnitudFinita = Field(..., ge=0, le=45)
    gamma_kn_m3: MagnitudFinita = Field(..., le=30, gt=0)
    B_m: MagnitudFinita = Field(..., gt=0)
    L_m: Optional[MagnitudFinita] = Field(..., gt=0, le=500, description="null = corrida")
    Df_m: MagnitudFinita = Field(..., le=100, ge=0)
    nivel_freatico_m: Optional[MagnitudFinita] = Field(
        ..., ge=0, description=DATUM_NIVEL_FREATICO + ", el mismo cero que Df_m; null = sin nivel freático (queda declarado)")
    gamma_sat_kn_m3: Optional[MagnitudFinita] = Field(default=None, le=30, gt=0, description="Obligatorio si hay nivel freático")
    factor_seguridad: MagnitudFinita = Field(..., ge=1.0, allow_inf_nan=False, description="NSR-10 Tabla H.4.7-1")
    q_aplicada_kpa: MagnitudFinita = Field(..., gt=0)
    condicion_carga: Optional[Literal["muerta_viva_normal", "muerta_viva_maxima", "muerta_viva_normal_sismo"]] = Field(
        default=None, description="Si se da, FS debe ser ≥ el mínimo de la Tabla H.4.7-1 para esa condición")


def _verificar_fs(fs: float, condicion: Optional[str]) -> tuple[list[str], list[str]]:
    """(supuestos, advertencias) del factor de seguridad frente a la Tabla H.4.7-1; FS bajo el mínimo es error."""
    if condicion is None:
        adv = [] if fs >= 3.0 else [f"Factor de seguridad {fs:g} < 3,0: verifique el mínimo de la Tabla H.4.7-1 de la NSR-10 para su caso de carga."]
        return ["Sin condición de carga declarada: el FS no se contrasta con la Tabla H.4.7-1."], adv
    minimo = FS_MINIMO[condicion]
    if fs < minimo:
        raise ValueError(f"FS = {fs:g} es menor que el mínimo de {minimo:g} de la Tabla H.4.7-1 de la NSR-10 para la condición {condicion}.")
    return [f"FS = {fs:g} ≥ {minimo:g}, mínimo de la Tabla H.4.7-1 para {condicion}."], []


def portante_contrato(s: SolicitudPortante) -> ResultadoMotor:
    r = capacidad_portante_general(c_kpa=s.c_kpa, phi_deg=s.phi_deg, gamma_kn_m3=s.gamma_kn_m3, B_m=s.B_m, L_m=s.L_m,
                                   Df_m=s.Df_m, nivel_freatico_m=s.nivel_freatico_m, gamma_sat_kn_m3=s.gamma_sat_kn_m3)
    q_adm = r["q_ult_kpa"] / s.factor_seguridad
    if not (r["q_ult_kpa"] > 0 and q_adm > 0):
        raise ValueError("La capacidad portante admisible es nula: no hay capacidad que verificar (Vesić / NSR-10 Título H).")
    utilizacion = s.q_aplicada_kpa / q_adm
    sup_fs, advertencias = _verificar_fs(s.factor_seguridad, s.condicion_carga)
    banda_df_b = _en_banda_df_b(s.Df_m, s.B_m)
    if banda_df_b:
        advertencias.append(AVISO_BANDA_DF_B)
    supuestos = ["Carga vertical y centrada: sin factores de inclinación ni de excentricidad (para eso, /geotecnia/portante-excentrica).",
                 "El Título H de la NSR-10 no da una fórmula de capacidad portante; este resultado NO sustituye el estudio geotécnico (H.4.2.3).",
                 "La presión última puede disminuir al ensanchar la zapata a igual Df porque el factor de profundidad depende de Df/B "
                 "(comportamiento de las formulaciones de Hansen/Vesić); la carga última total sí crece con B.",
                 f"Factor de seguridad {s.factor_seguridad:g} suministrado por el usuario (NSR-10 Tabla H.4.7-1)."] + sup_fs
    supuestos += ["q_aplicada es la presión de contacto bruta; la verificación de la tabla H.2.4-1 (F_SB) no se realiza aquí.",
                  "Los factores de profundidad de Hansen/Vesić cambian de forma en Df = B (k=Df/B → atan(Df/B)): q_ult puede caer al cruzar Df = B."]
    if s.nivel_freatico_m is None:
        supuestos.append("Sin nivel freático: no se reduce el peso unitario ni la sobrecarga.")
    else:
        supuestos.append(declarar_nivel_freatico(s.nivel_freatico_m, "Df"))
    return ResultadoMotor(
        valor={**r, "q_adm_kpa": q_adm, "q_aplicada_kpa": s.q_aplicada_kpa, "utilizacion": utilizacion, "cumple": s.q_aplicada_kpa <= q_adm},
        unidad_si="Presiones en kPa",
        ecuacion="q_ult = c·Nc·sc·dc + q·Nq·sq·dq + ½·γ'·B·Nγ·sγ; Nq = e^(π tanφ)·tan²(45°+φ/2), Nc = (Nq−1)cotφ, Nγ = 2(Nq+1)tanφ; q_adm = q_ult/FS",
        referencia_normativa="Vesić (1973) · NSR-10 Título H (H.4, Tabla H.4.7-1)",
        supuestos=supuestos,
        advertencias=advertencias,
        en_borde_dominio=bool(utilizacion >= _UTILIZACION_BORDE or s.phi_deg >= _PHI_BORDE_DEG or banda_df_b),
    )


# ── Asentamiento total a 20 años (H.4.8.4, H.4.9.2) ─────────────────────────────────────────────────────────────────
class EstratoTotal(EstratoArcilla):
    c_alfa: Optional[MagnitudFinita] = Field(
        ..., ge=0, description="Cα medido; null = sin medir. Si además no hay secundaria_no_aplicable, queda pendiente")
    secundaria_no_aplicable: Optional[str] = Field(
        default=None, min_length=15, max_length=400,
        description="Solo con c_alfa null: clasificación o ensayo con que el geotecnista descarta la secundaria (H.4.8.3)")

    @model_validator(mode="after")
    def _medida_o_descartada(self):
        if self.secundaria_no_aplicable is not None:
            if self.c_alfa is not None:
                raise ValueError("Con Cα medido no se declara secundaria_no_aplicable: use una de las dos (NSR-10 H.4.8.3).")
            if not self.secundaria_no_aplicable.strip():
                raise ValueError("secundaria_no_aplicable debe decir con qué clasificación o ensayo se descarta (NSR-10 H.4.8.3).")
        return self


class SolicitudAsentamientoTotal(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    q_kpa: MagnitudFinita = Field(..., gt=0, description="Presión neta aplicada por la zapata")
    B_m: MagnitudFinita = Field(..., gt=0)
    L_m: MagnitudFinita = Field(..., le=500, gt=0, description="L ≥ B (rectangular; el inmediato elástico no admite zapata corrida)")
    es_kpa: MagnitudFinita = Field(..., gt=0, description="Módulo elástico del suelo bajo la zapata (inmediato, H.4.8.1)")
    nu: MagnitudFinita = Field(..., ge=0, lt=0.5)
    estratos: list[EstratoTotal] = Field(..., min_length=1, max_length=20)
    metodo: Literal["boussinesq", "2a1"]
    tipo_cimentacion: Literal["aislada", "medianera"]
    huecos_no_compresibles: Optional[str] = Field(
        default=None, min_length=15, max_length=400, description="Si entre los estratos hay tramos sin describir: con qué sondeo o "
                                                                 "ensayo se sabe que no son compresibles")


def asentamiento_total_contrato(s: SolicitudAsentamientoTotal) -> ResultadoMotor:
    """S(20 años) = Si + Σ U(20 años)·Sc,i + Σ Ss,i, contra el límite de H.4.9.2."""
    if s.L_m < s.B_m:
        raise ValueError("Se requiere L ≥ B (B es la dimensión menor) (NSR-10 Título H, H.4.8.1).")
    _validar_estratos(s.estratos)
    si_m = asentamiento_inmediato_flexible(q_kpa=s.q_kpa, B_m=s.B_m, L_m=s.L_m, es_kpa=s.es_kpa, nu=s.nu,
                                           ubicacion="centro")
    capas, prim_ult, prim_20, sec_20 = [], 0.0, 0.0, 0.0
    pendientes, descartados = [], []
    for i, e in enumerate(s.estratos):
        delta = _delta_sigma(s, e.z_medio_m)
        ult = asentamiento_primario(cc=e.cc, cr=e.cr, e0=e.e0, espesor_m=e.espesor_m, sigma0_kpa=e.sigma0_kpa,
                                    delta_kpa=delta, sigma_p_kpa=e.sigma_p_kpa)
        u20 = grado_consolidacion(factor_tiempo(e.cv_m2_dia, HORIZONTE_DIAS, e.hdr_m))
        tp = tiempo_para_grado(GRADO_FIN_PRIMARIA, cv_m2_dia=e.cv_m2_dia, hdr_m=e.hdr_m)
        if tp >= HORIZONTE_DIAS:                       # la secundaria no empieza antes de 20 años con ningún Cα
            sec, estado_sec = 0.0, "no_inicia_en_20_anios"
        elif e.secundaria_no_aplicable is not None:
            sec, estado_sec = 0.0, "no_aplicable_declarada"
            descartados.append(f"estrato {i}: {e.secundaria_no_aplicable.strip()}")
        elif e.c_alfa is None:
            sec, estado_sec = 0.0, "pendiente"
            pendientes.append(i)
        else:
            estado_sec = "medida"
            sec = asentamiento_secundario(c_alfa=e.c_alfa, e0=e.e0, espesor_m=e.espesor_m,
                                          t_fin_dias=HORIZONTE_DIAS, t_primaria_dias=tp)
        prim_ult += ult
        prim_20 += u20 * ult
        sec_20 += sec
        capas.append({"delta_sigma_kpa": delta, "primario_ultimo_mm": ult * 1e3, "grado_20_anios": u20,
                      "primario_20_anios_mm": u20 * ult * 1e3, "tp95_dias": tp, "secundario_20_anios_mm": sec * 1e3,
                      "estado_secundaria": estado_sec})
    total_20_mm = (si_m + prim_20 + sec_20) * 1e3
    total_ult_mm = (si_m + prim_ult + sec_20) * 1e3
    limite = LIMITES_ASENT_TOTAL_MM[s.tipo_cimentacion]
    utilizacion = total_20_mm / limite
    advertencias, aumentos = _avisos_espesor(s, [c["primario_ultimo_mm"] / 1000.0 for c in capas])
    total_fino_mm = total_20_mm + 1e3 * sum(a * c["grado_20_anios"] for a, c in zip(aumentos, capas))
    if total_ult_mm > limite >= total_20_mm:
        advertencias.append(f"Cumple a 20 años ({total_20_mm:.1f} mm), pero con el primario último llega a {total_ult_mm:.1f} mm y "
                            f"supera el límite de {limite:.0f} mm: la consolidación sigue después del horizonte de H.4.9.2.")
    supuestos = [
        "Total = inmediato + consolidación primaria + secundaria (H.4.8.4); el asentamiento por sismo (H.4.8) no se calcula.",
        "Inmediato: semiespacio elástico, zapata flexible, en el centro (H.4.8.1). Una zapata rígida asienta algo menos.",
        "La consolidación a 20 años es U(20 años)·Sc última, con carga instantánea y estratos independientes (Terzaghi).",
        f"El secundario empieza en tp = t(U = {GRADO_FIN_PRIMARIA:.0%}) y llega hasta los 20 años; si tp ≥ 20 años, es cero.",
        "La presión q es neta; Δσ en el eje de la zapata y en el punto medio de cada estrato.",
        f"Límite de {limite:.0f} mm para cimentación {s.tipo_cimentacion} (H.4.9.2), 'siempre y cuando no se afecte' la "
        "funcionalidad de servicios y vecinos: esa condición NO se verifica.",
    ]
    supuestos += [f"Secundaria no aplicable por declaración del geotecnista, {d}" for d in descartados]
    # #1232: la secundaria pendiente solo puede aumentar el total. Superar el límite ya niega; no superarlo no alcanza para afirmar.
    dentro = total_20_mm <= limite
    dudoso = dentro and total_fino_mm > limite                 # #136: la división del estrato decide el veredicto
    if dudoso:
        advertencias.append(f"Con el estrato dividido el total a 20 años llegaría a {total_fino_mm:.1f} mm y pasaría el límite de {limite:.0f} mm: "
                            "el cumplimiento queda sin evaluar hasta tener σ'0 y σ'p por capa.")
    huecos = _huecos_m(s.estratos)
    declarado = (s.huecos_no_compresibles or "").strip()
    sin_describir = bool(huecos) and not declarado
    if sin_describir:
        tramos = ", ".join(f"{a:g}–{b:g} m" for a, b in huecos)
        advertencias.append(f"Sin describir bajo la zapata: {tramos}. Su consolidación no está sumada y puede aumentar el total. Agregue esos "
                            "estratos o declare en huecos_no_compresibles con qué se sabe que no se comprimen."
                            + (" El cumplimiento queda sin evaluar." if dentro else ""))
    elif huecos:
        supuestos.append(f"Tramos sin estrato tomados como no compresibles por declaración: {declarado}")
    if pendientes:
        advertencias.append(f"Compresión secundaria PENDIENTE en los estratos {pendientes}: no se midió Cα ni se declaró no "
                            "aplicable. Los totales no la incluyen y pueden aumentar; H.4.8.3 pide comprobarla en laboratorio."
                            + (" El cumplimiento queda sin evaluar." if dentro else ""))
    return ResultadoMotor(
        valor={"asentamiento_total_20_anios_mm": total_20_mm, "total_con_primario_ultimo_mm": total_ult_mm,
               "inmediato_mm": si_m * 1e3, "primario_20_anios_mm": prim_20 * 1e3, "primario_ultimo_mm": prim_ult * 1e3,
               "secundario_20_anios_mm": sec_20 * 1e3, "limite_total_mm": limite, "utilizacion": utilizacion,
               "cumple_asentamiento_total": None if (dentro and (pendientes or sin_describir)) or dudoso else dentro,
               "secundaria_pendiente": bool(pendientes), "estratos": capas},
        unidad_si="Asentamientos en mm; esfuerzos en kPa; tiempos en días",
        ecuacion="S20 = q·B·(1−ν²)/Es·Iw + Σ U(Tv20)·Sc + Σ Cα·H/(1+e0)·log10(t20/tp); "
                 "Sc = H/(1+e0)·[Cr·log10(σ'p/σ'0) + Cc·log10(σ'f/σ'p)]",
        referencia_normativa="NSR-10 H.4.8.1–H.4.8.4 y H.4.9.2 · Terzaghi (1943) · Harr / Timoshenko & Goodier",
        supuestos=supuestos,
        advertencias=advertencias,
        en_borde_dominio=bool(utilizacion >= _UTILIZACION_BORDE),
    )


# ── Asentamiento diferencial y giro (Tabla H.4.9-1, H.4.9.4) ────────────────────────────────────────────────────────
class Apoyo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    x_m: MagnitudFinita = Field(..., allow_inf_nan=False, description="Posición del apoyo o columna a lo largo del eje")
    asentamiento_mm: MagnitudFinita = Field(..., ge=0, allow_inf_nan=False)


class SolicitudDiferencial(BaseModel):
    model_config = ConfigDict(extra="forbid")
    apoyos: list[Apoyo] = Field(..., min_length=2, max_length=200)
    tipo_construccion: Literal["muros_acabados_susceptibles", "muros_de_carga", "porticos_concreto", "estructura_metalica"]


def diferencial_contrato(s: SolicitudDiferencial) -> ResultadoMotor:
    """Revisión vano por vano (#686): la peor entre la pendiente local y la distorsión angular de cada vano contra el límite más
    estricto de la Tabla H.4.9-1 (según el tipo de construcción) y ℓ/250 (H.4.9.4).

    La distorsión angular descuenta la inclinación de cuerpo rígido (recta de mínimos cuadrados de S(x)). La pendiente local no
    la descuenta: H.4.9.3 limita el diferencial calculado sin restarle nada y H.4.9.1(c) define el giro como la rotación de la
    edificación, así que un edificio que se inclina entero también tiene que cumplir aunque su distorsión sea nula."""
    ap = sorted(s.apoyos, key=lambda a: a.x_m)
    for a, b in zip(ap, ap[1:]):
        if b.x_m - a.x_m <= 0:
            raise ValueError("Dos apoyos comparten la misma posición x: la distancia ℓ entre apoyos debe ser positiva (NSR-10 Tabla H.4.9-1).")
    divisor = DIVISOR_DIFERENCIAL[s.tipo_construccion]
    adoptado = max(divisor, DIVISOR_GIRO)                                      # umbral más estricto de los dos
    norma = "Tabla H.4.9-1" if divisor > DIVISOR_GIRO else "H.4.9.4"
    x = np.array([a.x_m for a in ap]) * 1e3
    y = np.array([a.asentamiento_mm for a in ap])
    xc = x - x.mean()
    inclinacion = float(xc @ (y - y.mean()) / (xc @ xc))                       # cuerpo rígido (mm/mm, con signo)
    tol = 1.0 + 1e-9                                                           # redondeo en el límite exacto
    tramos = []
    for a, b in zip(ap, ap[1:]):
        luz_mm = (b.x_m - a.x_m) * 1e3
        pendiente = (b.asentamiento_mm - a.asentamiento_mm) / luz_mm
        angular = abs(pendiente - inclinacion)
        demanda = max(abs(pendiente), angular)
        tramos.append({
            "x_inicio_m": a.x_m, "x_fin_m": b.x_m, "luz_m": luz_mm / 1e3, "diferencial_mm": abs(pendiente) * luz_mm,
            "limite_mm": luz_mm / divisor, "distorsion": abs(pendiente), "utilizacion": abs(pendiente) * divisor,
            "distorsion_angular": angular, "utilizacion_giro": abs(pendiente) * DIVISOR_GIRO,
            "criterio": "distorsion_angular" if angular > abs(pendiente) * tol else "pendiente_local",
            "utilizacion_envolvente": demanda * adoptado, "cumple": demanda * adoptado <= tol})
    peor = max(t["utilizacion"] for t in tramos)
    giro = max(t["distorsion"] for t in tramos)
    util_giro = giro * DIVISOR_GIRO
    env = max(t["utilizacion_envolvente"] for t in tramos)
    ic = next(i for i, t in enumerate(tramos) if t["utilizacion_envolvente"] * tol >= env)      # el primero si hay empate
    c = tramos[ic]
    cumple = all(t["cumple"] for t in tramos)
    advertencias = []
    if not cumple:
        fallan = [f"{t['x_inicio_m']:g}–{t['x_fin_m']:g} m" for t in tramos if not t["cumple"]]
        advertencias.append(f"No cumplen {len(fallan)} de {len(tramos)} vanos: {', '.join(fallan[:10])}"
                            f"{' y otros' if len(fallan) > 10 else ''}. Gobierna {c['x_inicio_m']:g}–{c['x_fin_m']:g} m.")
    return ResultadoMotor(
        valor={"tramos": tramos, "utilizacion_diferencial_max": peor, "cumple_diferencial": peor <= tol,
               "giro": giro, "limite_giro": 1.0 / DIVISOR_GIRO, "utilizacion_giro": util_giro, "cumple_giro": util_giro <= tol,
               "inclinacion_global": inclinacion, "limite_adoptado": 1.0 / adoptado, "norma_limite_adoptado": norma,
               "utilizacion_envolvente": env,
               "vano_critico": {"indice": ic, "x_inicio_m": c["x_inicio_m"], "x_fin_m": c["x_fin_m"], "criterio": c["criterio"],
                                "demanda": env / adoptado, "utilizacion": env},
               "cumple": cumple, "asentamiento_maximo_mm": float(y.max())},
        unidad_si="Asentamientos en mm; distancias en m; distorsión, giro e inclinación adimensionales",
        ecuacion=f"En cada vano: máx(|ΔS/ℓ|, |ΔS/ℓ − ω|) ≤ 1/{adoptado:g} = mín(1/{divisor:g} Tabla H.4.9-1; 1/{DIVISOR_GIRO:g} H.4.9.4); "
                 "ω = pendiente de la recta de mínimos cuadrados de S(x)",
        referencia_normativa="NSR-10 H.4.9.1, H.4.9.3 (Tabla H.4.9-1) y H.4.9.4",
        supuestos=[
            "Apoyos sobre un mismo eje (análisis en una dirección); un edificio se revisa eje por eje.",
            "ℓ es la distancia entre apoyos contiguos del eje; los asentamientos vienen de un cálculo previo.",
            "Se aplica el límite más estricto entre la Tabla H.4.9-1 y ℓ/250. La envolvente con la distorsión angular es un criterio "
            "adicional de StructAI; la NSR-10 no pide descontar la inclinación.",
            "La inclinación global ω es solo un diagnóstico y el término que se descuenta: ya no se compara sola contra ℓ/250. Con dos "
            "apoyos la distorsión angular es nula por construcción y gobierna la pendiente del vano.",
            "H.4.9.4 pide además que el giro no produzca efectos estéticos o funcionales: eso no se verifica.",
        ],
        advertencias=advertencias,
        en_borde_dominio=bool(env >= _UTILIZACION_BORDE),
    )


# ── Consolidación multicapa ─────────────────────────────────────────────────────────────────────────────────────────
class CapaMulticapa(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    espesor_m: MagnitudFinita = Field(..., gt=0, allow_inf_nan=False)
    cv_m2_dia: MagnitudFinita = Field(..., gt=0, allow_inf_nan=False)
    mv_kpa_inv: MagnitudFinita = Field(..., le=0.1, gt=0, allow_inf_nan=False, description="Coeficiente de compresibilidad volumétrica")
    delta_sigma_kpa: MagnitudFinita = Field(..., le=10_000, ge=0, allow_inf_nan=False)


_DIF_RELATIVA_MALLA = 0.05


class SolicitudMulticapa(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    capas: list[CapaMulticapa] = Field(..., min_length=1, max_length=20)
    tiempos_dias: list[MagnitudFinita] = Field(..., min_length=1, max_length=200)
    drenaje_superior: bool
    drenaje_inferior: bool
    nodos_por_capa: EnteroEstricto = Field(40, ge=4, le=400, description=(
        f"Celdas por capa; además capas × nodos_por_capa ≤ {MAX_CELDAS_TOTALES} (límite de recursos, #757)"))

    @model_validator(mode="after")
    def _malla_total(self):
        n = len(self.capas) * self.nodos_por_capa
        if n > MAX_CELDAS_TOTALES:
            raise ValueError(f"Malla de {len(self.capas)} capas × {self.nodos_por_capa} celdas = {n} celdas supera el "
                             f"límite de recursos de {MAX_CELDAS_TOTALES} (no es un límite físico): reduzca nodos_por_capa")
        return self


def multicapa_contrato(s: SolicitudMulticapa) -> ResultadoMotor:
    capas = [c.model_dump() for c in s.capas]
    kw = dict(tiempos_dias=s.tiempos_dias, drenaje_superior=s.drenaje_superior, drenaje_inferior=s.drenaje_inferior)
    r = consolidacion_multicapa(capas, nodos_por_capa=s.nodos_por_capa, **kw)
    avisos: list[str] = []
    # #757: control de error espacial medido, no declarado: misma corrida con la mitad de celdas por capa
    if s.nodos_por_capa >= 8:
        gruesa = consolidacion_multicapa(capas, nodos_por_capa=s.nodos_por_capa // 2, **kw)
        dif = max(abs(a - b) for a, b in zip(r["grado"], gruesa["grado"]))
        # #136: en tiempos muy cortos los dos grados son diminutos y su diferencia también; ahí manda la relativa
        cortos = [t for t, a, b in zip(r["tiempos_dias"], r["grado"], gruesa["grado"]) if abs(a - b) > _DIF_RELATIVA_MALLA * a]
        if cortos:
            avisos.append(f"La malla no resuelve los tiempos de hasta {max(cortos):g} días: al afinarla el grado cambia más de "
                          f"{_DIF_RELATIVA_MALLA:.0%}, y puede ser mayor que el informado. Suba nodos_por_capa o use tiempos mayores.")
        nota_error = (f"Malla de {r['celdas_totales']} celdas ({s.nodos_por_capa} por capa). Diferencia máxima de grado "
                      f"contra la malla de {s.nodos_por_capa // 2} por capa: {dif:.4f} (estimación del error espacial; "
                      "el tiempo es exacto).")
    else:
        dif = None
        nota_error = (f"Malla de {r['celdas_totales']} celdas ({s.nodos_por_capa} por capa): con menos de 8 por capa no "
                      "se estima el error espacial.")
        avisos.append("PRECISIÓN NO VERIFICADA: con menos de 8 celdas por capa no se estima el error de la malla, y en tiempos cortos el "
                      "grado puede salir muy por debajo del real. Use nodos_por_capa de 8 o más (40 por defecto).")
    r["diferencia_grado_malla_mitad"] = dif
    return ResultadoMotor(
        valor={**r, "asentamiento_mm": [v * 1e3 for v in r["asentamiento_m"]],
               "asentamiento_final_mm": r["asentamiento_final_m"] * 1e3},
        unidad_si="Asentamientos en m y mm; tiempos en días",
        ecuacion="mv·∂u/∂t = ∂/∂z(cv·mv·∂u/∂z); volúmenes finitos con solución espectral exacta en el tiempo",
        referencia_normativa="NSR-10 H.4.8.2 · Terzaghi (1943)",
        supuestos=["Carga instantánea; u(0) = Δσ de cada capa; mv y cv constantes por capa (consolidación lineal).",
                   "El asentamiento final es Σ mv·Δσ·H: para arcillas con Cc use /geotecnia/asentamiento.",
                   f"Bordes: superior {'drenado' if s.drenaje_superior else 'impermeable'}, "
                   f"inferior {'drenado' if s.drenaje_inferior else 'impermeable'}.",
                   nota_error],
        en_borde_dominio=bool(avisos) or (dif is not None and dif > 0.01), advertencias=avisos,
    )


# ── Monte Carlo del asentamiento primario ───────────────────────────────────────────────────────────────────────────
class SolicitudMonteCarlo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    espesor_m: MagnitudFinita = Field(..., gt=0, allow_inf_nan=False)
    sigma0_kpa: MagnitudFinita = Field(..., gt=0, allow_inf_nan=False)
    delta_kpa: MagnitudFinita = Field(..., ge=0, allow_inf_nan=False)
    sigma_p_kpa: MagnitudFinita = Field(..., le=20_000, gt=0, allow_inf_nan=False)
    cr: MagnitudFinita = Field(..., le=5, ge=0, allow_inf_nan=False)
    cc_mediana: MagnitudFinita = Field(..., le=20, gt=0, allow_inf_nan=False)
    cc_cv: MagnitudFinita = Field(..., ge=0, le=2.0)
    e0_mediana: MagnitudFinita = Field(..., le=25, gt=0, allow_inf_nan=False)
    e0_cv: MagnitudFinita = Field(..., ge=0, le=2.0)
    rho_cc_e0: MagnitudFinita = Field(..., ge=-1.0, le=1.0, description=(
        "Correlación de Pearson entre las normales LATENTES de la cópula gaussiana (ln Cc, ln e0 estandarizados), "
        "no entre Cc y e0 físicos. La correlación física inducida depende de ambos CV y se devuelve en "
        "valor.correlacion_pearson_inducida; con CV distintos no alcanza ±1."))
    n: EnteroEstricto = Field(10_000, ge=100, le=200_000)
    semilla: EnteroEstricto = Field(..., ge=0)
    tipo_cimentacion: Literal["aislada", "medianera"]


def montecarlo_contrato(s: SolicitudMonteCarlo) -> ResultadoMotor:
    limite_mm = LIMITES_ASENT_TOTAL_MM[s.tipo_cimentacion]
    r = simular_asentamiento_primario(
        estrato=dict(espesor_m=s.espesor_m, sigma0_kpa=s.sigma0_kpa, delta_kpa=s.delta_kpa,
                     sigma_p_kpa=s.sigma_p_kpa, cr=s.cr),
        cc_mediana=s.cc_mediana, cc_cv=s.cc_cv, e0_mediana=s.e0_mediana, e0_cv=s.e0_cv, rho_cc_e0=s.rho_cc_e0,
        n=s.n, semilla=s.semilla, limite_m=limite_mm / 1e3)
    mm = {k.replace("_m", "_mm"): v * 1e3 for k, v in r.items() if k.endswith("_m")}
    p95 = mm["p95_mm"]
    corr = {k: r[k] for k in ("rho_latente", "correlacion_pearson_inducida", "correlacion_pearson_muestral", "fraccion_cr_recortado")}
    return ResultadoMotor(
        valor={**mm, "n": r["n"], "semilla": r["semilla"], "prob_exceder_limite": r["prob_exceder_limite"],
               "limite_total_mm": limite_mm, "cumple_p95": None if p95 <= limite_mm else False, **corr},
        unidad_si="Asentamientos en mm; probabilidad y correlaciones adimensionales",
        ecuacion="Cc, e0 ~ lognormal(mediana, CV) con cópula gaussiana de ρ latente; S = H/(1+e0)·[Cr·log10(σ'p/σ'0) + Cc·log10(σ'f/σ'p)]",
        referencia_normativa="NSR-10 H.4.8.2 y H.4.9.2 · Terzaghi (1943)",
        supuestos=["Solo el primario último de un estrato; Cr, σ'0, σ'p y Δσ son fijos.",
                   "La incertidumbre viene de Cc y e0; Cr se acota a Cr ≤ Cc en cada muestra "
                   f"(ocurrió en el {r['fraccion_cr_recortado']:.2%}).",
                   f"ρ = {s.rho_cc_e0:g} es la correlación latente de la cópula; la correlación física Cc–e0 inducida "
                   "se reporta aparte (nula si algún CV es 0).",
                   f"Semilla {s.semilla}: el resultado es reproducible.",
                   "cumple_p95 es un criterio informativo: la NSR-10 no fija un percentil.",
                   "prob_exceder_limite compara solo el primario último con el límite total de H.4.9.2: con el inmediato y la "
                   "secundaria (H.4.8.4) la probabilidad real es igual o mayor."],
        en_borde_dominio=bool(p95 >= _UTILIZACION_BORDE * limite_mm),
    )


# ── Capacidad portante con excentricidad e inclinación (H.4.10) ─────────────────────────────────────────────────────
class SolicitudPortanteExcentrica(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    c_kpa: MagnitudFinita = Field(..., le=1000, ge=0, allow_inf_nan=False)
    phi_deg: MagnitudFinita = Field(..., ge=0, le=45)
    gamma_kn_m3: MagnitudFinita = Field(..., le=30, gt=0, allow_inf_nan=False)
    B_m: MagnitudFinita = Field(..., gt=0, allow_inf_nan=False)
    L_m: Optional[MagnitudFinita] = Field(..., gt=0, le=500, description="null = corrida (cargas por metro)")
    Df_m: MagnitudFinita = Field(..., le=100, ge=0, allow_inf_nan=False)
    nivel_freatico_m: Optional[MagnitudFinita] = Field(
        ..., ge=0, description=DATUM_NIVEL_FREATICO + ", el mismo cero que Df_m; null = sin nivel freático (queda declarado)")
    gamma_sat_kn_m3: Optional[MagnitudFinita] = Field(default=None, le=30, gt=0)
    V_kn: MagnitudFinita = Field(..., gt=0, allow_inf_nan=False, description="Carga vertical (kN; kN/m en corrida)")
    H_kn: MagnitudFinita = Field(..., ge=0, allow_inf_nan=False, description="Carga horizontal en la dirección de B")
    eB_m: MagnitudFinita = Field(..., ge=0, allow_inf_nan=False)
    eL_m: MagnitudFinita = Field(..., ge=0, allow_inf_nan=False)
    factor_seguridad: MagnitudFinita = Field(..., ge=1.0, allow_inf_nan=False)
    condicion_carga: Literal["muerta_viva_normal", "muerta_viva_maxima", "muerta_viva_normal_sismo"]


def portante_excentrica_contrato(s: SolicitudPortanteExcentrica) -> ResultadoMotor:
    sup_fs, advertencias = _verificar_fs(s.factor_seguridad, s.condicion_carga)
    r = capacidad_portante_excentrica_inclinada(
        c_kpa=s.c_kpa, phi_deg=s.phi_deg, gamma_kn_m3=s.gamma_kn_m3, B_m=s.B_m, L_m=s.L_m, Df_m=s.Df_m,
        nivel_freatico_m=s.nivel_freatico_m, V_kn=s.V_kn, H_kn=s.H_kn, eB_m=s.eB_m, eL_m=s.eL_m,
        gamma_sat_kn_m3=s.gamma_sat_kn_m3)
    Q_adm = r["Q_ult_kn"] / s.factor_seguridad
    utilizacion = s.V_kn / Q_adm
    banda_df_b = _en_banda_df_b(s.Df_m, s.B_m)
    if banda_df_b:
        advertencias.append(AVISO_BANDA_DF_B)
    if not r["sin_traccion"]:
        advertencias.append("La resultante cae fuera del núcleo central (6eB/B + 6eL/L > 1): con presión lineal, parte de "
                            "la base queda en tracción y se levanta; revise la estabilidad al volcamiento y el diseño "
                            "estructural (H.4.10). El área efectiva de Meyerhof no sustituye un análisis de contacto parcial.")
    supuestos = [
        "Área efectiva de Meyerhof: B' = B − 2eB, L' = L − 2eL; la presión se supone uniforme sobre A'.",
        "Factores de inclinación de Vesić (1975) con H paralela a B; los de profundidad usan B real (Df/B).",
        "No se verifica el deslizamiento ni el volcamiento de la zapata; solo la capacidad portante.",
        "El Título H no da fórmula de capacidad portante; el resultado NO sustituye el estudio geotécnico (H.4.2.3).",
    ] + sup_fs
    if s.nivel_freatico_m is None:
        supuestos.append("Sin nivel freático: no se reduce el peso unitario ni la sobrecarga.")
    else:
        supuestos.append(f"Nivel freático: γ' bajo la base se interpola entre Df y Df + B con el ancho real B = {s.B_m:g} m "
                         f"(no con B' = {r['B_ef_m']:g} m); da el γ' menor y queda del lado seguro (#1096).")
        supuestos.append(declarar_nivel_freatico(s.nivel_freatico_m, "Df"))
    return ResultadoMotor(
        valor={**r, "Q_adm_kn": Q_adm, "V_kn": s.V_kn, "utilizacion": utilizacion, "cumple": s.V_kn <= Q_adm,
               "fs_minimo_tabla": FS_MINIMO[s.condicion_carga]},
        unidad_si="Presiones en kPa; cargas en kN (kN/m en corrida); dimensiones en m",
        ecuacion="q_ult = c·Nc·sc·dc·ic + q·Nq·sq·dq·iq + ½·γ'·B'·Nγ·sγ·iγ; Q_ult = q_ult·B'·L'; Q_adm = Q_ult/FS",
        referencia_normativa="Vesić (1973, 1975) · Meyerhof (1953) · NSR-10 H.4.7 (Tabla H.4.7-1) y H.4.10",
        supuestos=supuestos,
        advertencias=advertencias,
        en_borde_dominio=bool(utilizacion >= _UTILIZACION_BORDE or s.phi_deg >= _PHI_BORDE_DEG or not r["sin_traccion"] or banda_df_b),
    )
