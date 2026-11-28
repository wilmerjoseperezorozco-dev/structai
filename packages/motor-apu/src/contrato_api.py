"""Salida con contrato uniforme de motor-apu (#357).

Se agrega a la respuesta de /apu/calculate y /apu/calculate-dinamico como campo `resultados`, sin quitar los campos de
siempre.
"""
from __future__ import annotations

import sys
from pathlib import Path

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .models import APUResult  # noqa: E402

_ADV_CATALOGO = ["Los precios son del catálogo de Barranquilla; otras ciudades requieren ajuste (docs/motores.json).",
                 "El ítem «Cemento Gris» del catálogo mezcla unidades (#105)."]


def resultados_con_contrato(r: APUResult, cantidad: float) -> dict[str, ResultadoMotor]:
    unidad = r.unidad.value if hasattr(r.unidad, "value") else str(r.unidad)
    ref = f"{r.fuente_precios} ({r.ciudad})" + (f"; {r.norma_ref}" if r.norma_ref else "")
    base = [f"actividad {r.actividad_id}: {r.descripcion}", f"unidad {unidad}; cantidad {cantidad:g}",
            f"precios {r.fuente_precios}, {r.ciudad}" + (f", fecha {r.fecha}" if r.fecha else "")]
    a = r.aiu
    aiu_txt = f"A = {a.administracion:.0%}, I = {a.imprevistos:.0%}, U = {a.utilidad:.0%}"
    ic_ancho = (r.pu_p95 - r.pu_p05) / r.precio_unitario if r.precio_unitario > 0 else 0.0
    return {
        "costo_directo": ResultadoMotor(
            valor={"materiales_cop": round(r.costo_materiales * cantidad, 2),
                   "mano_obra_cop": round(r.costo_mano_obra * cantidad, 2),
                   "equipo_cop": round(r.costo_equipo * cantidad, 2),
                   "total_cop": round(r.costo_directo * cantidad, 2)},
            unidad_si="COP", ecuacion="CD = (materiales + mano de obra + equipo) × cantidad",
            referencia_normativa=ref, supuestos=base, en_borde_dominio=False, advertencias=list(_ADV_CATALOGO)),
        "precio_unitario": ResultadoMotor(
            valor={"pu_cop": round(r.precio_unitario, 2), "p05_cop": round(r.pu_p05, 2), "p95_cop": round(r.pu_p95, 2)},
            unidad_si=f"COP/{unidad}", ecuacion=f"PU = CD unitario × (1 + A + I + U); {aiu_txt}; IC90 por Monte Carlo",
            referencia_normativa=ref, supuestos=base + [f"AIU por defecto del motor: {aiu_txt}"],
            en_borde_dominio=ic_ancho > 0.5,
            advertencias=list(_ADV_CATALOGO) + ["El AIU real depende del contrato; el del motor es un valor por defecto."]
            + (["El intervalo P05–P95 supera el 50 % del PU: el precio es muy incierto."] if ic_ancho > 0.5 else [])),
    }
