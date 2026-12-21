"""Pórtico de punta a punta en una sola solicitud (#1269): diseño por pisos → análisis del pórtico final con equilibrio
global → refuerzo por elemento → cartilla de hierros → despiece con compra óptima de barras.

Las fases se encadenan. Si una se abstiene (no hay asignación factible, el equilibrio no cierra, una barra no admite
traslapo o el despiece no cabe), el flujo se detiene AHÍ y lo declara con `fase_detenida` y el estado de cada fase: la
respuesta nunca trae una cartilla de un diseño que no pasó, ni un despiece de una cartilla incompleta.

Cada fase reporta su tiempo, para medir el flujo completo con el mismo protocolo de #1264.
"""
from __future__ import annotations

import time
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from . import contrato_por_pisos as cpp
from . import diseno_portico as _dp
from . import diseno_por_pisos as pp
from . import cartilla_portico as cart
from .contrato_por_pisos import SolicitudPorPisos, ValorPorPisos
from .diseno_inverso import FC_MPA_POR_CALIDAD
from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.equilibrio import EquilibrioGlobal2D, equilibrio_2d  # noqa: E402

import importlib

_desp = importlib.import_module("motor_concreto.contrato_despiece")

Fase = Literal["diseno_por_pisos", "analisis_final", "cartilla", "despiece"]
FASES: tuple[str, ...] = ("diseno_por_pisos", "analisis_final", "cartilla", "despiece")


class SolicitudPuntaAPunta(SolicitudPorPisos):
    longitudes_comerciales_m: List[Annotated[float, Field(ge=3.0, le=14.0)]] = Field(
        default=[6.0, 9.0, 12.0], min_length=1, max_length=4,
        description="Longitudes de barra que se pueden comprar (6, 9 y 12 m son usuales, no fijadas por la norma)")
    precio_acero_cop_kg: Optional[float] = Field(None, gt=0, le=50000.0,
                                                 description="Si se da, se valora la compra del despiece")


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class EstadoFasePuntaAPunta(_Valor):
    fase: Fase
    estado: Literal["completa", "abstencion", "no_ejecutada"]
    motivo: Optional[str] = None
    tiempo_s: float = Field(ge=0, description="Tiempo de reloj de la fase (0 si no se ejecutó)")


class EquilibrioCasoFinal(_Valor):
    caso: str
    equilibrio: EquilibrioGlobal2D


class AnalisisPorticoFinal(_Valor):
    casos: List[EquilibrioCasoFinal] = Field(description="ΣFx, ΣFy y ΣM de cargas + reacciones por caso (#1245)")
    deriva_max: Optional[float] = Field(description="Deriva máxima de piso (fracción de hp) del pórtico final")


class RefuerzoVigaPiso(_Valor):
    piso: int
    b_mm: float
    h_mm: float
    barra: str
    n_superior: int
    n_inferior: int
    estribo: str
    s_confinamiento_mm: float
    s_centro_mm: float
    ganchos_por_estribo: int
    nivel: str


class RefuerzoColumnaPiso(_Valor):
    piso: int
    lado_mm: float
    barra: str
    n_barras: int
    estribo: str
    s_confinamiento_mm: float
    s_fuera_mm: float
    lo_mm: float
    estribos_por_columna: int = Field(description="En la luz libre más los juegos dentro del nudo de la cabeza")
    nivel: str


class RenglonCartilla(_Valor):
    marca: str
    elemento: Literal["viga", "columna"]
    piso: int
    uso: Literal["superior", "inferior", "longitudinal", "estribo", "gancho_suplementario"]
    barra: str
    figura: Literal["recta", "L", "C", "estribo", "gancho_suplementario"]
    cantidad: int = Field(ge=1)
    longitud_corte_m: float = Field(gt=0)
    kg: float = Field(gt=0)
    norma: str


class ValorPuntaAPunta(_Valor):
    completo: bool = Field(description="True solo si las cuatro fases terminaron")
    fase_detenida: Optional[Fase] = Field(description="Primera fase que se abstuvo; None si el flujo terminó")
    fases: List[EstadoFasePuntaAPunta]
    por_pisos: ValorPorPisos
    analisis: Optional[AnalisisPorticoFinal]
    refuerzo_vigas: List[RefuerzoVigaPiso]
    refuerzo_columnas: List[RefuerzoColumnaPiso]
    cartilla: List[RenglonCartilla]
    kg_cartilla: float = Field(ge=0, description="Peso de las barras cortadas según la cartilla (sin desperdicio)")
    despiece: Optional[_desp.ValorDespiece]
    duracion_s: float = Field(ge=0, description="Tiempo de reloj del flujo completo")


class ResultadoPuntaAPunta(ResultadoMotor):
    valor: ValorPuntaAPunta


def _cargas(modelo, caso) -> list[tuple[float, float, float, float, float]]:
    """Cargas del caso en su punto de aplicación; la uniforme como su resultante en el centro del elemento."""
    out = [(modelo.nodos[k].x, modelo.nodos[k].y, *v) for k, v in caso.nodales.items()]
    for k, w in caso.uniformes.items():
        e = modelo.elementos[k]
        a, b = modelo.nodos[e.i], modelo.nodos[e.j]
        out.append(((a.x + b.x) / 2, (a.y + b.y) / 2, 0.0, -w * modelo.longitud(e), 0.0))
    return out


def analisis_final(p: _dp.ProyectoPortico, asign) -> AnalisisPorticoFinal:
    """Vuelve a resolver el pórtico de la asignación elegida con todos sus casos y verifica el equilibrio global de cada
    uno con las reacciones del análisis (camino independiente del diseño: cargas aplicadas contra reacciones)."""
    cap, info = _dp._capacidad(p)
    ctx = _dp._ctx_sismico(p, cap, info)
    a = pp._analizar_asignacion(p, tuple(asign), ctx)
    modelo, res = a["modelo"], a["res"]
    casos = []
    for nombre, caso in a["casos"].items():
        r = res[nombre]
        eq = equilibrio_2d(_cargas(modelo, caso), [(modelo.nodos[k].x, modelo.nodos[k].y, *v) for k, v in r.reacciones.items()])
        casos.append(EquilibrioCasoFinal(caso=nombre, equilibrio=eq))
    der = [d for d in a["derivas"] if d == d]
    return AnalisisPorticoFinal(casos=casos, deriva_max=max(der) if der else None)


def _refuerzo(ev) -> tuple[list[RefuerzoVigaPiso], list[RefuerzoColumnaPiso]]:
    vigas, cols = [], []
    for j, rp in enumerate(ev.pisos):
        dv, dc = rp.viga, rp.columna
        vigas.append(RefuerzoVigaPiso(piso=j + 1, b_mm=dv.b, h_mm=dv.h, barra=dv.dia, n_superior=dv.n_sup, n_inferior=dv.n_inf,
                                      estribo=dv.estribo_dia, s_confinamiento_mm=dv.s_conf, s_centro_mm=dv.s_centro,
                                      ganchos_por_estribo=dv.ganchos_por_estribo, nivel=dv.nivel))
        cols.append(RefuerzoColumnaPiso(piso=j + 1, lado_mm=dc.h, barra=dc.dia, n_barras=dc.n_barras, estribo=dc.estribo,
                                        s_confinamiento_mm=dc.s_conf, s_fuera_mm=dc.s_fuera, lo_mm=dc.lo_mm,
                                        estribos_por_columna=dc.n_estribos + rp.juegos_nudo, nivel=dc.nivel))
    return vigas, cols


def punta_a_punta_contrato(s: SolicitudPuntaAPunta) -> ResultadoPuntaAPunta:
    t0 = time.perf_counter()
    estados: dict[str, EstadoFasePuntaAPunta] = {f: EstadoFasePuntaAPunta(fase=f, estado="no_ejecutada", tiempo_s=0.0)
                                                 for f in FASES}
    detenida: Optional[str] = None

    def _marcar(fase, t, motivo=None):
        nonlocal detenida
        estados[fase] = EstadoFasePuntaAPunta(fase=fase, estado="abstencion" if motivo else "completa", motivo=motivo,
                                              tiempo_s=time.perf_counter() - t)
        if motivo and detenida is None:
            detenida = fase

    # 1. diseño por pisos
    t = time.perf_counter()
    p, inf, rpp = cpp.ejecutar_por_pisos(s)
    ev = inf.optimo
    _marcar("diseno_por_pisos", t, None if ev is not None and ev.factible else
            "ninguna asignación de la biblioteca cumple (ver por_pisos y las advertencias)")
    analisis, vigas, cols, renglones, despiece = None, [], [], [], None
    # 2. análisis del pórtico final con equilibrio global
    if detenida is None:
        t = time.perf_counter()
        analisis = analisis_final(p, ev.asignacion)
        malos = [c.caso for c in analisis.casos if not c.equilibrio.cierra]
        _marcar("analisis_final", t, f"el equilibrio global no cierra en los casos {', '.join(malos)}" if malos else None)
    # 3. refuerzo por elemento y cartilla
    if detenida is None:
        t = time.perf_counter()
        vigas, cols = _refuerzo(ev)
        try:
            renglones = cart.cartilla(p, ev.pisos, FC_MPA_POR_CALIDAD[p.calidad_concreto])
            _marcar("cartilla", t)
        except ValueError as e:
            renglones = []
            _marcar("cartilla", t, str(e))
    # 4. despiece
    if detenida is None:
        t = time.perf_counter()
        grupos: dict[tuple[str, float], int] = {}
        for r in renglones:
            clave = (r.barra, round(r.longitud_corte_m, 3))
            grupos[clave] = grupos.get(clave, 0) + r.cantidad
        try:
            sd = _desp.SolicitudDespiece(
                barras=[_desp.GrupoBarras(barra=b, largo_m=L, cantidad=c) for (b, L), c in sorted(grupos.items())],
                longitudes_comerciales_m=s.longitudes_comerciales_m, fc_mpa=FC_MPA_POR_CALIDAD[p.calidad_concreto],
                fy_mpa=p.fy_mpa, precio_acero_cop_kg=s.precio_acero_cop_kg)
            despiece = _desp.despiece_contrato(sd).valor
            _marcar("despiece", t)
        except ValueError as e:     # incluye la validación de pydantic (p. ej. una barra #14 o #18) y los topes de piezas
            _marcar("despiece", t, str(e).splitlines()[0])
    cartilla_t = [RenglonCartilla(marca=r.marca, elemento=r.elemento, piso=r.piso, uso=r.uso, barra=r.barra, figura=r.figura,
                                  cantidad=r.cantidad, longitud_corte_m=r.longitud_corte_m, kg=r.kg, norma=r.norma)
                  for r in renglones]
    valor = ValorPuntaAPunta(
        completo=detenida is None, fase_detenida=detenida, fases=[estados[f] for f in FASES], por_pisos=rpp.valor,
        analisis=analisis, refuerzo_vigas=vigas, refuerzo_columnas=cols, cartilla=cartilla_t,
        kg_cartilla=sum(r.kg for r in cartilla_t), despiece=despiece, duracion_s=time.perf_counter() - t0)
    adv = list(rpp.advertencias)
    if detenida is not None:
        adv.append(f"El flujo se detuvo en la fase «{detenida}»: {estados[detenida].motivo}. Las fases siguientes no se "
                   "ejecutaron.")
    else:
        adv.append("La cartilla usa barras corridas en las vigas (sin bastones cortados por momento) y no incluye el arranque "
                   "de las columnas desde la cimentación ni el refuerzo de la losa: revísela contra el plano antes de figurar.")
    return ResultadoPuntaAPunta(
        valor=valor,
        unidad_si="secciones y separaciones en mm, longitudes de corte en m, masa en kg, costos en COP, tiempos en s",
        ecuacion="diseño por pisos (MILP + verificación) → equilibrio ΣF = ΣM = 0 del pórtico final → longitudes de corte "
                 "(figuras C.7.1/C.7.2, traslapo C.12.15) → mín Σ L·x del corte 1D por diámetro (ILP)",
        referencia_normativa=rpp.referencia_normativa + "; C.7.1 y C.7.2 (ganchos y doblado), C.12.15.1 y C.21.6.3.2 "
                             "(traslapos), C.21.5.3.6 (ganchos suplementarios)",
        supuestos=list(rpp.supuestos) + list(cart.SUPUESTOS_CARTILLA),
        en_borde_dominio=bool(rpp.en_borde_dominio or detenida is not None),
        advertencias=adv)
