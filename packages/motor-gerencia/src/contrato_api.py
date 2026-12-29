"""Salida con contrato uniforme de motor-gerencia (#357).

Se agrega a la respuesta de /gerencia/evm/snapshot como campo `resultados`, sin quitar los campos de siempre. Un
índice sin definir (p. ej. CPI con costo real cero) sale como null con advertencia, no como 0.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .models import Snapshot  # noqa: E402

_REF = "PMI, Practice Standard for Earned Value Management (gestión del valor ganado)"
_EAC = {"cpi": "EAC = BAC / CPI", "bac": "EAC = AC + (BAC − EV)", "composite": "EAC = AC + (BAC − EV) / (CPI·SPI)"}


def _o_none(x: float, definido: bool) -> Optional[float]:
    return round(x, 4) if definido else None


def resultados_con_contrato(s: Snapshot) -> dict[str, ResultadoMotor]:
    base = [f"periodo {s.period}", f"BAC = {s.bac:g}; PV = {s.pv:g}; EV = {s.ev:g}; AC = {s.ac:g} (misma moneda)"]
    adv = []
    if not s.ac:
        adv.append("AC = 0: CPI y EAC por CPI no están definidos.")
    if not s.pv:
        adv.append("PV = 0: SPI no está definido.")
    if s.tcpi is None:
        adv.append("BAC ≤ AC: TCPI no está definido (el presupuesto ya se gastó)."
                   + (" Falta trabajo por ejecutar: terminarlo exige más presupuesto." if s.ev < s.bac else ""))
    eac = s.eac_o_none
    return {
        "indices": ResultadoMotor(
            valor={"cpi": _o_none(s.cpi, bool(s.ac)), "spi": _o_none(s.spi, bool(s.pv)),
                   "tcpi": _o_none(s.tcpi, s.tcpi is not None)},
            unidad_si="adimensional", ecuacion="CPI = EV/AC; SPI = EV/PV; TCPI = (BAC − EV)/(BAC − AC)",
            referencia_normativa=_REF, supuestos=base, en_borde_dominio=bool(adv), advertencias=adv),
        "variaciones": ResultadoMotor(
            valor={"sv": round(s.sv, 2), "cv": round(s.cv, 2)}, unidad_si="moneda del proyecto",
            ecuacion="SV = EV − PV; CV = EV − AC", referencia_normativa=_REF, supuestos=base, en_borde_dominio=False),
        "eac": ResultadoMotor(
            valor=round(eac, 2) if eac is not None else None, unidad_si="moneda del proyecto",
            ecuacion=_EAC[s.eac_method], referencia_normativa=_REF,
            supuestos=base + [f"método {s.eac_method}"], en_borde_dominio=eac is None,
            advertencias=(["EAC indefinido con estos datos."] if eac is None else [])
            + ["El EAC es una proyección: supone que el desempeño medido se mantiene."]),
        "indices_propios": ResultadoMotor(
            valor={"qpi": round(s.qpi, 4), "ppi": round(s.ppi, 4) if s.ppi is not None else None},
            unidad_si="adimensional",
            ecuacion="QPI = calidad %/100; PPI = CPI · (recursos planeados / recursos reales)",
            referencia_normativa="Índices propios de StructAI, fuera del estándar del PMI", supuestos=base,
            en_borde_dominio=s.ppi is None,
            advertencias=["QPI y PPI no son índices del valor ganado del PMI: no los compare con otros reportes."]
            + ([s.ppi_motivo] if s.ppi_motivo else [])),
    }
