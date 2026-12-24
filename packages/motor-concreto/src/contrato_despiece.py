"""Despiece del acero de un proyecto por la API (#1202, oleada 1): entrada acotada y salida tipada campo por campo.

`despiece_proyecto.despiece_por_diametro` reúne las barras continuas de todos los elementos, las parte con traslapos y
resuelve, por diámetro, el corte 1D de mínima longitud comprada (ILP por patrones con `scipy.optimize.milp`). Se compara
con el primer ajuste decreciente (FFD), que es lo que pasa cuando el acero se corta a conveniencia en obra.

Traslapo: por defecto el de C.12.15 (clase B, 1,3·ℓd de C.12.2, nunca menos de 300 mm) con f'c y fy declarados, en
lugar de la hipótesis de 40·db del módulo. Quien llama puede fijarlo por diámetro.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from . import despiece_proyecto as dp  # noqa: E402
from .figuras_acero import traslapo_traccion_mm  # noqa: E402

MAX_GRUPOS, MAX_PIEZAS_TOTALES = 200, 4000
TIEMPO_ILP_TOTAL_S = 40.0          # Lambda corta a los 120 s; se reparte entre los diámetros
Barra = Literal["3", "4", "5", "6", "7", "8", "9", "10", "11"]        # #14 y #18 no se traslapan en tracción (C.12.14.2.1)


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class GrupoBarras(_Entrada):
    barra: Barra = Field(description="Número de la barra (#)")
    largo_m: float = Field(gt=0, le=80.0, description="Longitud continua de la barra en el elemento, incluidos ganchos")
    cantidad: int = Field(1, ge=1, le=1000)
    elemento: Optional[str] = Field(None, max_length=80, description="Etiqueta libre (p. ej. 'V-101 superior')")
    superior: bool = Field(False, description="Más de 300 mm de concreto fresco debajo (barras superiores de vigas): el "
                                              "traslapo usa ψt = 1,3 (C.12.2.4(a))")


class SolicitudDespiece(_Entrada):
    barras: List[GrupoBarras] = Field(min_length=1, max_length=MAX_GRUPOS)
    longitudes_comerciales_m: List[Annotated[float, Field(ge=3.0, le=14.0)]] = Field(
        default=[6.0, 9.0, 12.0], min_length=1, max_length=4,
        description="Longitudes que se pueden comprar (6, 9 y 12 m son usuales, no fijadas por la norma)")
    fc_mpa: float = Field(28.0, ge=17.0, le=56.0, description="Para el traslapo de C.12.15")
    fy_mpa: float = Field(420.0, ge=240.0, le=550.0)
    traslapo_m: Optional[dict[Barra, Annotated[float, Field(gt=0, le=4.0)]]] = Field(
        None, description="Traslapo por diámetro que reemplaza al de C.12.15 (p. ej. clase A o la del plano)")
    precio_acero_cop_kg: Optional[float] = Field(None, gt=0, le=50000.0,
                                                 description="Si se da, se valora la compra (mismo precio por kg en todo)")


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class CompraBarras(_Valor):
    longitud_m: float
    cantidad: int


class DespieceDiametro(_Valor):
    barra: str
    traslapo_m: float = Field(description="Traslapo de las barras con ψt = 1,0")
    traslapo_superior_m: Optional[float] = Field(description="Traslapo de las barras superiores (ψt = 1,3, C.12.2.4(a)); "
                                                             "null si este diámetro no tiene barras superiores")
    piezas: int = Field(description="Piezas después de partir con traslapos")
    longitud_util_m: float
    comprada_ffd_m: float = Field(description="Corte a conveniencia (primer ajuste decreciente)")
    comprada_ilp_m: float = Field(description="Corte planificado (ILP)")
    compra_ilp: List[CompraBarras]
    optimo_probado: bool
    desperdicio_ffd: float
    desperdicio_ilp: float
    kg_comprados_ilp: float
    kg_ahorrados: float = Field(description="kg de (FFD − ILP)")
    cop_ilp: Optional[float] = None
    cop_ahorrados: Optional[float] = None


class ValorDespiece(_Valor):
    por_diametro: List[DespieceDiametro]
    longitud_util_m: float
    comprada_ffd_m: float
    comprada_ilp_m: float
    kg_comprados_ffd: float
    kg_comprados_ilp: float
    kg_ahorrados: float
    cop_ahorrados: Optional[float]
    todos_optimos: bool


class ResultadoDespiece(ResultadoMotor):
    valor: ValorDespiece


def despiece_contrato(s: SolicitudDespiece) -> ResultadoDespiece:
    if sum(g.cantidad for g in s.barras) > MAX_PIEZAS_TOTALES:
        raise ValueError(f"Más de {MAX_PIEZAS_TOTALES} barras: divida el proyecto por etapas o por elementos")
    maxb = max(s.longitudes_comerciales_m)

    def _traslapo(barra: str, superior: bool) -> float:
        if s.traslapo_m and barra in s.traslapo_m:
            return s.traslapo_m[barra]
        return traslapo_traccion_mm(barra, s.fc_mpa, s.fy_mpa, "B", superior=superior) / 1000.0

    traslapos = {(g.barra, g.superior): _traslapo(g.barra, g.superior) for g in s.barras}
    for (b, _sup), t in traslapos.items():
        if t >= maxb:
            raise ValueError(f"El traslapo de la barra #{b} ({t:.2f} m) no cabe en la barra comercial más larga")
    # Cada grupo se parte con su propio traslapo; las piezas ya caben en la barra más larga, así que el despiece por
    # diámetro no las vuelve a partir.
    lista = []
    piezas = {g.barra: 0 for g in s.barras}
    for g in s.barras:
        partes = dp.dividir_con_traslapo(g.largo_m, maxb, traslapos[(g.barra, g.superior)])
        piezas[g.barra] += len(partes) * g.cantidad
        if sum(piezas.values()) > MAX_PIEZAS_TOTALES * 2:
            raise ValueError("Demasiadas piezas tras los traslapos: divida el proyecto por etapas o por elementos")
        lista.extend((g.barra, L) for _ in range(g.cantidad) for L in partes)
    try:
        res = dp.despiece_por_diametro(lista, s.longitudes_comerciales_m, traslapo_m={b: maxb / 2 for b in piezas},
                                       tiempo_max_s=TIEMPO_ILP_TOTAL_S / len(piezas))
    except RuntimeError as e:                                         # milp sin solución
        raise ValueError(str(e)) from e
    precio = s.precio_acero_cop_kg
    filas = []
    for r in res:
        kgm = dp._kg_m(r.dia)
        filas.append(DespieceDiametro(
            barra=r.dia, traslapo_m=_traslapo(r.dia, False),
            traslapo_superior_m=traslapos.get((r.dia, True)), piezas=piezas[r.dia], longitud_util_m=r.longitud_util_m,
            comprada_ffd_m=r.comprada_ffd_m, comprada_ilp_m=r.comprada_ilp_m,
            compra_ilp=[CompraBarras(longitud_m=k, cantidad=v) for k, v in sorted(r.barras_ilp.items())],
            optimo_probado=r.optimo_probado, desperdicio_ffd=r.desperdicio_ffd, desperdicio_ilp=r.desperdicio_ilp,
            kg_comprados_ilp=r.comprada_ilp_m * kgm, kg_ahorrados=r.kg_ahorrados,
            cop_ilp=r.comprada_ilp_m * kgm * precio if precio else None,
            cop_ahorrados=r.kg_ahorrados * precio if precio else None))
    kg_ffd = sum(r.comprada_ffd_m * dp._kg_m(r.dia) for r in res)
    kg_ilp = sum(f.kg_comprados_ilp for f in filas)
    valor = ValorDespiece(
        por_diametro=filas, longitud_util_m=sum(r.longitud_util_m for r in res),
        comprada_ffd_m=sum(r.comprada_ffd_m for r in res), comprada_ilp_m=sum(r.comprada_ilp_m for r in res),
        kg_comprados_ffd=kg_ffd, kg_comprados_ilp=kg_ilp, kg_ahorrados=kg_ffd - kg_ilp,
        cop_ahorrados=(kg_ffd - kg_ilp) * precio if precio else None, todos_optimos=all(r.optimo_probado for r in res))
    adv = ["Las piezas se redondean hacia arriba al centímetro; no se modelan mermas de obra ni el sobreprecio del figurado.",
           "El traslapo se ubica donde caiga el corte: el ingeniero verifica que quede fuera de las zonas de confinamiento "
           "y de máximo esfuerzo (C.21.5.2.3, C.12.15)."]
    if not s.traslapo_m:
        adv.append("Traslapo clase B de C.12.15 para todas las barras; si el plano indica clase A u otra, declárelo en traslapo_m.")
        if not any(g.superior for g in s.barras):
            adv.append("Ninguna barra se marcó como superior: si hay barras superiores de vigas con más de 300 mm de "
                       "concreto debajo, márquelas (superior = true) para que su traslapo use ψt = 1,3 (C.12.2.4(a)).")
    if not valor.todos_optimos:
        adv.append("Algún diámetro no tiene el óptimo probado (se agotó el tiempo del ILP): la compra es factible, "
                   "pero podría haber una mejor; compare comprada_ilp_m con comprada_ffd_m.")
    return ResultadoDespiece(
        valor=valor, unidad_si="longitudes en m, masa en kg, costo en COP",
        ecuacion="mín Σ L_j·x_j  s.a.  Σ a_ij·x_j ≥ d_i,  x_j ∈ ℕ (patrones maximales por longitud comercial); "
                 "traslapo = máx(1,3·ℓd, 300 mm) (C.12.15.1, clase B), con ψt = 1,3 en ℓd de las barras superiores (C.12.2.4(a))",
        referencia_normativa="NSR-10 C.12.2 (ℓd), C.12.14.2.1, C.12.15 (empalmes por traslapo en tracción)",
        supuestos=["Las longitudes continuas de cada barra las da quien llama (del despiece de cada elemento).",
                   "Cada empalme agrega un traslapo; las piezas sobrantes de un diámetro no se usan en otro.",
                   "El precio por kg es el mismo para todas las longitudes comerciales."],
        en_borde_dominio=not valor.todos_optimos, advertencias=adv)
