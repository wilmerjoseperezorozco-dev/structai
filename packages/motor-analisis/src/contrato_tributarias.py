"""Cargas tributarias de piso trasladadas al pórtico, con traza (#1240, punto 7).

Las cargas de superficie D y L (kN/m²) vienen declaradas o del avalúo de motor-cargas (/cargas/avaluo, que el router
compone). Cada viga del pórtico recibe su parte:

- reparto en una dirección: w = q · ancho aferente (suma de medias luces a cada lado, declarada);
- reparto en dos direcciones por paneles (líneas a 45° desde las esquinas): en la viga del lado corto a llega un
  triángulo de carga total q·a²/4; en la del lado largo b, un trapecio de carga total q·a·(2b − a)/4. Los cuatro bordes
  de un panel suman q·a·b. El pórtico solo admite carga uniforme, así que quien llama declara el criterio:
  «carga_total» (uniforme de igual carga: conserva reacciones y axiales, pero SUBESTIMA el momento al centro, porque el
  triángulo y el trapecio concentran la carga hacia el centro) o «momento» (uniforme de igual momento al centro como
  apoyo simple: sobrestima reacciones y axiales, del lado conservador). Los dos momentos se informan;
- más las cargas lineales declaradas (peso propio de la viga y muros sobre ella) en D.

Combinaciones de NSR-10 B.2.4.2: 1,4D (B.2.4-1) y 1,2D + 1,6L (B.2.4-2, sin Lr, G, S, W ni E).

Verificación independiente (#1245): Σ de los cuatro bordes de cada panel = q·a·b, y en cada combinación el pórtico
resuelto debe tener ΣRy = Σ w·L = carga total tributaria; si no, el motor se abstiene.
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .contrato_api import CasoIn, ElementoIn, ResultadoMotor
from .contrato_clasicos import Coord
from .portico import Caso, Elemento, Nodo, Portico

TOL = 1e-9
TOL_LONGITUD = 0.01          # el lado del panel donde va la viga debe coincidir con la longitud del elemento (1 %)
COMBINACIONES = (("1,4D", 1.4, 0.0, "NSR-10 B.2.4-1"), ("1,2D + 1,6L", 1.2, 1.6, "NSR-10 B.2.4-2"))


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class CargasSuperficie(_Entrada):
    muerta_kn_m2: float = Field(..., gt=0, le=50, description="D sobre la losa, incluido su peso propio")
    viva_kn_m2: float = Field(..., ge=0, le=50, description="L₀ (o la reducida, si aplica)")
    origen: str = Field(..., min_length=3, max_length=300, description="De dónde salen D y L (avalúo, memoria, tabla)")


class Panel(_Entrada):
    lado_corto_m: float = Field(..., gt=0, le=30)
    lado_largo_m: float = Field(..., gt=0, le=30)
    viga_en: Literal["lado_corto", "lado_largo"]

    @model_validator(mode="after")
    def _lados(self):
        if self.lado_corto_m > self.lado_largo_m:
            raise ValueError("lado_corto_m no puede ser mayor que lado_largo_m")
        return self


class Tributaria(_Entrada):
    elemento: int = Field(..., ge=0)
    reparto: Literal["una_direccion", "dos_direcciones"]
    ancho_aferente_m: Optional[float] = Field(None, gt=0, le=30, description="Una dirección: suma de medias luces")
    paneles: Optional[List[Panel]] = Field(None, min_length=1, max_length=2, description="Dos direcciones: 1 o 2 paneles")
    lineal_muerta_kn_m: float = Field(0, ge=0, le=300, description="Peso propio de la viga, muros encima (D)")
    descripcion_lineal: Optional[str] = Field(None, max_length=200)

    @model_validator(mode="after")
    def _datos(self):
        if self.reparto == "una_direccion" and (self.ancho_aferente_m is None or self.paneles is not None):
            raise ValueError("El reparto en una dirección lleva ancho_aferente_m y no paneles")
        if self.reparto == "dos_direcciones" and (self.paneles is None or self.ancho_aferente_m is not None):
            raise ValueError("El reparto en dos direcciones lleva paneles y no ancho_aferente_m")
        if self.lineal_muerta_kn_m > 0 and not self.descripcion_lineal:
            raise ValueError("Una carga lineal declarada necesita descripcion_lineal (traza)")
        return self


class SolicitudTributarias(_Entrada):
    nodos: List[tuple[Coord, Coord]] = Field(..., min_length=2, max_length=300, description="(x m, y m)")
    elementos: List[ElementoIn] = Field(..., min_length=1, max_length=300)
    apoyos: dict[int, tuple[bool, bool, bool]]
    cargas: CargasSuperficie
    tributarias: List[Tributaria] = Field(..., min_length=1, max_length=300)
    equivalente_dos_direcciones: Optional[Literal["carga_total", "momento"]] = Field(
        None, description="Obligatorio si hay reparto en dos direcciones: uniforme de igual carga total o de igual momento")

    @model_validator(mode="after")
    def _unicos(self):
        ids = [t.elemento for t in self.tributarias]
        if len(set(ids)) != len(ids):
            raise ValueError("Cada elemento aparece una sola vez en tributarias")
        dos = any(t.reparto == "dos_direcciones" for t in self.tributarias)
        if dos and self.equivalente_dos_direcciones is None:
            raise ValueError("Con reparto en dos direcciones declare equivalente_dos_direcciones: 'carga_total' (conserva "
                             "reacciones, subestima el momento al centro) o 'momento' (iguala el momento, sobrestima "
                             "reacciones)")
        if not dos and self.equivalente_dos_direcciones is not None:
            raise ValueError("equivalente_dos_direcciones solo aplica con reparto en dos direcciones")
        return self


class AporteTributario(_Salida):
    elemento: int
    longitud_m: float
    area_aferente_m2: float = Field(description="Área real que llega a la viga")
    area_equivalente_m2: float = Field(description="Área que se usa para la uniforme (igual a la real salvo criterio "
                                                   "'momento')")
    muerta_kn_m: float
    viva_kn_m: float
    momento_simple_real_d_knm: Optional[float] = Field(
        None, description="Dos direcciones: M al centro con la distribución real (triángulo/trapecio) y D, como apoyo simple")
    momento_simple_uniforme_d_knm: float = Field(description="M al centro con la uniforme equivalente y D, apoyo simple")
    traza: List[str]


class CombinacionTributaria(_Salida):
    caso: CasoIn
    referencia: str
    carga_total_kn: float
    reaccion_vertical_total_kn: float
    residuo: float


class ValorTributarias(_Salida):
    origen_cargas: str
    aportes: List[AporteTributario]
    combinaciones: List[CombinacionTributaria]
    pasos: List[str]


class ResultadoTributarias(ResultadoMotor):
    valor: ValorTributarias


def _panel(q: float, p: Panel) -> tuple[float, float, float]:
    """(carga total sobre la viga, área aferente, momento al centro como apoyo simple) para el borde del panel."""
    a, b = p.lado_corto_m, p.lado_largo_m
    if p.viga_en == "lado_corto":           # triángulo de base a y altura a/2
        area = a * a / 4
        momento = q * (a / 2) * a * a / 12  # w0·L²/12 con w0 = q·a/2 y L = a
    else:                                   # trapecio en L = b, rampas de a/2, meseta w0 = q·a/2
        area = a * (2 * b - a) / 4
        w0, c = q * a / 2, a / 2
        momento = w0 * (3 * b * b - 4 * c * c) / 24
    return q * area, area, momento


def tributarias_contrato(s: SolicitudTributarias) -> ResultadoTributarias:
    n, m = len(s.nodos), len(s.elementos)
    if any(e.i >= n or e.j >= n for e in s.elementos) or any(not 0 <= k < n for k in s.apoyos):
        raise ValueError("Elemento o apoyo con un nodo inexistente")
    modelo = Portico([Nodo(x, y) for x, y in s.nodos],
                     [Elemento(e.i, e.j, e.E, e.A, e.I, e.rotula_i, e.rotula_j) for e in s.elementos], s.apoyos)
    D, L = s.cargas.muerta_kn_m2, s.cargas.viva_kn_m2
    aportes: list[AporteTributario] = []
    for t in s.tributarias:
        if not 0 <= t.elemento < m:
            raise ValueError(f"Tributaria en el elemento inexistente {t.elemento}")
        el = modelo.elementos[t.elemento]
        a, b = modelo.nodos[el.i], modelo.nodos[el.j]
        if abs(a.y - b.y) > 1e-9:
            raise ValueError(f"Elemento {t.elemento}: las cargas de piso solo se trasladan a vigas horizontales")
        Lg = modelo.longitud(el)
        traza = []
        m_real = None
        if t.reparto == "una_direccion":
            area = t.ancho_aferente_m * Lg
            area_eq = area
            traza.append(f"Una dirección: ancho aferente {t.ancho_aferente_m:g} m × {Lg:g} m = {area:.4g} m²")
        else:
            area, area_eq, m_real = 0.0, 0.0, 0.0
            for p in t.paneles:
                lado = p.lado_corto_m if p.viga_en == "lado_corto" else p.lado_largo_m
                if abs(lado - Lg) > TOL_LONGITUD * Lg:
                    raise ValueError(f"Elemento {t.elemento}: el {p.viga_en.replace('_', ' ')} del panel ({lado:g} m) no "
                                     f"coincide con la longitud de la viga ({Lg:g} m)")
                cargas4 = [_panel(1.0, Panel(lado_corto_m=p.lado_corto_m, lado_largo_m=p.lado_largo_m, viga_en=v))[0]
                           for v in ("lado_corto", "lado_corto", "lado_largo", "lado_largo")]
                if abs(sum(cargas4) - p.lado_corto_m * p.lado_largo_m) > TOL * p.lado_corto_m * p.lado_largo_m:
                    raise ValueError("Abstención: el reparto del panel no conserva la carga")
                _, ap, mp = _panel(D, p)
                area += ap
                m_real += mp
                area_eq += ap if s.equivalente_dos_direcciones == "carga_total" else 8 * _panel(1.0, p)[2] / Lg
                forma = "triángulo" if p.viga_en == "lado_corto" else "trapecio"
                traza.append(f"Panel {p.lado_corto_m:g} × {p.lado_largo_m:g} m, viga en el {p.viga_en.replace('_', ' ')}: "
                             f"{forma}, área aferente {ap:.4g} m²")
        if t.reparto == "dos_direcciones" and s.equivalente_dos_direcciones == "momento":
            traza.append(f"Criterio de igual momento al centro: área equivalente {area_eq:.4g} m² (real {area:.4g} m²)")
        wd = D * area_eq / Lg + t.lineal_muerta_kn_m
        wl = L * area_eq / Lg
        traza.append(f"D: {D:g} kN/m² × {area_eq:.4g} m² / {Lg:g} m = {D * area_eq / Lg:.4g} kN/m")
        if t.lineal_muerta_kn_m:
            traza.append(f"D lineal: {t.descripcion_lineal} = {t.lineal_muerta_kn_m:g} kN/m")
        traza.append(f"L: {L:g} kN/m² × {area_eq:.4g} m² / {Lg:g} m = {wl:.4g} kN/m")
        if m_real is not None:
            m_real += t.lineal_muerta_kn_m * Lg * Lg / 8
        aportes.append(AporteTributario(elemento=t.elemento, longitud_m=Lg, area_aferente_m2=area, area_equivalente_m2=area_eq, muerta_kn_m=wd,
                                        viva_kn_m=wl, momento_simple_real_d_knm=m_real,
                                        momento_simple_uniforme_d_knm=wd * Lg * Lg / 8, traza=traza))
    combinaciones = []
    for nombre, fd, fl, ref in COMBINACIONES:
        unif = {a.elemento: fd * a.muerta_kn_m + fl * a.viva_kn_m for a in aportes}
        total = sum(unif[a.elemento] * a.longitud_m for a in aportes)
        r = modelo.resolver(Caso(nombre, {}, unif))
        ry = float(sum(v[1] for v in r.reacciones.values()))
        res = abs(ry - total) / max(total, 1e-12)
        if res > 1e-8:
            raise ValueError(f"Abstención: en {nombre} las reacciones ({ry:.6g} kN) no equilibran la carga tributaria "
                             f"({total:.6g} kN)")
        combinaciones.append(CombinacionTributaria(caso=CasoIn(nombre=nombre, uniformes=unif), referencia=ref,
                                                   carga_total_kn=total, reaccion_vertical_total_kn=ry, residuo=res))
    adv = ["Las combinaciones son solo gravitacionales (B.2.4-1 y B.2.4-2 sin Lr, G, S, W ni E); las de sismo y viento "
           "van en los endpoints de análisis sísmico."]
    if s.equivalente_dos_direcciones == "carga_total":
        adv.append("Dos direcciones con uniforme de igual carga total: reacciones y axiales correctos, pero el momento al "
                   "centro de las vigas SUBESTIMA el del triángulo o trapecio real (compare los dos momentos de "
                   "referencia por elemento).")
    elif s.equivalente_dos_direcciones == "momento":
        adv.append("Dos direcciones con uniforme de igual momento al centro: el momento de tramo se conserva y las "
                   "reacciones y axiales quedan sobrestimadas (conservador); la carga total del modelo supera la real.")
    sin = [k for k in range(m) if k not in {a.elemento for a in aportes}]
    if sin:
        adv.append(f"Elementos sin carga tributaria: {sin} (columnas o vigas sin losa).")
    largos = sorted({(p.lado_corto_m, p.lado_largo_m) for t in s.tributarias for p in t.paneles or [] if p.lado_largo_m > 2 * p.lado_corto_m})
    if largos:
        adv.append("Paneles con más de 2 veces de largo que de ancho (" + ", ".join(f"{a:g} × {b:g} m" for a, b in largos) + "): la losa trabaja en "
                   "UNA dirección, la corta (C.13.1.6.2). El reparto a 45° sigue siendo válido para las vigas, pero diseñe la losa como de una dirección.")
    if any(t.reparto == "una_direccion" for t in s.tributarias):
        adv.append("Declaró reparto en una dirección: solo vale si la losa es nervada o colaborante, tiene libres los otros dos bordes o su largo pasa "
                   "de 2 veces su ancho (C.13.1.6). Compruébelo con /concreto/losa-clasificacion.")
    pasos = [f"Cargas de superficie: D = {D:g} kN/m², L = {L:g} kN/m² ({s.cargas.origen}).",
             f"Áreas aferentes de {len(aportes)} vigas; en dos direcciones, líneas a 45° y Σ bordes = a·b por panel.",
             "w = q · área aferente / longitud + cargas lineales declaradas.",
             *[f"{c.caso.nombre} ({c.referencia}): carga {c.carga_total_kn:.4g} kN, ΣRy {c.reaccion_vertical_total_kn:.4g} kN "
               f"(residuo {c.residuo:.1e})" for c in combinaciones]]
    return ResultadoTributarias(
        valor=ValorTributarias(origen_cargas=s.cargas.origen, aportes=aportes, combinaciones=combinaciones, pasos=pasos),
        unidad_si="kN/m², kN/m, kN, kN·m, m²",
        ecuacion="w = q·A_af/L; triángulo q·a²/4, trapecio q·a(2b − a)/4; U = 1,4D y 1,2D + 1,6L",
        referencia_normativa="NSR-10 B.2.4.2 (combinaciones B.2.4-1 y B.2.4-2); reparto por áreas aferentes (épica #1237)",
        supuestos=["Losa apoyada en las vigas del pórtico; en dos direcciones, paneles con líneas de rotura a 45°.",
                   "D y L de superficie uniformes en todo el piso del pórtico."],
        en_borde_dominio=False, advertencias=adv)
