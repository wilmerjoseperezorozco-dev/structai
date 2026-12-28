"""Funciones públicas de motor-concreto con contrato uniforme (`contrato_motor.ResultadoMotor`).

Las solicitudes no traen valores por defecto físicos: suelo, agua, sobrecarga y sismo se declaran siempre.
Lo que no se verifica (asentamiento sin ks, agua ausente, cota de profundidad asumida) queda escrito en `supuestos`.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.entradas import EnteroEstricto, MagnitudFinita  # noqa: E402  (#714: rechaza true/false, NaN y ±inf)

from .excavacion_estabilidad import SueloExc, factor_seguridad_requerido, factor_seguridad_talud, perfil_talud  # noqa: E402
from .viga import Materiales  # noqa: E402
from .zapata import (CargasZapata, LIMITE_GIRO, SUPUESTOS as SUPUESTOS_ZAPATA, Suelo,  # noqa: E402
                     comprobar_asentamientos, disenar)

_FRACCION_BORDE_FS = 0.05      # |FS/FSrequerido − 1| < 5 % se considera borde
_UTILIZACION_BORDE = 0.95      # demanda/capacidad ≥ 95 % en alguna verificación
_LADO_MAX_M = 6.0              # tope de la búsqueda de lados en zapata.disenar
_H_MAX_MM = 1000.0


class AsentamientoGeotecnico(BaseModel):
    """#677: asentamientos calculados por el geotecnista (H.4.9). El motor no los calcula: solo los compara."""
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    total_mm: MagnitudFinita = Field(..., ge=0, description="Asentamiento total calculado a 20 años (H.4.9.2), mm")
    diferencial_mm: MagnitudFinita = Field(..., ge=0, description="Asentamiento diferencial entre apoyos vecinos (H.4.9.3), mm")
    luz_entre_apoyos_m: MagnitudFinita = Field(..., gt=0, description="Luz entre los apoyos del diferencial, m (Tabla H.4.9-1)")
    giro_rad: Optional[MagnitudFinita] = Field(default=None, ge=0, description="Giro calculado (H.4.9.4); null = no se verifica")
    tipo: Literal["aislada", "medianera"] = Field(..., description="Construcción aislada o entre medianeros (H.4.9.2)")
    construccion: Literal["acabados_sensibles", "muros_carga", "porticos_concreto", "acero"] = Field(
        ..., description="Fila de la Tabla H.4.9-1 para el diferencial")
    fuente: str = Field(..., min_length=3, max_length=300, description="Estudio geotécnico de donde salen los valores")
    fecha: date = Field(..., description="Fecha del estudio geotécnico")


class SolicitudZapata(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")   # #1083: un campo mal escrito (Mx_ser) no puede quedar en 0 sin avisar
    c1_mm: MagnitudFinita = Field(..., gt=0)
    c2_mm: MagnitudFinita = Field(..., gt=0)
    P_serv: MagnitudFinita = Field(..., gt=0, description="kN, compresión positiva")
    P_u: MagnitudFinita = Field(..., gt=0, description="kN")
    Mx_serv: MagnitudFinita = 0.0
    My_serv: MagnitudFinita = 0.0
    Mx_u: MagnitudFinita = 0.0
    My_u: MagnitudFinita = 0.0
    q_adm_kpa: MagnitudFinita = Field(..., gt=0, description="Capacidad admisible bruta del estudio geotécnico (NSR-10 H.4.2.3)")
    profundidad_desplante_m: MagnitudFinita = Field(..., gt=0)
    peso_unitario_relleno_kn_m3: MagnitudFinita = Field(..., gt=0)
    asentamiento_max_mm: MagnitudFinita = Field(..., le=300, gt=0)
    ks_kn_m3: Optional[MagnitudFinita] = Field(..., gt=0, description="Módulo de balasto > 0; null = NO se verifica asentamiento (queda declarado). Con valor, se verifica q_neta,máx/ks ≤ asentamiento_max_mm (#966)")
    fc_mpa: MagnitudFinita = Field(..., le=100, gt=0)
    fy_mpa: MagnitudFinita = Field(..., le=550, gt=0)
    asentamiento_geotecnico: Optional[AsentamientoGeotecnico] = Field(
        default=None, description="Asentamientos del estudio geotécnico; con ellos se verifican H.4.9.2–H.4.9.4 (#677)")


class SolicitudTalud(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")   # #1083: un campo mal escrito (Mx_ser) no puede quedar en 0 sin avisar
    altura_m: MagnitudFinita = Field(..., gt=0)
    angulo_deg: MagnitudFinita = Field(..., gt=0, le=90)
    gamma_kn_m3: MagnitudFinita = Field(..., gt=0)
    c_kpa: MagnitudFinita = Field(..., ge=0)
    phi_deg: MagnitudFinita = Field(..., ge=0, lt=60)
    prof_freatico_m: Optional[MagnitudFinita] = Field(
        ..., ge=0, description="Profundidad del agua en m, positiva hacia abajo desde la corona del talud (superficie del "
                               "terreno arriba); null = sin agua (queda declarado)")
    sobrecarga_kpa: MagnitudFinita = Field(..., ge=0)
    kh: MagnitudFinita = Field(..., ge=0, description=(
        "Coeficiente sísmico horizontal que se aplica tal cual. En construcción la nota (*) de la Tabla H.2.4-1 lo fija en el "
        "50 % del de diseño: envíelo ya reducido, el motor no lo cambia (#1054)"))
    estado: Literal["diseno", "construccion"]
    prof_estrato_firme_m: Optional[MagnitudFinita] = Field(default=None, gt=0)
    grieta_llena_agua: bool = Field(
        default=False, description="La grieta de tracción puede llenarse de agua (lluvia, escorrentía): se aplica el "
                                   "empuje hidrostático con la grieta llena (#1056). Sin esto solo se llena desde el nivel freático.")


def disenar_zapata_contrato(s: SolicitudZapata) -> ResultadoMotor:
    suelo = Suelo(q_adm_kpa=s.q_adm_kpa, profundidad_desplante_m=s.profundidad_desplante_m,
                  peso_unitario_relleno_kn_m3=s.peso_unitario_relleno_kn_m3,
                  ks_kn_m3=s.ks_kn_m3, asentamiento_max_mm=s.asentamiento_max_mm)
    cargas = CargasZapata(P_serv=s.P_serv, P_u=s.P_u, Mx_serv=s.Mx_serv, My_serv=s.My_serv, Mx_u=s.Mx_u, My_u=s.My_u)
    sols = disenar(s.c1_mm, s.c2_mm, cargas, suelo, Materiales(fc=s.fc_mpa, fy=s.fy_mpa, fyt=s.fy_mpa), top=1)
    if not sols:
        raise ValueError(
            "Ninguna zapata de lados ≤ 6 m y espesor ≤ 1000 mm cumple las verificaciones de NSR-10 (Título C, "
            "capítulos 11 y 15, y Título H, H.4): aumentar q_adm, mejorar el suelo o usar cimentación profunda."
        )
    z = sols[0]
    # Solo las verificaciones con tope (demanda ≤ capacidad). En las de mínimo (As, d) «demanda» es lo provisto: su cociente
    # daba 2,3 en una zapata que cumple.
    utilizacion = max((v.demanda / v.capacidad for v in z.verificaciones if v.capacidad > 0 and not v.minimo), default=0.0)
    lx_m, ly_m = z.Lx / 1000.0, z.Ly / 1000.0        # DisenoZapata guarda los lados en mm
    borde = utilizacion >= _UTILIZACION_BORDE or z.h >= _H_MAX_MM or max(lx_m, ly_m) >= _LADO_MAX_M
    supuestos = list(SUPUESTOS_ZAPATA)
    advertencias = list(z.advertencias)
    verifs = list(z.verificaciones)
    g = s.asentamiento_geotecnico
    if g is not None:     # #677: valores del geotecnista comparados uno a uno con H.4.9
        geo = comprobar_asentamientos(g.total_mm, g.diferencial_mm, g.luz_entre_apoyos_m, g.tipo, g.construccion,
                                      g.giro_rad if g.giro_rad is not None else 0.0)
        if g.giro_rad is None:
            geo = [v for v in geo if v.norma != "H.4.9.4"]
            advertencias.append(f"Giro no entregado: H.4.9.4 (límite {LIMITE_GIRO:g} rad) no se verificó.")
        verifs += geo
        estado_asent = "verificado_geotecnico"
        supuestos.append(f"Asentamientos del estudio geotécnico «{g.fuente}» ({g.fecha.isoformat()}), comparados con "
                         "H.4.9.2, Tabla H.4.9-1 y H.4.9.4; el motor no los calcula.")
    elif s.ks_kn_m3 is not None:
        estado_asent = "estimado_balasto"
        supuestos.append("Asentamiento estimado por balasto (Winkler) con la presión neta máxima de servicio: q_neta/ks. "
                         "Es una cota de diseño, no un cálculo de consolidación; el valor de proyecto lo da el estudio "
                         "geotécnico (H.4.9).")
    else:
        estado_asent = "no_evaluado"
        supuestos.append("Asentamiento NO verificado: no se entregó ks (NSR-10 H.4.9 queda pendiente del estudio geotécnico).")
        advertencias.append("Asentamientos NO evaluados (H.4.9): `cumple` queda sin valor; `cumple_verificaciones_ejecutadas` "
                            "solo cubre resistencia y presión de contacto. Entregue ks o asentamiento_geotecnico (#677).")
    cumple_ejec = all(v.cumple for v in verifs)
    cumple_global = cumple_ejec if estado_asent != "no_evaluado" else None
    return ResultadoMotor(
        valor={"Lx_m": lx_m, "Ly_m": ly_m, "h_mm": z.h, "d_mm": z.d, "barras_x": z.barras_x, "barras_y": z.barras_y,
               "q_max_serv_kpa": z.q_max_serv, "q_min_serv_kpa": z.q_min_serv, "q_min_ult_kpa": z.q_min_ult, "volumen_concreto_m3": z.volumen_concreto_m3,
               "masa_acero_kg": z.masa_acero_kg, "cumple": cumple_global, "cumple_verificaciones_ejecutadas": cumple_ejec,
               "recubrimiento_mm": z.recubrimiento_mm, "estado_asentamiento": estado_asent, "utilizacion_maxima": utilizacion,
               "verificaciones": [{"norma": v.norma, "nombre": v.nombre, "demanda": v.demanda, "capacidad": v.capacidad,
                                   "unidad": v.unidad, "cumple": v.cumple,
                                   "sentido": "minimo" if v.minimo else "maximo"} for v in verifs]},
        unidad_si="Lx, Ly en m; h, d en mm; presiones en kPa; volumen en m³; masa en kg",
        ecuacion="Presión de contacto q = P/A ± M/S ≤ q_adm; flexión As por bloque rectangular de Whitney; cortante en una y dos direcciones; "
                 "barrido de lados y espesores con menor volumen equivalente (concreto + acero/7850)",
        referencia_normativa="NSR-10 Título C (C.11, C.15) y Título H (H.4)",
        supuestos=supuestos, en_borde_dominio=bool(borde), advertencias=advertencias,
    )


def evaluar_talud_contrato(s: SolicitudTalud) -> ResultadoMotor:
    suelo = SueloExc(gamma=s.gamma_kn_m3, c_kpa=s.c_kpa, phi_deg=s.phi_deg)
    res = factor_seguridad_talud(perfil_talud(s.altura_m, s.angulo_deg), suelo, prof_freatico=s.prof_freatico_m,
                                 sobrecarga_kpa=s.sobrecarga_kpa, kh=s.kh, prof_estrato_firme=s.prof_estrato_firme_m,
                                 grieta_llena=s.grieta_llena_agua)
    fs_req = factor_seguridad_requerido(s.estado, s.kh > 0)
    borde_busqueda = bool(res.en_borde_dominio)
    borde = borde_busqueda or abs(res.fs / fs_req - 1.0) < _FRACCION_BORDE_FS
    z_g, zw = res.profundidad_grieta_m, res.agua_grieta_m
    if z_g <= 0:
        sup_grieta = "Sin grieta de tracción (c = 0)."
    elif zw > 0:
        sup_grieta = (f"Grieta de tracción de {z_g:.2f} m con {zw:.2f} m de agua: empuje hidrostático ½·γw·zw² hacia el pie "
                      "(USACE EM 1110-2-1902 §2-2f)" + ("; grieta declarada llena." if s.grieta_llena_agua else "; agua desde el nivel freático."))
    else:
        sup_grieta = (f"Grieta de tracción de {z_g:.2f} m SECA: el FS vale solo si la grieta no puede llenarse de agua; con "
                      "lluvia o escorrentía declare grieta_llena_agua (#1056).")
    supuestos = [sup_grieta, "Agua sin red de flujo; presión de poros acotada a la superficie del terreno."]
    supuestos.append("Sin agua: no se declaró nivel freático." if s.prof_freatico_m is None else f"Nivel freático a {s.prof_freatico_m} m bajo la corona.")
    if s.kh > 0:
        supuestos.append(f"Sismo con kh = {s.kh:g}, aplicado tal cual." + (
            " En construcción debe ser el 50 % del de diseño (nota de la Tabla H.2.4-1): el motor no lo redujo."
            if s.estado == "construccion" else ""))
    if s.prof_estrato_firme_m is None:
        supuestos.append("Profundidad de la superficie de falla limitada a 1,2·H por defecto de búsqueda (no hay estrato firme declarado): el FS en φ=0 con sismo depende de esa cota.")
    # #824: si el círculo crítico toca el límite de búsqueda, el FS depende de ese límite y puede ser menor fuera de él;
    # no se aprueba el talud (mismo criterio que decidir_talud_o_contencion).
    advertencias = []
    if borde_busqueda:
        estado = "no_evaluable_borde_busqueda"
        advertencias.append(
            "El círculo crítico toca el límite de la búsqueda (radio máximo o profundidad de 1,2·H sin estrato firme "
            "declarado), o uno más profundo daría menos: el FS depende de ese límite y puede ser menor. No se aprueba el talud; declare "
            "prof_estrato_firme_m con el dato del estudio geotécnico.")
    else:
        estado = "cumple" if res.fs >= fs_req else "no_cumple"
    return ResultadoMotor(
        valor={"fs": res.fs, "fs_requerido": fs_req, "cumple": estado == "cumple", "estado": estado, "radio_m": res.radio,
               "requiere_abatimiento": bool(res.requiere_abatimiento), "en_borde_busqueda": borde_busqueda,
               "profundidad_grieta_m": res.profundidad_grieta_m, "agua_grieta_m": res.agua_grieta_m},
        unidad_si="FS adimensional; radio en m",
        ecuacion="Bishop simplificado por equilibrio límite: FS = Σ[(c'b + (W−ub)tanφ')/mα]/ΣW sinα, con mα = cosα + sinα·tanφ'/FS (iterativo); círculo crítico por búsqueda",
        referencia_normativa="NSR-10 Título H, H.2.4 (Tabla H.2.4-1, factores de seguridad); Bishop (1955)",
        supuestos=supuestos, en_borde_dominio=bool(borde), advertencias=advertencias,
    )
