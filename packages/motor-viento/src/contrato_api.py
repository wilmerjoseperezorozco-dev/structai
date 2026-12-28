"""Salida con contrato uniforme de motor-viento (#357): presiones de componentes y revestimientos, NSR-10 B.6.

Solo se expone lo validado (validacion/RESULTADOS_FEMA_P55.md, #292): GCp de muros y cubiertas a dos aguas de
edificios bajos y la presión neta p = qh·(GCp − (±GCpi)).

No se expone (se declara, no se calcula aquí):
  - la velocidad básica por municipio (v_municipio.py: SIN VALIDAR, #320). V entra como dato o como región del mapa;
  - el levantamiento de cubierta y los anclajes (un solo punto validado, componentes horizontales sin medir);
  - las fuerzas por nivel del sistema principal y el factor de ráfaga.

Kz se calcula en la altura media de cubierta h con el caso 1 de la Tabla B.6.5-3, que es el de componentes y
revestimientos. Signos (B.6.5.12.1.1): positivo hacia la superficie, negativo hacia afuera (succión).
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor, exigir  # noqa: E402

from . import b6  # noqa: E402

H_MAX_M = 18.0                     # alcance v1: edificios bajos (b6.py)
_REF = "NSR-10 B.6.5 (Método 2, procedimiento analítico); validado contra FEMA P-55, Ejemplo 8.7 (#292)"


class Superficie(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)

    tipo: Literal["cubierta", "muro", "alero"]
    zona: Literal["1", "2", "3", "4", "5"] = Field(..., description="Cubierta y alero: 1, 2 o 3. Muro: 4 o 5")
    area_efectiva_m2: float = Field(..., gt=0, le=1000, allow_inf_nan=False,
                                    description="Área efectiva del elemento (luz × max(ancho aferente, luz/3))")

    @model_validator(mode="after")
    def _zona_valida(self):
        if self.tipo == "muro" and self.zona not in ("4", "5"):
            raise ValueError("Los muros usan las zonas 4 y 5 (NSR-10 Fig. B.6.5-8A).")
        if self.tipo in ("cubierta", "alero") and self.zona not in ("1", "2", "3"):
            raise ValueError("Cubiertas y aleros usan las zonas 1, 2 y 3 (NSR-10 Figs. B.6.5-8B a 8D).")
        if self.tipo == "alero" and self.zona == "1":
            raise ValueError("Los aleros solo tienen GCp en las zonas 2 y 3 (NSR-10 Figs. B.6.5-8B a 8D).")
        return self


class SolicitudPresiones(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)

    v_m_s: Optional[float] = Field(None, gt=0, le=80, allow_inf_nan=False,
                                   description="Velocidad básica V (m/s) leída por el ingeniero en la Fig. B.6.4-1")
    region: Optional[Literal[1, 2, 3, 4, 5, 6, 7]] = Field(
        None, description="Región del mapa Fig. B.6.4-1 (Decreto 1711 de 2021: 6 = San Andrés, 7 = Providencia), en lugar de V")
    exposicion: Literal["B", "C", "D"]
    altura_media_m: float = Field(..., gt=0, le=H_MAX_M, allow_inf_nan=False,
                                  description="Altura media de cubierta h; alcance v1: h ≤ 18 m")
    pendiente_deg: float = Field(..., ge=0, le=45, allow_inf_nan=False, description="Pendiente θ de la cubierta a dos aguas")
    kzt: float = Field(..., ge=1, le=5, allow_inf_nan=False, description="Factor topográfico Kzt (dato del sitio); 1,0 en terreno plano")
    grupo_uso: Literal["I", "II", "III", "IV"]
    cerramiento: Literal["cerrado", "parcialmente_cerrado", "abierto"]
    superficies: List[Superficie] = Field(..., min_length=1, max_length=50)

    @model_validator(mode="after")
    def _una_velocidad(self):
        if (self.v_m_s is None) == (self.region is None):
            raise ValueError("Dé la velocidad básica V o la región del mapa, una sola de las dos (NSR-10 Fig. B.6.4-1).")
        if self.cerramiento == "abierto":
            # L2c-03 (#559): una cubierta de edificio abierto se diseña con el coeficiente neto CN (B.6.5.13.3, ec. B.6.5-24),
            # no con los GCp de edificio cerrado de las Figs. B.6.5-8. Fuera de alcance hasta implementarlo y validarlo.
            raise ValueError("Edificio abierto: los componentes se diseñan con el coeficiente neto CN (NSR-10 B.6.5.13.3, "
                             "ec. B.6.5-24), que este motor no implementa. Use cerrado o parcialmente cerrado solo si lo es.")
        return self


def _avisos_huracan(region: int) -> list[str]:
    return [
        f"Región {region} (Decreto 1711 de 2021): qh usa V = {b6.V_REGION[region]:g} m/s, la columna de las combinaciones "
        f"B.2.3. El decreto da {b6.V_REGION_B24[region]:g} m/s para las combinaciones B.2.4, que en la NSR-10 ya mayoran "
        "W con 1,6; el ingeniero decide cómo se aplican.",
        "Zona propensa a huracanes: los vidrios deben ser resistentes a impacto o protegerse (NSR-10 B.6.5.9.3, "
        "ASTM E1886 y E1996), salvo las excepciones de esa sección; si no lo son, revise la clasificación de cerramiento.",
    ]


P_MINIMA_COMPONENTES_PA = 400.0   # NSR-10 B.6.1.3.2 (pág. 240 del PDF): 0,40 kN/m² netos


def presiones_componentes(s: SolicitudPresiones) -> dict[str, ResultadoMotor]:
    v = s.v_m_s if s.v_m_s is not None else exigir(s.region, b6.V_REGION, "NSR-10 Fig. B.6.4-1", "Región")
    huracan = s.region in b6.REGIONES_HURACAN
    imp = b6.importancia(s.grupo_uso, v, huracan)
    gcpi = exigir(s.cerramiento, b6.GCPI, "NSR-10 Fig. B.6.5-2", "Cerramiento")
    kz = b6.kz(s.altura_media_m, s.exposicion, caso=1)
    qh = b6.qz(v, kz, s.kzt, b6.KD_EDIFICIOS, imp)
    base = [f"V = {v:g} m/s" + (f" (región {s.region} del mapa, columna de las combinaciones B.2.3)"
                                if s.region is not None else " (dato del ingeniero)"),
            f"exposición {s.exposicion}; Kz = {kz:.3f} en h = {s.altura_media_m:g} m (Tabla B.6.5-3, caso 1)",
            f"Kzt = {s.kzt:g}; Kd = {b6.KD_EDIFICIOS} (Tabla B.6.5-4); I = {imp} (grupo {s.grupo_uso}, Tabla B.6.5-1)"]
    out = {"qh": ResultadoMotor(
        valor=round(qh, 2), unidad_si="Pa", ecuacion="qh = 0,613·Kz·Kzt·Kd·V²·I (ec. B.6.5-13)",
        referencia_normativa="NSR-10 ec. B.6.5-13", supuestos=base, en_borde_dominio=s.altura_media_m >= 0.95 * H_MAX_M,
        advertencias=(["h cerca del límite de 18 m del alcance v1."] if s.altura_media_m >= 0.95 * H_MAX_M else [])
        + (_avisos_huracan(s.region) if huracan else []))}
    for k, sup in enumerate(s.superficies, start=1):
        adv = []
        if sup.tipo == "muro":
            fig = "B.6.5-8A"
            gcp_neg = b6.gcp_muro(sup.zona, sup.area_efectiva_m2, "-", s.pendiente_deg)
            gcp_pos = b6.gcp_muro(sup.zona, sup.area_efectiva_m2, "+", s.pendiente_deg)
            if s.pendiente_deg <= 10.0:
                adv.append("Con θ ≤ 10° los GCp de muro se reducen 10 % (nota de la Fig. B.6.5-8A).")
        else:
            fig = "B.6.5-" + b6.figura_cubierta(s.pendiente_deg)
            alero = sup.tipo == "alero"
            gcp_neg = b6.gcp_cubierta(sup.zona, sup.area_efectiva_m2, s.pendiente_deg, "-", alero=alero)
            gcp_pos = None if alero else b6.gcp_cubierta(sup.zona, sup.area_efectiva_m2, s.pendiente_deg, "+")
            if alero:
                adv.append("Errata de la NSR-10: en la Fig. B.6.5-8B el GCp del alero se imprime con signo +; es "
                           "succión (−), como en las Figs. 8C y 8D.")
        en_borde = sup.area_efectiva_m2 <= 1.0 or sup.area_efectiva_m2 >= (50.0 if sup.tipo == "muro" else 10.0)
        if en_borde:
            adv.append("Área en un tramo plano de la figura (fuera de los quiebres dibujados): GCp constante.")
        _, p_min = b6.presiones_netas(qh, gcp_neg, gcpi)
        valor = {"succion_neta_pa": round(p_min, 1), "gcp_succion": round(gcp_neg, 3), "gcpi": gcpi}
        p_max = None
        if gcp_pos is not None:
            p_max, _ = b6.presiones_netas(qh, gcp_pos, gcpi)
            valor |= {"presion_neta_pa": round(p_max, 1), "gcp_presion": round(gcp_pos, 3)}
        # L2c-01 (#559): B.6.1.3.2 fija una presión neta mínima de 0,40 kN/m² en cualquier dirección normal a la superficie.
        # Se conservan las presiones calculadas y se publican las de diseño, ya con el mínimo aplicado antes de redondear.
        succion_diseno = min(p_min, -P_MINIMA_COMPONENTES_PA)
        presion_diseno = max(p_max if p_max is not None else 0.0, P_MINIMA_COMPONENTES_PA)
        valor |= {"succion_diseno_pa": round(succion_diseno, 1), "presion_diseno_pa": round(presion_diseno, 1),
                  "gobierna_minimo_succion": bool(p_min > -P_MINIMA_COMPONENTES_PA),
                  "gobierna_minimo_presion": bool(p_max is None or p_max < P_MINIMA_COMPONENTES_PA)}
        if valor["gobierna_minimo_succion"] or valor["gobierna_minimo_presion"]:
            adv.append("Gobierna el mínimo de B.6.1.3.2: presión neta de diseño de 0,40 kN/m² (400 Pa) en cualquier dirección "
                       "normal a la superficie; las presiones calculadas quedan en succion_neta_pa y presion_neta_pa.")
        out[f"superficie_{k}_{sup.tipo}_zona_{sup.zona}"] = ResultadoMotor(
            valor=valor, unidad_si="Pa",
            ecuacion="p = qh·(GCp − (±GCpi)) (NSR-10 B.6.5.12, componentes y revestimientos); se reportan la combinación más positiva y la más negativa; diseño: |p| ≥ 400 Pa (B.6.1.3.2)",
            referencia_normativa=f"{_REF}; GCp de la Fig. {fig}; GCpi de la Fig. B.6.5-2",
            supuestos=base + [f"{sup.tipo}, zona {sup.zona}, A = {sup.area_efectiva_m2:g} m², θ = {s.pendiente_deg:g}°",
                              f"cerramiento {s.cerramiento}: GCpi = ±{gcpi}",
                              "cubierta a dos aguas de edificio bajo; viento perpendicular a la cumbrera"],
            en_borde_dominio=bool(en_borde), advertencias=adv)
    return out
