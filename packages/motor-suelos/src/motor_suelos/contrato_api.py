"""Contrato HTTP de motor-suelos (#1243 F1): ResultadoMotor con valor tipado. Lo consume apps/api/routers/suelos.py."""
from __future__ import annotations

import sys
from pathlib import Path

from .fases import EntradaFases, ResultadoFases, resolver_fases
from .perfil import ResultadoPerfil, SolicitudPerfil, resolver_perfil

_RUTA = str(Path(__file__).resolve().parents[3] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

_REF = "Mecánica de suelos elemental (Terzaghi, Peck & Mesri, Soil Mechanics in Engineering Practice, 3.ª ed.); sin norma"


class ResultadoFasesMotor(ResultadoMotor):
    valor: ResultadoFases


class ResultadoPerfilMotor(ResultadoMotor):
    valor: ResultadoPerfil


def fases_contrato(s: EntradaFases) -> ResultadoFasesMotor:
    v = resolver_fases(s)
    adv = []
    if not 2.4 <= s.gravedad_especifica_solidos <= 3.0:
        adv.append(f"Gs = {s.gravedad_especifica_solidos:g} fuera de 2,4–3,0 (minerales comunes): verifique el ensayo o "
                   "si hay materia orgánica o minerales pesados.")
    return ResultadoFasesMotor(valor=v, unidad_si="pesos unitarios en kN/m³, volúmenes en m³, pesos en kN",
                               ecuacion="; ".join(v.ecuaciones), referencia_normativa=_REF, supuestos=list(v.supuestos),
                               en_borde_dominio=False, advertencias=adv)


def perfil_contrato(s: SolicitudPerfil) -> ResultadoPerfilMotor:
    v = resolver_perfil(s)
    return ResultadoPerfilMotor(valor=v, unidad_si="esfuerzos en kPa (kN/m²), profundidades en m",
                                ecuacion="σv = q₀ + ∫γ dz; u = γw·max(z − zw, 0); σ′ = σv − u",
                                referencia_normativa=_REF, supuestos=list(v.supuestos), en_borde_dominio=False,
                                advertencias=["Condición hidrostática sin flujo ni capilaridad: con filtración, u no es "
                                              "γw(z − zw)."])
