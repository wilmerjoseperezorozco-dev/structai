"""Parejas críticas del presupuesto: la cantidad que da el plano y la cantidad que se paga (#528).

Fuente: criterio de obra de Wilmer (costa Caribe, 2026-12-27). Cada pareja recibe por separado lo que mide el plano y cómo se cobra, y
devuelve cuánto se dejaría de presupuestar si se multiplicara la cantidad del plano por el precio. Las tarifas las declara quien consulta;
los factores por defecto son rangos de una persona, salvo el de ganchos y traslapos, que además se midió con cartillas del motor.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .cantidades import DESPERDICIO_ACERO, DESPERDICIO_CONCRETO  # noqa: E402
from .catalogue import FACTOR_PREST  # noqa: E402

DIAS_SOPORTE_LOSA = (14, 21)              # antes de descimbrar una losa
EXPANSION_USUAL_PCT = (20.0, 35.0)        # banco → suelto
PERDIDA_POR_PISO_PCT, PERDIDA_MAXIMA_PCT = 5.0, 20.0     # sin pluma ni malacate: 0 % en el piso 1 y 20 % en el 5
MAX_COP = 1e12


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Formaleta(_Base):
    area_contacto_m2: float = Field(..., gt=0, le=1e6, description="Superficie de concreto que toca el tablero")
    tablero_cop_m2_uso: float = Field(..., gt=0, le=1e7, description="Precio del tablero por m² de contacto y por uso")
    area_apuntalada_m2: float = Field(..., ge=0, le=1e6, description="Área en planta sobre tacos, cerchas o camillas; 0 si no lleva")
    soporte_cop_m2_mes: float = Field(..., ge=0, le=1e7, description="Alquiler del soporte por m² de planta y por mes")
    dias_soporte: float = Field(..., ge=0, le=365, description="Días hasta descimbrar. En losas, de 14 a 21")


class Excavacion(_Base):
    volumen_banco_m3: float = Field(..., gt=0, le=1e8, description="Volumen del plano, suelo sin excavar")
    expansion_pct: float = Field(..., ge=0, le=100, description="Aumento de volumen al soltarse. Usual: 20 a 35 % según el suelo")
    transporte_cop_m3_suelto: float = Field(..., gt=0, le=1e7, description="Tarifa de la volqueta por m³ suelto")


class Acero(_Base):
    kg_plano: float = Field(..., gt=0, le=1e8, description="Peso del plano, la cartilla o la cuantía")
    incluye_ganchos_y_traslapos: bool = Field(..., description="True si viene de una cartilla; False si viene de una cuantía teórica")
    ganchos_y_traslapos_pct: float = Field(15.0, ge=0, le=40, description="Parte del peso REAL que omite una cuantía. Usual: 12 a 18 %")
    origen: Literal["figurado_en_planta", "cortado_en_obra"] = Field(..., description="Fija la merma por corte: 3 % o 10 %")
    acero_cop_kg: float = Field(..., gt=0, le=1e6)
    alambre_pct: float = Field(2.0, ge=0, le=10, description="Alambre recocido, en % del peso del acero")
    alambre_cop_kg: float = Field(..., gt=0, le=1e6)


class Bombeo(_Base):
    tarifa_cop_m3: float = Field(..., ge=0, le=1e7)
    minimo_cop_despacho: float = Field(..., ge=0, le=MAX_COP, description="Lo que cobra la bomba aunque el despacho sea pequeño")
    despachos: int = Field(..., ge=1, le=10_000, description="Días o viajes de bomba en que se reparte el concreto")


class Concreto(_Base):
    volumen_plano_m3: float = Field(..., gt=0, le=1e7)
    origen: Literal["premezclado", "mezclado_en_obra"] = Field(..., description="Fija la merma: 3 % o 7,5 %")
    concreto_cop_m3: float = Field(..., gt=0, le=1e8)
    bombeo: Optional[Bombeo] = Field(None, description="Solo si se bombea")


class ManoObra(_Base):
    cantidad: float = Field(..., gt=0, le=1e8, description="Unidades de la actividad (m², m³, kg…)")
    rendimiento_piso_1: float = Field(..., gt=0, le=1e6, description="Unidades por día de la cuadrilla en el piso 1")
    jornal_basico_cuadrilla_cop_dia: float = Field(..., gt=0, le=1e8, description="Suma de jornales básicos, sin prestaciones")
    factor_prestacional: float = Field(FACTOR_PREST, ge=1, le=3)
    piso: int = Field(..., ge=1, le=100)
    transporte_vertical: bool = Field(..., description="True si hay pluma, malacate o torre grúa")


class Ingrediente(_Base):
    nombre: str = Field(..., min_length=1, max_length=80)
    consumo_por_unidad: float = Field(..., gt=0, le=1e6, description="Consumo por unidad de material compuesto")
    precio_cop: float = Field(..., gt=0, le=MAX_COP)


class Compuesto(_Base):
    cantidad: float = Field(..., gt=0, le=1e8, description="Cantidad geométrica de mortero, pañete u otra mezcla")
    ingredientes: List[Ingrediente] = Field(..., min_length=1, max_length=15)
    merma_pct: float = Field(..., ge=0, le=100, description="Lo que se cae, se fragua o rellena irregularidades")
    precio_catalogo_cop: Optional[float] = Field(None, gt=0, le=MAX_COP, description="Precio del compuesto ya hecho, para contrastarlo")


class SolicitudParejasCriticas(_Base):
    formaleta: Optional[Formaleta] = None
    excavacion: Optional[Excavacion] = None
    acero: Optional[Acero] = None
    concreto: Optional[Concreto] = None
    mano_obra: Optional[ManoObra] = None
    compuesto: Optional[Compuesto] = None

    @model_validator(mode="after")
    def _alguna(self):
        if not any(getattr(self, x) is not None for x in type(self).model_fields):
            raise ValueError("Declare al menos una pareja.")
        return self


class Linea(_Base):
    concepto: str
    cantidad: float
    unidad: str
    precio_cop: float
    costo_cop: float


class ParejaRevisada(_Base):
    pareja: Literal["formaleta", "excavacion", "acero", "concreto", "mano_obra", "compuesto"]
    costo_directo_del_plano_cop: float = Field(description="Cantidad del plano × precio, sin separar cobro de geometría")
    costo_cop: float
    faltante_cop: float
    faltante_pct: float = Field(description="Sobre el costo separado: qué parte se dejaría de presupuestar")
    lineas: List[Linea]
    avisos: List[str]


class ValorParejasCriticas(_Base):
    parejas: List[ParejaRevisada]
    costo_directo_del_plano_cop: float
    costo_cop: float
    faltante_cop: float


class ResultadoParejasCriticas(ResultadoMotor):
    valor: ValorParejasCriticas


def _linea(concepto: str, cantidad: float, unidad: str, precio: float) -> Linea:
    return Linea(concepto=concepto, cantidad=cantidad, unidad=unidad, precio_cop=precio, costo_cop=cantidad * precio)


def _pareja(nombre: str, plano: float, lineas: list[Linea], avisos: list[str]) -> ParejaRevisada:
    costo = sum(x.costo_cop for x in lineas)
    return ParejaRevisada(pareja=nombre, costo_directo_del_plano_cop=plano, costo_cop=costo, faltante_cop=costo - plano,
                          faltante_pct=100 * (costo - plano) / costo, lineas=lineas, avisos=avisos)


def _formaleta(f: Formaleta) -> ParejaRevisada:
    lineas, avisos = [_linea("Tablero de contacto", f.area_contacto_m2, "m²·uso", f.tablero_cop_m2_uso)], []
    if f.area_apuntalada_m2 > 0:
        lineas.append(_linea(f"Soporte durante {f.dias_soporte:g} días", f.area_apuntalada_m2 * f.dias_soporte / 30, "m²·mes", f.soporte_cop_m2_mes))
        if f.dias_soporte < DIAS_SOPORTE_LOSA[0]:
            avisos.append(f"Menos de {DIAS_SOPORTE_LOSA[0]} días de soporte es poco para una losa o el fondo de una viga: confirme la resistencia antes de descimbrar.")
    return _pareja("formaleta", lineas[0].costo_cop, lineas, avisos)


def _excavacion(e: Excavacion) -> ParejaRevisada:
    bajo, alto = EXPANSION_USUAL_PCT
    avisos = [] if bajo <= e.expansion_pct <= alto else [f"La expansión usual va de {bajo:g} a {alto:g} %: confirme el dato con el estudio de suelos."]
    suelto = e.volumen_banco_m3 * (1 + e.expansion_pct / 100)
    return _pareja("excavacion", e.volumen_banco_m3 * e.transporte_cop_m3_suelto,
                   [_linea("Transporte de sobrantes, volumen suelto", suelto, "m³ sueltos", e.transporte_cop_m3_suelto)], avisos)


def _acero(a: Acero) -> ParejaRevisada:
    real = a.kg_plano if a.incluye_ganchos_y_traslapos else a.kg_plano / (1 - a.ganchos_y_traslapos_pct / 100)
    lineas = [_linea("Acero del plano", a.kg_plano, "kg", a.acero_cop_kg)]
    if real > a.kg_plano:
        lineas.append(_linea("Ganchos, traslapos y desarrollo", real - a.kg_plano, "kg", a.acero_cop_kg))
    lineas.append(_linea("Merma por corte", real * DESPERDICIO_ACERO[a.origen], "kg", a.acero_cop_kg))
    if a.alambre_pct > 0:
        lineas.append(_linea("Alambre recocido", real * a.alambre_pct / 100, "kg", a.alambre_cop_kg))
    return _pareja("acero", lineas[0].costo_cop, lineas, [])


def _concreto(c: Concreto) -> ParejaRevisada:
    pedido, avisos = c.volumen_plano_m3 * (1 + DESPERDICIO_CONCRETO[c.origen]), []
    lineas = [_linea("Concreto pedido, con merma", pedido, "m³", c.concreto_cop_m3)]
    if c.bombeo is not None:
        b = c.bombeo
        por_despacho = pedido / b.despachos * b.tarifa_cop_m3
        lineas.append(_linea("Bombeo", b.despachos, "despacho", max(b.minimo_cop_despacho, por_despacho)))
        if b.minimo_cop_despacho > por_despacho:
            avisos.append(f"Manda el mínimo de la bomba: cada despacho lleva {pedido / b.despachos:.1f} m³. Agrupar vaciados lo abarata.")
    return _pareja("concreto", c.volumen_plano_m3 * c.concreto_cop_m3, lineas, avisos)


def perdida_por_altura_pct(piso: int, transporte_vertical: bool) -> float:
    """Rendimiento que se va en acarreo interno."""
    return 0.0 if transporte_vertical else min(PERDIDA_POR_PISO_PCT * (piso - 1), PERDIDA_MAXIMA_PCT)


def _mano_obra(m: ManoObra) -> ParejaRevisada:
    perdida = perdida_por_altura_pct(m.piso, m.transporte_vertical)
    dias_base, basico = m.cantidad / m.rendimiento_piso_1, m.jornal_basico_cuadrilla_cop_dia
    dias = dias_base / (1 - perdida / 100)
    lineas = [_linea("Jornales básicos", dias_base, "día·cuadrilla", basico)]
    if m.factor_prestacional > 1:
        lineas.append(_linea("Prestaciones", dias_base, "día·cuadrilla", basico * (m.factor_prestacional - 1)))
    if dias > dias_base:
        lineas.append(_linea(f"Acarreo hasta el piso {m.piso}", dias - dias_base, "día·cuadrilla", basico * m.factor_prestacional))
    avisos = []
    if not m.transporte_vertical and m.piso > 5:
        avisos.append("Por encima del piso 5 sin pluma ni malacate el 20 % se queda corto: el criterio de obra solo llega hasta el piso 5.")
    return _pareja("mano_obra", dias_base * basico, lineas, avisos)


def _compuesto(c: Compuesto) -> ParejaRevisada:
    unitario = sum(i.consumo_por_unidad * i.precio_cop for i in c.ingredientes)
    lineas = [_linea(i.nombre, c.cantidad * i.consumo_por_unidad, "unidad del insumo", i.precio_cop) for i in c.ingredientes]
    if c.merma_pct > 0:
        lineas.append(_linea("Merma", c.cantidad * c.merma_pct / 100, "unidad del compuesto", unitario))
    avisos, plano = [], c.cantidad * unitario
    if c.precio_catalogo_cop is not None:
        plano = c.cantidad * c.precio_catalogo_cop
        if c.precio_catalogo_cop < unitario:
            avisos.append(f"El precio del compuesto ({c.precio_catalogo_cop:,.0f}) no paga ni sus ingredientes ({unitario:,.0f}): revise la unidad de ese precio."
                          .replace(",", "."))
    return _pareja("compuesto", plano, lineas, avisos)


_REGLAS = {"formaleta": _formaleta, "excavacion": _excavacion, "acero": _acero, "concreto": _concreto, "mano_obra": _mano_obra, "compuesto": _compuesto}


def parejas_criticas(s: SolicitudParejasCriticas) -> ResultadoParejasCriticas:
    r = [regla(getattr(s, nombre)) for nombre, regla in _REGLAS.items() if getattr(s, nombre) is not None]
    plano, costo = sum(x.costo_directo_del_plano_cop for x in r), sum(x.costo_cop for x in r)
    return ResultadoParejasCriticas(
        valor=ValorParejasCriticas(parejas=r, costo_directo_del_plano_cop=plano, costo_cop=costo, faltante_cop=costo - plano),
        unidad_si="COP de costo directo, sin AIU ni IVA",
        ecuacion="faltante = Σ(cantidad cobrada × precio) − cantidad del plano × precio",
        referencia_normativa="Criterio de obra de la costa Caribe (2026); no es un requisito de la NSR-10",
        supuestos=["Merma: concreto premezclado 3 % o mezclado en obra 7,5 %; acero de planta 3 % o cortado en obra 10 %.",
                   "Sin pluma ni malacate se pierde 5 % de rendimiento por piso, hasta 20 % desde el piso 5.",
                   "Las tarifas son las que declara quien consulta."],
        en_borde_dominio=False, advertencias=[a for x in r for a in x.avisos])
