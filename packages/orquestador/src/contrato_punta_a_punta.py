"""Pórtico de punta a punta en una sola solicitud (#1269): diseño por pisos → análisis del pórtico final con equilibrio
global → refuerzo por elemento → cartilla de hierros → despiece con compra óptima de barras.

Las fases se encadenan. Si una se abstiene (no hay asignación factible, el equilibrio no cierra, una barra no admite
traslapo o el despiece no cabe), el flujo se detiene AHÍ y lo declara con `fase_detenida` y el estado de cada fase: la
respuesta nunca trae una cartilla de un diseño que no pasó, ni un despiece de una cartilla incompleta.

Cada fase reporta su tiempo, para medir el flujo completo con el mismo protocolo de #1264.
"""
from __future__ import annotations

import dataclasses
import math
import time
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from . import contrato_por_pisos as cpp
from . import diseno_portico as _dp
from . import diseno_por_pisos as pp
from . import cartilla_portico as cart
from . import bastones_viga as bast
from . import remediacion as _rem
from .contrato_por_pisos import SolicitudPorPisos, ValorPorPisos
from . import diseno_integral as _di
from .diseno_inverso import FC_MPA_POR_CALIDAD
from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.equilibrio import EquilibrioGlobal2D, equilibrio_2d  # noqa: E402

import importlib

_desp = importlib.import_module("motor_concreto.contrato_despiece")
_viga = importlib.import_module("motor_concreto.viga")

Fase = Literal["diseno_por_pisos", "analisis_final", "cartilla", "despiece"]
FASES: tuple[str, ...] = ("diseno_por_pisos", "analisis_final", "cartilla", "despiece")


class SolicitudPuntaAPunta(SolicitudPorPisos):
    model_config = ConfigDict(allow_inf_nan=False)
    longitudes_comerciales_m: List[Annotated[float, Field(ge=3.0, le=14.0)]] = Field(
        default=[6.0, 9.0, 12.0], min_length=1, max_length=4,
        description="Longitudes de barra que se pueden comprar (6, 9 y 12 m son usuales, no fijadas por la norma)")
    precio_acero_cop_kg: Optional[float] = Field(None, gt=0, le=50000.0,
                                                 description="Si se da, se valora la compra del despiece")
    remediar: bool = Field(True, description="Si el flujo se abstiene, calcular qué cambiar (columna mínima, f'c, barra, "
                                             "altura de cimentación) y buscar una sección verificada (#1300)")
    bastones: bool = Field(True, description="Cortar el refuerzo de vigas por la envolvente de momentos (#1294); False "
                                             "deja todas las barras corridas")
    altura_cimentacion_mm: Optional[float] = Field(
        None, ge=250.0, le=3000.0, allow_inf_nan=False,
        description="Altura de la zapata o viga de cimentación donde se anclan los arranques. Si no se da, la respuesta "
                    "informa la altura mínima que los desarrolla")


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
    empalme: Literal["traslapo", "mecanico_tipo_2", "no_cabe", "ninguno"] = Field(
        description="De estas barras con las del piso de arriba (ninguno en el último piso)")
    traslapo_mm: Optional[float] = Field(description="Traslapo que exigiría (C.12.15.3 con la fila de C.12.2.2 demostrada)")
    fila_c_12_2_2: Optional[str]
    hp_minima_traslapo_mm: Optional[float] = Field(description="DES: altura del piso de arriba con la que el traslapo "
                                                               "cabría en su mitad central (2·traslapo)")
    empalmes_mecanicos: int = Field(description="Empalmes mecánicos tipo 2 de este nivel (todas las líneas de columna)")


class RenglonCartilla(_Valor):
    marca: str
    elemento: Literal["viga", "columna", "nudo", "arranque"]
    piso: int
    uso: Literal["superior", "inferior", "superior_baston", "inferior_baston", "longitudinal", "estribo",
                 "gancho_suplementario"]
    barra: str
    figura: Literal["recta", "L", "C", "estribo", "gancho_suplementario"]
    cantidad: int = Field(ge=1)
    longitud_corte_m: float = Field(gt=0)
    kg: float = Field(gt=0)
    norma: str


class ArranqueCartilla(_Valor):
    barra: str
    embebido_mm: float = Field(description="Del nivel superior de la cimentación al exterior del gancho de 90°")
    ldh_traccion_mm: float = Field(description="C.12.5; la barra se desarrolla en tracción en la interfaz (C.21.12.2.1)")
    ldc_compresion_mm: float = Field(description="C.12.3.2; se compara con el tramo recto (el gancho no cuenta, C.12.5.5)")
    tramo_recto_mm: float
    altura_minima_cimentacion_mm: float = Field(description="Embebido exigido + 75 mm de recubrimiento (C.7.7.1)")
    altura_cimentacion_mm: Optional[float] = Field(description="La declarada; None si no se declaró")
    proyeccion_mm: float = Field(description="Sobre la cimentación: inicio del empalme (hp/4 en DES) + traslapo (0 si "
                                             "es mecánico)")
    empalme: Literal["traslapo", "mecanico_tipo_2"]
    empalmes_mecanicos: int


class NudoVerificado(_Valor):
    piso: int = Field(description="Nudo de la cabeza de este piso")
    tipo: Literal["exterior", "interior"]
    nivel: str
    vu_kn: Optional[float] = Field(description="Cortante del nudo con 1,25·fy (C.21.7.2.1); solo DES")
    phi_vn_kn: Optional[float] = Field(description="φ·γ·√f'c·Aj (C.21.7.4.1), φ = 0,85; solo DES")
    utilizacion_cortante: Optional[float] = Field(description="Vu/φVn; > 1 no cumple")
    gamma: Optional[float] = Field(description="Coeficiente de confinamiento de C.21.7.4.1")
    juegos_estribo: int = Field(description="Juegos de estribo dentro de la altura de la viga (C.21.7.3 / C.11.10.2)")
    separacion_juegos_mm: float
    ash_provisto_mm2: Optional[float]
    ash_requerido_mm2: Optional[float]
    refuerzo_cumple: bool
    ldh_anclaje_viga_mm: float = Field(description="Anclaje con gancho de 90° de la viga en el nudo exterior (C.21.7.5.1 / C.12.5)")
    disponible_anclaje_mm: float
    anclaje_cumple: bool


class CorteVigaPiso(_Valor):
    piso: int
    continuas_superior: int = Field(description="Barras corridas arriba (continuidad mínima del nivel de disipación)")
    continuas_inferior: int
    ld_superior_mm: float = Field(description="ℓd de los bastones superiores, con ψt = 1,3 (C.12.2.4(a))")
    ld_inferior_mm: float
    margen_superior_knm: float = Field(description="mín(φMn de las barras presentes − Mu⁻) en la malla del vano")
    margen_inferior_knm: float = Field(description="mín(φMn de las barras presentes − Mu⁺) en la malla del vano")
    kg_corridas: float = Field(description="Barras longitudinales de la viga si fueran todas corridas")
    kg_con_bastones: float


class DespiecePiso(_Valor):
    piso: int
    despiece: _desp.ValorDespiece


class RemedioAbstencion(_Valor):
    fase: Fase
    causa: str
    piso: Optional[int] = Field(description="Piso (1 = el de abajo); None si aplica a todo el pórtico")
    parametro: str = Field(description="Qué cambiar: columna_mm, seccion_uniforme, fc_mpa, barra_viga, barra_columna, "
                                       "empalme, altura_cimentacion_mm, deriva, q_estabilidad")
    unidad: str
    valor_actual: Optional[float]
    valor_sugerido: Optional[float]
    verificado: bool = Field(description="True si se volvió a correr el cálculo con el cambio y cumple; False si es una "
                                         "cota cerrada que deja fijo lo demás")
    numeral: str
    mensaje: str
    seccion_mm: Optional[List[float]] = Field(None, description="[columna, b de viga, h de viga] de la sección verificada")


class ValorPuntaAPunta(_Valor):
    completo: bool = Field(description="True solo si las cuatro fases terminaron")
    fase_detenida: Optional[Fase] = Field(description="Primera fase que se abstuvo; None si el flujo terminó")
    fases: List[EstadoFasePuntaAPunta]
    por_pisos: ValorPorPisos
    analisis: Optional[AnalisisPorticoFinal]
    refuerzo_vigas: List[RefuerzoVigaPiso]
    refuerzo_columnas: List[RefuerzoColumnaPiso]
    cartilla: List[RenglonCartilla]
    arranque: Optional[ArranqueCartilla]
    cortes_vigas: List[CorteVigaPiso] = Field(description="Continuidad mínima, bastones y verificación por nivel (#1294)")
    nudos: List[NudoVerificado] = Field(description="Verificación y refuerzo de cada nudo viga–columna (DES y DMO)")
    kg_cartilla: float = Field(ge=0, description="Peso de las barras cortadas según la cartilla (sin desperdicio)")
    despiece: Optional[_desp.ValorDespiece] = Field(description="Compra del proyecto completo, si cabe en un solo despiece")
    despiece_por_piso: List[DespiecePiso] = Field(description="Compra por etapa (piso) cuando el proyecto completo pasa los "
                                                              "topes del despiece; vacío si `despiece` existe")
    kg_comprados: Optional[float] = Field(description="Acero comprado (ILP), sumado sobre las etapas")
    remedios: List[RemedioAbstencion] = Field(description="Qué cambiar para que el flujo no se abstenga (#1300)")
    duracion_s: float = Field(ge=0, description="Tiempo de reloj del flujo completo")


class ResultadoPuntaAPunta(ResultadoMotor):
    valor: ValorPuntaAPunta


def _cabe_en_un_despiece(renglones) -> bool:
    return (sum(r.cantidad for r in renglones) <= _desp.MAX_PIEZAS_TOTALES
            and len(_grupos(renglones)) <= _desp.MAX_GRUPOS)


def _techo_mm(largo_m: float) -> float:
    """Al milímetro hacia arriba: al más cercano, una barra de 3,0004 m se pedía de 3,000 m (#1269)."""
    return math.ceil(largo_m * 1000 - 1e-6) / 1000


def _grupos(renglones) -> list:
    """Agrupa por (barra, longitud de corte) y parte los grupos en lotes del tope por grupo del despiece."""
    tope = _desp.GrupoBarras.model_fields["cantidad"].metadata
    tope = min(m.le for m in tope if getattr(m, "le", None) is not None)
    acum: dict[tuple[str, float, bool], int] = {}
    for r in renglones:
        # C.12.2.4(a): las barras superiores de viga tienen más de 300 mm de concreto fresco debajo (ψt = 1,3).
        superior = r.elemento == "viga" and r.uso in ("superior", "superior_baston")
        clave = (r.barra, _techo_mm(r.longitud_corte_m), superior)
        acum[clave] = acum.get(clave, 0) + r.cantidad
    out = []
    for (b, L, sup), c in sorted(acum.items()):
        while c > 0:
            out.append(_desp.GrupoBarras(barra=b, largo_m=L, cantidad=min(c, tope), superior=sup))
            c -= tope
    return out


def _despiece(renglones, s, p):
    sd = _desp.SolicitudDespiece(barras=_grupos(renglones), longitudes_comerciales_m=s.longitudes_comerciales_m,
                                 fc_mpa=FC_MPA_POR_CALIDAD[p.calidad_concreto], fy_mpa=p.fy_mpa,
                                 precio_acero_cop_kg=s.precio_acero_cop_kg)
    return _desp.despiece_contrato(sd).valor


def _cargas(modelo, caso) -> list[tuple[float, float, float, float, float]]:
    """Cargas del caso en su punto de aplicación; la uniforme como su resultante en el centro del elemento."""
    out = [(modelo.nodos[k].x, modelo.nodos[k].y, *v) for k, v in caso.nodales.items()]
    for k, w in caso.uniformes.items():
        e = modelo.elementos[k]
        a, b = modelo.nodos[e.i], modelo.nodos[e.j]
        out.append(((a.x + b.x) / 2, (a.y + b.y) / 2, 0.0, -w * modelo.longitud(e), 0.0))
    return out


def analisis_final(p: _dp.ProyectoPortico, asign) -> AnalisisPorticoFinal:
    return _analisis(p, asign)[0]


def _analisis(p: _dp.ProyectoPortico, asign):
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
    return AnalisisPorticoFinal(casos=casos, deriva_max=max(der) if der else None), a


def _refuerzo(p, ev) -> tuple[list[RefuerzoVigaPiso], list[RefuerzoColumnaPiso]]:
    vigas, cols = [], []
    emps = cart.empalmes(p, ev.pisos, FC_MPA_POR_CALIDAD[p.calidad_concreto])
    for j, rp in enumerate(ev.pisos):
        e = emps[j]
        dv, dc = rp.viga, rp.columna
        vigas.append(RefuerzoVigaPiso(piso=j + 1, b_mm=dv.b, h_mm=dv.h, barra=dv.dia, n_superior=dv.n_sup, n_inferior=dv.n_inf,
                                      estribo=dv.estribo_dia, s_confinamiento_mm=dv.s_conf, s_centro_mm=dv.s_centro,
                                      ganchos_por_estribo=dv.ganchos_por_estribo, nivel=dv.nivel))
        cols.append(RefuerzoColumnaPiso(piso=j + 1, lado_mm=dc.h, barra=dc.dia, n_barras=dc.n_barras, estribo=dc.estribo,
                                        s_confinamiento_mm=dc.s_conf, s_fuera_mm=dc.s_fuera, lo_mm=dc.lo_mm,
                                        estribos_por_columna=dc.n_estribos + rp.juegos_nudo, nivel=dc.nivel,
                                        empalme=e.tipo if e else "ninguno", traslapo_mm=e.traslapo_mm if e else None,
                                        fila_c_12_2_2=e.fila_c_12_2_2 if e else None,
                                        hp_minima_traslapo_mm=e.hp_minima_traslapo_mm if e else None,
                                        empalmes_mecanicos=e.n_mecanicos if e else 0))
    return vigas, cols


def _nudos(p, ev) -> list[NudoVerificado]:
    cap = ev.pisos[0].viga.nivel
    if cap not in ("DES", "DMO"):
        return []
    fc = FC_MPA_POR_CALIDAD[p.calidad_concreto]
    mat = _viga.Materiales(fc=fc, fy=p.fy_mpa, fyt=p.fy_mpa)
    nx = len(p.luces_m) + 1
    out = []
    for j, rp in enumerate(ev.pisos):
        dv, dc, c = rp.viga, rp.columna, rp.seccion.c
        ref = (_di.refuerzo_nudo_des(dc, dv, mat, p.recubrimiento_mm) if cap == "DES" else _di.refuerzo_nudo_dmo(dc, dv, mat))
        an = _di._nudo.anclaje_gancho_nudo(nivel=cap, dia=dv.dia, fy=mat.fy, fc=mat.fc, hc=c, recubrimiento=p.recubrimiento_mm)
        chequeos = (_di.chequeos_nudo_des(dv, c, mat, max(p.alturas_piso_m), nx, p.recubrimiento_mm) if cap == "DES"
                    else [("ext", None, None)] + ([("int", None, None)] if nx > 2 else []))
        for tipo, _conf, r in chequeos:
            out.append(NudoVerificado(
                piso=j + 1, tipo="exterior" if tipo == "ext" else "interior", nivel=cap,
                vu_kn=r.vu_n / 1000 if r else None, phi_vn_kn=r.phi_vn_n / 1000 if r else None,
                utilizacion_cortante=r.utilizacion if r else None, gamma=r.gamma if r else None,
                juegos_estribo=ref.n_juegos, separacion_juegos_mm=ref.s_mm,
                ash_provisto_mm2=getattr(ref, "ash_prov_mm2", None), ash_requerido_mm2=getattr(ref, "ash_req_mm2", None),
                refuerzo_cumple=ref.cumple, ldh_anclaje_viga_mm=an.ldh_mm, disponible_anclaje_mm=an.disponible_mm,
                anclaje_cumple=an.cumple))
    return out


def nudos_que_no_cumplen(nudos: list[NudoVerificado]) -> list[str]:
    """El diseño por pisos ya descarta estas secciones; aquí se vuelve a exigir para no entregar una cartilla si algo cambia (#1269)."""
    out = []
    for n in nudos:
        faltas = [t for t, mal in (("cortante", n.utilizacion_cortante is not None and n.utilizacion_cortante > 1.0 + 1e-9),
                                   ("refuerzo transversal", not n.refuerzo_cumple),
                                   ("anclaje de la viga", n.tipo == "exterior" and not n.anclaje_cumple)) if mal]
        if faltas:
            out.append(f"piso {n.piso} {n.tipo} ({', '.join(faltas)})")
    return out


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
    analisis, vigas, cols, renglones, despiece, arr, nudos, cortes = None, [], [], [], None, None, [], []
    por_piso: list[DespiecePiso] = []
    remedios: list = []
    if detenida is not None and s.remediar:
        remedios = _rem.remediar_diseno(p, s.columnas_mm, s.bases_mm, s.alturas_viga_mm)
    # 2. análisis del pórtico final con equilibrio global
    if detenida is None:
        t = time.perf_counter()
        analisis, crudo = _analisis(p, ev.asignacion)
        malos = [c.caso for c in analisis.casos if not c.equilibrio.cierra]
        _marcar("analisis_final", t, f"el equilibrio global no cierra en los casos {', '.join(malos)}" if malos else None)
    # 3. refuerzo por elemento y cartilla
    if detenida is None:
        t = time.perf_counter()
        vigas, cols = _refuerzo(p, ev)
        nudos = _nudos(p, ev)
        fc = FC_MPA_POR_CALIDAD[p.calidad_concreto]
        try:
            malos = nudos_que_no_cumplen(nudos)
            if malos:
                raise ValueError("nudos que no cumplen: " + "; ".join(malos))
            a = cart.arranque(p, ev.pisos[0], fc, s.altura_cimentacion_mm)
            arr = ArranqueCartilla(barra=a.barra, embebido_mm=a.embebido_mm, ldh_traccion_mm=a.ldh_mm,
                                   ldc_compresion_mm=a.ldc_mm, tramo_recto_mm=a.tramo_recto_mm,
                                   altura_minima_cimentacion_mm=a.altura_minima_cimentacion_mm,
                                   altura_cimentacion_mm=a.altura_cimentacion_mm, proyeccion_mm=a.proyeccion_mm,
                                   empalme=a.empalme.tipo, empalmes_mecanicos=a.empalme.n_mecanicos)
            cortadas = None
            if s.bastones:
                cps = [bast.cortar_nivel(p, ev.pisos, j, crudo["modelo"], crudo["res"], crudo["vigas_p"][j], fc)
                       for j in range(len(ev.pisos))]
                cortadas = {c.piso: c.renglones for c in cps}
                cortes = [CorteVigaPiso(piso=c.piso, continuas_superior=c.continuas_superior,
                                        continuas_inferior=c.continuas_inferior, ld_superior_mm=c.ld_superior_mm,
                                        ld_inferior_mm=c.ld_inferior_mm, margen_superior_knm=c.margen_superior_knm,
                                        margen_inferior_knm=c.margen_inferior_knm, kg_corridas=c.kg_corridas,
                                        kg_con_bastones=c.kg_con_bastones) for c in cps]
            renglones = cart.cartilla(p, ev.pisos, fc, s.altura_cimentacion_mm, cortadas)
            _marcar("cartilla", t)
        except ValueError as e:
            renglones = []
            _marcar("cartilla", t, str(e))
            if s.remediar:
                remedios = _rem.remediar_cartilla(e, p, ev.pisos, fc)
    # 4. despiece
    if detenida is None:
        t = time.perf_counter()
        try:
            if _cabe_en_un_despiece(renglones):
                despiece = _despiece(renglones, s, p)
            else:                       # compra por etapa: cada piso con sus columnas, su viga y su nudo (y los arranques)
                por_piso = [DespiecePiso(piso=k, despiece=_despiece([r for r in renglones if r.piso == k], s, p))
                            for k in sorted({r.piso for r in renglones})]
            _marcar("despiece", t)
        except ValueError as e:     # incluye la validación de pydantic (p. ej. una barra #14 o #18) y los topes de piezas
            _marcar("despiece", t, str(e).splitlines()[0])
    cartilla_t = [RenglonCartilla(marca=r.marca, elemento=r.elemento, piso=r.piso, uso=r.uso, barra=r.barra, figura=r.figura,
                                  cantidad=r.cantidad, longitud_corte_m=r.longitud_corte_m, kg=r.kg, norma=r.norma)
                  for r in renglones]
    valor = ValorPuntaAPunta(
        completo=detenida is None, fase_detenida=detenida, fases=[estados[f] for f in FASES], por_pisos=rpp.valor,
        analisis=analisis, refuerzo_vigas=vigas, refuerzo_columnas=cols, cartilla=cartilla_t, arranque=arr, cortes_vigas=cortes, nudos=nudos,
        kg_cartilla=sum(r.kg for r in cartilla_t), despiece=despiece, despiece_por_piso=por_piso,
        kg_comprados=(despiece.kg_comprados_ilp if despiece is not None else
                      sum(d.despiece.kg_comprados_ilp for d in por_piso) if por_piso else None),
        remedios=[RemedioAbstencion(**dataclasses.asdict(r)) for r in remedios], duracion_s=time.perf_counter() - t0)
    adv = list(rpp.advertencias)
    if detenida is not None:
        adv.append(f"El flujo se detuvo en la fase «{detenida}»: {estados[detenida].motivo}. Las fases siguientes no se "
                   "ejecutaron.")
    else:
        adv.append(("Las vigas llevan bastones cortados por la envolvente de momentos; " if s.bastones else
                    "La cartilla usa barras corridas en las vigas (sin bastones); ") +
                   "no incluye el refuerzo de la cimentación ni el de la losa: revísela contra el plano antes de figurar.")
        if por_piso:
            adv.append(f"El proyecto pasa los topes de un solo despiece ({_desp.MAX_PIEZAS_TOTALES} barras): la compra se "
                       "optimizó por etapa (piso). Se pierde el aprovechamiento de retazos entre pisos.")
        mec = [c for c in valor.refuerzo_columnas if c.empalme == "mecanico_tipo_2"]
        n_mec = sum(c.empalmes_mecanicos for c in mec) + (arr.empalmes_mecanicos if arr is not None else 0)
        if n_mec:
            pisos_mec = ", ".join(f"{c.piso}→{c.piso + 1} (#{c.barra}, traslapo {c.traslapo_mm:.0f} mm; cabría con un "
                                  f"piso de {c.hp_minima_traslapo_mm:.0f} mm)" for c in mec)
            adv.append(f"{n_mec} empalmes mecánicos tipo 2 (C.21.1.6.1(b): desarrollan la resistencia a tracción "
                       "especificada y al menos 1,25fy, C.12.14.3.2) donde el traslapo no cabe en la mitad central "
                       f"(C.21.6.3.2): {pisos_mec}. Su costo NO está en el diseño (sin precio verificado) y el producto "
                       "debe tener ensayos que lo certifiquen como tipo 2.")
        if s.altura_cimentacion_mm is None and arr is not None:
            adv.append(f"No se declaró la altura de la cimentación: los arranques se figuraron con la mínima que los desarrolla "
                       f"({arr.altura_minima_cimentacion_mm:.0f} mm). Declárela para verificarla.")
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
