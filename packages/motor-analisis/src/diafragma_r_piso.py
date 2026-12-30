"""Indicador R_piso: ¿el diafragma rígido equivocará en más de 5 % el cortante o la deriva de los muros? (teoría E, #642)

Estado: CANDIDATA. Orienta y no autoriza: R_piso no reemplaza la verificación de NSR-10 A.3.6.7.2 (a) (p. A-47), que
sigue siendo la del modelo con diafragma semirrígido.

Cálculo a mano (el mismo de la validación, `validacion/teoria_e3_irregular.r_piso_general`):
- La losa es una viga Timoshenko de luz S (lado perpendicular a la carga) y peralte B (lado paralelo), con
  E = fe·Ec, I = t·B³/12 y A_s = 5/6·t·B, apoyada rígidamente en cada línea de muros paralelos a la carga.
- c = flecha máxima bajo carga uniforme / carga total.
- Los muros paralelos a la carga forman un voladizo con EI = Σ 0,70·Ec·tw·l³/12 (C.10.10.4.1 a) y fuerzas F_i ∝ i.
- R_piso = máx_i c·|F_i − F_{i−1}| / máx deriva de piso del voladizo (adimensional).

Umbral R* = 0,008451. Se ajustó con la regla corregida sobre los datos ya vistos de HE5b2 (8 964 pares; ver
`validacion/PRERREGISTRO_TEORIA_E3.md`). R_piso > R* indica error ≥ 5 % probable: modele el diafragma semirrígido.

Ámbito (lo que se validó):
- solo plantas regulares (E3 NO PASA en irregulares, #644);
- al menos dos líneas de muros paralelos a la carga;
- 3 a 12 pisos de 3,0 m; losa de 0,05 a 0,15 m; fe de 0,25 a 1,0;
- muros de 4 a 8 m de largo y 0,15 a 0,30 m de espesor;
- relación S/B de 1/3 a 3.
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import List, Literal, Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import AVISO_RESPONSABILIDAD  # noqa: E402
from contrato_motor.abstencion import reglas_aplicables as _reglas  # noqa: E402

R_ESTRELLA = 0.008451180877770123
NU = 0.2
FC_MURO = 0.70
TEMA = "diafragma_rigido_r_piso"
REFERENCIA = ("Teoría E (#642): validada en 864 edificios nuevos (1 728 pares), AUC 0,951 [IC95 0,942–0,960] y exactitud "
              "balanceada 0,872 con el código preregistrado; no inferior al cociente de NSR-10 A.3.6.7.2 (a) "
              "calculado con el modelo semirrígido. En plantas irregulares NO PASA (E3, #644: AUC 0,571).")
DOMINIO = {"n_pisos": (3, 12), "altura_entrepiso_m": (3.0, 3.0), "espesor_losa_m": (0.05, 0.15),
           "factor_rigidez_losa": (0.25, 1.0), "longitud_muro_m": (4.0, 8.0), "espesor_muro_m": (0.15, 0.30),
           "relacion_S_B": (1 / 3, 3.0)}
Irregularidad = Literal["1aP", "1bP", "2P", "3P", "4P", "5P"]


class MuroIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    direccion: Literal["x", "y"] = Field(description="Dirección del plano del muro: resiste la carga en esa dirección")
    posicion_m: float = Field(ge=0, le=1000, allow_inf_nan=False,
                              description="Coordenada perpendicular al muro: la y de un muro en X, la x de un muro en Y")
    longitud_m: float = Field(gt=0, le=60, allow_inf_nan=False)
    espesor_m: float = Field(gt=0, le=1.0, allow_inf_nan=False)


class SolicitudRPiso(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    largo_x_m: float = Field(gt=0, le=500, allow_inf_nan=False, description="Rectángulo envolvente de la planta")
    largo_y_m: float = Field(gt=0, le=500, allow_inf_nan=False)
    espesor_losa_m: float = Field(gt=0, le=1.0, allow_inf_nan=False,
                                  description="Espesor efectivo de la losa en su plano (m)")
    fc_mpa: float = Field(ge=17.5, le=70, allow_inf_nan=False, description="Ec = 4700·√f'c (C.8.5.1), losa y muros")
    factor_rigidez_losa: float = Field(0.5, gt=0, le=1.0, allow_inf_nan=False,
                                       description="fe: fracción de Ec en el plano de la losa (fisuración)")
    n_pisos: int = Field(ge=1, le=60)
    altura_entrepiso_m: float = Field(gt=0, le=10, allow_inf_nan=False)
    muros: List[MuroIn] = Field(min_length=1, max_length=400)
    irregularidades_planta: List[Irregularidad] = Field(
        max_length=20,
        description="Irregularidades en planta de la Tabla A.3-6 que el ingeniero identificó; [] si la planta es regular")

    @model_validator(mode="after")
    def _muros_dentro(self):
        for m in self.muros:
            lado = self.largo_y_m if m.direccion == "x" else self.largo_x_m
            if m.posicion_m > lado + 1e-9:
                raise ValueError(f"muro en {m.direccion} con posición {m.posicion_m} m fuera de la planta (0 a {lado} m)")
        lineas: dict[tuple[str, float], float] = defaultdict(float)
        for m in self.muros:                                              # #642: 60 m de muro en una planta de 3 m, o un muro repetido
            lineas[m.direccion, round(m.posicion_m, 2)] += m.longitud_m
        for (d, pos), largo in lineas.items():
            lado = self.largo_x_m if d == "x" else self.largo_y_m
            if largo > lado + 1e-9:
                raise ValueError(f"los muros en {d} de la línea {pos:g} m suman {largo:g} m y la planta mide {lado:g} m en esa "
                                 "dirección: revise las longitudes o si hay un muro repetido")
        return self


class RPisoDireccion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    direccion_carga: Literal["x", "y"]
    lineas_de_muros: int
    resolucion_malla_m: Optional[float] = Field(None, description="Largo de elemento base de la viga equivalente (S/240); los "
                                                                  "apoyos van en sus coordenadas reales (#1139)")
    r_piso: Optional[float]
    r_estrella: float
    supera_umbral: Optional[bool]
    recomendacion: Literal["MODELAR_SEMIRRIGIDO", "SIN_INDICIO_DE_ERROR", "NO_APLICA"]
    motivo: str


class VerificacionRPiso(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: Literal["CANDIDATA"] = "CANDIDATA"
    direcciones: List[RPisoDireccion]
    unidad_si: Literal["adimensional"] = "adimensional"
    ecuacion: str
    referencia: str
    referencia_normativa: str
    en_borde_dominio: bool
    uso: Literal["tamizaje"] = "tamizaje"
    supuestos: List[str]
    advertencias: List[str]
    aviso_responsabilidad_profesional: str = AVISO_RESPONSABILIDAD


def ec_kn_m2(fc_mpa: float) -> float:
    return 4700 * math.sqrt(fc_mpa) * 1000.0


N_ELEMENTOS = 240


def malla_viga(S: float, apoyos, n: int = N_ELEMENTOS) -> tuple[np.ndarray, list[int]]:
    """Nodos de la viga: la malla uniforme de n elementos MÁS las coordenadas reales de los apoyos (#1139).

    Antes cada apoyo se proyectaba al nodo más cercano: dos líneas a menos de medio elemento caían en el mismo nodo
    (matriz singular → HTTP 500) y, cerca de ese límite, la flecha cambiaba hasta 50 %. Ahora cada apoyo es un nodo; el
    nodo uniforme a menos de un cuarto de elemento de un apoyo se reemplaza por él, para no crear elementos diminutos.
    Con apoyos que ya caen en nodos (los casos de la validación) la malla es la misma de antes."""
    le = S / n
    xs_apoyo = sorted({min(max(float(a), 0.0), S) for a in apoyos})
    grid = [k * le for k in range(n + 1)]
    xs = sorted(set(xs_apoyo) | {x for x in grid if all(abs(x - a) >= 0.25 * le for a in xs_apoyo)})
    x = np.array(xs)
    idx = [int(np.argmin(np.abs(x - a))) for a in xs_apoyo]
    return x, idx


def flecha_viga(S: float, B: float, t: float, E: float, apoyos, n: int = N_ELEMENTOS) -> float:
    """Flecha máxima de una viga Timoshenko con apoyos rígidos en `apoyos` bajo carga uniforme w = 1 kN/m."""
    G = E / (2 * (1 + NU))
    EI, GA = E * t * B**3 / 12, 5 / 6 * G * t * B
    x, idx = malla_viga(S, apoyos, n)
    if len(set(idx)) < 2:
        raise ValueError(f"la viga equivalente de R_piso necesita dos apoyos distintos; se recibió {list(apoyos)}")
    nd = 2 * len(x)
    K, F = np.zeros((nd, nd)), np.zeros(nd)
    for e, le in enumerate(np.diff(x)):
        phi = 12 * EI / (GA * le**2)
        k = EI / (le**3 * (1 + phi)) * np.array([
            [12, 6 * le, -12, 6 * le], [6 * le, (4 + phi) * le**2, -6 * le, (2 - phi) * le**2],
            [-12, -6 * le, 12, -6 * le], [6 * le, (2 - phi) * le**2, -6 * le, (4 + phi) * le**2]])
        ix = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        K[np.ix_(ix, ix)] += k
        F[ix] += np.array([le / 2, le**2 / 12, le / 2, -le**2 / 12])
    fijos = {2 * k for k in idx}
    libres = [i for i in range(nd) if i not in fijos]
    u = np.zeros(nd)
    try:
        u[libres] = np.linalg.solve(K[np.ix_(libres, libres)], F[libres])
    except np.linalg.LinAlgError as e:                         # nunca como HTTP 500 (#1139)
        raise ValueError(f"la viga equivalente de R_piso no es resoluble con apoyos en {list(apoyos)}: {e}") from e
    return float(np.abs(u[0::2]).max())


def deriva_muro_max(N: int, EI: float, F, H: float) -> float:
    """Deriva de piso máxima de un voladizo con cargas puntuales F_i a la altura i·H."""
    h = np.arange(1, N + 1) * H
    z = np.concatenate([[0.0], h])
    u = np.zeros(N + 1)
    for Fi, hi in zip(F, h):
        u += Fi * np.where(z <= hi, z**2 * (3 * hi - z), hi**2 * (3 * z - hi)) / (6 * EI)
    return float(np.max(np.diff(u)))


def r_piso(s: SolicitudRPiso, d: Literal["x", "y"]) -> tuple[Optional[float], int]:
    """R_piso para la carga en la dirección d, y el número de líneas de muros paralelos a ella."""
    paralelos = [m for m in s.muros if m.direccion == d]
    lineas = sorted({round(m.posicion_m, 2) for m in paralelos})
    if len(lineas) < 2:
        return None, len(lineas)
    S, B = (s.largo_x_m, s.largo_y_m) if d == "y" else (s.largo_y_m, s.largo_x_m)
    ec = ec_kn_m2(s.fc_mpa)
    c = flecha_viga(S, B, s.espesor_losa_m, s.factor_rigidez_losa * ec, lineas) / S
    F = np.arange(1, s.n_pisos + 1, dtype=float)
    F *= 1000.0 / F.sum()
    EI = sum(ec * FC_MURO * m.espesor_m * m.longitud_m**3 / 12 for m in paralelos)
    salto = c * np.abs(np.diff(np.concatenate([[0.0], F])))
    return float(salto.max() / deriva_muro_max(s.n_pisos, EI, F, s.altura_entrepiso_m)), len(lineas)


def _fuera_de_dominio(s: SolicitudRPiso) -> list[str]:
    fuera = []

    def revisar(nombre, valor, etiqueta):
        lo, hi = DOMINIO[nombre]
        if not (lo - 1e-9 <= valor <= hi + 1e-9):
            fuera.append(f"{etiqueta} = {valor:g} (estudiado: {lo:g} a {hi:g})")

    revisar("n_pisos", s.n_pisos, "número de pisos")
    revisar("altura_entrepiso_m", s.altura_entrepiso_m, "altura de entrepiso (m)")
    revisar("espesor_losa_m", s.espesor_losa_m, "espesor de losa (m)")
    revisar("factor_rigidez_losa", s.factor_rigidez_losa, "fe")
    for m in s.muros:
        revisar("longitud_muro_m", m.longitud_m, "longitud de muro (m)")
        revisar("espesor_muro_m", m.espesor_m, "espesor de muro (m)")
    revisar("relacion_S_B", s.largo_x_m / s.largo_y_m, "relación largo X / largo Y")
    return sorted(set(fuera))


def verificar_r_piso(s: SolicitudRPiso) -> VerificacionRPiso:
    planta = "irregular" if s.irregularidades_planta else "regular"
    reglas = _reglas({"tema": TEMA, "planta": planta})
    abstencion = next((r for r in reglas if r.accion == "ABSTENERSE"), None)
    avisos = [r.mensaje for r in reglas if r.accion != "ABSTENERSE"]
    fuera = _fuera_de_dominio(s)
    direcciones = []
    for d in ("x", "y"):
        if abstencion is not None:
            n_lin = len({round(m.posicion_m, 2) for m in s.muros if m.direccion == d})
            direcciones.append(RPisoDireccion(direccion_carga=d, lineas_de_muros=n_lin, resolucion_malla_m=(s.largo_x_m if d == "y" else s.largo_y_m) / N_ELEMENTOS, r_piso=None, r_estrella=R_ESTRELLA,
                                              supera_umbral=None, recomendacion="NO_APLICA",
                                              motivo=abstencion.mensaje + " Irregularidades declaradas: "
                                              + ", ".join(s.irregularidades_planta) + "."))
            continue
        r, n_lin = r_piso(s, d)
        if r is None:
            direcciones.append(RPisoDireccion(
                direccion_carga=d, lineas_de_muros=n_lin, resolucion_malla_m=(s.largo_x_m if d == "y" else s.largo_y_m) / N_ELEMENTOS, r_piso=None, r_estrella=R_ESTRELLA, supera_umbral=None,
                recomendacion="NO_APLICA",
                motivo=(f"Con {n_lin} línea(s) de muros paralelos a la carga en {d.upper()}, la losa como viga no tiene "
                        "dos apoyos: el giro lo resisten los muros perpendiculares (torsión) y R_piso no lo representa. "
                        "Use el modelo con diafragma semirrígido y la verificación de A.3.6.7.2 (a).")))
            continue
        supera = r > R_ESTRELLA
        direcciones.append(RPisoDireccion(
            direccion_carga=d, lineas_de_muros=n_lin, resolucion_malla_m=(s.largo_x_m if d == "y" else s.largo_y_m) / N_ELEMENTOS, r_piso=r, r_estrella=R_ESTRELLA, supera_umbral=supera,
            recomendacion="MODELAR_SEMIRRIGIDO" if supera else "SIN_INDICIO_DE_ERROR",
            motivo=(f"R_piso = {r:.4g} > R* = {R_ESTRELLA:.4g}: es probable que el diafragma rígido se equivoque en 5 % o "
                    "más en el cortante o la deriva de los muros. Modele el diafragma semirrígido."
                    if supera else
                    f"R_piso = {r:.4g} ≤ R* = {R_ESTRELLA:.4g}: no hay indicio de error de 5 % o más del diafragma rígido. "
                    "Esto no reemplaza la verificación de A.3.6.7.2 (a); en la validación, entre 1 de cada 8 y 1 de cada 4 casos con "
                    "error ≥ 5 % quedaron por debajo del umbral (E1 y control de E4).")))
    if fuera and abstencion is None:
        avisos.append("Fuera del rango validado, el umbral R* no está probado: " + "; ".join(fuera) + ".")
    avisos.append("Indicador CANDIDATA: falta un ejemplo publicado independiente y la revisión humana del paquete de "
                  "evidencia (PROTOCOLO_GRADUACION §3). Un optimizador propone; el ingeniero firma.")
    return VerificacionRPiso(
        direcciones=direcciones,
        ecuacion="R_piso = máx_i c·|F_i − F_(i−1)| / máx Δ_muros; c = flecha de la losa-viga Timoshenko sobre las líneas "
                 "de muros / carga total; Δ_muros del voladizo Σ0,70·Ec·tw·l³/12 con F_i ∝ i",
        referencia=REFERENCIA,
        referencia_normativa="NSR-10 A.3.6.7.2 (a), p. A-47 (diafragma flexible); Tabla A.3-6 (irregularidades en planta); "
                             "C.8.5.1 (Ec); C.10.10.4.1 (a) (0,70 Ig en muros)",
        en_borde_dominio=bool(fuera),
        supuestos=["Análisis lineal sin torsión accidental, con carga lateral triangular (F_i proporcional al nivel).",
                   "Losa de espesor uniforme sin aberturas; los muros paralelos a la carga son apoyos rígidos de la losa.",
                   "Muros de concreto en voladizo desde la base, sin deformación por cortante ni interacción con pórticos.",
                   "El umbral R* proviene de edificios simulados (3 vanos en X); no se ha contrastado con edificios reales."],
        advertencias=avisos,
    )
