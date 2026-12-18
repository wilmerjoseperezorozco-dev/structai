"""Pórtico plano por rigidez directa con contrato uniforme (`contrato_motor.ResultadoMotor`)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.equilibrio import EquilibrioGlobal2D, equilibrio_2d  # noqa: E402

from .portico import Caso, Elemento, Nodo, Portico  # noqa: E402

_COND_BORDE = 1e10           # el solver rechaza > 1e14; entre ambos el resultado pierde ≥ 10 cifras
_PUNTOS_DIAGRAMA = 41


class ElementoIn(BaseModel):
    i: int = Field(..., ge=0)
    j: int = Field(..., ge=0)
    E: float = Field(..., gt=0, description="kN/m²")
    A: float = Field(..., gt=0, description="m²")
    I: float = Field(..., gt=0, description="m⁴")


class CasoIn(BaseModel):
    nombre: str
    nodales: dict[int, tuple[float, float, float]] = Field(default_factory=dict, description="nodo → (fx kN, fy kN, mz kN·m)")
    uniformes: dict[int, float] = Field(default_factory=dict, description="elemento horizontal → w kN/m hacia abajo")


class SolicitudPortico(BaseModel):
    nodos: list[tuple[float, float]] = Field(..., min_length=2, description="(x m, y m)")
    elementos: list[ElementoIn] = Field(..., min_length=1)
    apoyos: dict[int, tuple[bool, bool, bool]] = Field(..., description="nodo → (ux, uy, rz) restringidos")
    casos: list[CasoIn] = Field(..., min_length=1)


class CasoPorticoOut(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    reacciones: dict[str, list[float]] = Field(description="nodo → [Rx kN, Ry kN, Mz kN·m]")
    flecha_max_m: float
    desplazamiento_horizontal_max_m: float
    momento_max_knm: float
    residuo_equilibrio_vertical_kn: float
    equilibrio: EquilibrioGlobal2D = Field(description="ΣFx, ΣFy y ΣM de cargas + reacciones (#1245)")


class ValorPortico(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    casos: dict[str, CasoPorticoOut]
    numero_condicion: float


class ResultadoPortico(ResultadoMotor):
    valor: ValorPortico


def _cargas_aplicadas(modelo: Portico, c: CasoIn) -> list[tuple[float, float, float, float, float]]:
    """Cargas del caso en su punto de aplicación: nodales en el nodo; la uniforme w (hacia abajo) como su resultante
    −w·L en el centro del elemento (equivalente estático exacto para ΣF y ΣM)."""
    out = []
    for k, (fx, fy, mz) in c.nodales.items():
        nd = modelo.nodos[k]
        out.append((nd.x, nd.y, fx, fy, mz))
    for k, w in c.uniformes.items():
        e = modelo.elementos[k]
        a, b = modelo.nodos[e.i], modelo.nodos[e.j]
        out.append(((a.x + b.x) / 2, (a.y + b.y) / 2, 0.0, -w * modelo.longitud(e), 0.0))
    return out


def resolver_portico_contrato(s: SolicitudPortico) -> ResultadoPortico:
    n = len(s.nodos)
    for e in s.elementos:
        if e.i >= n or e.j >= n:
            raise ValueError("Un elemento referencia un nodo inexistente")
    for c in s.casos:
        for k in c.nodales:
            if not 0 <= k < n:
                raise ValueError(f"Caso {c.nombre}: carga en el nodo inexistente {k}")
        for k in c.uniformes:
            if not 0 <= k < len(s.elementos):
                raise ValueError(f"Caso {c.nombre}: carga uniforme en el elemento inexistente {k}")
    modelo = Portico([Nodo(x, y) for x, y in s.nodos], [Elemento(e.i, e.j, e.E, e.A, e.I) for e in s.elementos], s.apoyos)
    lib = modelo._libres
    cond = float(np.linalg.cond(modelo._K[np.ix_(lib, lib)])) if lib.size else 1.0
    casos: dict[str, CasoPorticoOut] = {}
    for c in s.casos:
        r = modelo.resolver(Caso(c.nombre, c.nodales, c.uniformes))
        m_max = 0.0
        for idx, el in enumerate(modelo.elementos):
            xs = np.linspace(0.0, modelo.longitud(el), _PUNTOS_DIAGRAMA)
            m_max = max(m_max, float(np.max(np.abs(modelo.diagrama(r, idx, xs)["M"]))))
        carga_y = sum(f[1] for f in c.nodales.values()) - sum(
            w * modelo.longitud(modelo.elementos[k]) for k, w in c.uniformes.items())
        reac_y = sum(v[1] for v in r.reacciones.values())
        eq = equilibrio_2d(_cargas_aplicadas(modelo, c),
                           [(modelo.nodos[k].x, modelo.nodos[k].y, *v) for k, v in r.reacciones.items()])
        if not eq.cierra:   # #1245: un análisis que no equilibra sus cargas no se entrega
            raise ValueError(f"Abstención: el equilibrio global del caso {c.nombre} no cierra (residuo relativo "
                             f"{eq.residuo_relativo:.2e} > {eq.tolerancia_relativa:.0e}; ΣFx = {eq.suma_fx_kn:.4g} kN, "
                             f"ΣFy = {eq.suma_fy_kn:.4g} kN, ΣM = {eq.suma_m_knm:.4g} kN·m). Revise apoyos y cargas.")
        casos[c.nombre] = CasoPorticoOut(
            reacciones={str(k): list(v) for k, v in r.reacciones.items()},
            flecha_max_m=float(np.max(np.abs(r.u[:, 1]))),
            desplazamiento_horizontal_max_m=float(np.max(np.abs(r.u[:, 0]))),
            momento_max_knm=m_max, residuo_equilibrio_vertical_kn=float(reac_y + carga_y), equilibrio=eq)
    return ResultadoPortico(
        valor=ValorPortico(casos=casos, numero_condicion=cond),
        unidad_si="reacciones en kN y kN·m; desplazamientos en m; momentos en kN·m",
        ecuacion="Rigidez directa K·u = F con elementos viga-columna de Euler-Bernoulli (3 gdl/nodo); reacciones R = K·u − F; "
                 "verificación independiente ΣFx = ΣFy = ΣM₀ = 0 de cargas + reacciones",
        referencia_normativa="Método matricial de rigidez directa (análisis estructural lineal); combinaciones de carga según NSR-10 B.2 las define el llamador",
        supuestos=["Elementos prismáticos, material lineal, sin segundo orden ni deformación por cortante.",
                   "Cargas uniformes solo sobre elementos horizontales.",
                   "Los efectos de agrietamiento se representan reduciendo I desde fuera.",
                   "El equilibrio se toma respecto al origen global; la uniforme entra como su resultante en el centro."],
        en_borde_dominio=bool(cond > _COND_BORDE),
    )
