"""Salida con contrato uniforme de motor-apu (#357).

Se agrega a la respuesta de /apu/calculate y /apu/calculate-dinamico como campo `resultados`, sin quitar los campos de
siempre.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .catalogue import P  # noqa: E402
from .engine import MotorAPU  # noqa: E402
from .models import APUResult  # noqa: E402


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ValorCostoDirecto(_Valor):
    materiales_cop: float
    mano_obra_cop: float
    equipo_cop: float
    total_cop: float


class ValorPrecioUnitario(_Valor):
    pu_cop: float
    p05_cop: Optional[float]
    p95_cop: Optional[float]


class ResultadoCostoDirecto(ResultadoMotor):
    valor: ValorCostoDirecto


class ResultadoPrecioUnitario(ResultadoMotor):
    valor: ValorPrecioUnitario


class ResultadosAPU(_Valor):
    costo_directo: ResultadoCostoDirecto
    precio_unitario: ResultadoPrecioUnitario


# #751: P05–P95 es la banda central del 90 % de la distribución simulada del PU, no un intervalo de confianza.
NOTA_BANDA_P05_P95 = (
    "P05–P95: intervalo central que cubre el 90 % de la distribución simulada del PU (Monte Carlo, N = {n}, semilla 42; las líneas "
    "con el mismo código comparten la variación del precio y los materiales distintos varían por separado). No es un "
    "intervalo de confianza: refleja solo las variaciones supuestas de rendimientos, precios y cantidades (normales, "
    "independientes salvo lo dicho, con COV por defecto que son hipótesis, no calibradas con datos de obra) y no incluye la "
    "incertidumbre de esas distribuciones. Error de Monte Carlo de la media ≈ σ/√N = {emc:,.0f} COP."
)

_SIN_FUENTE = len(json.loads((Path(__file__).resolve().parents[1] / "data" / "precios_fuentes.json").read_text(encoding="utf8"))["pendientes"])
_ADV_CATALOGO = [f"Jornales con el salario mínimo de 2027; {_SIN_FUENTE} de los {len(P)} precios de insumos siguen sin fuente de 2026.",
                 "Los precios son del catálogo de Barranquilla; otras ciudades requieren ajuste (docs/motores.json).",
                 "El ítem «Cemento Gris» del catálogo mezcla unidades (#105)."]


def _nota_banda(r: APUResult) -> str:
    if r.pu_std is None:
        return "Sin simulación Monte Carlo: la banda P05–P95 no se calculó (null); no significa que la incertidumbre sea nula."
    n = MotorAPU.N_SIMULATIONS
    return NOTA_BANDA_P05_P95.format(n=n, emc=r.pu_std / n ** 0.5)


def resultados_con_contrato(r: APUResult, cantidad: float) -> ResultadosAPU:
    unidad = r.unidad.value if hasattr(r.unidad, "value") else str(r.unidad)
    ref = f"{r.fuente_precios} ({r.ciudad})" + (f"; {r.norma_ref}" if r.norma_ref else "")
    base = [f"actividad {r.actividad_id}: {r.descripcion}", f"unidad {unidad}; cantidad {cantidad:g}",
            f"precios {r.fuente_precios}, {r.ciudad}" + (f", fecha {r.fecha}" if r.fecha else "")]
    a = r.aiu
    aiu_txt = f"A = {a.administracion:.0%}, I = {a.imprevistos:.0%}, U = {a.utilidad:.0%}"
    simulado = r.pu_p05 is not None and r.pu_p95 is not None
    ic_ancho = (r.pu_p95 - r.pu_p05) / r.precio_unitario if simulado and r.precio_unitario > 0 else 0.0
    banda = "; banda P05–P95 de la distribución simulada (Monte Carlo)" if simulado else ""
    return ResultadosAPU(
        costo_directo=ResultadoCostoDirecto(
            valor=ValorCostoDirecto(materiales_cop=round(r.costo_materiales * cantidad, 2),
                                    mano_obra_cop=round(r.costo_mano_obra * cantidad, 2),
                                    equipo_cop=round(r.costo_equipo * cantidad, 2),
                                    total_cop=round(r.costo_directo * cantidad, 2)),
            unidad_si="COP", ecuacion="CD = (materiales + mano de obra + equipo) × cantidad",
            referencia_normativa=ref, supuestos=base, en_borde_dominio=False, advertencias=list(_ADV_CATALOGO)),
        precio_unitario=ResultadoPrecioUnitario(
            valor=ValorPrecioUnitario(pu_cop=round(r.precio_unitario, 2), p05_cop=round(r.pu_p05, 2) if simulado else None,
                                      p95_cop=round(r.pu_p95, 2) if simulado else None),
            unidad_si=f"COP/{unidad}", ecuacion=f"PU = CD unitario × (1 + A + I + U); {aiu_txt}{banda}",
            referencia_normativa=ref, supuestos=base + [f"AIU aplicado: {aiu_txt}", _nota_banda(r)],
            en_borde_dominio=ic_ancho > 0.5,
            advertencias=list(_ADV_CATALOGO) + ["El AIU real depende del contrato: confirme el aplicado."]
            + (["El intervalo P05–P95 supera el 50 % del PU: el precio es muy incierto."] if ic_ancho > 0.5 else [])),
    )
