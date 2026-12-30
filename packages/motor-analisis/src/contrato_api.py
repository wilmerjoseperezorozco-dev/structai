"""Pórtico plano por rigidez directa con contrato uniforme (`contrato_motor.ResultadoMotor`)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.equilibrio import EquilibrioGlobal2D, equilibrio_2d  # noqa: E402

from .portico import Caso, Elemento, Nodo, Portico  # noqa: E402

_COND_BORDE = 1e10           # el solver rechaza > 1e14; entre ambos el resultado pierde ≥ 10 cifras
NODOS_MAX = 800              # rigidez densa: el tiempo crece con el cubo de los nodos
ELEMENTOS_MAX = 1600
CASOS_MAX = 50
VALORES_DIAGRAMA_MAX = 100_000   # elementos × casos × puntos


class ElementoIn(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    i: int = Field(..., ge=0)
    j: int = Field(..., ge=0)
    E: float = Field(..., gt=0, description="kN/m²")
    A: float = Field(..., gt=0, description="m²")
    I: float = Field(..., gt=0, description="m⁴")
    rotula_i: bool = Field(False, description="Extremo i articulado (momento nulo): rótula o barra biarticulada")
    rotula_j: bool = Field(False, description="Extremo j articulado (momento nulo)")


class CasoIn(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    nodales: dict[int, tuple[float, float, float]] = Field(default_factory=dict, description="nodo → (fx kN, fy kN, mz kN·m)")
    uniformes: dict[int, float] = Field(default_factory=dict, description="elemento horizontal → w kN/m hacia abajo")


class SolicitudPortico(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nodos: list[tuple[float, float]] = Field(..., min_length=2, max_length=NODOS_MAX, description="(x m, y m)")
    elementos: list[ElementoIn] = Field(..., min_length=1, max_length=ELEMENTOS_MAX)
    apoyos: dict[int, tuple[bool, bool, bool]] = Field(..., description="nodo → (ux, uy, rz) restringidos")
    casos: list[CasoIn] = Field(..., min_length=1, max_length=CASOS_MAX)
    diagramas: bool = Field(False, description="Entregar N, V, M y deformada de cada elemento con sus puntos notables")
    puntos_diagrama: int = Field(21, ge=3, le=201, description="Puntos por elemento en los diagramas")

    @field_validator("casos")
    @classmethod
    def _nombres_unicos(cls, v):
        repetidos = sorted({c.nombre for c in v if sum(x.nombre == c.nombre for x in v) > 1})
        if repetidos:                                             # #772: el segundo borraba en silencio el resultado del primero
            raise ValueError(f"nombres de caso repetidos: {repetidos}; cada caso necesita un nombre propio")
        return v

    @model_validator(mode="after")
    def _tamano_de_los_diagramas(self):
        n = len(self.elementos) * len(self.casos) * self.puntos_diagrama
        if self.diagramas and n > VALORES_DIAGRAMA_MAX:
            raise ValueError(f"Los diagramas pedidos suman {n} puntos y el máximo es {VALORES_DIAGRAMA_MAX}: reduzca "
                             "puntos_diagrama, los casos o los elementos")
        return self


class DiagramaElementoPortico(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    elemento: int
    longitud_m: float
    x_m: list[float] = Field(description="Abscisa local desde el nudo i")
    n_kn: list[float] = Field(description="Axial, + tracción")
    v_kn: list[float]
    m_knm: list[float] = Field(description="Momento, + tracción en la fibra inferior local")
    deformada_m: list[float] = Field(description="Desplazamiento transversal local v(x)")
    x_momento_max_m: float
    momento_max_knm: float = Field(description="Momento de mayor valor absoluto, con su signo")
    x_cortante_cero_m: list[float]
    x_inflexion_m: list[float] = Field(description="Puntos de inflexión (M = 0 con cambio de signo)")


class CasoPorticoOut(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    reacciones: dict[str, list[float]] = Field(description="nodo → [Rx kN, Ry kN, Mz kN·m]")
    flecha_max_m: float = Field(description="Mayor desplazamiento vertical, en nudos o dentro de los tramos (#1240)")
    desplazamiento_horizontal_max_m: float
    momento_max_knm: float
    residuo_equilibrio_vertical_kn: float
    equilibrio: EquilibrioGlobal2D = Field(description="ΣFx, ΣFy y ΣM de cargas + reacciones (#1245)")
    diagramas: Optional[list[DiagramaElementoPortico]] = None


class ValorPortico(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    casos: dict[str, CasoPorticoOut]
    numero_condicion: float
    nudos_giro_liberado: list[int] = Field(default_factory=list,
                                           description="Nudos con todas las barras articuladas: su giro no entra al sistema")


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
    modelo = Portico([Nodo(x, y) for x, y in s.nodos], [Elemento(e.i, e.j, e.E, e.A, e.I, e.rotula_i, e.rotula_j) for e in s.elementos], s.apoyos)
    lib = modelo._libres
    cond = float(np.linalg.cond(modelo._K[np.ix_(lib, lib)])) if lib.size else 1.0
    casos: dict[str, CasoPorticoOut] = {}
    for c in s.casos:
        r = modelo.resolver(Caso(c.nombre, c.nodales, c.uniformes))
        m_max = 0.0
        for idx in range(len(modelo.elementos)):
            m_max = max(m_max, abs(float(modelo.puntos_notables(r, idx)["m_max"][1])))        # extremo exacto (#1240)
        carga_y = sum(f[1] for f in c.nodales.values()) - sum(
            w * modelo.longitud(modelo.elementos[k]) for k, w in c.uniformes.items())
        reac_y = sum(v[1] for v in r.reacciones.values())
        eq = equilibrio_2d(_cargas_aplicadas(modelo, c),
                           [(modelo.nodos[k].x, modelo.nodos[k].y, *v) for k, v in r.reacciones.items()])
        if not eq.cierra:   # #1245: un análisis que no equilibra sus cargas no se entrega
            raise ValueError(f"Abstención: el equilibrio global del caso {c.nombre} no cierra (residuo relativo "
                             f"{eq.residuo_relativo:.2e} > {eq.tolerancia_relativa:.0e}; ΣFx = {eq.suma_fx_kn:.4g} kN, "
                             f"ΣFy = {eq.suma_fy_kn:.4g} kN, ΣM = {eq.suma_m_knm:.4g} kN·m). Revise apoyos y cargas.")
        diags = None
        if s.diagramas:
            diags = []
            for idx, el in enumerate(modelo.elementos):
                L = modelo.longitud(el)
                xs = np.linspace(0.0, L, s.puntos_diagrama)
                d, pn = modelo.diagrama(r, idx, xs), modelo.puntos_notables(r, idx)
                diags.append(DiagramaElementoPortico(
                    elemento=idx, longitud_m=L, x_m=xs.tolist(), n_kn=d["N"].tolist(), v_kn=d["V"].tolist(),
                    m_knm=d["M"].tolist(), deformada_m=modelo.deformada(r, idx, xs).tolist(),
                    x_momento_max_m=float(pn["m_max"][0]), momento_max_knm=float(pn["m_max"][1]),
                    x_cortante_cero_m=[float(x) for x in pn["v_cero"]], x_inflexion_m=pn["inflexion"]))
        casos[c.nombre] = CasoPorticoOut(diagramas=diags, 
            reacciones={str(k): list(v) for k, v in r.reacciones.items()},
            flecha_max_m=modelo.flecha_vertical_max(r),
            desplazamiento_horizontal_max_m=float(np.max(np.abs(r.u[:, 0]))),
            momento_max_knm=m_max, residuo_equilibrio_vertical_kn=float(reac_y + carga_y), equilibrio=eq)
    return ResultadoPortico(
        valor=ValorPortico(casos=casos, numero_condicion=cond, nudos_giro_liberado=modelo.giro_liberado),
        unidad_si="reacciones en kN y kN·m; desplazamientos en m; momentos en kN·m",
        ecuacion="Rigidez directa K·u = F con elementos viga-columna de Euler-Bernoulli (3 gdl/nodo); reacciones R = K·u − F; "
                 "verificación independiente ΣFx = ΣFy = ΣM₀ = 0 de cargas + reacciones",
        referencia_normativa="Método matricial de rigidez directa (análisis estructural lineal); combinaciones de carga según NSR-10 B.2 las define el llamador",
        supuestos=["Elementos prismáticos, material lineal, sin segundo orden ni deformación por cortante.",
                   "Cargas uniformes solo sobre elementos horizontales.",
                   "Rótulas de extremo por condensación estática (momento nulo en el extremo liberado); una estructura "
                   "que con ellas se vuelve mecanismo se rechaza por matriz singular.",
                   "Los efectos de agrietamiento se representan reduciendo I desde fuera.",
                   "El equilibrio se toma respecto al origen global; la uniforme entra como su resultante en el centro."],
        en_borde_dominio=bool(cond > _COND_BORDE),
    )
