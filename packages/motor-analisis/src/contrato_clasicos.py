"""Contrato de pendiente-deflexión, Cross y líneas de influencia (#1240 F3)."""
from __future__ import annotations

from typing import Annotated, List, Literal, Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import clasicos, influencia
from .contrato_api import CasoIn, ElementoIn, ResultadoMotor
from .portico import Caso, Elemento, Nodo, Portico

Coord = Annotated[float, Field(ge=-1e4, le=1e4)]
ELEMENTOS_MAX_INFLUENCIA = 60


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Modelo(_Entrada):
    nodos: List[tuple[Coord, Coord]] = Field(..., min_length=2, max_length=200, description="(x m, y m)")
    elementos: List[ElementoIn] = Field(..., min_length=1, max_length=200)
    apoyos: dict[int, tuple[bool, bool, bool]]


def _portico(s: _Modelo) -> Portico:
    n = len(s.nodos)
    if any(e.i >= n or e.j >= n for e in s.elementos) or any(not 0 <= k < n for k in s.apoyos):
        raise ValueError("Elemento o apoyo con un nodo inexistente")
    return Portico([Nodo(x, y) for x, y in s.nodos],
                   [Elemento(e.i, e.j, e.E, e.A, e.I, e.rotula_i, e.rotula_j) for e in s.elementos], s.apoyos)


# ───────── Cross y pendiente-deflexión ─────────
class SolicitudCross(_Modelo):
    caso: CasoIn


class FactorDistribucion(_Salida):
    nudo: int
    elemento: int
    extremo: Literal["i", "j"]
    rigidez: float = Field(description="kN·m/rad (4EI/L, o 3EI/L con el otro extremo articulado)")
    factor: float
    transporte: float


class MomentosElemento(_Salida):
    elemento: int
    empotramiento_knm: List[float] = Field(description="[Mi, Mj] de empotramiento perfecto, antihorario +")
    cross_knm: List[float]
    pendiente_deflexion_knm: List[float]
    rigidez_directa_knm: List[float]


class GiroNudo(_Salida):
    nudo: int
    pendiente_deflexion_rad: float
    rigidez_directa_rad: float


class ValorCross(_Salida):
    factores: List[FactorDistribucion]
    momentos: List[MomentosElemento]
    giros: List[GiroNudo]
    ciclos_cross: int
    residuo_cross: float
    residuo_pendiente_deflexion: float
    pasos: List[str]


class ResultadoCross(ResultadoMotor):
    valor: ValorCross


def cross_contrato(s: SolicitudCross) -> ResultadoCross:
    modelo = _portico(s)
    if any(not 0 <= k < len(s.nodos) for k in s.caso.nodales) or any(not 0 <= k < len(s.elementos) for k in s.caso.uniformes):
        raise ValueError("Carga en un nodo o elemento inexistente")
    r = clasicos.resolver(modelo, Caso(s.caso.nombre, s.caso.nodales, s.caso.uniformes))
    momentos = [MomentosElemento(elemento=k, empotramiento_knm=[float(x) for x in r["mep"][k]],
                                 cross_knm=[float(x) for x in r["m_cross"][k]],
                                 pendiente_deflexion_knm=[float(x) for x in r["m_pd"][k]],
                                 rigidez_directa_knm=[float(x) for x in r["m_rigidez"][k]])
                for k in range(len(s.elementos))]
    giros = [GiroNudo(nudo=k, pendiente_deflexion_rad=float(v), rigidez_directa_rad=r["giros_rigidez"][k])
             for k, v in sorted(r["giros"].items())]
    pasos = ["Sin ladeo: con barras inextensibles y los apoyos dados ningún nudo se traslada.",
             "Momentos de empotramiento perfecto por elemento (condensados si hay rótula).",
             "Factores de distribución k/Σk en cada nudo libre de girar; transporte ½ (0 hacia un extremo articulado).",
             f"Cross: {r['ciclos']} ciclos de equilibrar y transportar hasta un desbalance < {clasicos.TOL_CROSS:g}·escala.",
             f"Pendiente-deflexión: K·θ = M_aplicado − ΣMEP con {len(giros)} giros, solución directa.",
             f"Comparación con la rigidez directa (A × {clasicos.FACTOR_AXIAL:g}): residuo Cross {r['residuo_cross']:.1e}, "
             f"pendiente-deflexión {r['residuo_pd']:.1e}."]
    v = ValorCross(factores=[FactorDistribucion(**f) for f in r["factores"]], momentos=momentos, giros=giros,
                   ciclos_cross=r["ciclos"], residuo_cross=r["residuo_cross"], residuo_pendiente_deflexion=r["residuo_pd"],
                   pasos=pasos)
    return ResultadoCross(valor=v, unidad_si="momentos en kN·m, giros en rad",
                          ecuacion="M = k_ii·θi + k_ij·θj + MEP; ΣM_extremos = M_aplicado en cada nudo; Cross: "
                                   "distribución k/Σk y transporte k_ij/k_ii",
                          referencia_normativa="Análisis estructural clásico: pendiente-deflexión y distribución de "
                                               "momentos de Hardy Cross (épica #1237)",
                          supuestos=["Pórtico sin ladeo y barras axialmente indeformables; Euler-Bernoulli, lineal.",
                                     "Cargas uniformes solo en elementos horizontales; momentos antihorarios positivos "
                                     "sobre el extremo de la barra."],
                          en_borde_dominio=False, advertencias=[])


# ───────── líneas de influencia ─────────
class RespuestaInfluencia(_Entrada):
    tipo: Literal["reaccion", "cortante", "momento"]
    nudo: Optional[int] = Field(None, ge=0, description="Reacción: nudo del apoyo")
    gdl: Optional[Literal["uy", "rz"]] = Field(None, description="Reacción: vertical o momento")
    x_m: Optional[Coord] = Field(None, description="Cortante o momento: abscisa global de la sección")

    @model_validator(mode="after")
    def _datos(self):
        if self.tipo == "reaccion" and (self.nudo is None or self.gdl is None or self.x_m is not None):
            raise ValueError("Una reacción lleva nudo y gdl, sin x_m")
        if self.tipo != "reaccion" and (self.x_m is None or self.nudo is not None or self.gdl is not None):
            raise ValueError("Cortante y momento llevan x_m, sin nudo ni gdl")
        return self


class Eje(_Entrada):
    carga_kn: float = Field(..., gt=0, le=5000)
    distancia_m: float = Field(..., ge=0, le=100, description="Distancia detrás del primer eje")


class SolicitudInfluencia(_Modelo):
    respuestas: List[RespuestaInfluencia] = Field(..., min_length=1, max_length=8)
    puntos_por_elemento: int = Field(10, ge=4, le=40)
    carga_movil: Optional[List[Eje]] = Field(None, min_length=1, max_length=20,
                                             description="Ejes declarados por quien llama (p. ej. el camión CCP-14)")

    @model_validator(mode="after")
    def _ejes(self):
        if len(self.elementos) > ELEMENTOS_MAX_INFLUENCIA:
            raise ValueError(f"Las líneas de influencia admiten hasta {ELEMENTOS_MAX_INFLUENCIA} elementos (cada punto "
                             "de la malla resuelve la viga completa)")
        if self.carga_movil and min(e.distancia_m for e in self.carga_movil) != 0:
            raise ValueError("El primer eje va en distancia_m = 0")
        return self


class EfectoMovil(_Salida):
    maximo: float
    x_primer_eje_maximo_m: float
    minimo: float
    x_primer_eje_minimo_m: float


class LineaInfluencia(_Salida):
    respuesta: RespuestaInfluencia
    x_m: List[float]
    ordenada: List[float] = Field(description="Por carga unitaria hacia abajo (kN/kN o kN·m/kN)")
    maximo: float
    x_maximo_m: float
    minimo: float
    x_minimo_m: float
    area_positiva: float = Field(description="Por trapecios en la malla: × w da el efecto de una carga repartida")
    area_negativa: float
    verificacion: Literal["muller_breslau", "equilibrio_global", "equilibrio_tramo_izquierdo"]
    residuo: float
    carga_movil: Optional[EfectoMovil]


class ValorInfluencia(_Salida):
    lineas: List[LineaInfluencia]
    pasos: List[str]


class ResultadoInfluencia(ResultadoMotor):
    valor: ValorInfluencia


def influencia_contrato(s: SolicitudInfluencia) -> ResultadoInfluencia:
    modelo = _portico(s)
    viga = influencia.Viga(modelo)
    xs0 = influencia.malla(viga, s.puntos_por_elemento)
    nudos_x = sorted({modelo.nodos[k].x for e in modelo.elementos for k in (e.i, e.j)})
    lineas = []
    pasos = ["Carga unitaria hacia abajo en cada punto de la malla: fuerzas de empotramiento de Hermite y rigidez directa."]
    for rq in s.respuestas:
        if rq.tipo == "reaccion":
            if rq.nudo not in modelo.apoyos or not modelo.apoyos[rq.nudo][{"uy": 1, "rz": 2}[rq.gdl]]:
                raise ValueError(f"El nudo {rq.nudo} no tiene restringido {rq.gdl}: no hay reacción")
            f = lambda p, rq=rq: viga.respuesta(p, "reaccion", nudo=rq.nudo, gdl=rq.gdl)  # noqa: E731
        else:
            if not viga.x0 < rq.x_m < viga.x1:
                raise ValueError(f"La sección x = {rq.x_m:g} m debe quedar dentro de la viga")
            if rq.tipo == "cortante" and min(abs(rq.x_m - x) for x in nudos_x) < 1e-9:
                raise ValueError("El cortante en un nudo no está definido (salta): ponga la sección a un lado del nudo")
            f = lambda p, rq=rq: viga.respuesta(p, rq.tipo, x=rq.x_m)  # noqa: E731
        xs = xs0
        if rq.x_m is not None:       # la sección y un punto justo a su izquierda (el cortante salta en ella)
            xs = np.array(sorted(set(xs0.tolist()) | {rq.x_m, max(viga.x0, rq.x_m - 1e-9 * (viga.x1 - viga.x0))}))
        ys = np.array([f(float(x)) for x in xs])
        if rq.tipo == "reaccion":
            mb = influencia.muller_breslau(viga, rq.nudo, rq.gdl, xs)
            if mb is not None:
                ver, res = "muller_breslau", float(np.abs(mb - ys).max()) / max(float(np.abs(ys).max()), 1e-12)
            else:
                ver = "equilibrio_global"
                res = 0.0
                for x in xs:
                    r, _, _ = viga.estado(float(x))
                    fy = sum(v[1] for v in r.reacciones.values()) - 1.0
                    mz = sum(modelo.nodos[n].x * v[1] + v[2] for n, v in r.reacciones.items()) - float(x)
                    res = max(res, abs(fy), abs(mz) / max(viga.x1 - viga.x0, 1.0))
        else:
            ver = "equilibrio_tramo_izquierdo"
            iz = np.array([viga.estatica_izquierda(float(x), rq.tipo, rq.x_m) for x in xs])
            res = float(np.abs(iz - ys).max()) / max(float(np.abs(ys).max()), 1e-12)
        if res > influencia.TOL:
            raise ValueError(f"Abstención: la línea de influencia no pasa la verificación ({ver}, residuo {res:.2e})")
        dx = np.diff(xs)
        prom_pos = (np.maximum(ys[:-1], 0) + np.maximum(ys[1:], 0)) / 2
        prom_neg = (np.minimum(ys[:-1], 0) + np.minimum(ys[1:], 0)) / 2
        imax, imin = int(np.argmax(ys)), int(np.argmin(ys))
        movil = None
        if s.carga_movil:
            paso = min(modelo.longitud(e) for e in modelo.elementos) / (2 * s.puntos_por_elemento)
            crit = nudos_x + ([rq.x_m] if rq.x_m is not None else [])
            cm = influencia.carga_movil(viga, [(e.carga_kn, e.distancia_m) for e in s.carga_movil], f, paso, crit,
                                        saltos=(rq.x_m,) if rq.tipo == "cortante" else ())
            movil = EfectoMovil(maximo=cm["maximo"][0], x_primer_eje_maximo_m=cm["maximo"][1],
                                minimo=cm["minimo"][0], x_primer_eje_minimo_m=cm["minimo"][1])
        lineas.append(LineaInfluencia(respuesta=rq, x_m=[float(x) for x in xs], ordenada=[float(y) for y in ys],
                                      maximo=float(ys[imax]), x_maximo_m=float(xs[imax]), minimo=float(ys[imin]),
                                      x_minimo_m=float(xs[imin]), area_positiva=float((prom_pos * dx).sum()),
                                      area_negativa=float((prom_neg * dx).sum()), verificacion=ver, residuo=res,
                                      carga_movil=movil))
        pasos.append(f"{rq.tipo}{' en ' + str(rq.nudo) + ' (' + rq.gdl + ')' if rq.tipo == 'reaccion' else ' en x = ' + format(rq.x_m, 'g')}: "
                     f"máximo {ys[imax]:.4g} en x = {xs[imax]:.4g} m, mínimo {ys[imin]:.4g}; verificación {ver.replace('_', ' ')} "
                     f"(residuo {res:.1e})" + (f"; carga móvil: máx {movil.maximo:.4g}, mín {movil.minimo:.4g}" if movil else ""))
    adv = ["Las áreas se integran por trapecios en la malla (aproximadas entre puntos); las ordenadas son exactas."]
    if s.carga_movil:
        if any(rq.tipo == "cortante" for rq in s.respuestas):
            adv.append("Cortante con carga móvil: el valor salta cuando un eje cruza la sección. El máximo y el mínimo son los límites "
                       "con el eje justo a un lado de ella.")
        adv.append("La carga móvil la declara quien llama (ejes y separaciones); el motor no aplica el impacto ni el "
                   "carril de CCP-14.")
    return ResultadoInfluencia(valor=ValorInfluencia(lineas=lineas, pasos=pasos),
                               unidad_si="ordenadas en kN/kN (reacción, cortante) o kN·m/kN (momento); x en m",
                               ecuacion="η(x) = respuesta a una carga unitaria en x; efecto = Σ Pk·η(xk); "
                                        "Müller-Breslau: η = deformada con desplazamiento unitario en la restricción",
                               referencia_normativa="Análisis estructural: líneas de influencia y principio de "
                                                    "Müller-Breslau (épica #1237); los ejes de CCP-14 son un dato declarado",
                               supuestos=["Viga continua recta, Euler-Bernoulli, lineal; carga vertical unitaria.",
                                          "Cortante positivo: el de una reacción izquierda hacia arriba; momento positivo: "
                                          "tracción abajo."],
                               en_borde_dominio=False, advertencias=adv)
