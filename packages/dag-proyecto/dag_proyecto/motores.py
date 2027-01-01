"""Nodos reales del DAG: diseño integral (orquestador) → análisis (pórtico) → zapata (motor-concreto).

Los motores se cargan con los mismos alias que usan los routers de la API (idempotente).
Cada parámetro físico es obligatorio: ninguno tiene valor por defecto (regla 1).
"""
from __future__ import annotations

import importlib
import importlib.util
import math
import re
import sys
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Annotated, Any, Literal, Mapping, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import Artefacto, Nodo
from .flujo import huella_de_archivos

_PAQUETES = Path(__file__).resolve().parents[2]
if str(_PAQUETES / "contrato-motor") not in sys.path:
    sys.path.insert(0, str(_PAQUETES / "contrato-motor"))

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.entradas import MagnitudFinita  # noqa: E402

# Código y datos de los que sale cada resultado. Su huella es la versión del nodo: al corregir un motor, los artefactos guardados
# con el código anterior dejan de servirse.
_FUENTES = {
    "cargas": ("motor-cargas/src", "motor-analisis/src"),
    "orquestador": ("orquestador/src", "motor-concreto/src", "motor-apu/src", "motor-geopot/src", "motor-analisis/src"),
    "analisis": ("motor-analisis/src", "orquestador/src"),
    "zapata": ("motor-concreto/src", "orquestador/src"),
}
_DATOS = {"orquestador": ("motor-geopot/data", "motor-apu/data", "../data/factores_emision")}
_CAMPOS_ORQUESTADOR = ("luces_m", "alturas_piso_m", "carga_muerta_kn_m", "carga_viva_kn_m", "calidad_concreto", "fy_mpa",
                       "recubrimiento_mm", "municipio", "departamento", "codigo_dane", "perfil_suelo", "grupo_uso", "capacidad",
                       "columnas_mm", "b_mm", "h_mm", "deposito_o_bodega")
_CAMPOS_ANALISIS = ("luces_m", "alturas_piso_m", "carga_muerta_kn_m", "carga_viva_kn_m", "E_mpa")
_CAMPOS_ZAPATA = ("q_adm_kpa", "profundidad_desplante_m", "peso_unitario_relleno_kn_m3", "asentamiento_max_mm",
                  "ks_kn_m3", "fc_mpa", "fy_mpa")
PARAMETROS_REQUERIDOS = tuple(dict.fromkeys(_CAMPOS_ORQUESTADOR + _CAMPOS_ANALISIS + _CAMPOS_ZAPATA))
AVISO_SIN_SISMO = ("Zapata dimensionada solo con carga vertical: el diseño de vigas y columnas sí incluye el sismo, pero el momento y la carga "
                   "axial que el sismo lleva a la base NO están aquí. No la use como zapata definitiva.")
_FACTOR_CM, _FACTOR_CV = 1.2, 1.6      # NSR-10 B.2.4.2, combinación 1,2D + 1,6L
_TOL_E = 0.05                           # diferencia de E_mpa con 4700·√f'c que se avisa
_FACTOR_SOLO_CM = 1.4                  # NSR-10 B.2.4.2, combinación 1,4D: gobierna con poca carga viva (#150)


def _cargar(carpeta: str, alias: str) -> ModuleType:
    if alias in sys.modules:
        return sys.modules[alias]
    init = _PAQUETES / carpeta / "src" / "__init__.py"
    spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(init.parent)])
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


_cargar("motor-cargas", "motor_cargas")
from motor_cargas.solicitudes import SolicitudAvaluo  # noqa: E402

_Positivo = Annotated[float, Field(gt=0)]
_RX_PESO_VIGA = re.compile(r"peso\s+propio\s+(de\s+)?(las?\s+)?vigas?\b", re.IGNORECASE)
_SIN_PESO_VIGA = "El diseño suma el peso propio de vigas y columnas: no lo incluya aquí o entra dos veces."


class CargasDePiso(BaseModel):
    """Carga del entrepiso por m² y cómo llega a las vigas del pórtico (#1519). Un solo valor para todas las vigas y todos los niveles."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    avaluo: SolicitudAvaluo = Field(..., description="Losa, acabados, muros y uso (NSR-10 B.3 y B.4). " + _SIN_PESO_VIGA)
    reparto: Literal["una_direccion", "dos_direcciones"] = Field(
        ..., description="una_direccion: la losa trabaja perpendicular al pórtico y se apoya en estas vigas")
    separaciones_m: list[Annotated[MagnitudFinita, Field(gt=0, le=30)]] = Field(
        ..., min_length=1, max_length=2, description="Distancia entre ejes a los pórticos vecinos: 1 en un pórtico de borde, 2 en uno interior. Sin voladizos")
    muros_sobre_viga_kn_m: Optional[MagnitudFinita] = Field(
        None, gt=0, le=300, description="Muros apoyados en la viga que no estén ya en el avalúo. " + _SIN_PESO_VIGA)
    descripcion_muros: Optional[str] = Field(None, min_length=3, max_length=200, description="Obligatoria si hay muros sobre la viga")

    @model_validator(mode="after")
    def _coherente(self):
        if (self.muros_sobre_viga_kn_m is None) != (self.descripcion_muros is None):
            raise ValueError("muros_sobre_viga_kn_m y descripcion_muros van juntos")
        a = self.avaluo
        for campo in ("reduccion", "cubierta", "pisos_edificio"):
            if getattr(a, campo) is not None:
                raise ValueError(f"avaluo.{campo}: esta cadena usa la misma carga viva sin reducir en todos los niveles; quite el campo. Para "
                                 "reducirla o tratar la cubierta aparte, use /cargas/avaluo y dé la carga en kN/m")
        textos = [self.descripcion_muros or "", *(e.descripcion for e in [*a.elementos, *a.equipos_fijos] if hasattr(e, "descripcion"))]
        if any(_RX_PESO_VIGA.search(t) for t in textos):
            raise ValueError("Una carga declarada parece ser el peso propio de la viga. " + _SIN_PESO_VIGA)
        return self


class SolicitudProyectoEstructural(BaseModel):
    """Proyecto de entrada del DAG estructural. Sin valores por defecto físicos; rejilla acotada como en el orquestador."""
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _sin_booleanos(cls, datos):
        """Pydantic convierte verdadero/falso en 1 y 0: E_mpa = true se calculaba como 1 MPa (#150)."""
        if isinstance(datos, dict):
            for k, v in datos.items():
                if k != "deposito_o_bodega" and any(isinstance(x, bool) for x in (v if isinstance(v, (list, tuple)) else [v])):
                    raise ValueError(f"{k}: se esperaba un número o un texto, no verdadero/falso")
        return datos

    luces_m: list[_Positivo] = Field(..., min_length=1, max_length=6)
    alturas_piso_m: list[_Positivo] = Field(..., min_length=1, max_length=8)
    carga_muerta_kn_m: Optional[float] = Field(None, ge=0, description="Carga muerta ya repartida a la viga; null si se da cargas_piso. "
                                               + _SIN_PESO_VIGA)
    carga_viva_kn_m: Optional[float] = Field(None, ge=0, description="Carga viva ya repartida a la viga; null si se da cargas_piso")
    cargas_piso: Optional[CargasDePiso] = Field(None, description="En vez de las dos anteriores: se calculan desde la losa, los acabados y el uso")
    calidad_concreto: str
    fy_mpa: float = Field(..., gt=0)
    recubrimiento_mm: float = Field(..., gt=0)
    municipio: Optional[str] = None
    departamento: Optional[str] = None
    codigo_dane: Optional[str] = Field(None, description="Código oficial del municipio (5 dígitos): distingue los homónimos (#150)")
    perfil_suelo: str
    grupo_uso: str
    capacidad: Optional[str] = None
    deposito_o_bodega: Optional[bool] = Field(None, description="True suma 25 % de la viva a la masa sísmica; null = no declarado, y se avisa (#709)")
    columnas_mm: list[_Positivo] = Field(..., min_length=1, max_length=8)
    b_mm: list[_Positivo] = Field(..., min_length=1, max_length=8)
    h_mm: list[_Positivo] = Field(..., min_length=1, max_length=12)
    E_mpa: float = Field(..., gt=0, description="Módulo del concreto del pórtico para el análisis de cargas verticales")
    q_adm_kpa: float = Field(..., gt=0)
    profundidad_desplante_m: float = Field(..., gt=0)
    peso_unitario_relleno_kn_m3: float = Field(..., gt=0)
    asentamiento_max_mm: float = Field(..., gt=0)
    ks_kn_m3: Optional[float] = Field(..., gt=0)
    fc_mpa: float = Field(..., gt=0, description="f'c de la ZAPATA; puede ser distinto del pórtico (calidad_concreto), y entonces se avisa")

    @model_validator(mode="after")
    def _una_sola_fuente_de_carga(self):
        directas = [self.carga_muerta_kn_m, self.carga_viva_kn_m]
        if self.cargas_piso is not None and directas != [None, None]:
            raise ValueError("Dé cargas_piso o las cargas en kN/m (carga_muerta_kn_m y carga_viva_kn_m), no las dos cosas")
        if self.cargas_piso is None and None in directas:
            falta = "carga_muerta_kn_m" if directas[0] is None else "carga_viva_kn_m"
            raise ValueError(f"Falta {falta}: dé las dos cargas en kN/m, o cargas_piso para calcularlas; no se asume ningún valor")
        return self


class ValorCargasViga(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    carga_muerta_piso_kn_m2: float
    carga_viva_piso_kn_m2: float = Field(description="L₀ sin reducir")
    area_equivalente_por_metro_m: float = Field(description="Ancho de piso que carga cada metro de viga")
    muros_sobre_viga_kn_m: float
    carga_muerta_kn_m: float = Field(description="Sin el peso propio de la viga, que suma el diseño")
    carga_viva_kn_m: float
    partidas_muerta: list[dict[str, Any]]
    traza: list[str]


class ResultadoCargasViga(ResultadoMotor):
    valor: ValorCargasViga


@lru_cache(maxsize=None)
def version_nodo(nombre: str) -> str:
    """Huella del código y los datos del nodo, fija mientras viva el proceso. Los motores también cargan sus datos una sola vez, así que
    huella y cálculo son siempre de la misma generación: para cambiar código o datos hay que reiniciar el proceso (#914)."""
    comunes = (_PAQUETES / "contrato-motor" / "contrato_motor", Path(__file__))
    h = huella_de_archivos(*(_PAQUETES / r for r in _FUENTES[nombre]), *comunes)
    datos = [_PAQUETES / r for r in _DATOS.get(nombre, ())]
    # la huella de los datos va completa: con 8 caracteres dos contenidos distintos podían dar la misma versión (#150)
    return h[:24] + (huella_de_archivos(*datos, patron="*.json") if datos else "")


_TOL_VIGAS = 0.01                      # diferencia de carga entre luces que aún se trata como una sola carga


def _cargas_fn(p: Mapping[str, Any], _ent: Mapping[str, Artefacto]) -> ResultadoMotor:
    """Piso (kN/m²) → viga (kN/m). El diseño recibe una sola carga para todas las vigas: si las luces dan cargas distintas, no se promedia."""
    c = CargasDePiso.model_validate(p["cargas_piso"])
    luces = list(p["luces_m"])
    av = importlib.import_module("motor_cargas.avaluo").avaluo(c.avaluo)
    _cargar("motor-analisis", "motor_analisis")
    t = importlib.import_module("motor_analisis.contrato_tributarias")
    xs = [sum(luces[:i]) for i in range(len(luces) + 1)]
    muros = dict(lineal_muerta_kn_m=c.muros_sobre_viga_kn_m, descripcion_lineal=c.descripcion_muros) if c.muros_sobre_viga_kn_m else {}
    if c.reparto == "una_direccion":
        reparto = [dict(reparto="una_direccion", ancho_aferente_m=sum(c.separaciones_m) / 2)] * len(luces)
    else:
        reparto = [dict(reparto="dos_direcciones", paneles=[
            dict(lado_corto_m=min(lz, s), lado_largo_m=max(lz, s), viga_en="lado_corto" if lz <= s else "lado_largo") for s in c.separaciones_m])
            for lz in luces]
    r = t.tributarias_contrato(t.SolicitudTributarias(
        nodos=[(x, 0.0) for x in xs], elementos=[dict(i=i, j=i + 1, E=1.0, A=1.0, I=1.0) for i in range(len(luces))],
        apoyos={i: (True, True, False) for i in range(len(xs))},
        cargas=dict(muerta_kn_m2=av.valor.carga_muerta_kn_m2, viva_kn_m2=av.valor.carga_viva_kn_m2, origen="avalúo NSR-10 B.3 y B.4"),
        tributarias=[dict(elemento=i, **rep, **muros) for i, rep in enumerate(reparto)],
        equivalente_dos_direcciones="momento" if c.reparto == "dos_direcciones" else None))
    ap = r.valor.aportes
    anchos = [a.area_equivalente_m2 / a.longitud_m for a in ap]
    if max(anchos) > min(anchos) * (1 + _TOL_VIGAS):
        raise ValueError("Con estas luces cada viga recibe una carga distinta (" + "; ".join(
            f"luz {a.longitud_m:g} m: D = {a.muerta_kn_m:.4g} y L = {a.viva_kn_m:.4g} kN/m" for a in ap) + ") y este diseño admite una sola para "
            "todas. No se promedia: elija usted la carga y délas en carga_muerta_kn_m y carga_viva_kn_m.")
    k = max(range(len(ap)), key=lambda i: anchos[i])
    dos = ["Dos direcciones: uniforme de igual momento al centro que el triángulo o trapecio real. Es conservador: sobrestima el cortante, la "
           "carga que baja a la zapata y la masa sísmica."] if c.reparto == "dos_direcciones" else []
    return ResultadoCargasViga(
        valor=ValorCargasViga(
            carga_muerta_piso_kn_m2=av.valor.carga_muerta_kn_m2, carga_viva_piso_kn_m2=av.valor.carga_viva_kn_m2,
            area_equivalente_por_metro_m=anchos[k], muros_sobre_viga_kn_m=c.muros_sobre_viga_kn_m or 0.0,
            carga_muerta_kn_m=ap[k].muerta_kn_m, carga_viva_kn_m=ap[k].viva_kn_m,
            partidas_muerta=[x.model_dump() for x in av.valor.partidas_muerta], traza=ap[k].traza),
        unidad_si="kN/m², kN/m", ecuacion="w = q·A_eq/L + muros sobre la viga",
        referencia_normativa="NSR-10 B.3 (carga muerta) y B.4 (carga viva); reparto por áreas aferentes",
        supuestos=[*av.supuestos, *r.supuestos, "La misma carga en todos los niveles, incluida la cubierta, y sin voladizos.",
                   "El peso propio de vigas y columnas no está aquí: lo suma el diseño.",
                   "La losa se cuenta también sobre el ancho de la viga: del lado conservador."],
        en_borde_dominio=av.en_borde_dominio or r.en_borde_dominio,
        advertencias=[*av.advertencias, *dos, *(a for a in r.advertencias if not a.startswith(("Las combinaciones son", "Dos direcciones con")))])


def _con_cargas(p: Mapping[str, Any], ent: Mapping[str, Artefacto]) -> dict[str, Any]:
    """Los parámetros del nodo, con la carga de la viga calculada aguas arriba si el proyecto la pidió."""
    if "cargas" not in ent:
        return dict(p)
    v = ent["cargas"].resultado["valor"]
    return {**p, "carga_muerta_kn_m": v["carga_muerta_kn_m"], "carga_viva_kn_m": v["carga_viva_kn_m"]}


def _orquestador_fn(p: Mapping[str, Any], ent: Mapping[str, Artefacto]) -> ResultadoMotor:
    p = _con_cargas(p, ent)
    _cargar("motor-concreto", "motor_concreto")
    _cargar("orquestador", "orquestador")
    api = importlib.import_module("orquestador.contrato_api")
    return api.disenar_integral_contrato(api.SolicitudDisenoIntegral(**{k: p[k] for k in _CAMPOS_ORQUESTADOR}))


def _malla(luces: list[float], alturas: list[float], c_m: float, b_m: float, h_m: float, e_kpa: float,
           factor_i_columna: float, factor_i_viga: float):
    xs = [0.0]
    for lz in luces:
        xs.append(xs[-1] + lz)
    ys = [0.0]
    for hp in alturas:
        ys.append(ys[-1] + hp)
    nx = len(xs)
    nodos = [(x, y) for y in ys for x in xs]
    idx = lambda i, j: j * nx + i  # noqa: E731
    col = dict(E=e_kpa, A=c_m * c_m, I=factor_i_columna * c_m ** 4 / 12.0)
    vig = dict(E=e_kpa, A=b_m * h_m, I=factor_i_viga * b_m * h_m ** 3 / 12.0)
    elementos, vigas = [], []
    for j in range(len(alturas)):
        for i in range(nx):
            elementos.append(dict(i=idx(i, j), j=idx(i, j + 1), **col))
    for j in range(1, len(ys)):
        for i in range(nx - 1):
            vigas.append(len(elementos))
            elementos.append(dict(i=idx(i, j), j=idx(i + 1, j), **vig))
    apoyos = {idx(i, 0): (True, True, True) for i in range(nx)}
    return nodos, elementos, vigas, apoyos


def _analisis_fn(p: Mapping[str, Any], ent: Mapping[str, Artefacto]) -> ResultadoMotor:
    p = _con_cargas(p, ent)
    # La carga muerta declarada no trae el peso propio (el diseño integral lo suma aparte): aquí se suma también, o la zapata
    # recibe menos carga de la que el diseño usó.
    _cargar("motor-concreto", "motor_concreto")
    _cargar("orquestador", "orquestador")
    dp = importlib.import_module("orquestador.diseno_portico")
    gamma = dp.PESO_UNIT_KN_M3
    _cargar("motor-analisis", "motor_analisis")
    api = importlib.import_module("motor_analisis.contrato_api")
    sec = ent["orquestador"].resultado["valor"]
    nodos, elementos, vigas, apoyos = _malla(list(p["luces_m"]), list(p["alturas_piso_m"]), sec["c_mm"] / 1000.0,
                                             sec["b_mm"] / 1000.0, sec["h_mm"] / 1000.0, p["E_mpa"] * 1000.0,
                                             dp.FACTOR_I_COLUMNA, dp.FACTOR_I_VIGA)       # las mismas rigideces del diseño (#150)
    c_m, nx = sec["c_mm"] / 1000.0, len(p["luces_m"]) + 1
    w_viga = gamma * sec["b_mm"] * sec["h_mm"] / 1e6
    columnas = {(j + 1) * nx + i: (0.0, -gamma * c_m ** 2 * hp, 0.0) for j, hp in enumerate(p["alturas_piso_m"]) for i in range(nx)}
    casos = [dict(nombre="D", uniformes={k: p["carga_muerta_kn_m"] + w_viga for k in vigas}, nodales=columnas),
             dict(nombre="L", uniformes={k: p["carga_viva_kn_m"] for k in vigas})]
    r = api.resolver_portico_contrato(api.SolicitudPortico(nodos=nodos, elementos=elementos, apoyos=apoyos, casos=casos))
    v = r.valor.model_dump()
    base = {c: max(react[1] for react in v["casos"][c]["reacciones"].values()) for c in ("D", "L")}
    ec = 4700.0 * math.sqrt(_fc_portico(p))
    avisos = [] if abs(p["E_mpa"] / ec - 1) <= _TOL_E else [
        f"E_mpa = {p['E_mpa']:g} no corresponde al concreto del pórtico: 4700·√f'c = {ec:.0f} MPa (C.8.5.1), el que usa el diseño. Las "
        "reacciones no cambian, porque todo el pórtico tiene el mismo E, pero los desplazamientos sí."]
    return ResultadoMotor(**{
        **r.model_dump(),
        "advertencias": list(r.advertencias) + avisos,
        "valor": {**v, "reaccion_base_max_kn": base},
        "supuestos": list(r.supuestos) + [
            "Solo cargas gravitacionales D y L sobre todas las vigas; sin sismo ni viento.",
            f"D incluye el peso propio de vigas y columnas ({gamma:g} kN/m³); el de cada columna se aplica en su cabeza.",
            f"Dimensiones óptimas del diseño integral, con sus mismas inercias agrietadas: {dp.FACTOR_I_COLUMNA:g}·Ig en columnas y "
            f"{dp.FACTOR_I_VIGA:g}·Ig en vigas (C.10.10.4.1); bases empotradas.",
            "Reacción vertical máxima entre apoyos, tomada como carga de la zapata más cargada."]})


def _fc_portico(p: Mapping[str, Any]) -> float:
    if "orquestador" not in sys.modules:                       # el diseño pudo salir del almacén, sin cargar el motor
        _cargar("motor-concreto", "motor_concreto")
        _cargar("orquestador", "orquestador")
    return importlib.import_module("orquestador.diseno_inverso").FC_MPA_POR_CALIDAD[p["calidad_concreto"]]


def _zapata_fn(p: Mapping[str, Any], ent: Mapping[str, Artefacto]) -> ResultadoMotor:
    _cargar("motor-concreto", "motor_concreto")
    api = importlib.import_module("motor_concreto.contrato_api")
    fc_portico = _fc_portico(p)
    avisos = [AVISO_SIN_SISMO]
    if abs(p["fc_mpa"] - fc_portico) > 0.5:
        avisos.append(f"La zapata usa f'c = {p['fc_mpa']:g} MPa y el pórtico {fc_portico:g} MPa (calidad {p['calidad_concreto']}): son dos concretos "
                      "distintos. Si es uno solo, corrija fc_mpa; si son dos, déjelo escrito en los planos y revise el aplastamiento "
                      "bajo la columna con el menor (C.10.14).")
    c = ent["orquestador"].resultado["valor"]["c_mm"]
    rd = ent["analisis"].resultado["valor"]["reaccion_base_max_kn"]
    p_serv, p_u = rd["D"] + rd["L"], max(_FACTOR_SOLO_CM * rd["D"], _FACTOR_CM * rd["D"] + _FACTOR_CV * rd["L"])
    r = api.disenar_zapata_contrato(api.SolicitudZapata(
        c1_mm=c, c2_mm=c, P_serv=p_serv, P_u=p_u, **{k: p[k] for k in _CAMPOS_ZAPATA}))
    return r.model_copy(update={
        "valor": {**r.valor, "P_serv_kn": p_serv, "P_u_kn": p_u},
        "supuestos": list(r.supuestos) + [
            "Carga axial tomada de la reacción del análisis (artefacto aguas arriba); sin momentos en la base.",
            "La mayor entre 1,4D y 1,2D + 1,6L (NSR-10 B.2.4.2); sin sismo."],
        "advertencias": list(r.advertencias) + avisos})


def nodos_estructurales(con_cargas_piso: bool = False) -> list[Nodo]:
    """Con `con_cargas_piso`, el avalúo es el primer nodo y las cargas en kN/m dejan de ser un parámetro: salen de él."""
    antes = ("cargas",) if con_cargas_piso else ()
    sin = {"carga_muerta_kn_m", "carga_viva_kn_m"} if con_cargas_piso else set()
    campos = lambda cs: tuple(c for c in cs if c not in sin)  # noqa: E731
    primero = [Nodo("cargas", version_nodo("cargas"), (), ("cargas_piso", "luces_m"), _cargas_fn)] if con_cargas_piso else []
    return primero + [
        Nodo("orquestador", version_nodo("orquestador"), antes, campos(_CAMPOS_ORQUESTADOR), _orquestador_fn),
        Nodo("analisis", version_nodo("analisis"), (*antes, "orquestador"), (*campos(_CAMPOS_ANALISIS), "calidad_concreto"), _analisis_fn),
        Nodo("zapata", version_nodo("zapata"), ("orquestador", "analisis"), (*_CAMPOS_ZAPATA, "calidad_concreto"), _zapata_fn),
    ]
