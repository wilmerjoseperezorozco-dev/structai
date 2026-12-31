"""Salida con contrato uniforme de motor-topovia (#357): solo lo propio de topografía.

Se expone:
  - poligonal cerrada: cierre angular y lineal y compensación por Bowditch o Tránsito;
  - áreas por trapecios, volúmenes por áreas medias y diagrama de masas (Brückner);
  - elementos de la curva circular simple y su replanteo por deflexiones.

No se expone (ya existe en motor-vias o no está verificado):
  - el radio mínimo INVIAS (lo da /vias/geometrico) ni el número estructural SN (lo da /vias/pavimentos);
  - el diagrama de masas propio de engine.py, que multiplica el relleno por un factor de abundamiento y el corte por
    uno de compactación con valores por defecto; aquí la ordenada usa un solo factor de conversión que da el ingeniero.

Las tolerancias de cierre por orden (models.py) no están cotejadas contra un documento del IGAC: se reportan como
parámetros del paquete, con advertencia.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Annotated, List, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor, exigir  # noqa: E402

from .engine import calcular_curva_horizontal, calcular_poligonal_cerrada, calcular_volumenes, puntos_replanteo_curva  # noqa: E402
from .models import MetodoCompensacion, OrdenPoligonal, SeccionTransversal, Vertice  # noqa: E402

_ORDENES = {"primer_orden": OrdenPoligonal.PRIMER_ORDEN, "segundo_orden": OrdenPoligonal.SEGUNDO_ORDEN,
            "tercer_orden": OrdenPoligonal.TERCER_ORDEN, "topografico": OrdenPoligonal.TOPOGRAFICO,
            "preliminar": OrdenPoligonal.PRELIMINAR}
_METODOS = {"bowditch": MetodoCompensacion.BOWDITCH, "transito": MetodoCompensacion.TRANSITO}
_AVISO_TOL = ("Las tolerancias por orden son parámetros del paquete (models.py) sin cotejar contra un documento del "
              "IGAC: verifique la tolerancia que exige el contrato o la interventoría.")


# ── Poligonal cerrada ────────────────────────────────────────────────────────────────────────────────────────────────

class VerticeEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)

    id: str = Field(..., min_length=1, max_length=40)
    angulo_interior_deg: float = Field(..., gt=0, lt=360, allow_inf_nan=False,
                                       description="Ángulo interior en el vértice, grados decimales")
    distancia_al_siguiente_m: float = Field(..., gt=0, le=100_000, allow_inf_nan=False,
                                            description="Distancia horizontal al vértice siguiente")


class SolicitudPoligonal(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)

    vertices: List[VerticeEntrada] = Field(..., min_length=3, max_length=200)
    azimut_inicial_deg: float = Field(..., ge=0, lt=360, allow_inf_nan=False,
                                      description="Azimut del lado del primer vértice al segundo")
    norte_inicial_m: float = Field(..., allow_inf_nan=False)
    este_inicial_m: float = Field(..., allow_inf_nan=False)
    orden: Literal["primer_orden", "segundo_orden", "tercer_orden", "topografico", "preliminar"]
    metodo: Literal["bowditch", "transito"]

    @model_validator(mode="after")
    def _ids_unicos(self):
        ids = [v.id for v in self.vertices]
        if len(set(ids)) != len(ids):
            raise ValueError("Los identificadores de los vértices deben ser únicos.")
        return self


def poligonal_cerrada(s: SolicitudPoligonal) -> dict[str, ResultadoMotor]:
    orden = exigir(s.orden, _ORDENES, "tolerancias del paquete (models.py)", "Orden")
    metodo = exigir(s.metodo, _METODOS, "métodos de compensación", "Método")
    r = calcular_poligonal_cerrada(
        [Vertice(id=v.id, angulo_horizontal=v.angulo_interior_deg, distancia_al_siguiente=v.distancia_al_siguiente_m)
         for v in s.vertices],
        s.azimut_inicial_deg, s.norte_inicial_m, s.este_inicial_m, orden=orden, metodo=metodo)
    n = len(s.vertices)
    base = [f"{n} vértices; ángulos interiores medidos a la derecha (sentido horario) desde el vértice anterior, "
            "con el recorrido en sentido antihorario",
            f"azimut inicial {s.azimut_inicial_deg:g}° del lado {s.vertices[0].id}→{s.vertices[1].id}",
            f"orden {s.orden}; compensación {s.metodo}"]
    adv_ang = [] if r.cumple_angular else ["El error angular supera la tolerancia: repita las lecturas antes de compensar."]
    adv_lin = [] if r.cumple_lineal else ["La precisión lineal no alcanza la del orden pedido: la compensación reparte un "
                                          "error que no debería repartirse."]
    cierra = bool(r.cumple_angular and r.cumple_lineal)                 # #704: sin cierre no hay coordenadas compensadas
    out = {
        "cierre_angular": ResultadoMotor(
            valor={"suma_observada_deg": round(r.suma_angulos_observados, 6), "suma_teorica_deg": r.suma_angulos_teorica,
                   "error_seg": round(r.error_angular, 1), "tolerancia_seg": round(r.tolerancia_angular, 1),
                   "cumple": bool(r.cumple_angular)},
            unidad_si="segundos de arco", ecuacion="Σ teórica = (n − 2)·180°; tolerancia = k·√n; corrección = −e/n por vértice",
            referencia_normativa="Cierre angular de poligonal cerrada (topografía clásica); k por orden: models.py",
            supuestos=base, en_borde_dominio=False, advertencias=[_AVISO_TOL] + adv_ang),
        "cierre_lineal": ResultadoMotor(
            valor={"error_norte_m": round(r.error_norte, 4), "error_este_m": round(r.error_este, 4),
                   "error_lineal_m": round(r.error_lineal, 4), "perimetro_m": round(r.perimetro, 3),
                   "precision_1_en": (round(r.precision) if math.isfinite(r.precision) else None),
                   "precision_requerida_1_en": round(r.precision_requerida), "cumple": bool(r.cumple_lineal)},
            unidad_si="m", ecuacion="e = √(ΣΔN² + ΣΔE²); precisión = 1 : (perímetro / e)",
            referencia_normativa="Cierre lineal de poligonal cerrada (topografía clásica); precisión por orden: models.py",
            supuestos=base + ["precision_1_en = null si el error lineal es menor que 0,1 mm: la precisión no es significativa "
                                        "(ruido de punto flotante, #441)"], en_borde_dominio=False,
            advertencias=[_AVISO_TOL] + adv_lin),
        ("coordenadas_compensadas" if cierra else "coordenadas_preliminares"): ResultadoMotor(
            valor=[{"id": p.id, "norte_m": round(p.norte, 4), "este_m": round(p.este, 4)} for p in r.coordenadas_finales],
            unidad_si="m",
            ecuacion=("Bowditch: c = −e·(d / perímetro) por lado" if s.metodo == "bowditch" else
                      "Tránsito: c = −e·(|Δ| / Σ|Δ|) por lado y por componente"),
            referencia_normativa="Compensación de poligonales por el método de la brújula (Bowditch) o del tránsito",
            supuestos=base, en_borde_dominio=not cierra,
            advertencias=[] if cierra else ["NO USAR PARA REPLANTEO: el cierre no cumple la tolerancia del orden pedido. Estas coordenadas "
                                            "reparten un error que hay que buscar en campo."] + adv_ang + adv_lin),
    }
    return out


# ── Volúmenes y diagrama de masas ────────────────────────────────────────────────────────────────────────────────────

class SeccionEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)

    abscisa_m: float = Field(..., ge=0, le=1_000_000, allow_inf_nan=False)
    puntos: List[Annotated[List[float], Field(max_length=2)]] = Field(
        ..., min_length=2, max_length=200,
        description="(distancia al eje m, terreno − plantilla m); positivo = corte, negativo = relleno. La plantilla "
                    "incluye corona y taludes de diseño")

    @model_validator(mode="after")
    def _finitos_y_distintos(self):
        if any(len(p) != 2 for p in self.puntos):
            raise ValueError("Cada punto de la sección es un par [distancia al eje, terreno − plantilla].")
        if not all(math.isfinite(x) and math.isfinite(y) for x, y in self.puntos):
            raise ValueError("Los puntos de la sección deben ser finitos.")
        xs = [x for x, _ in self.puntos]
        if len(set(xs)) != len(xs):
            raise ValueError("Dos puntos de una sección no pueden tener la misma distancia al eje.")
        return self


class SolicitudVolumenes(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)

    secciones: List[SeccionEntrada] = Field(..., min_length=2, max_length=2000)
    factor_conversion_corte: float = Field(
        ..., gt=0.3, le=2.0, allow_inf_nan=False,
        description="Volumen de terraplén compactado que da 1 m³ de corte en banco (lo fija el estudio de suelos)")

    @model_validator(mode="after")
    def _abscisas_crecientes(self):
        a = [x.abscisa_m for x in self.secciones]
        if any(b <= c for c, b in zip(a, a[1:])):
            raise ValueError("Las abscisas deben ser estrictamente crecientes.")
        return self


def volumenes_masas(s: SolicitudVolumenes) -> dict[str, ResultadoMotor]:
    secc = [SeccionTransversal(abscisa=x.abscisa_m, puntos=[(p[0], p[1]) for p in x.puntos], cota_eje_terreno=0.0)
            for x in s.secciones]
    vols, _ = calcular_volumenes(secc)
    fh = s.factor_conversion_corte
    masa, diagrama = 0.0, [{"abscisa_m": s.secciones[0].abscisa_m, "ordenada_m3": 0.0}]
    for v in vols:
        masa += v.volumen_corte * fh - v.volumen_relleno
        diagrama.append({"abscisa_m": v.abscisa_fin, "ordenada_m3": round(masa, 2)})
    vc, vr = sum(v.volumen_corte for v in vols), sum(v.volumen_relleno for v in vols)
    base = [f"{len(s.secciones)} secciones, {len(vols)} tramos",
            "área por trapecios entre los puntos dados; un tramo que cruza la plantilla se parte en el punto de cruce",
            "las secciones no se extrapolan: fuera del primer y último punto no hay área"]
    adv_vol = ["Las áreas medias sobrestiman el volumen entre secciones muy distintas; el prismoide exige secciones "
               "intermedias."]
    paso = [v for v in vols if (v.area_corte_1 > 0 and v.area_relleno_2 > 0 and v.area_relleno_1 == v.area_corte_2 == 0)
            or (v.area_relleno_1 > 0 and v.area_corte_2 > 0 and v.area_corte_1 == v.area_relleno_2 == 0)]
    if paso:
        adv_vol.append("Entre K" + ", K".join(f"{v.abscisa_inicio:g} y K{v.abscisa_fin:g}" for v in paso[:5])
                       + (f" y {len(paso) - 5} tramos más" if len(paso) > 5 else "")
                       + " se pasa de corte pleno a relleno pleno: las áreas medias reparten los dos volúmenes por todo el tramo y "
                         "los sobrestiman (el doble si las dos áreas son iguales). Añada la sección del punto de paso.")
    return {
        "volumenes": ResultadoMotor(
            valor={"corte_m3": round(vc, 2), "relleno_m3": round(vr, 2),
                   "tramos": [{"abscisa_inicio_m": v.abscisa_inicio, "abscisa_fin_m": v.abscisa_fin,
                               "area_corte_1_m2": round(v.area_corte_1, 3), "area_corte_2_m2": round(v.area_corte_2, 3),
                               "area_relleno_1_m2": round(v.area_relleno_1, 3),
                               "area_relleno_2_m2": round(v.area_relleno_2, 3),
                               "corte_m3": round(v.volumen_corte, 2), "relleno_m3": round(v.volumen_relleno, 2)}
                              for v in vols]},
            unidad_si="m³", ecuacion="V = L·(A1 + A2)/2 (áreas medias)",
            referencia_normativa="Cubicación por áreas medias de secciones transversales (topografía vial)",
            supuestos=base, en_borde_dominio=False, advertencias=adv_vol),
        "diagrama_masas": ResultadoMotor(
            valor=diagrama, unidad_si="m³",
            ecuacion="ordenada = Σ (Vcorte·Fh − Vrelleno), con Fh = factor de conversión del corte",
            referencia_normativa="Diagrama de masas (Brückner)",
            supuestos=base + [f"Fh = {fh:g} (dato del ingeniero)"], en_borde_dominio=False,
            advertencias=["Ordenada que sube = sobra corte; que baja = falta material. No incluye distancias de acarreo "
                          "ni préstamos."]),
    }


# ── Curva circular simple ────────────────────────────────────────────────────────────────────────────────────────────

MAX_ESTACAS = 5000


class SolicitudCurva(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)

    radio_m: float = Field(..., gt=0, le=10_000, allow_inf_nan=False)
    deflexion_deg: float = Field(..., gt=0, lt=180, allow_inf_nan=False, description="Ángulo de deflexión Δ en el PI")
    pi_abscisa_m: float = Field(..., ge=0, le=1_000_000, allow_inf_nan=False)
    intervalo_m: float = Field(..., ge=0.01, le=50, allow_inf_nan=False,
                               description="Longitud de arco entre estacas; mínimo 1 cm, porque las abscisas salen al milímetro (#443)")

    @model_validator(mode="after")
    def _pc_no_negativo(self):
        if self.pi_abscisa_m - self.radio_m * math.tan(math.radians(self.deflexion_deg) / 2) < 0:
            raise ValueError("La tangente es mayor que la abscisa del PI: el PC quedaría en abscisa negativa.")
        largo = self.radio_m * math.radians(self.deflexion_deg)
        if largo < 0.01:
            raise ValueError(f"La curva mide {largo * 1000:.2g} mm: no se puede replantear. Revise el radio y la deflexión.")
        n = largo / self.intervalo_m
        if n > MAX_ESTACAS:                                      # #737: un intervalo diminuto pedía hasta 1e14 puntos
            raise ValueError(f"El intervalo pide {n:,.0f} estacas y el máximo es {MAX_ESTACAS}: aumente intervalo_m.")
        return self


def curva_circular(s: SolicitudCurva) -> dict[str, ResultadoMotor]:
    c = calcular_curva_horizontal(s.radio_m, s.deflexion_deg, s.pi_abscisa_m)
    pts = puntos_replanteo_curva(c, s.intervalo_m)
    base = [f"R = {s.radio_m:g} m; Δ = {s.deflexion_deg:g}°; PI en K{s.pi_abscisa_m:g}",
            "curva circular simple, sin espirales de transición"]
    borde = s.deflexion_deg >= 120
    return {
        "elementos": ResultadoMotor(
            valor={"tangente_m": round(c.tangente, 3), "longitud_curva_m": round(c.longitud, 3),
                   "externa_m": round(c.externa, 3), "ordenada_media_m": round(c.ordenada_media, 3),
                   "cuerda_larga_m": round(c.cuerda_larga, 3), "pc_abscisa_m": round(c.pc_abscisa, 3),
                   "pt_abscisa_m": round(c.pt_abscisa, 3)},
            unidad_si="m", ecuacion="T = R·tan(Δ/2); L = R·Δ; E = R·(sec(Δ/2) − 1); M = R·(1 − cos(Δ/2)); CL = 2R·sen(Δ/2)",
            referencia_normativa="Elementos de la curva circular simple (diseño geométrico de vías)",
            supuestos=base, en_borde_dominio=borde,
            advertencias=["No verifica el radio mínimo ni el peralte: use /vias/geometrico."]
            + (["Δ ≥ 120°: tangentes muy largas; revise si conviene otra solución."] if borde else [])),
        "replanteo": ResultadoMotor(
            valor=[{"abscisa_m": round(a, 3), "deflexion_acumulada_deg": round(d, 6), "cuerda_desde_pc_m": round(k, 3)}
                   for a, d, k in pts],
            unidad_si="m", ecuacion="δ = l/(2R) (rad); cuerda desde el PC = 2R·sen(δ)",
            referencia_normativa="Replanteo de curva circular por deflexiones desde el PC",
            supuestos=base + [f"estacas cada {s.intervalo_m:g} m de arco medidos desde el PC (no a abscisas redondas)"],
            en_borde_dominio=False),
    }
