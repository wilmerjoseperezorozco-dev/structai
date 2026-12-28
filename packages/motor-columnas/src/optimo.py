"""Óptimo determinista de columna sobre la altura H (#490 F1).

Para una altura H, un factor K, cargas de servicio D y L y una familia y forma, recorre una rejilla paramétrica de
secciones (sin tablas de fabricante) y devuelve la de menor masa por metro que resiste:
  - LRFD (acero, CFST, concreto): capacidad ≥ Pu = máx(1,4D; 1,2D + 1,6L)  (B.2.4-1, B.2.4-2);
  - ASD (madera, guadua): carga admisible ≥ D + L  (B.2.3-2).
En perfil I la longitud efectiva a torsión se toma igual a la de flexión, Kz·Lz = K·H (sin arriostramiento torsional
intermedio, #559 C-02). La masa por metro es un indicador del material usado, no un costo: no hay precios aquí. En acero y CFST no se propone
una sección con KL/r > 200, que F.2.5.2 pide preferiblemente no exceder.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, List, Literal, Optional

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor.entradas import MagnitudFinita, es_magnitud  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field

from . import concreto as _co
from . import familias as _f
from . import secciones as _s
from .esquemas import ResultadoColumna

RHO_ACERO = 7850.0       # kg/m³
# Barras de concreto de la H1 de #490, fijas: `columna.BARRAS_COL` llega a #11 desde #460 F3, pero aquí el estribo es
# siempre #3 (con #11 no cumpliría C.7.10.5.1) y abrirlo movería resultados ya publicados; va en otra fase con su medición.
BARRAS_H1_490 = ("5", "6", "7", "8")
ESPESORES_TUBO = (3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 16.0, 20.0)

Familia = Literal["acero_laminado", "cfst", "madera", "guadua", "concreto"]
Forma = Literal["perfil_i", "tubo_rectangular", "tubo_circular", "rectangular", "circular", "culmos"]


class Materiales(BaseModel):
    """Propiedades que fija el ingeniero; nada se asume por defecto salvo lo que dice cada campo."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    fy: MagnitudFinita = Field(350.0, gt=0, le=700, description="MPa, acero estructural")
    fc: MagnitudFinita = Field(28.0, gt=0, description="MPa, concreto")
    fy_barras: MagnitudFinita = Field(420.0, gt=0, description="MPa, refuerzo de concreto")
    wc: MagnitudFinita = Field(2300.0, ge=1500, le=2500, description="kg/m³, concreto")
    fc_madera: Optional[MagnitudFinita] = Field(None, gt=0, description="Fc* (MPa), madera: obligatorio para madera")
    e_min_madera: Optional[MagnitudFinita] = Field(None, gt=0, description="E'min (MPa), madera")
    densidad_madera: Optional[MagnitudFinita] = Field(None, gt=0, description="kg/m³, madera")
    tipo_madera: Literal["aserrada", "rolliza", "laminada"] = "aserrada"
    fc_guadua: Optional[MagnitudFinita] = Field(None, gt=0, description="F'c (MPa), guadua")
    e05_guadua: Optional[MagnitudFinita] = Field(None, gt=0, description="E0,05 (MPa), guadua")
    densidad_guadua: Optional[MagnitudFinita] = Field(None, gt=0, description="kg/m³, guadua")


def materiales_guadua_nsr10(densidad_kg_m3: float, duracion: str = "diez_anos", ch_pct: float = 12.0,
                            temperatura_c: float = 20.0, condicion: str = "seco", **otros) -> Materiales:
    """Materiales con F'c y E'0,05 de la guadua tomados de las Tablas G.12.7-1/-2 y modificados por CD, Cm y Ct
    (G.12.7-3; #559 S-03). La densidad la da el ingeniero (la NSR-10 no la tabula para el peso propio)."""
    g = _f.guadua_modificada(duracion, ch_pct, temperatura_c, condicion)      # type: ignore[arg-type]
    return Materiales(fc_guadua=g["fc_mod"], e05_guadua=g["e05_mod"], densidad_guadua=densidad_kg_m3, **otros)


class OptimoColumna(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    familia: Familia
    forma: Forma
    altura_m: float
    k: float
    demanda_kN: float = Field(description="Pu (LRFD) o D + L (ASD) según la base de la familia")
    base: Literal["LRFD", "ASD"]
    seccion: str
    masa_kg_m: float
    resultado: ResultadoColumna
    utilizacion: float = Field(description="demanda / capacidad (≤ 1)")
    eficiencia_forma: float = Field(description="I/A² (adimensional): mayor = más rigidez por material")
    candidatos: int
    factibles: int
    en_borde_rejilla: bool = Field(description="el óptimo es la sección más liviana de la rejilla: el óptimo real puede ser "
                                               "menor y su λ* refleja el borde de la rejilla, no la mecánica")
    parametros_en_tope: List[str] = Field(description="parámetros de la sección que quedaron en el máximo de la rejilla: el óptimo "
                                                      "real puede estar fuera de ella (#787)")


@dataclass(frozen=True)
class _Cand:
    seccion: str
    masa_kg_m: float
    evaluar: Callable[[float, float], ResultadoColumna]
    area: float
    i_min: float
    rasgos: tuple = ()          # parámetros geométricos de la sección (entradas del sustituto de F2)


_RASGOS = {"tubo_circular": ("diámetro", "espesor"), "tubo_rectangular": ("lado", "espesor"), "rectangular": ("lado",),
           "circular": ("diámetro",), "perfil_i": ("peralte", "ancho de aleta", "espesor de aleta", "espesor de alma"),
           "culmos": ("diámetro", "espesor", "número de culmos")}
_RASGOS_CONCRETO = ("lado", "barras por cara", "diámetro de barra")


def _rango(a: float, b: float, paso: float) -> Iterator[float]:
    x = a
    while x <= b + 1e-9:
        yield round(x, 6)
        x += paso


def candidatos(familia: Familia, forma: Forma, m: Materiales, beta_dns: float = 0.6) -> List[_Cand]:
    out: List[_Cand] = []
    if familia == "acero_laminado":
        if forma == "tubo_circular":
            for d in _rango(60, 600, 10):
                for t in ESPESORES_TUBO:
                    if 2 * t < d:
                        sec = _s.tubo_circular(d, t)
                        out.append(_Cand(f"tubo Ø{d:.0f}×{t:.0f}", sec.area * 1e-6 * RHO_ACERO,
                                         lambda k, l, sec=sec, d=d, t=t: _f.acero_laminado(sec, "tubo_circular", {"D/t": d / t}, m.fy, k, l),
                                         sec.area, sec.i_min, (d, t)))
        elif forma == "tubo_rectangular":
            for b in _rango(60, 500, 10):
                for t in ESPESORES_TUBO:
                    if 3 * t < b:
                        sec = _s.tubo_rectangular(b, b, t)
                        out.append(_Cand(f"tubo □{b:.0f}×{t:.0f}", sec.area * 1e-6 * RHO_ACERO,
                                         lambda k, l, sec=sec, b=b, t=t: _f.acero_laminado(sec, "tubo_rectangular", {"pared": (b - 3 * t) / t}, m.fy, k, l),
                                         sec.area, sec.i_min, (b, t)))
        elif forma == "perfil_i":
            for d in _rango(100, 600, 50):
                for bf in _rango(100, 400, 50):
                    for tf in (8.0, 10.0, 12.0, 16.0, 20.0, 25.0):
                        for tw in (6.0, 8.0, 10.0, 12.0):
                            if 2 * tf < d and tw < bf and tw <= tf:
                                sec = _s.perfil_i(d, bf, tf, tw)
                                esb = {"aleta": bf / (2 * tf), "alma": (d - 2 * tf) / tw}
                                out.append(_Cand(f"I {d:.0f}×{bf:.0f} tf{tf:.0f} tw{tw:.0f}", sec.area * 1e-6 * RHO_ACERO,
                                                 lambda k, l, sec=sec, esb=esb: _f.acero_laminado(sec, "perfil_i", esb, m.fy, k, l,
                                                                                                  kz_lz_mm=k * l),
                                                 sec.area, sec.i_min, (d, bf, tf, tw)))
    elif familia == "cfst":
        if forma == "tubo_circular":
            for d in _rango(100, 600, 10):
                for t in ESPESORES_TUBO:
                    if 2 * t < d:
                        ac, cc = _s.tubo_circular(d, t), _s.circular(d - 2 * t)
                        masa = (ac.area * RHO_ACERO + cc.area * m.wc) * 1e-6
                        out.append(_Cand(f"CFST Ø{d:.0f}×{t:.0f}", masa,
                                         lambda k, l, ac=ac, cc=cc, d=d, t=t: _f.cfst("tubo_circular", ac, cc, d / t, m.fy, m.fc, m.wc, k, l),
                                         ac.area + cc.area, ac.i_min + cc.i_min, (d, t)))
        elif forma == "tubo_rectangular":
            for b in _rango(100, 500, 10):
                for t in ESPESORES_TUBO:
                    if 3 * t < b:
                        ac, cc = _s.tubo_rectangular(b, b, t), _s.rectangular(b - 2 * t, b - 2 * t)
                        masa = (ac.area * RHO_ACERO + cc.area * m.wc) * 1e-6
                        out.append(_Cand(f"CFST □{b:.0f}×{t:.0f}", masa,
                                         lambda k, l, ac=ac, cc=cc, b=b, t=t: _f.cfst("tubo_rectangular", ac, cc, (b - 3 * t) / t, m.fy, m.fc, m.wc, k, l),
                                         ac.area + cc.area, ac.i_min + cc.i_min, (b, t)))
    elif familia == "madera":
        if m.fc_madera is None or m.e_min_madera is None or m.densidad_madera is None:
            raise ValueError("madera: faltan fc_madera, e_min_madera o densidad_madera (no se asumen)")
        if forma == "rectangular":
            for b in _rango(60, 400, 10):
                sec = _s.rectangular(b, b)
                out.append(_Cand(f"madera {b:.0f}×{b:.0f}", sec.area * 1e-6 * m.densidad_madera,
                                 lambda k, l, sec=sec: _f.madera(sec, m.tipo_madera, m.fc_madera, m.e_min_madera, k, l),
                                 sec.area, sec.i_min, (b,)))
        elif forma == "circular":
            for d in _rango(60, 400, 10):
                sec = _s.circular(d)
                out.append(_Cand(f"madera Ø{d:.0f}", sec.area * 1e-6 * m.densidad_madera,
                                 lambda k, l, sec=sec: _f.madera(sec, "rolliza", m.fc_madera, m.e_min_madera, k, l),
                                 sec.area, sec.i_min, (d,)))
    elif familia == "guadua":
        if m.fc_guadua is None or m.e05_guadua is None or m.densidad_guadua is None:
            raise ValueError("guadua: faltan fc_guadua, e05_guadua o densidad_guadua (no se asumen)")
        if forma == "culmos":
            for de in _rango(80, 160, 10):
                for t in (8.0, 10.0, 12.0, 15.0):
                    for n, centros in _arreglos(de):
                        for unidos in ((False, True) if n > 1 else (False,)):
                            sec = _s.culmos(de, t, centros, unidos)
                            out.append(_Cand(f"{n} culmo(s) Ø{de:.0f}×{t:.0f}{' unidos' if unidos else ''}",
                                             sec.area * 1e-6 * m.densidad_guadua,
                                             lambda k, l, sec=sec, n=n: _f.guadua(sec, n, m.fc_guadua, m.e05_guadua, k, l),
                                             sec.area, sec.i_min, (de, t, n, float(unidos))))
    elif familia == "concreto":
        if forma == "rectangular":
            col = _co._mc()
            for lado in _rango(250, 800, 50):
                for n_cara in col.N_CARA:
                    for dia in BARRAS_H1_490:
                        sec = col.SeccionColumna(lado, lado, n_cara, dia, "3")
                        if not col.RHO_MIN <= sec.rho <= col.RHO_MAX:
                            continue
                        masa = (sec.ast * RHO_ACERO + (lado * lado - sec.ast) * m.wc) * 1e-6
                        out.append(_Cand(f"concreto {lado:.0f}×{lado:.0f}, {sec.n_barras}#{dia}", masa,
                                         lambda k, l, lado=lado, n_cara=n_cara, dia=dia: _co.concreto(
                                             lado, n_cara, dia, m.fc, m.fy_barras, k, l, beta_dns),
                                         lado * lado, lado ** 4 / 12, (lado, n_cara, col.DIAMETRO_MM[dia])))
    if not out:
        raise ValueError(f"combinación familia/forma no soportada: {familia}/{forma}")
    return out


def _arreglos(de: float):
    """1 culmo; 2 en línea; 3 en triángulo; 4 en cuadrado (centros a distancia de = culmos en contacto)."""
    yield 1, [(0.0, 0.0)]
    yield 2, [(0.0, 0.0), (de, 0.0)]
    yield 3, [(0.0, 0.0), (de, 0.0), (de / 2, de * math.sqrt(3) / 2)]
    yield 4, [(0.0, 0.0), (de, 0.0), (0.0, de), (de, de)]


def demanda(familia: Familia, d_kN: float, l_kN: float) -> tuple[float, Literal["LRFD", "ASD"]]:
    if not (es_magnitud(d_kN) and es_magnitud(l_kN)):
        raise ValueError("cargas D y L deben ser números finitos")          # #559 lote 2a C-01: NaN/inf daban "ninguna resiste"
    if d_kN < 0 or l_kN < 0 or d_kN + l_kN <= 0:
        raise ValueError("cargas D y L no negativas y no ambas nulas")
    if familia in ("madera", "guadua"):
        return d_kN + l_kN, "ASD"                                     # B.2.3-2
    return max(1.4 * d_kN, 1.2 * d_kN + 1.6 * l_kN), "LRFD"           # B.2.4-1, B.2.4-2


def optimo(familia: Familia, forma: Forma, altura_m: float, k: float, d_kN: float, l_kN: float,
           m: Materiales) -> Optional[OptimoColumna]:
    """Sección de menor masa por metro que resiste; None si ninguna de la rejilla resiste."""
    if not (0 < altura_m <= 30) or not (0 < k <= 3):
        raise ValueError("altura entre 0 y 30 m y K entre 0 y 3")
    dem, base = demanda(familia, d_kN, l_kN)
    # #680: βdns es de la MISMA combinación que Pu (C.10.10.6.2). En 1,4D toda la carga es sostenida (βdns = 1) y el Pc baja, así
    # que esa combinación puede gobernar aunque su Pu sea menor: en concreto se revisan las dos.
    combos = [(dem, 0.0)]
    if familia == "concreto":
        pu = 1.2 * d_kN + 1.6 * l_kN
        combos = [(pu, 1.2 * d_kN / pu)] + ([(1.4 * d_kN, 1.0)] if d_kN > 0 else [])
    listas = [sorted(candidatos(familia, forma, m, b), key=lambda c: c.masa_kg_m) for _, b in combos]
    cands = listas[0]
    rechazos: List[str] = []
    factibles = 0
    mejor = None
    for i, c in enumerate(cands):
        try:
            pares = [(p, lista[i].evaluar(k, altura_m * 1000)) for (p, _), lista in zip(combos, listas)]
        except ValueError as e:
            rechazos.append(str(e))
            continue                                                  # sección no admitida por la norma a esa altura
        dem_c, r = max(pares, key=lambda x: x[0] / x[1].capacidad_kN if x[1].capacidad_kN > 0 else math.inf)
        if r.esbeltez > r.esbeltez_maxima:
            continue                                                  # KL/r > 200 en acero y CFST (F.2.5.2): no se propone
        if r.capacidad_kN >= dem_c:
            factibles += 1
            if mejor is None:
                mejor = (c, r, dem_c)
    if mejor is None:
        if len(rechazos) == len(cands):                              # #768: nada se evaluó; no es «ninguna resiste»
            raise ValueError(f"Ninguna sección de {familia}/{forma} es admisible con estos datos: {rechazos[0]}")
        return None
    c, r, dem = mejor
    return OptimoColumna(familia=familia, forma=forma, altura_m=altura_m, k=k, demanda_kN=dem, base=base,
                         seccion=c.seccion, masa_kg_m=c.masa_kg_m, resultado=r, utilizacion=dem / r.capacidad_kN,
                         eficiencia_forma=c.i_min / c.area ** 2, candidatos=len(cands), factibles=factibles,
                         en_borde_rejilla=c is cands[0],
                         parametros_en_tope=[n for i, n in enumerate(_RASGOS[forma] if familia != "concreto" else _RASGOS_CONCRETO)
                                             if c.rasgos[i] >= max(x.rasgos[i] for x in cands)])
