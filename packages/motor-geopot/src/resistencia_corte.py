"""GeoPot: interpretación de corte directo y triaxial UU/CU/CD (#447 F1 y F2).

Del ensayo salen los parámetros que hoy el usuario teclea en geotecnia, pilotes y taludes (c, φ, su). Los métodos se
fijaron en el preregistro del issue antes de escribir este código:

- Corte directo (INV E-154 / ASTM D3080 como parámetros): τ = c + σ·tan φ por mínimos cuadrados, pico y residual.
- Triaxial (INV E-153 y afines / ASTM D2850, D4767, D7181): recta en p–q del MIT, q = a + p·tan α, de donde
  sen φ = tan α y c = a / cos φ. CU y CD en efectivos (σ' = σ − u_f); CU también en totales. UU: φu = 0, su = q_f.

Nada se corrige en silencio: si c sale negativo se informa tal cual y, aparte, el ajuste por el origen.
El FS del motor nunca reemplaza el estudio de suelos ni la firma del ingeniero.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Literal, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import schemas_salida as sal

_KPA = dict(ge=0, le=20_000, allow_inf_nan=False)
_R2_MINIMO = 0.9
_PHI_MAXIMO_RAZONABLE = 50.0


class _Entrada(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


# ── Entradas ────────────────────────────────────────────────────────────────

class ProbetaCorteDirecto(_Entrada):
    sigma_normal_kpa: float = Field(..., **_KPA, description="Esfuerzo normal sobre el plano de falla (kPa)")
    tau_pico_kpa: float = Field(..., **_KPA, description="Esfuerzo cortante máximo (kPa)")
    tau_residual_kpa: Optional[float] = Field(None, **_KPA, description="Cortante a gran desplazamiento (kPa)")


class SolicitudCorteDirecto(_Entrada):
    id_muestra: str = Field("", max_length=80)
    probetas: List[ProbetaCorteDirecto] = Field(..., min_length=1, max_length=20)
    cohesion_nula: bool = Field(False, description="Declarar c = 0 (arena limpia o arcilla normalmente consolidada)")

    @model_validator(mode="after")
    def _coherencia(self):
        n = len(self.probetas)
        if n < 2 and not self.cohesion_nula:
            raise ValueError("Con una sola probeta no hay envolvente: entregue al menos 2 o declare cohesion_nula.")
        if len({p.sigma_normal_kpa for p in self.probetas}) < min(n, 2):
            raise ValueError("Las probetas deben tener esfuerzos normales distintos.")
        if self.cohesion_nula and not any(p.sigma_normal_kpa > 0 for p in self.probetas):      # #788: dividía por cero
            raise ValueError("Con cohesion_nula hace falta al menos una probeta con esfuerzo normal mayor que cero.")
        residuales = [p.tau_residual_kpa is not None for p in self.probetas]
        if any(residuales) and not all(residuales):
            raise ValueError("El cortante residual va en todas las probetas o en ninguna.")
        for p in self.probetas:
            if p.tau_residual_kpa is not None and p.tau_residual_kpa > p.tau_pico_kpa:
                raise ValueError("El cortante residual no puede superar al de pico.")
        return self


class EnsayoTriaxial(_Entrada):
    sigma3_kpa: float = Field(..., **_KPA, description="Presión de cámara total en la falla (kPa)")
    desviador_falla_kpa: float = Field(..., gt=0, le=20_000, allow_inf_nan=False,
                                       description="σ1 − σ3 en la falla (kPa)")
    u_falla_kpa: Optional[float] = Field(None, ge=-1_000, le=20_000, allow_inf_nan=False,
                                         description="Presión de poros en la falla (kPa); en CD la contrapresión")


class SolicitudTriaxial(_Entrada):
    id_muestra: str = Field("", max_length=80)
    tipo: Literal["UU", "CU", "CD"]
    ensayos: List[EnsayoTriaxial] = Field(..., min_length=1, max_length=20)
    cohesion_nula: bool = Field(False, description="Declarar c' = 0 (arena o arcilla normalmente consolidada)")

    @model_validator(mode="after")
    def _coherencia(self):
        n = len(self.ensayos)
        if self.tipo != "UU" and n < 2 and not self.cohesion_nula:
            raise ValueError("Con un solo ensayo CU o CD hay que declarar cohesion_nula (c' = 0).")
        for e in self.ensayos:
            if e.u_falla_kpa is not None and e.u_falla_kpa > e.sigma3_kpa:
                raise ValueError("La presión de poros en la falla no puede superar la presión de cámara (σ'3 < 0).")
        if self.tipo in ("CU", "CD") and any(e.u_falla_kpa is None for e in self.ensayos) and \
                any(e.u_falla_kpa is not None for e in self.ensayos):
            raise ValueError("En CU la presión de poros va en todos los ensayos o en ninguno.")
        return self


# ── Regresión ───────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Recta:
    a: float
    b: float
    var_a: Optional[float]
    var_b: Optional[float]
    cov_ab: Optional[float]
    r2: Optional[float]
    n: int


def recta(x: Sequence[float], y: Sequence[float]) -> Recta:
    """y = a + b·x por mínimos cuadrados ordinarios, con varianzas clásicas si n > 2."""
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((xi - mx) ** 2 for xi in x)
    sxy = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y))
    b = sxy / sxx
    a = my - b * mx
    sse = sum((yi - a - b * xi) ** 2 for xi, yi in zip(x, y))
    sst = sum((yi - my) ** 2 for yi in y)
    r2 = None if sst == 0 else 1 - sse / sst
    if n <= 2:
        return Recta(a, b, None, None, None, r2, n)
    s2 = sse / (n - 2)
    return Recta(a, b, s2 * (1 / n + mx * mx / sxx), s2 / sxx, -mx * s2 / sxx, r2, n)


def recta_por_origen(x: Sequence[float], y: Sequence[float]) -> Recta:
    """y = b·x; varianza de b si n > 1."""
    n = len(x)
    sxx = sum(xi * xi for xi in x)
    b = sum(xi * yi for xi, yi in zip(x, y)) / sxx
    sse = sum((yi - b * xi) ** 2 for xi, yi in zip(x, y))
    my = sum(y) / n
    sst = sum((yi - my) ** 2 for yi in y)
    r2 = None if n < 2 or sst == 0 else 1 - sse / sst
    var_b = None if n < 2 else sse / (n - 1) / sxx
    return Recta(0.0, b, 0.0 if n >= 2 else None, var_b, 0.0 if n >= 2 else None, r2, n)


def _raiz(v: Optional[float]) -> Optional[float]:
    return None if v is None else math.sqrt(max(v, 0.0))


def envolvente_tau_sigma(r: Recta, metodo: str, impuesta: bool) -> sal.EnvolventeMohrCoulomb:
    """De τ = a + b·σ: c = a, φ = atan b; σφ = σb / (1 + b²) por el método delta."""
    se_b = _raiz(r.var_b)
    return sal.EnvolventeMohrCoulomb(
        c_kpa=r.a, phi_grados=math.degrees(math.atan(r.b)), se_c_kpa=_raiz(r.var_a),
        se_phi_grados=None if se_b is None else math.degrees(se_b / (1 + r.b * r.b)),
        r2=r.r2, n=r.n, metodo=metodo, cohesion_impuesta=impuesta)


def envolvente_pq(r: Recta, metodo: str, impuesta: bool) -> Optional[sal.EnvolventeMohrCoulomb]:
    """De q = a + p·tan α: sen φ = tan α, c = a / cos φ; errores por el método delta. None si tan α ∉ (−1, 1)."""
    if not -1 < r.b < 1:
        return None
    cos_phi = math.sqrt(1 - r.b * r.b)
    se_phi = se_c = None
    if r.var_b is not None:
        dphi_db = 1 / cos_phi
        se_phi = math.degrees(dphi_db * math.sqrt(max(r.var_b, 0.0)))
        dc_da, dc_db = 1 / cos_phi, r.a * r.b / cos_phi ** 3
        var_c = dc_da ** 2 * r.var_a + dc_db ** 2 * r.var_b + 2 * dc_da * dc_db * r.cov_ab
        se_c = math.sqrt(max(var_c, 0.0))
    return sal.EnvolventeMohrCoulomb(
        c_kpa=r.a / cos_phi, phi_grados=math.degrees(math.asin(r.b)), se_c_kpa=se_c, se_phi_grados=se_phi,
        r2=r.r2, n=r.n, metodo=metodo, cohesion_impuesta=impuesta)


def _avisos_envolvente(e: Optional[sal.EnvolventeMohrCoulomb], nombre: str) -> List[str]:
    if e is None:
        return [f"{nombre}: la recta p–q tiene pendiente ≥ 1 o ≤ −1; no existe un φ que la produzca. Revise los datos."]
    avisos = []
    if e.c_kpa < 0:
        avisos.append(f"{nombre}: la cohesión ajustada es negativa ({e.c_kpa:.1f} kPa). No tiene sentido físico; "
                      "se informa también el ajuste por el origen. Revise las probetas o la curvatura de la envolvente.")
    if not 0 <= e.phi_grados <= _PHI_MAXIMO_RAZONABLE:
        avisos.append(f"{nombre}: φ = {e.phi_grados:.1f}° está fuera de 0°–{_PHI_MAXIMO_RAZONABLE:.0f}°; "
                      "revise unidades y datos.")
    if e.r2 is not None and e.r2 < _R2_MINIMO and e.n > 2:
        avisos.append(f"{nombre}: R² = {e.r2:.3f} < {_R2_MINIMO}; los puntos no se alinean bien con una recta.")
    return avisos


_DISCLAIMER = "El FS del motor nunca reemplaza el estudio de suelos ni la firma del ingeniero."


# ── F4: enlace con los motores que consumen c, φ y su ───────────────────────

def _aceptan(condicion: str, c: float, phi: float, su: Optional[float]) -> List[str]:
    """Rutas cuyos esquemas de entrada aceptan estos valores (rangos copiados de geotecnia y pilotes)."""
    out = []
    if condicion == "no_drenada":
        if su is not None and 0 < su:
            out.append("/geotecnia/portante")
        if su is not None and 0 < su <= 1000:
            out.append("/pilotes/capacidad")
        return out
    if condicion == "drenada":
        if c >= 0 and 0 <= phi <= 45:
            out.append("/geotecnia/portante")
        if 0 <= c <= 500 and 0 < phi < 50:
            out.append("/pilotes/capacidad")
    return out


def para_motores(e: Optional[sal.EnvolventeMohrCoulomb], origen_e: Optional[sal.EnvolventeMohrCoulomb],
                 condicion: str, origen: str, advertencias: List[str]) -> Optional[sal.ResistenciaParaMotores]:
    """Regla preregistrada: si c < 0 pasa el ajuste por el origen (c = 0); CU sin u pasa como 'total'."""
    usar = origen_e if (e is not None and e.c_kpa < 0 and origen_e is not None) else e
    if usar is None:
        return None
    return sal.ResistenciaParaMotores(
        condicion=condicion, c_kpa=usar.c_kpa, phi_deg=usar.phi_grados, su_kpa=None, se_c_kpa=usar.se_c_kpa,
        se_phi_deg=usar.se_phi_grados, origen=f"{origen}; {usar.metodo}",
        motores_que_lo_aceptan=_aceptan(condicion, usar.c_kpa, usar.phi_grados, None),
        advertencias=advertencias)          # quien consuma solo este objeto debe ver las reservas del ensayo (#447)


# ── Corte directo ───────────────────────────────────────────────────────────

def _ajuste_tau(sig: List[float], tau: List[float], cero: bool, nombre: str):
    if cero:
        e = envolvente_tau_sigma(recta_por_origen(sig, tau), "mínimos cuadrados por el origen (c = 0 declarado)", True)
        return e, None
    e = envolvente_tau_sigma(recta(sig, tau), "mínimos cuadrados ordinarios τ = c + σ·tan φ", False)
    origen = None
    if e.c_kpa < 0:
        origen = envolvente_tau_sigma(recta_por_origen(sig, tau), "mínimos cuadrados por el origen (informativo)", True)
    return e, origen


def corte_directo(s: SolicitudCorteDirecto) -> sal.ResultadoCorteDirecto:
    sig = [p.sigma_normal_kpa for p in s.probetas]
    pico, pico_origen = _ajuste_tau(sig, [p.tau_pico_kpa for p in s.probetas], s.cohesion_nula, "pico")
    residual = residual_origen = None
    if s.probetas[0].tau_residual_kpa is not None:
        residual, residual_origen = _ajuste_tau(sig, [p.tau_residual_kpa for p in s.probetas], s.cohesion_nula, "residual")
    avisos = []
    if len(s.probetas) < 3:
        avisos.append(f"Solo {len(s.probetas)} probeta(s): la práctica pide al menos 3 para trazar la envolvente.")
    avisos += _avisos_envolvente(pico, "Pico")
    if residual is not None:
        avisos += _avisos_envolvente(residual, "Residual")
    pm = para_motores(pico, pico_origen, "drenada", f"corte directo {s.id_muestra or '(sin id)'}, pico",
                      [a for a in avisos if not a.startswith("Residual")])
    valor = sal.ValorCorteDirecto(id_muestra=s.id_muestra, n_probetas=len(s.probetas), pico=pico,
                                  pico_por_origen=pico_origen, residual=residual, residual_por_origen=residual_origen,
                                  para_motores=pm)
    return sal.ResultadoCorteDirecto(
        valor=valor, unidad_si="kPa, grados",
        ecuacion="τ = c + σ·tan φ (mínimos cuadrados); σφ = σb/(1 + b²)",
        referencia_normativa="INV E-154 / ASTM D3080 (procedimiento del ensayo; la interpretación es de mecánica de suelos)",
        supuestos=["Los esfuerzos ya vienen corregidos por área; el motor no recalcula fuerzas ni desplazamientos.",
                   "Envolvente lineal en el rango ensayado; fuera de él no se extrapola.",
                   "Condición de drenaje y velocidad de ensayo según el laboratorio: el motor no la verifica.",
                   _DISCLAIMER],
        en_borde_dominio=len(s.probetas) < 3 or any("negativa" in a or "R²" in a for a in avisos),
        advertencias=avisos)


# ── Triaxial ────────────────────────────────────────────────────────────────

def _circulos(s3: List[float], q2: List[float]) -> List[sal.CirculoMohr]:
    return [sal.CirculoMohr(sigma3_kpa=a, sigma1_kpa=a + d, centro_kpa=a + d / 2, radio_kpa=d / 2)
            for a, d in zip(s3, q2)]


def _ajuste_pq(circ: List[sal.CirculoMohr], cero: bool, nombre: str):
    p = [c.centro_kpa for c in circ]
    q = [c.radio_kpa for c in circ]
    if cero:
        return envolvente_pq(recta_por_origen(p, q), "p–q del MIT por el origen (c = 0 declarado)", True), None
    if len(set(p)) < 2:
        raise ValueError(f"{nombre}: todos los círculos tienen el mismo centro; ensaye con presiones de cámara distintas.")
    e = envolvente_pq(recta(p, q), "p–q del MIT: q = a + p·tan α, sen φ = tan α, c = a/cos φ", False)
    origen = None
    if e is not None and e.c_kpa < 0:
        origen = envolvente_pq(recta_por_origen(p, q), "p–q del MIT por el origen (informativo)", True)
    return e, origen


def triaxial(s: SolicitudTriaxial) -> sal.ResultadoTriaxial:
    s3 = [e.sigma3_kpa for e in s.ensayos]
    dq = [e.desviador_falla_kpa for e in s.ensayos]
    totales = _circulos(s3, dq)
    avisos: List[str] = []
    reservas: List[str] = []
    valor = dict(id_muestra=s.id_muestra, tipo=s.tipo, n_ensayos=len(s.ensayos), circulos_totales=totales)
    if s.tipo == "UU":
        qs = [c.radio_kpa for c in totales]
        su = sum(qs) / len(qs)
        valor["su_kpa"] = su
        if len(qs) > 1:
            valor["su_desviacion_kpa"] = math.sqrt(sum((x - su) ** 2 for x in qs) / (len(qs) - 1))
            if valor["su_desviacion_kpa"] > 0.15 * su:
                avisos.append("Los ensayos UU difieren más de 15 % entre sí: la muestra puede no estar saturada o ser "
                              "heterogénea; su promedio no representa bien el estrato.")
                reservas.append(avisos[-1])
        ecuacion = "φu = 0; su = (σ1 − σ3)/2 promedio"
        valor["para_motores"] = sal.ResistenciaParaMotores(
            condicion="no_drenada", c_kpa=su, phi_deg=0.0, su_kpa=su, se_c_kpa=None, se_phi_deg=None,
            origen=f"triaxial UU {s.id_muestra or '(sin id)'}; su promedio (c = su, φ = 0)",
            motores_que_lo_aceptan=_aceptan("no_drenada", su, 0.0, su), advertencias=reservas)
    else:
        if s.tipo == "CU":
            tot, tot_origen = _ajuste_pq(totales, s.cohesion_nula, "Totales")
            valor["envolvente_total"], valor["envolvente_total_por_origen"] = tot, tot_origen
            avisos += _avisos_envolvente(tot, "Totales")
        tiene_u = all(e.u_falla_kpa is not None for e in s.ensayos)
        if s.tipo == "CD" or tiene_u:
            u = [e.u_falla_kpa or 0.0 for e in s.ensayos]
            efectivos = _circulos([a - b for a, b in zip(s3, u)], dq)
            valor["circulos_efectivos"] = efectivos
            ef, ef_origen = _ajuste_pq(efectivos, s.cohesion_nula, "Efectivos")
            valor["envolvente_efectiva"], valor["envolvente_efectiva_por_origen"] = ef, ef_origen
            avisos += _avisos_envolvente(ef, "Efectivos")
            if not tiene_u:
                avisos.append("CD sin contrapresión declarada: se tomó u = 0, o sea que σ3 ya es efectivo. Si el ensayo usó "
                              "contrapresión, declárela en `u_falla_kpa` de cada probeta: cambia c'.")
        else:
            avisos.append("CU sin presión de poros: solo hay envolvente en totales; para c' y φ' mida u en la falla.")
        if len(s.ensayos) < 3:
            avisos.append(f"Solo {len(s.ensayos)} ensayo(s): la práctica pide al menos 3 presiones de cámara.")
        ident = f"triaxial {s.tipo} {s.id_muestra or '(sin id)'}"
        if valor.get("envolvente_efectiva") is not None:
            valor["para_motores"] = para_motores(valor["envolvente_efectiva"], valor.get("envolvente_efectiva_por_origen"),
                                                 "drenada", f"{ident}, efectivos",
                                                 [a for a in avisos if not a.startswith("Totales")])
        elif valor.get("envolvente_total") is not None:
            valor["para_motores"] = para_motores(valor["envolvente_total"], valor.get("envolvente_total_por_origen"),
                                                 "total", f"{ident}, totales (no sirve para diseño drenado)",
                                                 list(avisos))
        ecuacion = "q = a + p·tan α; sen φ = tan α; c = a/cos φ (p = (σ1+σ3)/2, q = (σ1−σ3)/2)"
    return sal.ResultadoTriaxial(
        valor=sal.ValorTriaxial(**valor), unidad_si="kPa, grados", ecuacion=ecuacion,
        referencia_normativa="INV E-153 / ASTM D2850, D4767, D7181 (procedimiento; la interpretación es de mecánica "
                             "de suelos)",
        supuestos=["σ3 es la presión de cámara total; σ' = σ − u_f. En CD u_f es la contrapresión (exceso nulo).",
                   "Criterio de falla (desviador máximo u otro) definido por el laboratorio.",
                   "Envolvente lineal en el rango de presiones ensayado; fuera de él no se extrapola.",
                   _DISCLAIMER],
        en_borde_dominio=any("negativa" in a or "R²" in a or "15 %" in a for a in avisos)
        or (s.tipo != "UU" and len(s.ensayos) < 3),
        advertencias=avisos)
