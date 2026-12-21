"""Contrato de trabajo virtual, Castigliano y método de las fuerzas sobre el pórtico plano (#1240 F2)."""
from __future__ import annotations

from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .contrato_api import CasoIn, ElementoIn, ResultadoMotor
from .energia import Deformacion, grado_hiperestaticidad, metodo_fuerzas, trabajo_virtual
from .portico import Caso, Elemento, Nodo, Portico

Coord = Annotated[float, Field(ge=-1e4, le=1e4)]
GRADO_MAX_FUERZAS = 6          # «grado bajo» del alcance de #1240: más allá, rigidez directa


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class DeformacionIn(_Entrada):
    elemento: int = Field(..., ge=0)
    alfa_por_c: Optional[float] = Field(None, gt=0, le=1e-3, description="Coeficiente de dilatación (1/°C); obligatorio "
                                                                         "con temperatura (acero y concreto ≈ 1,0–1,2·10⁻⁵)")
    delta_t_uniforme_c: float = Field(0.0, ge=-200, le=200, description="Cambio uniforme de temperatura (°C)")
    delta_t_gradiente_c: float = Field(0.0, ge=-200, le=200, description="T inferior − T superior (cara −y local) (°C)")
    peralte_m: Optional[float] = Field(None, gt=0, le=10, description="Obligatorio con gradiente")
    error_fabricacion_m: float = Field(0.0, ge=-1, le=1, description="Barra más larga (+) o más corta (−) que lo previsto")

    @model_validator(mode="after")
    def _datos(self):
        if (self.delta_t_uniforme_c or self.delta_t_gradiente_c) and self.alfa_por_c is None:
            raise ValueError(f"Elemento {self.elemento}: con temperatura declare alfa_por_c")
        if self.delta_t_gradiente_c and self.peralte_m is None:
            raise ValueError(f"Elemento {self.elemento}: con gradiente declare peralte_m")
        return self

    def interna(self) -> Deformacion:
        return Deformacion(alfa=self.alfa_por_c or 0.0, dt_uniforme=self.delta_t_uniforme_c,
                           dt_gradiente=self.delta_t_gradiente_c, peralte=self.peralte_m or 1.0,
                           error=self.error_fabricacion_m)


class _Estructura(_Entrada):
    nodos: List[tuple[Coord, Coord]] = Field(..., min_length=2, max_length=300, description="(x m, y m)")
    elementos: List[ElementoIn] = Field(..., min_length=1, max_length=600)
    apoyos: dict[int, tuple[bool, bool, bool]]
    caso: CasoIn
    deformaciones: List[DeformacionIn] = Field(default_factory=list, max_length=600)


class Desplazamiento(_Entrada):
    nudo: int = Field(..., ge=0)
    gdl: Literal["ux", "uy", "rz"]


class SolicitudTrabajoVirtual(_Estructura):
    objetivo: Desplazamiento


class SolicitudMetodoFuerzas(_Estructura):
    redundantes: List[Desplazamiento] = Field(..., min_length=1, max_length=GRADO_MAX_FUERZAS,
                                              description="Reacciones de apoyo que se liberan (nudo y dirección)")


class AporteElemento(_Salida):
    elemento: int
    flexion: float = Field(description="∫ m·M/EI dx")
    axial: float = Field(description="n·N·L/EA")
    temperatura: float = Field(description="∫ m·κ_T dx + n·α·ΔT·L")
    fabricacion: float = Field(description="n·e")


class ValorTrabajoVirtual(_Salida):
    desplazamiento: float = Field(description="m (ux, uy) o rad (rz); positivo en el sentido de +x, +y o antihorario")
    unidad: Literal["m", "rad"]
    aportes: List[AporteElemento]
    rigidez_directa: float
    castigliano: Optional[float] = Field(description="∂U/∂P; null con temperatura o errores de fabricación")
    residuo_rigidez: float
    residuo_castigliano: Optional[float]
    grado_hiperestaticidad: int
    pasos: List[str]


class ResultadoTrabajoVirtual(ResultadoMotor):
    valor: ValorTrabajoVirtual


class Redundante(_Salida):
    nudo: int
    gdl: Literal["ux", "uy", "rz"]
    metodo_fuerzas: float = Field(description="kN o kN·m")
    rigidez_directa: float


class ValorMetodoFuerzas(_Salida):
    grado_hiperestaticidad: int
    flexibilidad: List[List[float]] = Field(description="δij = Σ ∫ mi·mj/EI + ni·nj·L/EA")
    desplazamientos_primaria: List[float] = Field(description="Δi0 de la estructura primaria con las cargas")
    redundantes: List[Redundante]
    momentos_extremo_knm: List[List[float]] = Field(description="[Mi, Mj] por elemento, ejes locales, antihorario +")
    residuo_relativo: float
    pasos: List[str]


class ResultadoMetodoFuerzas(ResultadoMotor):
    valor: ValorMetodoFuerzas


def _modelo(s: _Estructura) -> tuple[Portico, Caso, dict[int, Deformacion]]:
    n = len(s.nodos)
    for e in s.elementos:
        if e.i >= n or e.j >= n:
            raise ValueError("Un elemento referencia un nodo inexistente")
    if any(not 0 <= k < n for k in list(s.caso.nodales) + list(s.apoyos)):
        raise ValueError("Carga o apoyo en un nodo inexistente")
    if any(not 0 <= k < len(s.elementos) for k in list(s.caso.uniformes) + [d.elemento for d in s.deformaciones]):
        raise ValueError("Carga uniforme o deformación en un elemento inexistente")
    if len({d.elemento for d in s.deformaciones}) != len(s.deformaciones):
        raise ValueError("Dos deformaciones para el mismo elemento")
    modelo = Portico([Nodo(x, y) for x, y in s.nodos],
                     [Elemento(e.i, e.j, e.E, e.A, e.I, e.rotula_i, e.rotula_j) for e in s.elementos], s.apoyos)
    return modelo, Caso(s.caso.nombre, s.caso.nodales, s.caso.uniformes), {d.elemento: d.interna() for d in s.deformaciones}


_SUP = ["Elementos prismáticos de Euler-Bernoulli, material lineal y primer orden; sin deformación por cortante.",
        "Cargas uniformes solo sobre elementos horizontales; rótulas de extremo por condensación."]


def trabajo_virtual_contrato(s: SolicitudTrabajoVirtual) -> ResultadoTrabajoVirtual:
    modelo, caso, deform = _modelo(s)
    o = s.objetivo
    r = trabajo_virtual(modelo, caso, o.nudo, o.gdl, deform)
    g = grado_hiperestaticidad(modelo)
    u = "rad" if o.gdl == "rz" else "m"
    carga = "un par unitario" if o.gdl == "rz" else f"una fuerza unitaria en {o.gdl[1]}"
    pasos = [f"Estado real: rigidez directa con las cargas" + (" y las deformaciones impuestas (f0 = −k·d)" if deform else "")
             + f"; estructura de grado {g}.",
             f"Estado virtual: {carga} en el nudo {o.nudo}; m(x) y n en cada elemento.",
             "Δ = Σ ∫ m·(M/EI + κ_T) dx + Σ n·(N·L/EA + α·ΔT·L + e), con Gauss–Legendre de 3 puntos por elemento.",
             f"Δ = {r['delta']:.6g} {u}; por rigidez directa {r['rigidez']:.6g} {u} (residuo {r['residuo_rigidez']:.1e})."]
    if r["castigliano"] is not None:
        pasos.append(f"Castigliano: ∂U/∂P = {r['castigliano']:.6g} {u} (residuo {r['residuo_castigliano']:.1e}).")
    adv = []
    if g > 0:
        adv.append(f"Estructura hiperestática de grado {g}: el estado virtual se resolvió sobre la misma estructura "
                   "(también valdría cualquier primaria isostática, por el teorema de reducción).")
    v = ValorTrabajoVirtual(desplazamiento=r["delta"], unidad=u,
                            aportes=[AporteElemento(**d) for d in r["detalle"]], rigidez_directa=r["rigidez"],
                            castigliano=r["castigliano"], residuo_rigidez=r["residuo_rigidez"],
                            residuo_castigliano=r["residuo_castigliano"], grado_hiperestaticidad=g, pasos=pasos)
    return ResultadoTrabajoVirtual(valor=v, unidad_si="desplazamientos en m, giros en rad, fuerzas en kN",
                                   ecuacion="1·Δ = Σ ∫ m·M/EI dx + Σ n·N·L/EA (+ temperatura y fabricación); Δ = ∂U/∂P",
                                   referencia_normativa="Análisis estructural: principio de los trabajos virtuales y "
                                                        "segundo teorema de Castigliano (épica #1237)",
                                   supuestos=_SUP + ["Temperatura lineal en el peralte; α constante."],
                                   en_borde_dominio=False, advertencias=adv)


def metodo_fuerzas_contrato(s: SolicitudMetodoFuerzas) -> ResultadoMetodoFuerzas:
    modelo, caso, deform = _modelo(s)
    red = [(d.nudo, d.gdl) for d in s.redundantes]
    r = metodo_fuerzas(modelo, caso, red, deform, GRADO_MAX_FUERZAS)
    g = r["grado"]
    pasos = [f"Grado de hiperestaticidad 3m − c + r − 3j + G = {g}; se liberan {', '.join(f'{gd} en {n}' for n, gd in red)}.",
             "Estructura primaria isostática: Δi0 con las cargas y mi, ni con cada redundante unitaria.",
             "Compatibilidad: Σj δij·Xj + Δi0 = 0 (el movimiento liberado es nulo en la estructura real).",
             "X = " + ", ".join(f"{x:.6g}" for x in r["X"]) + "; por rigidez directa: "
             + ", ".join(f"{x:.6g}" for x in r["x_rigidez"]) + f" (residuo {r['residuo']:.1e})."]
    v = ValorMetodoFuerzas(
        grado_hiperestaticidad=g, flexibilidad=[[float(x) for x in fila] for fila in r["d"]],
        desplazamientos_primaria=[float(x) for x in r["d0"]],
        redundantes=[Redundante(nudo=n, gdl=gd, metodo_fuerzas=float(x), rigidez_directa=float(xk))
                     for (n, gd), x, xk in zip(red, r["X"], r["x_rigidez"])],
        momentos_extremo_knm=[[float(f[2]), float(f[5])] for f in r["extremos"]], residuo_relativo=r["residuo"],
        pasos=pasos)
    return ResultadoMetodoFuerzas(valor=v, unidad_si="fuerzas en kN, momentos en kN·m, flexibilidades en m/kN",
                                  ecuacion="δ·X = −Δ0; δij = Σ ∫ mi·mj/EI dx + Σ ni·nj·L/EA",
                                  referencia_normativa="Análisis estructural: método de las fuerzas (flexibilidad) "
                                                       "(épica #1237)",
                                  supuestos=_SUP + ["Redundantes: reacciones de apoyo (sin asentamientos)."],
                                  en_borde_dominio=False, advertencias=[])
