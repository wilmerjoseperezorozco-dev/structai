"""Salida con contrato uniforme de motor-pilotes (#118): capacidad axial a compresión de un grupo de pilotes contra la
reacción vertical de una columna (eslabón motor-analisis → pilotes → optimizador-portico)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.datum import DATUM_NIVEL_FREATICO, declarar_nivel_freatico  # noqa: E402
from contrato_motor.entradas import EnteroEstricto, MagnitudFinita  # noqa: E402

from .arena_spt import EstratoSPT  # noqa: E402
from .asentamiento import CasoZapata, asentamiento_grupo  # noqa: E402
from .axial import Estrato, Pilote  # noqa: E402
from .grupo import SEPARACION_MIN_REL, capacidad_grupo  # noqa: E402

_UTILIZACION_BORDE = 0.95
_PHI_BORDE_DEG = 40.0
_L_SOBRE_D_MIN = 10.0
from .axial import ZONA_PUNTA_DIAMETROS as _ZONA_PUNTA_DIAMETROS  # noqa: E402  (#729: una sola fuente)


class EstratoEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    espesor_m: MagnitudFinita = Field(..., le=500, gt=0)
    gamma_kn_m3: MagnitudFinita = Field(..., gt=0, le=30)
    gamma_sat_kn_m3: Optional[MagnitudFinita] = Field(default=None, gt=0, le=30)
    comportamiento: Literal["drenado", "no_drenado", "granular_spt"]
    su_kpa: Optional[MagnitudFinita] = Field(default=None, gt=0, le=1000)
    c_kpa: Optional[MagnitudFinita] = Field(default=None, ge=0, le=500)
    phi_deg: Optional[MagnitudFinita] = Field(default=None, gt=0, lt=50)
    k_lateral: Optional[MagnitudFinita] = Field(default=None, gt=0, le=5)
    qp_ult_kpa: Optional[MagnitudFinita] = Field(default=None, gt=0, le=50000)
    n60: Optional[MagnitudFinita] = Field(default=None, gt=0, le=100, description="granular_spt: N corregido al 60 % de energía")
    suelo_spt: Optional[Literal["arena", "limo_no_plastico", "grava"]] = None

    @model_validator(mode="after")
    def _spt(self):
        if self.comportamiento == "granular_spt" and (self.n60 is None or self.suelo_spt is None):
            raise ValueError("Estrato granular_spt: faltan n60 y suelo_spt (CCP-14 §10.7.3.8.6g / §10.8.3.5.2).")
        return self

    def a_motor(self):
        if self.comportamiento == "granular_spt":
            return EstratoSPT(espesor_m=self.espesor_m, gamma_kn_m3=self.gamma_kn_m3,
                              gamma_sat_kn_m3=self.gamma_sat_kn_m3, n60=self.n60, suelo=self.suelo_spt)
        return Estrato(**self.model_dump(exclude={"n60", "suelo_spt"}))


class SolicitudPilotes(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    estratos: list[EstratoEntrada] = Field(..., min_length=1, max_length=30)
    nivel_freatico_m: Optional[MagnitudFinita] = Field(
        ..., ge=0, description=DATUM_NIVEL_FREATICO + ", el mismo cero que los estratos y la longitud del pilote; "
                               "null = sin nivel freático (queda declarado)")
    seccion: Literal["circular", "cuadrada"]
    ancho_m: MagnitudFinita = Field(..., gt=0, le=3.0)
    longitud_m: MagnitudFinita = Field(..., gt=0, le=80.0)
    tipo: Literal["hincado", "excavado"]
    filas: EnteroEstricto = Field(..., ge=1, le=10)
    columnas: EnteroEstricto = Field(..., ge=1, le=10)
    separacion_m: Optional[MagnitudFinita] = Field(..., le=100, gt=0, description="Entre ejes; null solo para un pilote")
    combinacion: Literal["cm_cv_normal", "cm_cv_maxima", "cm_cv_sismo"]
    eficiencia_grupo: Literal["converse_labarre", "ninguna"] = Field(
        ..., description="Reducción por eficiencia (H.4.4.1 b-3, «posible»): la decide el ingeniero")
    reaccion_vertical_kn: MagnitudFinita = Field(..., gt=0, description="Compresión de servicio (sin mayorar) que baja de la columna")

    @model_validator(mode="after")
    def _separacion(self):
        if self.filas * self.columnas > 1 and self.separacion_m is None:
            raise ValueError("Grupo de más de un pilote: falta separacion_m (NSR-10 H.4.4.1).")
        if self.filas * self.columnas > 1 and self.separacion_m < self.ancho_m:
            raise ValueError("separacion_m entre ejes menor que ancho_m: los pilotes se superponen (#792).")
        return self


def pilotes_contrato(s: SolicitudPilotes) -> ResultadoMotor:
    estratos = [e.a_motor() for e in s.estratos]
    pilote = Pilote(seccion=s.seccion, ancho_m=s.ancho_m, longitud_m=s.longitud_m, tipo=s.tipo)
    g = capacidad_grupo(estratos, pilote, filas=s.filas, columnas=s.columnas, separacion_m=s.separacion_m or 0.0,
                        nivel_freatico_m=s.nivel_freatico_m, combinacion=s.combinacion,
                        eficiencia=s.eficiencia_grupo)
    ind = g["individual"]
    razon = s.reaccion_vertical_kn / g["q_adm_grupo_kn"]

    advertencias, borde = [], razon >= _UTILIZACION_BORDE
    # #729: la punta ya toma el estrato más débil de la zona [L, L + 3·D]; aquí se informa y se bloquea el veredicto
    # cuando esa zona no está modelada o tiene capas sin datos para evaluarla.
    punta_sin_verificar = []
    if ind["punta_reducida_por_capa_debil"]:
        borde = True
        advertencias.append(f"Punta limitada por el estrato {ind['estrato_punta_gobierna']}, más débil, dentro de "
                            f"{_ZONA_PUNTA_DIAMETROS:g}·D bajo la punta: qp = {ind['qp_unitaria_kpa']:.0f} kPa en vez de "
                            f"{ind['qp_unitaria_estrato_apoyo_kpa']:.0f} kPa del estrato de apoyo (regla del mínimo, hipótesis #729).")
    if not ind["zona_punta_cubierta"]:
        punta_sin_verificar.append(f"el perfil termina antes de {_ZONA_PUNTA_DIAMETROS:g}·D = {ind['zona_punta_m']:.2f} m bajo la punta")
    if ind["estratos_zona_punta_sin_evaluar"]:
        punta_sin_verificar.append(f"los estratos {ind['estratos_zona_punta_sin_evaluar']} bajo la punta son drenados sin qp_ult_kpa")
    if any(e.comportamiento == "drenado" and e.phi_deg >= _PHI_BORDE_DEG for e in s.estratos):
        borde = True
        advertencias.append(f"φ' ≥ {_PHI_BORDE_DEG:g}° en algún estrato: fuera del rango usual de los métodos.")
    if s.longitud_m / s.ancho_m < _L_SOBRE_D_MIN:
        borde = True
        advertencias.append(f"L/D < {_L_SOBRE_D_MIN:g}: el elemento se acerca a una cimentación superficial y Nc = 9 deja de aplicar.")
    if g["separacion_relativa"] is not None and g["separacion_relativa"] < SEPARACION_MIN_REL:
        borde = True
        advertencias.append(f"Separación s/D = {g['separacion_relativa']:.2f} < {SEPARACION_MIN_REL:g} (práctica usual).")
    if any(e.comportamiento == "granular_spt" for e in s.estratos):
        advertencias.append("Estratos granulares con SPT (CCP-14): en la validación CYCU (#118, n = 81) el método queda "
                            "calibrado en promedio (λ = 0,96) pero con COV 0,63; con los FS de la NSR-10, en el 14 % de "
                            "las pruebas la capacidad medida quedó por debajo de la admisible. Se recomienda prueba de carga.")
    # #745/#823: un modo de H.4.4.1(b) sin evaluar impide afirmar cumplimiento; si el mínimo parcial ya no alcanza,
    # el modo faltante solo podría bajar la capacidad, así que el «no cumple» sí es concluyente.
    if razon > 1.0:
        estado = "no_cumple"
    elif punta_sin_verificar:
        estado = "no_verificado"
        borde = True
        advertencias.append("NO VERIFICADO: la zona de influencia bajo la punta no se pudo evaluar ("
                            + "; ".join(punta_sin_verificar) + "): una capa más débil ahí reduciría la punta (#729). "
                            "Extienda el perfil o dé qp_ult_kpa de esos estratos; no se certifica cumplimiento.")
    elif g["modos_no_evaluados"]:
        estado = "no_verificado"
        borde = True
        advertencias.append("NO VERIFICADO: la falla en bloque (H.4.4.1 b-2) no se evaluó porque hay estratos drenados "
                            "(solo está implementada en arcilla no drenada). La capacidad del grupo es el mínimo de los "
                            "modos evaluados y puede sobrestimar la real; no se certifica cumplimiento.")
    else:
        estado = "cumple"

    supuestos = [
        "Solo compresión axial: no se considera la tracción (H.4.4.1), la carga lateral, la excentricidad ni la fricción negativa.",
        "Fricción y punta con factores de seguridad separados (H.4.4.1): F_SL = F_SB de la Tabla H.2.4-1 y F_SICP de la Tabla H.4.7-1, valores mínimos de diseño.",
        "En arcilla con Su se usa FSBUM (H.2.4.2), que no se permite en análisis seudo-estático: con sismo hay que analizar en esfuerzos efectivos.",
        "τL = 2/3·τF en suelo drenado (H.4.7-2) y τL = α·Su en arcilla (H.4.7-3); K del fuste lo da el estudio geotécnico.",
        f"Punta: el mínimo entre el estrato de apoyo y los estratos dentro de {_ZONA_PUNTA_DIAMETROS:g}·D bajo la punta (#729; en granulares con SPT, su resistencia límite); hipótesis conservadora sin interpolar por el espesor de la capa fuerte.",
        "Punta en arcilla qp = 9·Su (Skempton, 1951); en suelo drenado con K, qp viene del estudio geotécnico; en estratos granulares con SPT, CCP-14 §10.7.3.8.6g (hincado, Meyerhof) o §10.8.3.5.2 (excavado, β), con las erratas del CCP-14 corregidas.",
        "Perfil mixto: cada estrato con su método y su factor de seguridad; en Meyerhof, Db es la penetración dentro del estrato granular de apoyo. El CCP-14 es LRFD: aquí se usan los FS de la NSR-10.",
        "N60 lo entrega el usuario ya corregido por energía; el motor no asume la relación de energía del equipo.",
        "Nordlund/Thurman (CCP-14 §10.7.3.8.6f) y geomateriales intermedios (N60 > 50 en excavadas): próximamente.",
        "La cabeza del pilote está en la superficie del perfil (z = 0); no se descuenta el peso propio del pilote ni del encepado.",
        "No se demuestra que los F_SB directos equivalentes cumplan la Tabla H.2.4-1 (H.4.7.1); eso queda al ingeniero.",
        f"Eficiencia de grupo: {s.eficiencia_grupo} (Converse-Labarre si se pide). El bloque en arcilla es el de Terzaghi y Peck con Nc de Skempton; la NSR-10 no fija fórmulas.",
        "Los asentamientos (H.4.4.2) van en /pilotes/asentamiento; no se verifica la resistencia estructural del pilote.",
        f"Tipo '{s.tipo}': en estratos con SPT elige el método del CCP-14; en estratos con K y qp la diferencia entra a través del estudio.",
        "Se reporta el perfil de entrada tal como se recibe; las correlaciones SPT → Su/φ' están próximamente.",
    ]
    if s.nivel_freatico_m is None:
        supuestos.append("Sin nivel freático: σ'v = σv en todo el perfil.")
    else:
        supuestos.append(declarar_nivel_freatico(s.nivel_freatico_m, "los estratos y la cabeza del pilote"))
    return ResultadoMotor(
        valor={"capacidad_pilote_kn": ind["q_adm_kn"], "capacidad_grupo_kn": g["q_adm_grupo_kn"],
               "razon_demanda_capacidad": razon, "cumple": {"cumple": True, "no_cumple": False}.get(estado),
               "estado_verificacion": estado, "modos_no_evaluados": g["modos_no_evaluados"], "gobierna": g["gobierna"],
               "eficiencia_grupo": g["eficiencia"], "individual": ind, "modos_adm_kn": g["modos_adm_kn"],
               "modos_ult_kn": g["modos_ult_kn"], "bloque": g["bloque"]},
        unidad_si="Fuerzas en kN; esfuerzos en kPa; longitudes en m",
        ecuacion="Qadm = Σ τL·p·Δz / F_SL + qp·Ap / F_SICP; τL = 2/3(c' + K·σ'v·tanφ') o α·Su, "
                 "α = 0.2 + 0.8·exp[0.35 − 2Su/PA] ≤ 1; con SPT: qs = 0.0019·N1_60 MPa (hincado) o β·σ'v ≤ 0.19 MPa "
                 "(excavado), qp = 0.038·N1_60·Db/D ≤ 0.4·N1_60 MPa o 0.057·N60 ≤ 3 MPa; "
                 "grupo = mín(Σ individuales, bloque, E·Σ individuales)",
        referencia_normativa="NSR-10 Título H (H.4.4.1, H.4.7.1, H.4.7.2, Tablas H.4.7-1 y H.2.4-1) · Skempton (1951) · "
                             "CCP-14 §10.4.6.2.4, §10.7.3.8.6g y §10.8.3.5.2 · Terzaghi y Peck · Converse-Labarre",
        supuestos=supuestos,
        advertencias=advertencias,
        en_borde_dominio=bool(borde),
    )


# NSR-10 H.4.9.2, cotejado con la impresa (H-18); los mismos valores de motor-geotecnia
LIMITES_ASENT_TOTAL_MM = {"aislada": 300.0, "medianera": 150.0}


TOL_HUECO_M = 0.05       # diferencias de redondeo entre topes y bases de estratos


class EstratoCompresible(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    z_tope_m: MagnitudFinita = Field(..., ge=0, description="Profundidad del tope bajo la zapata equivalente")
    espesor_m: MagnitudFinita = Field(..., le=500, gt=0)
    sigma0_kpa: MagnitudFinita = Field(..., gt=0, description="Esfuerzo efectivo vertical inicial en el punto medio")
    sigma_p_kpa: MagnitudFinita = Field(..., le=20_000, gt=0, description="Presión de preconsolidación (= σ'0 si es normalmente consolidada)")
    cc: MagnitudFinita = Field(..., le=20, gt=0)
    cr: MagnitudFinita = Field(..., le=5, ge=0)
    e0: MagnitudFinita = Field(..., le=25, gt=0)


class SolicitudAsentamientoPilotes(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    carga_permanente_kn: MagnitudFinita = Field(..., gt=0, description="Carga permanente de servicio sobre el grupo (§10.7.2.3.1)")
    seccion: Literal["circular", "cuadrada"]
    ancho_m: MagnitudFinita = Field(..., gt=0, le=3.0)
    longitud_m: MagnitudFinita = Field(..., gt=0, le=80.0)
    ep_mpa: MagnitudFinita = Field(..., gt=0, le=250000, description="Módulo de elasticidad del pilote (sin valor por defecto)")
    filas: EnteroEstricto = Field(..., ge=1, le=10)
    columnas: EnteroEstricto = Field(..., ge=1, le=10)
    separacion_m: Optional[MagnitudFinita] = Field(..., le=100, gt=0, description="Entre ejes; null solo para un pilote")
    db_m: MagnitudFinita = Field(..., gt=0, description="Empotramiento en la capa que da el soporte (Fig. 10.7.2.3.1-1)")
    caso_zapata_equivalente: CasoZapata
    suelo_bajo_zapata: Literal["cohesivo", "granular_spt"]
    estratos_compresibles: Optional[list[EstratoCompresible]] = Field(default=None, max_length=30)
    n1_60_bajo_zapata: Optional[MagnitudFinita] = Field(default=None, gt=0, le=100,
                                               description="N1_60 promediado en una profundidad B bajo la zapata equivalente")
    tipo_cimentacion: Literal["aislada", "medianera"] = Field(..., description="Límite de H.4.9.2: 30 cm o 15 cm")
    huecos_no_compresibles: Optional[str] = Field(
        default=None, min_length=15, max_length=400, description="Si entre los estratos hay tramos sin describir: con qué sondeo o "
                                                                 "ensayo se sabe que no son compresibles")

    def huecos_m(self) -> list[tuple[float, float]]:
        """Tramos bajo la zapata equivalente, hasta el estrato más hondo, que nadie describió (#118, #559)."""
        z, out = 0.0, []
        for e in sorted(self.estratos_compresibles or [], key=lambda e: e.z_tope_m):
            if e.z_tope_m - z > TOL_HUECO_M:
                out.append((z, e.z_tope_m))
            z = e.z_tope_m + e.espesor_m
        return out

    @model_validator(mode="after")
    def _coherencia(self):
        if self.filas * self.columnas > 1 and self.separacion_m is None:
            raise ValueError("Grupo de más de un pilote: falta separacion_m (NSR-10 H.4.4.1).")
        if self.filas * self.columnas > 1 and self.separacion_m < self.ancho_m:
            raise ValueError("separacion_m entre ejes menor que ancho_m: los pilotes se superponen (#792).")
        if self.db_m > self.longitud_m:
            raise ValueError("db_m no puede superar la longitud del pilote (CCP-14 Fig. 10.7.2.3.1-1).")
        if self.suelo_bajo_zapata == "cohesivo" and not self.estratos_compresibles:
            raise ValueError("Suelo cohesivo: faltan estratos_compresibles con Cc, Cr, e0, σ'0 y σ'p (CCP-14 §10.7.2.3.2).")
        if self.suelo_bajo_zapata == "granular_spt" and self.n1_60_bajo_zapata is None:
            raise ValueError("Suelo granular: falta n1_60_bajo_zapata (CCP-14 Ec. 10.7.2.3.2-1).")
        orden = sorted(self.estratos_compresibles or [], key=lambda e: e.z_tope_m)
        for a, b in zip(orden, orden[1:]):                        # #689: un tramo repetido sumaba su asentamiento dos veces
            if a.z_tope_m + a.espesor_m > b.z_tope_m + 1e-9:
                raise ValueError(f"Los estratos compresibles se solapan: uno va de {a.z_tope_m:g} a {a.z_tope_m + a.espesor_m:g} m y "
                                 f"otro empieza en {b.z_tope_m:g} m.")
        return self


def asentamiento_pilotes_contrato(s: SolicitudAsentamientoPilotes) -> ResultadoMotor:
    pilote = Pilote(seccion=s.seccion, ancho_m=s.ancho_m, longitud_m=s.longitud_m, tipo="hincado")
    r = asentamiento_grupo(
        carga_permanente_kn=s.carga_permanente_kn, filas=s.filas, columnas=s.columnas, separacion_m=s.separacion_m,
        ancho_m=s.ancho_m, area_m2=pilote.area_punta_m2, longitud_m=s.longitud_m, ep_mpa=s.ep_mpa, db_m=s.db_m,
        caso=s.caso_zapata_equivalente, suelo_bajo_zapata=s.suelo_bajo_zapata,
        estratos_cohesivos=[e.model_dump() for e in s.estratos_compresibles] if s.estratos_compresibles else None,
        n1_60_bajo_zapata=s.n1_60_bajo_zapata)
    total_mm = r["asentamiento_total_m"] * 1000.0
    limite = LIMITES_ASENT_TOTAL_MM[s.tipo_cimentacion]
    utilizacion = total_mm / limite
    advertencias, borde = [], utilizacion >= _UTILIZACION_BORDE
    if s.suelo_bajo_zapata == "granular_spt":
        advertencias.append("Meyerhof (1976) con SPT tiende a sobrepredecir el asentamiento (C10.7.2.3.2).")
        if r["detalle"]["I"] == 0.5:
            borde = True
            advertencias.append("I llegó al mínimo 0,5 (Ec. 10.7.2.3.2-3): empotramiento grande frente al ancho del grupo.")
    if s.filas * s.columnas == 1:
        advertencias.append("Pilote individual: la zapata equivalente de un solo pilote es una aproximación; el CCP-14 "
                            "la plantea para grupos (§10.7.2.3.1).")
    huecos = s.huecos_m() if s.suelo_bajo_zapata == "cohesivo" else []
    sin_describir = bool(huecos) and not (s.huecos_no_compresibles or "").strip()
    if sin_describir:
        tramos = ", ".join(f"{a:g}–{b:g} m" for a, b in huecos)
        advertencias.append(f"Sin describir bajo la zapata equivalente: {tramos}. Su asentamiento no está sumado y puede aumentar el total. "
                            "Agregue esos estratos o declare en huecos_no_compresibles con qué se sabe que no se comprimen."
                            + (" El cumplimiento queda sin evaluar." if total_mm <= limite else ""))
    supuestos = [
        "H.4.4.2 no fija fórmulas: se usa la zapata equivalente del CCP-14 §10.7.2.3 (Hannigan et al., 2006).",
        "Zapata equivalente a z = (L − Db) + f·Db con f = 1 (a), 2/3 (b), 8/9 (c) o 2/3 (d) según la "
        "Fig. 10.7.2.3.1-1; planta = perímetro exterior del grupo, sin B' = B − 2e.",
        "Presión repartida 2V:1H bajo la zapata equivalente; q = carga permanente / área, sin peso de pilotes ni suelo.",
        "Acortamiento elástico con la carga completa en toda la longitud: cota superior de la deformación propia.",
        "Consolidación primaria última (no a 20 años): del lado conservador frente al límite de H.4.9.2.",
        "No incluye fricción negativa, excentricidad, asentamiento por sismo ni consolidación secundaria (H.4.4.2 los pide: próximamente).",
        "Los parámetros de compresibilidad (Cc, Cr, e0, σ'0, σ'p) y N1_60 los entrega el estudio geotécnico.",
    ]
    if huecos and not sin_describir:
        supuestos.append(f"Tramos sin estrato tomados como no compresibles por declaración: {s.huecos_no_compresibles.strip()}")
    return ResultadoMotor(
        valor={"asentamiento_total_mm": total_mm, "limite_total_mm": limite, "utilizacion": utilizacion,
               "cumple": None if sin_describir and total_mm <= limite else total_mm <= limite, "acortamiento_mm": r["acortamiento_m"] * 1000.0,
               "asentamiento_suelo_mm": r["asentamiento_suelo_m"] * 1000.0,
               "zapata_equivalente": {"B_m": r["B_m"], "L_m": r["L_m"], "z_m": r["z_zapata_equivalente_m"],
                                      "q_kpa": r["q_kpa"]},
               "detalle": r["detalle"]},
        unidad_si="Asentamientos en mm; esfuerzos en kPa; longitudes en m",
        ecuacion="S = Q·L/(n·A·Ep) + S_suelo; S_suelo = Σ Cc·H/(1+e0)·log(σ'f/σ'p) (+ Cr) bajo la zapata equivalente, "
                 "o ρ = 30·q·I·√B / N1_60, I = 1 − 0.125·D'/B ≥ 0.5",
        referencia_normativa="NSR-10 H.4.4.2 y H.4.9.2 · CCP-14 §10.7.2.3.1, §10.7.2.3.2 (Ec. 10.7.2.3.2-1 y -3) · "
                             "Hannigan et al. (2006) · Meyerhof (1976)",
        supuestos=supuestos,
        advertencias=advertencias,
        en_borde_dominio=bool(borde),
    )
