"""Capacidad axial a compresión de un pilote individual en suelo estratificado (NSR-10 H.4.4 y H.4.7).

Fricción y punta se evalúan por separado, cada una con su factor de seguridad (H.4.4.1, último párrafo):

  Fricción, suelo drenado  (H.2.4-4, H.4.7-2):  τF = c' + K·σ'v·tanφ'     τL = 2/3·τF
  Fricción, suelo no drenado (H.2-6, H.4.7-3):  τF = Su                   τL = α·Su,
                                                α = 0.2 + 0.8·exp[0.35 − 2·Su/PA] ≤ 1.0
  Admisible por fricción:  Qs,adm = Σ τL·p·Δz / FSL     FSL = F_SB de la Tabla H.2.4-1
  Punta:                   Qp,adm = qp,ult·Ap / F_SICP  F_SICP de la Tabla H.4.7-1

La NSR-10 no da fórmula de resistencia por punta. En arcilla se usa qp,ult = 9·Su (Skempton, 1951). En suelo drenado
la resistencia por punta debe venir del estudio geotécnico; con SPT, el camino del CCP-14 (Meyerhof y método β) está en
`arena_spt.py`. La roca (H.4.7-4) queda fuera hasta verificar la ecuación con el PDF oficial.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional, Sequence

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import exigir  # noqa: E402
from contrato_motor.entradas import es_magnitud  # noqa: E402

PA_KPA = 101.325          # presión atmosférica, H.4.7-3
GAMMA_W = 9.81            # kN/m³
NC_PUNTA_ARCILLA = 9.0    # Skempton (1951), pilote profundo
FACTOR_TAU_L = 2.0 / 3.0  # H.4.7-2

Combinacion = Literal["cm_cv_normal", "cm_cv_maxima", "cm_cv_sismo"]
# Tabla H.4.7-1: F_SICP mínimos (diseño), capacidad por punta de cimentaciones profundas
FS_PUNTA = {"cm_cv_normal": 3.0, "cm_cv_maxima": 2.5, "cm_cv_sismo": 1.5}
# Tabla H.2.4-1, diseño: FSBM (análisis en esfuerzos efectivos) y FSBUM (con Su; no se permite en seudo-estático)
FS_FRICCION_DRENADO = {"cm_cv_normal": 1.50, "cm_cv_maxima": 1.25, "cm_cv_sismo": 1.10}
FS_FRICCION_NO_DRENADO = {"cm_cv_normal": 1.80, "cm_cv_maxima": 1.40}

_REF = "NSR-10 H.4.4 / H.4.7"


@dataclass(frozen=True)
class Estrato:
    espesor_m: float
    gamma_kn_m3: float                      # peso unitario sobre el nivel freático
    comportamiento: Literal["drenado", "no_drenado"]
    gamma_sat_kn_m3: Optional[float] = None  # obligatorio si el estrato queda (en parte) bajo el nivel freático
    su_kpa: Optional[float] = None           # no drenado
    c_kpa: Optional[float] = None            # drenado: c'
    phi_deg: Optional[float] = None          # drenado: φ'
    k_lateral: Optional[float] = None        # drenado: K = σ'h/σ'v en el fuste (sin valor por defecto)
    qp_ult_kpa: Optional[float] = None       # drenado: resistencia última por punta del estudio geotécnico


@dataclass(frozen=True)
class Pilote:
    seccion: Literal["circular", "cuadrada"]
    ancho_m: float                           # diámetro o lado
    longitud_m: float                        # cabeza en z = 0 (superficie del perfil)
    tipo: Literal["hincado", "excavado"]

    @property
    def perimetro_m(self) -> float:
        return math.pi * self.ancho_m if self.seccion == "circular" else 4.0 * self.ancho_m

    @property
    def area_punta_m2(self) -> float:
        return math.pi * self.ancho_m ** 2 / 4.0 if self.seccion == "circular" else self.ancho_m ** 2


def _falla(msg: str) -> None:
    raise ValueError(f"{msg} ({_REF}).")


def alfa_nsr10(su_kpa: float) -> float:
    """α de la ecuación H.4.7-3, acotado a 1.0."""
    if not (math.isfinite(su_kpa) and su_kpa > 0):
        _falla(f"Su debe ser positivo y finito; se recibió {su_kpa!r}")
    return min(1.0, 0.2 + 0.8 * math.exp(0.35 - 2.0 * su_kpa / PA_KPA))


def _validar_nivel_freatico(nivel_freatico_m: Optional[float]) -> None:
    """None = sin nivel freático modelado. Un NaN o +inf no es "sin agua": se rechaza (#698)."""
    if nivel_freatico_m is None:
        return
    if not es_magnitud(nivel_freatico_m):
        _falla(f"El nivel freático debe ser un número finito o null (sin nivel freático); se recibió {nivel_freatico_m!r}")
    if nivel_freatico_m < 0:
        _falla("El nivel freático no puede ser negativo (z medido desde la superficie)")


def _validar_pilote(pilote: Pilote) -> None:
    for nombre in ("ancho_m", "longitud_m"):
        v = getattr(pilote, nombre)
        if not (es_magnitud(v) and v > 0):                       # #1021: True no es 1 m
            _falla(f"El pilote: {nombre} debe ser un número finito y positivo; se recibió {v!r}")


def _validar_peso_saturado(e, i: int) -> None:
    """γsat > γw, o el peso sumergido no es positivo y σ'v deja de crecer con la profundidad; y γsat ≥ γ, porque llenar de
    agua los poros del mismo suelo no puede volverlo más liviano (#1004). Aplica también si el estrato está en seco."""
    g = e.gamma_sat_kn_m3
    if g is None:
        return
    if not es_magnitud(g):
        _falla(f"Estrato {i}: gamma_sat_kn_m3 debe ser un número finito (no booleano); se recibió {g!r}")
    if not (g > GAMMA_W and g >= e.gamma_kn_m3):
        _falla(f"Estrato {i}: gamma_sat_kn_m3 debe ser mayor que el peso del agua ({GAMMA_W} kN/m³) y no menor que "
               f"gamma_kn_m3 ({e.gamma_kn_m3}); se recibió {g!r}")


def _validar_estrato(e: Estrato, i: int) -> None:
    for nombre in ("espesor_m", "gamma_kn_m3"):
        v = getattr(e, nombre)
        if not (es_magnitud(v) and v > 0):                       # #1021: True no es 1
            _falla(f"Estrato {i}: {nombre} debe ser positivo; se recibió {v!r}")
    _validar_peso_saturado(e, i)
    for nombre in ("su_kpa", "c_kpa", "phi_deg", "k_lateral", "qp_ult_kpa"):
        v = getattr(e, nombre)
        if v is not None and not es_magnitud(v):
            _falla(f"Estrato {i}: {nombre} debe ser un número finito (no booleano); se recibió {v!r}")
    if e.comportamiento == "no_drenado":
        if e.su_kpa is None:
            _falla(f"Estrato {i} no drenado: falta Su")
        alfa_nsr10(e.su_kpa)
    elif e.comportamiento == "drenado":
        for nombre in ("c_kpa", "phi_deg", "k_lateral"):
            if getattr(e, nombre) is None:
                _falla(f"Estrato {i} drenado: falta {nombre} (no se asume valor por defecto)")
        if e.c_kpa < 0 or not (0 < e.phi_deg < 50) or not (0 < e.k_lateral <= 5):
            _falla(f"Estrato {i}: c' ≥ 0, 0 < φ' < 50° y 0 < K ≤ 5")
    else:
        _falla(f"Estrato {i}: comportamiento '{e.comportamiento}' no reconocido")


def _tramos(estratos: Sequence[Estrato], nivel_freatico_m: Optional[float], hasta_m: float):
    """Divide el perfil en tramos con σ'v lineal (cortes en bordes de estrato, nivel freático y punta).
    Devuelve [(i_estrato, z0, z1, σ'v en z0, σ'v en z1)]."""
    cortes = {0.0, hasta_m}
    z = 0.0
    limites = []
    for e in estratos:
        limites.append((z, z + e.espesor_m))
        z += e.espesor_m
        cortes.add(min(z, hasta_m))
    if nivel_freatico_m is not None and 0 < nivel_freatico_m < hasta_m:
        cortes.add(nivel_freatico_m)
    zs = sorted(c for c in cortes if c <= hasta_m)

    def estrato_en(zm: float) -> int:
        for i, (a, b) in enumerate(limites):
            if a <= zm < b:
                return i
        _falla(f"La punta (z = {hasta_m} m) queda por debajo del perfil definido ({limites[-1][1]} m)")

    sv, out = 0.0, []
    for z0, z1 in zip(zs, zs[1:]):
        i = estrato_en((z0 + z1) / 2.0)
        e = estratos[i]
        bajo_nf = nivel_freatico_m is not None and z0 >= nivel_freatico_m - 1e-12
        if bajo_nf and e.gamma_sat_kn_m3 is None:
            _falla(f"Estrato {i} queda bajo el nivel freático: falta gamma_sat_kn_m3")
        g = e.gamma_sat_kn_m3 if bajo_nf else e.gamma_kn_m3
        u0 = GAMMA_W * max(0.0, z0 - nivel_freatico_m) if nivel_freatico_m is not None else 0.0
        u1 = GAMMA_W * max(0.0, z1 - nivel_freatico_m) if nivel_freatico_m is not None else 0.0
        s0 = sv - u0
        sv += g * (z1 - z0)
        s1 = sv - u1
        if s1 <= 0:
            _falla(f"σ'v no positivo en z = {z1} m: revise pesos unitarios y nivel freático")
        out.append((i, z0, z1, s0, s1))
    return out


def fuste_tramo_nsr(e: Estrato, perimetro_m: float, z0: float, z1: float, s0: float, s1: float,
                    combinacion: Combinacion) -> dict:
    """Fricción última de un tramo con σ'v lineal (H.4.7-2 / H.4.7-3) y su factor de seguridad (Tabla H.2.4-1)."""
    if e.comportamiento == "no_drenado":
        fsl = exigir(combinacion, FS_FRICCION_NO_DRENADO, "NSR-10 H.2.4.2 y Tabla H.2.4-1 (FSBUM)",
                     "Combinación con Su (no se permite en análisis seudo-estático)")
        a = alfa_nsr10(e.su_kpa)
        tau_l = a * e.su_kpa
    else:
        fsl = exigir(combinacion, FS_FRICCION_DRENADO, "NSR-10 Tabla H.2.4-1 (FSBM)", "Combinación de carga")
        a = None
        tau_l = FACTOR_TAU_L * (e.c_kpa + e.k_lateral * 0.5 * (s0 + s1) * math.tan(math.radians(e.phi_deg)))
    return {"metodo": "α NSR-10 H.4.7-3" if a is not None else "K·σ'v·tanφ' NSR-10 H.4.7-2", "z0_m": z0, "z1_m": z1,
            "sigma_v_ef_medio_kpa": 0.5 * (s0 + s1), "alfa": a, "tau_l_kpa": tau_l, "fs_friccion": fsl,
            "qs_ult_kn": tau_l * perimetro_m * (z1 - z0)}


def punta_unitaria_nsr(ep: Estrato) -> float:
    """qp,ult (kPa): 9·Su en arcilla; en suelo drenado, el valor del estudio geotécnico."""
    if ep.comportamiento == "no_drenado":
        return NC_PUNTA_ARCILLA * ep.su_kpa
    if ep.qp_ult_kpa is None or not (ep.qp_ult_kpa > 0):
        _falla("Punta en suelo drenado: la NSR-10 no da fórmula; ingrese qp_ult_kpa del estudio geotécnico "
               "(con SPT use arena_spt.capacidad_spt, CCP-14 §10.7.3.8.6g / §10.8.3.5.2)")
    return ep.qp_ult_kpa


ZONA_PUNTA_DIAMETROS = 3.0   # #729: zona de influencia bajo la punta (hipótesis de práctica, no literal de NSR-10/CCP-14)


def punta_gobernante(estratos, longitud_m: float, ancho_m: float, i_punta: int, qp_de) -> dict:
    """#729: la punta no puede valer más que el estrato más débil de la zona de influencia [L, L + 3·D].

    Antes se usaba solo el estrato del último tramo (asignado por su punto medio): con la punta justo en el contacto
    fuerte/débil, mandaba el estrato fuerte de arriba y el blando de abajo no entraba al cálculo. `qp_de(i)` devuelve
    qp,ult (kPa) del estrato i como estrato de apoyo, o None si no se puede evaluar con los datos dados.
    HIPÓTESIS (no está en la NSR-10): zona de 3·D y regla del mínimo, sin interpolar por el espesor de la capa fuerte
    (conservadora frente a Meyerhof 1976; el manual USACE EM 1110-2-2906 §4-18 pide considerar capas débiles cercanas)."""
    zona_m = ZONA_PUNTA_DIAMETROS * ancho_m
    z, en_zona = 0.0, []
    for i, e in enumerate(estratos):
        a, b = z, z + e.espesor_m
        z = b
        if i != i_punta and b > longitud_m + 1e-9 and a < longitud_m + zona_m - 1e-9:
            en_zona.append(i)
    cubierta = z >= longitud_m + zona_m - 1e-9
    qp_apoyo = qp_de(i_punta)
    candidatos, sin_evaluar = [(qp_apoyo, i_punta)], []
    for i in en_zona:
        q = qp_de(i)
        if q is None:
            sin_evaluar.append(i)
        else:
            candidatos.append((q, i))
    qp, i_gob = min(candidatos)
    return {"qp_unitaria_kpa": qp, "qp_unitaria_estrato_apoyo_kpa": qp_apoyo, "estrato_punta_gobierna": i_gob,
            "estratos_zona_punta": en_zona, "estratos_zona_punta_sin_evaluar": sin_evaluar,
            "zona_punta_m": zona_m, "zona_punta_cubierta": cubierta,
            "punta_reducida_por_capa_debil": i_gob != i_punta}


def capacidad_individual(estratos: Sequence[Estrato], pilote: Pilote, *, nivel_freatico_m: Optional[float],
                         combinacion: Combinacion) -> dict:
    """Capacidad última y admisible a compresión (kN) de un pilote individual."""
    if not estratos:
        _falla("Se requiere al menos un estrato")
    for i, e in enumerate(estratos):
        _validar_estrato(e, i)
    _validar_pilote(pilote)
    _validar_nivel_freatico(nivel_freatico_m)
    fs_punta = exigir(combinacion, FS_PUNTA, "NSR-10 Tabla H.4.7-1", "Combinación de carga")
    p, L = pilote.perimetro_m, pilote.longitud_m
    tramos = _tramos(estratos, nivel_freatico_m, L)

    qs_ult = qs_adm = 0.0
    detalle = []
    for i, z0, z1, s0, s1 in tramos:
        d = fuste_tramo_nsr(estratos[i], p, z0, z1, s0, s1, combinacion)
        qs_ult += d["qs_ult_kn"]
        qs_adm += d["qs_ult_kn"] / d["fs_friccion"]
        detalle.append({"estrato": i, **d})

    i_punta = tramos[-1][0]
    ep = estratos[i_punta]

    def qp_de(i):
        e = estratos[i]
        if i != i_punta and e.comportamiento != "no_drenado" and not (e.qp_ult_kpa is not None and e.qp_ult_kpa > 0):
            return None                                   # capa drenada bajo la punta sin qp del estudio: no evaluable
        return punta_unitaria_nsr(e)
    zona = punta_gobernante(estratos, L, pilote.ancho_m, i_punta, qp_de)
    qp_unit = zona["qp_unitaria_kpa"]
    qp_ult = qp_unit * pilote.area_punta_m2
    qp_adm = qp_ult / fs_punta

    z_base_estrato = sum(e.espesor_m for e in estratos[: i_punta + 1])
    return {"qs_ult_kn": qs_ult, "qs_adm_kn": qs_adm, "qp_ult_kn": qp_ult, "qp_adm_kn": qp_adm,
            "q_ult_kn": qs_ult + qp_ult, "q_adm_kn": qs_adm + qp_adm, "fs_punta": fs_punta,
            "estrato_punta": i_punta, **zona,
            "distancia_punta_a_base_estrato_m": z_base_estrato - L, "tramos": detalle}
