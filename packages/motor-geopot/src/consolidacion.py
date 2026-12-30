"""GeoPot: interpretación del ensayo de consolidación unidimensional (#447 F3).

Métodos fijados en el preregistro del issue antes de escribir este código (INV E-151 / ASTM D2435 como parámetros):

- Cc: recta e–log σ' por mínimos cuadrados en los últimos k puntos de carga, con su error estándar.
- Cr: rama de descarga; sin descarga, puntos de carga con σ' < 0,8·σ'p (declarado).
- σ'p por Casagrande (máxima curvatura de una interpolación PCHIP de e contra log10 σ', bisectriz, recta virgen) y
  por Pacheco Silva (horizontal en e0 → recta virgen → vertical a la curva → horizontal a la recta virgen).
- Cv por escalón: Taylor (√t, 1,15, Cv = 0,848·H²/t90) y Casagrande (log t, Cv = 0,197·H²/t50).

El FS del motor nunca reemplaza el estudio de suelos ni la firma del ingeniero.
"""
from __future__ import annotations

import math
from typing import List, Literal, Optional, Tuple

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.interpolate import PchipInterpolator

from . import schemas_salida as sal
from .resistencia_corte import recta

T90_TAYLOR = 0.848
T50_CASAGRANDE = 0.197
PRIMARIA_INCOMPLETA = 0.05      # cambio de pendiente entre los dos últimos tramos (log t), en fracción de la pendiente máxima
_MIN_POR_DIA = 1440.0
_FRACCION_CR = 0.8
_DISCLAIMER = "El FS del motor nunca reemplaza el estudio de suelos ni la firma del ingeniero."


class _Entrada(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class PuntoCompresibilidad(_Entrada):
    sigma_v_kpa: float = Field(..., gt=0, le=50_000, allow_inf_nan=False, description="Esfuerzo vertical efectivo (kPa)")
    e: float = Field(..., gt=0, le=10, allow_inf_nan=False, description="Relación de vacíos al final del escalón")
    rama: Literal["carga", "descarga"] = "carga"


class LecturaTiempo(_Entrada):
    t_min: float = Field(..., ge=0, le=100_000, allow_inf_nan=False, description="Tiempo desde la aplicación (min)")
    deformacion_mm: float = Field(..., ge=0, le=50, allow_inf_nan=False, description="Asentamiento acumulado en el escalón")


class EscalonTiempo(_Entrada):
    sigma_v_kpa: float = Field(..., gt=0, le=50_000, allow_inf_nan=False)
    altura_drenaje_mm: float = Field(..., gt=0, le=100, allow_inf_nan=False,
                                     description="Mitad del espesor medio de la probeta si drena por ambas caras")
    lecturas: List[LecturaTiempo] = Field(..., min_length=6, max_length=60)

    @model_validator(mode="after")
    def _orden(self):
        t = [x.t_min for x in self.lecturas]
        if any(b <= a for a, b in zip(t, t[1:])):
            raise ValueError("Las lecturas de tiempo deben ir en orden creciente y sin repetir.")
        return self


class SolicitudConsolidacion(_Entrada):
    id_muestra: str = Field("", max_length=80)
    e0: float = Field(..., gt=0, le=10, allow_inf_nan=False, description="Relación de vacíos inicial de la probeta")
    puntos: List[PuntoCompresibilidad] = Field(..., min_length=4, max_length=40)
    puntos_tramo_virgen: int = Field(3, ge=2, le=10, description="Últimos puntos de carga usados para Cc")
    sigma_v0_kpa: Optional[float] = Field(None, gt=0, le=50_000, allow_inf_nan=False,
                                          description="Esfuerzo efectivo de campo, para el OCR")
    escalones_tiempo: List[EscalonTiempo] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _coherencia(self):
        ramas = [p.rama for p in self.puntos]
        if "descarga" in ramas and "carga" in ramas[ramas.index("descarga"):]:
            raise ValueError("Los puntos de descarga van después de todos los de carga.")
        carga = [p for p in self.puntos if p.rama == "carga"]
        if len(carga) < self.puntos_tramo_virgen + 2:
            raise ValueError(f"Hacen falta al menos {self.puntos_tramo_virgen + 2} puntos de carga "
                             f"({self.puntos_tramo_virgen} para la recta virgen y 2 antes).")
        if any(b.sigma_v_kpa <= a.sigma_v_kpa for a, b in zip(carga, carga[1:])):
            raise ValueError("En la rama de carga σ' debe crecer en cada escalón.")
        if any(b.e > a.e for a, b in zip(carga, carga[1:])) or carga[0].e > self.e0:
            raise ValueError("En la rama de carga e no puede aumentar (ni superar e0).")
        desc = [p for p in self.puntos if p.rama == "descarga"]
        if desc and (desc[0].sigma_v_kpa >= carga[-1].sigma_v_kpa
                     or any(b.sigma_v_kpa >= a.sigma_v_kpa for a, b in zip(desc, desc[1:]))):
            raise ValueError("En la descarga σ' debe bajar en cada escalón.")
        return self


# ── Compresibilidad ─────────────────────────────────────────────────────────

def _x(s: float) -> float:
    return math.log10(s)


_EMPATE_CURVATURA = 0.9


def _casagrande(xs: np.ndarray, es: np.ndarray, a: float, b: float, x_virgen: float) -> Tuple[Optional[float], bool]:
    """σ'p por Casagrande y si la máxima curvatura es ambigua.

    Un ciclo log = una unidad de e para la curvatura (declarado en supuestos). Con PCHIP la curvatura máxima cae en
    una lectura; si otra lectura alejada tiene ≥ 90 % de esa curvatura, el punto M puede saltar de una a otra con un
    cambio mínimo en los datos, y se avisa.
    """
    f = PchipInterpolator(xs, es)
    lo, hi = xs[0], x_virgen
    if hi - lo <= 1e-9:
        return None, False
    g = np.linspace(lo, hi, 600)[1:-1]
    d1, d2 = f(g, 1), f(g, 2)
    k = np.abs(d2) / (1 + d1 ** 2) ** 1.5
    i = int(np.argmax(k))
    picos = [j for j in range(1, len(k) - 1) if k[j] >= k[j - 1] and k[j] >= k[j + 1]]
    ambigua = any(abs(g[j] - g[i]) > 0.05 and k[j] >= _EMPATE_CURVATURA * k[i] for j in picos)
    xm, em, m = float(g[i]), float(f(g[i])), float(d1[i])
    t = math.tan(math.atan(m) / 2)
    if abs(b - t) < 1e-12:
        return None, ambigua
    xp = (em - t * xm - a) / (b - t)
    return 10 ** xp, ambigua


def _pacheco_silva(xs: np.ndarray, es: np.ndarray, e0: float, a: float, b: float) -> Optional[float]:
    if b >= 0:
        return None
    x_a = (e0 - a) / b
    e_b = float(np.interp(x_a, xs, es, left=e0, right=es[-1]))
    return 10 ** ((e_b - a) / b)


def compresibilidad(s: SolicitudConsolidacion):
    carga = [p for p in s.puntos if p.rama == "carga"]
    desc = [p for p in s.puntos if p.rama == "descarga"]
    xs = np.array([_x(p.sigma_v_kpa) for p in carga])
    es = np.array([p.e for p in carga])
    k = s.puntos_tramo_virgen
    r = recta(list(xs[-k:]), list(es[-k:]))
    cc = -r.b
    se_cc = None if r.var_b is None else math.sqrt(max(r.var_b, 0.0))
    avisos: List[str] = []
    sp_cas, ambigua = _casagrande(xs, es, r.a, r.b, float(xs[-k])) if cc > 0 else (None, False)
    if ambigua:
        avisos.append("Casagrande: dos lecturas tienen casi la misma curvatura máxima; σ'p por este método puede saltar "
                      "con un cambio mínimo en los datos. Use Pacheco Silva o densifique los escalones.")
    sp_ps = _pacheco_silva(xs, es, s.e0, r.a, r.b) if cc > 0 else None
    smin, smax = carga[0].sigma_v_kpa, carga[-1].sigma_v_kpa
    if cc <= 0:
        avisos.append("La recta virgen no tiene pendiente negativa: Cc ≤ 0. Revise los últimos puntos de carga.")
    for nombre, v in (("Casagrande", sp_cas), ("Pacheco Silva", sp_ps)):
        if v is not None and not smin <= v <= smax:
            avisos.append(f"σ'p por {nombre} ({v:.0f} kPa) cae fuera del rango ensayado ({smin:.0f}–{smax:.0f} kPa); "
                          "no se usa.")
    sp_cas = sp_cas if sp_cas is not None and smin <= sp_cas <= smax else None
    sp_ps = sp_ps if sp_ps is not None and smin <= sp_ps <= smax else None
    candidatos = [v for v in (sp_cas, sp_ps) if v is not None]
    sp = min(candidatos) if candidatos else None
    if sp is None:
        avisos.append("No se pudo leer σ'p con ninguno de los dos métodos: la curva no muestra un quiebre claro "
                      "dentro del rango ensayado.")
    cr = None
    origen_cr = None
    if len(desc) >= 1:
        rd = recta([_x(carga[-1].sigma_v_kpa)] + [_x(p.sigma_v_kpa) for p in desc], [carga[-1].e] + [p.e for p in desc])
        cr, origen_cr = -rd.b, "rama de descarga"
    elif sp is not None:
        pre = [(x, e) for x, e, p in zip(xs, es, carga) if p.sigma_v_kpa < _FRACCION_CR * sp]
        if len(pre) >= 2:
            rp = recta([x for x, _ in pre], [e for _, e in pre])
            cr, origen_cr = -rp.b, f"recompresión (puntos de carga con σ' < {_FRACCION_CR}·σ'p), sin descarga"
            avisos.append("Cr se estimó de la recompresión porque no hay rama de descarga; suele salir mayor que el de "
                          "descarga.")
    if cr is None:
        avisos.append("No hay datos para Cr (ni descarga ni 2 puntos antes de σ'p).")
    elif cr < 0:
        avisos.append(f"Cr salió negativo ({cr:.4f}); revise la descarga.")
    if len(carga) - k < 2:
        avisos.append("Pocos puntos antes del tramo virgen: σ'p queda mal definido.")
    if cc > 0 and r.r2 is not None and r.r2 < 0.98 and k > 2:
        avisos.append(f"El tramo virgen no es recto (R² = {r.r2:.3f}); pruebe con otro número de puntos.")
    ocr = None if sp is None or s.sigma_v0_kpa is None else sp / s.sigma_v0_kpa
    comp = sal.CompresibilidadConsolidacion(
        cc=cc, se_cc=se_cc, r2_tramo_virgen=r.r2, puntos_tramo_virgen=k, cr=cr, origen_cr=origen_cr,
        sigma_p_casagrande_kpa=sp_cas, sigma_p_pacheco_silva_kpa=sp_ps, sigma_p_kpa=sp, ocr=ocr)
    return comp, avisos


# ── Tiempo: Cv ──────────────────────────────────────────────────────────────

def _cruce(xs: np.ndarray, ys: np.ndarray, d0: float, m: float) -> Optional[float]:
    """Primer x donde la curva d(x), que arranca por encima de la recta d0 + m·x, pasa por debajo.

    La curva entre lecturas se traza con PCHIP (monótona, como la curva suave que se dibuja a mano): con una poligonal
    las lecturas estándar (8 → 15 → 30 min) sesgaban t90 hasta ~10 % (diagnóstico en el PR de #447).
    """
    f = PchipInterpolator(xs, ys)
    g = np.linspace(xs[0], xs[-1], 4000)
    h = f(g) - (d0 + m * g)
    for i in range(1, len(g)):
        if h[i - 1] > 0 >= h[i]:
            fr = h[i - 1] / (h[i - 1] - h[i])
            return float(g[i - 1] + fr * (g[i] - g[i - 1]))
    return None


def taylor(t: np.ndarray, d: np.ndarray, h_mm: float, n_inicial: int = 3) -> Tuple[Optional[float], Optional[float]]:
    """t90 (min) y Cv (m²/día) por el método de la raíz del tiempo."""
    rt = np.sqrt(t)
    sel = rt > 0
    xs, ys = rt[sel], d[sel]
    if len(xs) < n_inicial + 2:
        return None, None
    r = recta(list(xs[:n_inicial]), list(ys[:n_inicial]))
    if r.b <= 0:
        return None, None
    x90 = _cruce(xs, ys, r.a, r.b / 1.15)
    if x90 is None:
        return None, None
    t90 = x90 ** 2
    return t90, T90_TAYLOR * (h_mm / 1000) ** 2 / (t90 / _MIN_POR_DIA)


def casagrande_log(t: np.ndarray, d: np.ndarray, h_mm: float) -> Tuple[Optional[float], Optional[float]]:
    """t50 (min) y Cv (m²/día) por el método del logaritmo del tiempo."""
    sel = t > 0
    tt, dd = t[sel], d[sel]
    if len(tt) < 6:
        return None, None
    lt = np.log10(tt)
    # d0: corrección parabólica con t1 y 4·t1, tomando t1 como la primera lectura que tenga otra ≈ 4 veces mayor
    d0 = None
    for i in range(len(tt)):
        t4 = 4 * tt[i]
        if t4 <= tt[-1]:
            d_t4 = float(np.interp(math.log10(t4), lt, dd))
            d0 = 2 * dd[i] - d_t4
            break
    if d0 is None:
        return None, None
    # d100: tangente en la máxima pendiente (entre lecturas consecutivas) ∩ recta de las 3 últimas lecturas
    pend = np.diff(dd) / np.diff(lt)
    j = int(np.argmax(pend))
    m1 = float(pend[j])
    # Si la primaria no ha terminado, las 3 últimas lecturas aún están en la S: su recta no es la secundaria, d100 queda corto y Cv sale
    # alto (hasta varias veces). Terminada la primaria, los dos últimos tramos tienen la misma pendiente aunque haya secundaria.
    if pend[-2] - pend[-1] > PRIMARIA_INCOMPLETA * m1 or j >= len(pend) - 2:
        return None, None
    xm, ym = (lt[j] + lt[j + 1]) / 2, (dd[j] + dd[j + 1]) / 2
    rs = recta(list(lt[-3:]), list(dd[-3:]))
    if m1 - rs.b <= 1e-12:
        return None, None
    x100 = (rs.a - ym + m1 * xm) / (m1 - rs.b)
    d100 = rs.a + rs.b * x100
    d50 = (d0 + d100) / 2
    if not dd[0] <= d50 <= dd[-1]:
        return None, None
    k = int(np.searchsorted(dd, d50))
    k = min(max(k, 1), len(dd) - 1)
    x50 = lt[k - 1] + (d50 - dd[k - 1]) / (dd[k] - dd[k - 1]) * (lt[k] - lt[k - 1]) if dd[k] != dd[k - 1] else lt[k]
    t50 = 10 ** x50
    return t50, T50_CASAGRANDE * (h_mm / 1000) ** 2 / (t50 / _MIN_POR_DIA)


def coeficientes_cv(s: SolicitudConsolidacion) -> Tuple[List[sal.CvEscalon], List[str]]:
    out, avisos = [], []
    for esc in s.escalones_tiempo:
        t = np.array([x.t_min for x in esc.lecturas])
        d = np.array([x.deformacion_mm for x in esc.lecturas])
        baja = any(b < a for a, b in zip(d, d[1:]))
        if baja:
            avisos.append(f"Escalón {esc.sigma_v_kpa:.0f} kPa: la deformación baja en alguna lectura (hinchamiento o "
                          "error de lectura). No se calcula Cv: los métodos gráficos suponen que siempre crece.")
            out.append(sal.CvEscalon(sigma_v_kpa=esc.sigma_v_kpa, altura_drenaje_mm=esc.altura_drenaje_mm))
            continue
        t90, cv_t = taylor(t, d, esc.altura_drenaje_mm)
        t50, cv_c = casagrande_log(t, d, esc.altura_drenaje_mm)
        if cv_t is None:
            avisos.append(f"Escalón {esc.sigma_v_kpa:.0f} kPa: Taylor no encontró t90 (faltan lecturas tempranas o la "
                          "curva no llega al 90 %).")
        if cv_c is None:
            avisos.append(f"Escalón {esc.sigma_v_kpa:.0f} kPa: Casagrande no entrega t50 (la primaria no ha terminado en las "
                          "últimas lecturas, o faltan lecturas al comienzo).")
        out.append(sal.CvEscalon(sigma_v_kpa=esc.sigma_v_kpa, altura_drenaje_mm=esc.altura_drenaje_mm,
                                 t90_taylor_min=t90, cv_taylor_m2_dia=cv_t, t50_casagrande_min=t50,
                                 cv_casagrande_m2_dia=cv_c))
    return out, avisos


def _aceptan_consolidacion(cr: Optional[float], cv: Optional[float]) -> List[str]:
    if cr is None or cr < 0:
        return []
    return (["/geotecnia/asentamiento", "/geotecnia/asentamiento-total"] if cv is not None else []) + \
        ["/pilotes/asentamiento"]


def _cv_para_motores(cvs: List[sal.CvEscalon], sp: Optional[float], sigma_max: float) -> Tuple[Optional[float], List[str]]:
    """Menor Cv de los escalones vírgenes (σ' ≥ σ'p) y las reservas que deben acompañarlo (#447)."""
    def valores(lista):
        return [v for c in lista for v in (c.cv_taylor_m2_dia, c.cv_casagrande_m2_dia) if v is not None]
    virgen = valores([c for c in cvs if sp is not None and c.sigma_v_kpa >= sp])
    todos = valores(cvs)
    if not virgen:
        if todos and sp is not None:
            return None, [f"Todos los escalones con Cv están por debajo de σ'p ({sp:.0f} kPa): son de recompresión, y no se pasa "
                          "Cv a los motores porque el asentamiento virgen es más lento. Ensaye un escalón por encima de σ'p."]
        return None, []
    cv = min(virgen)
    if all(c.sigma_v_kpa > sigma_max for c in cvs if cv in (c.cv_taylor_m2_dia, c.cv_casagrande_m2_dia)):
        return cv, [f"El Cv que se pasa a los motores sale de un escalón por encima de la curva de compresibilidad "
                    f"(que llega a {sigma_max:.0f} kPa): confirme que es de la misma muestra."]
    return cv, []


def _metodos_discrepan(c: sal.CompresibilidadConsolidacion) -> bool:
    a, b = c.sigma_p_casagrande_kpa, c.sigma_p_pacheco_silva_kpa
    return a is not None and b is not None and max(a, b) / min(a, b) > 1.25


def consolidacion(s: SolicitudConsolidacion) -> sal.ResultadoConsolidacion:
    comp, avisos = compresibilidad(s)
    cvs, av_cv = coeficientes_cv(s)
    avisos += av_cv
    cv, reservas = _cv_para_motores(cvs, comp.sigma_p_kpa, max(p.sigma_v_kpa for p in s.puntos))
    avisos += reservas
    discrepancia = ["Casagrande y Pacheco Silva difieren más de 25 % en σ'p: la curva no tiene un quiebre claro; se "
                    "pasa el menor a los motores."] if _metodos_discrepan(comp) else []
    pm = None
    if comp.sigma_p_kpa is not None and comp.cc > 0:
        pm = sal.ConsolidacionParaMotores(
            sigma_p_kpa=comp.sigma_p_kpa, cc=comp.cc, cr=comp.cr if comp.cr is not None and comp.cr >= 0 else None,
            e0=s.e0, cv_m2_dia=cv, se_cc=comp.se_cc,
            sigma_p_rango_kpa=[v for v in (comp.sigma_p_casagrande_kpa, comp.sigma_p_pacheco_silva_kpa) if v is not None],
            origen=f"consolidación {s.id_muestra or '(sin id)'}: σ'p = menor entre Casagrande y Pacheco Silva; "
                   "Cv = menor de los escalones con σ' ≥ σ'p",
            motores_que_lo_aceptan=_aceptan_consolidacion(comp.cr, cv), advertencias=list(avisos) + discrepancia)
        if not pm.motores_que_lo_aceptan:
            avisos.append("Falta Cr: los motores de asentamiento no pueden usar estos parámetros todavía.")
    avisos += discrepancia
    valor = sal.ValorConsolidacion(id_muestra=s.id_muestra, e0=s.e0, compresibilidad=comp, cv_por_escalon=cvs,
                                   para_motores=pm)
    return sal.ResultadoConsolidacion(
        valor=valor, unidad_si="kPa, adimensional, m²/día, min",
        ecuacion="Cc = −Δe/Δlog σ'; σ'p por Casagrande y Pacheco Silva; Cv = 0,848·H²/t90 (Taylor), 0,197·H²/t50 "
                 "(Casagrande)",
        referencia_normativa="INV E-151 / ASTM D2435 (procedimiento; la interpretación es de mecánica de suelos)",
        supuestos=["Curvatura de Casagrande con un ciclo logarítmico = una unidad de e: el método gráfico depende de la "
                   "escala y es subjetivo; por eso se informa también Pacheco Silva.",
                   "e de cada escalón al final de la consolidación primaria, como lo entrega el laboratorio.",
                   "Cv con drenaje por la altura declarada; sin corrección por fricción del anillo.",
                   _DISCLAIMER],
        en_borde_dominio=comp.sigma_p_kpa is None or _metodos_discrepan(comp),
        advertencias=avisos)
