"""Análisis dimensional y similitud (#1242 F3).

- Buckingham π: exponentes por eliminación con fracciones exactas. Verificación: al cambiar de unidades las cuatro
  dimensiones base, el valor de cada grupo no debe cambiar.
- Similitud de Froude o de Reynolds. Verificación: las escalas de caudal, fuerza, presión y potencia se derivan de las
  escalas de masa, longitud y tiempo, y el número que gobierna debe dar igual en modelo y prototipo.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Literal, Optional

from pydantic import Field, model_validator

from .calculos import VELOCIDAD_MAX, Entrada, PropiedadesFluido

DIMS = ("M", "L", "T", "Θ")
TOL = 1e-9


class VariableDimensional(Entrada):
    nombre: str = Field(min_length=1, max_length=40)
    masa: int = Field(ge=-6, le=6)
    longitud: int = Field(ge=-6, le=6)
    tiempo: int = Field(ge=-6, le=6)
    temperatura: int = Field(ge=-6, le=6)
    valor: Optional[float] = Field(None, gt=0, le=1e15, description="En SI; con todos los valores se evalúan los grupos")

    @property
    def dims(self) -> tuple[int, ...]:
        return self.masa, self.longitud, self.tiempo, self.temperatura


class SolicitudBuckingham(Entrada):
    variables: tuple[VariableDimensional, ...] = Field(min_length=2, max_length=15)
    variable_dependiente: str = Field(min_length=1, max_length=40, description="No puede ser repetida")
    variables_repetidas: Optional[tuple[str, ...]] = Field(None, max_length=4, description="None: las elige el motor")

    @model_validator(mode="after")
    def _nombres(self):
        n = [v.nombre for v in self.variables]
        if len(set(n)) != len(n):
            raise ValueError("Hay variables con el mismo nombre")
        if self.variable_dependiente not in n:
            raise ValueError("variable_dependiente no está en la lista de variables")
        for r in self.variables_repetidas or ():
            if r not in n or r == self.variable_dependiente:
                raise ValueError(f"«{r}» no puede ser repetida: no está en la lista o es la dependiente")
        if any(v.valor is not None for v in self.variables) and any(v.valor is None for v in self.variables):
            raise ValueError("Declare el valor de todas las variables o de ninguna")
        return self


class ExponenteGrupo(Entrada):
    variable: str
    exponente: float
    exponente_exacto: str


class GrupoPi(Entrada):
    nombre: str
    expresion: str
    exponentes: tuple[ExponenteGrupo, ...]
    valor: Optional[float] = None


class ResultadoBuckingham(Entrada):
    numero_variables: int
    rango: int
    numero_grupos: int
    variables_repetidas: tuple[str, ...]
    grupos: tuple[GrupoPi, ...]
    variables_sin_grupo: tuple[str, ...]
    residuo_cambio_unidades: float
    pasos: tuple[str, ...]


def _rango(filas) -> int:
    m = [[Fraction(x) for x in f] for f in filas]
    r = 0
    for c in range(len(DIMS)):
        p = next((i for i in range(r, len(m)) if m[i][c] != 0), None)
        if p is None:
            continue
        m[r], m[p] = m[p], m[r]
        for i in range(r + 1, len(m)):
            k = m[i][c] / m[r][c]
            m[i] = [a - k * b for a, b in zip(m[i], m[r])]
        r += 1
    return r


def _resolver(base, objetivo):
    """Exponentes x con Σ x_j·dims(base_j) = objetivo (base independiente y sistema compatible)."""
    n = len(base)
    m = [[Fraction(b[d]) for b in base] + [Fraction(objetivo[d])] for d in range(len(DIMS))]
    for c in range(n):
        p = next(i for i in range(c, len(m)) if m[i][c] != 0)
        m[c], m[p] = m[p], m[c]
        m[c] = [a / m[c][c] for a in m[c]]
        for i in range(len(m)):
            if i != c:
                k = m[i][c]
                m[i] = [a - k * b for a, b in zip(m[i], m[c])]
    return [m[i][n] for i in range(n)]


def _producto(factores: list[tuple[float, float]], nombre: str) -> float:
    """Π valor^exponente sumando logaritmos: un factor intermedio puede salirse de rango aunque el producto no (#1242)."""
    suma = math.fsum(e * math.log(v) for v, e in factores)
    if not -708 < suma < 709:
        raise ValueError(f"Abstención: {nombre} vale 10^{suma / math.log(10):.0f} y no cabe en doble precisión")
    return math.exp(suma)


def resolver_buckingham(s: SolicitudBuckingham) -> ResultadoBuckingham:
    por = {v.nombre: v for v in s.variables}
    r = _rango([v.dims for v in s.variables])
    if r == len(s.variables):
        raise ValueError("Abstención: las variables son dimensionalmente independientes; no hay grupo adimensional y "
                         "falta al menos una variable en el problema")
    if s.variables_repetidas is None:
        rep: list[str] = []
        for v in s.variables:
            if v.nombre != s.variable_dependiente and _rango([por[n].dims for n in rep] + [v.dims]) > len(rep):
                rep.append(v.nombre)
    else:
        rep = list(s.variables_repetidas)
    if len(rep) != r or _rango([por[n].dims for n in rep]) != r:
        raise ValueError(f"Abstención: se necesitan {r} variables repetidas independientes, sin la dependiente; "
                         f"{', '.join(rep) or 'ninguna'} no lo cumple")
    base = [por[n].dims for n in rep]
    con_valor = s.variables[0].valor is not None
    # cambio de unidades arbitrario: el valor de cada variable se multiplica por Π factor^dimensión
    factor = (7.3, 3.1, 0.6, 1.7)
    escala = {v.nombre: math.prod(f ** e for f, e in zip(factor, v.dims)) for v in s.variables}

    grupos, residuo, usadas = [], 0.0, set()
    restantes = sorted((v for v in s.variables if v.nombre not in rep), key=lambda v: v.nombre != s.variable_dependiente)
    for i, v in enumerate(restantes, 1):
        x = _resolver(base, [-d for d in v.dims])
        ex = [(v.nombre, Fraction(1))] + [(n, e) for n, e in zip(rep, x) if e != 0]
        usadas |= {n for n, _ in ex}
        residuo = max(residuo, abs(math.expm1(min(700.0, math.fsum(math.log(escala[n]) * float(e) for n, e in ex)))))
        grupos.append(GrupoPi(
            nombre=f"π{i}", expresion=" · ".join(n if e == 1 else f"{n}^({e})" for n, e in ex),
            exponentes=tuple(ExponenteGrupo(variable=n, exponente=float(e), exponente_exacto=str(e)) for n, e in ex),
            valor=_producto([(por[n].valor, float(e)) for n, e in ex], f"π{i}") if con_valor else None))
    if residuo > TOL:
        raise ValueError(f"Abstención: un grupo cambia al cambiar de unidades ({residuo:.2e})")
    pasos = (f"n = {len(s.variables)} variables, rango de la matriz dimensional r = {r}: {len(grupos)} grupos",
             f"Repetidas: {', '.join(rep) or 'ninguna'}", *(f"{g.nombre} = {g.expresion}" for g in grupos),
             f"Al cambiar las unidades de M, L, T y Θ los grupos no cambian (residuo {residuo:.1e})")
    return ResultadoBuckingham(numero_variables=len(s.variables), rango=r, numero_grupos=len(grupos),
                               variables_repetidas=tuple(rep), grupos=tuple(grupos),
                               variables_sin_grupo=tuple(v.nombre for v in s.variables if v.nombre not in usadas),
                               residuo_cambio_unidades=residuo, pasos=pasos)


# ───────── similitud modelo–prototipo ─────────
class SolicitudSimilitud(Entrada):
    criterio: Literal["froude", "reynolds"]
    superficie_libre: bool = Field(description="true si hay ondas, vertederos o canales")
    escala_longitud: float = Field(ge=1, le=1000, description="λ = L prototipo / L modelo")
    longitud_prototipo_m: float = Field(gt=0, le=10_000, description="Longitud característica de Re y Fr")
    velocidad_prototipo_m_s: float = Field(gt=0, le=VELOCIDAD_MAX)
    propiedades_prototipo: PropiedadesFluido
    propiedades_modelo: PropiedadesFluido
    que_longitud: str = Field(min_length=3, max_length=80,
                              description="Qué longitud es: tirante, radio hidráulico, diámetro… De ella dependen Re, Fr y We (#1339)")
    reynolds_minimo_modelo: Optional[float] = Field(
        None, gt=0, le=1e9, description="Criterio de independencia viscosa del ensayo, con esa misma longitud")
    fuente_reynolds_minimo: Optional[str] = Field(None, min_length=5, max_length=240)
    tension_superficial_prototipo_n_m: Optional[float] = Field(None, gt=0, le=1, description="Con la del modelo, da Weber")
    tension_superficial_modelo_n_m: Optional[float] = Field(None, gt=0, le=1)

    @model_validator(mode="after")
    def _pares(self):
        if (self.reynolds_minimo_modelo is None) != (self.fuente_reynolds_minimo is None):
            raise ValueError("reynolds_minimo_modelo exige fuente_reynolds_minimo, y al revés")
        if (self.tension_superficial_prototipo_n_m is None) != (self.tension_superficial_modelo_n_m is None):
            raise ValueError("Weber exige la tensión superficial del prototipo y la del modelo")
        return self


class ResultadoSimilitud(Entrada):
    longitud_modelo_m: float
    velocidad_modelo_m_s: float
    escala_velocidad: float = Field(description="Todas las escalas son prototipo / modelo")
    escala_tiempo: float
    escala_caudal: float
    escala_fuerza: float
    escala_presion: float
    escala_potencia: float
    froude_prototipo: float
    froude_modelo: float
    reynolds_prototipo: float
    reynolds_modelo: float
    razon_reynolds: float = Field(description="Re modelo / Re prototipo; 1 solo si la viscosidad queda a escala")
    weber_prototipo: Optional[float] = Field(None, description="ρV²L/σ")
    weber_modelo: Optional[float] = None
    efectos_viscosos: Literal["a_escala", "criterio_declarado_cumple", "criterio_declarado_no_cumple", "no_evaluados"] = Field(
        description="La igualdad de Froude es matemática; esto dice si la fricción se puede transferir (#1339)")
    residuo_relativo: float
    pasos: tuple[str, ...]


def resolver_similitud(s: SolicitudSimilitud) -> ResultadoSimilitud:
    p, m, lam = s.propiedades_prototipo, s.propiedades_modelo, s.escala_longitud
    if s.criterio == "reynolds" and s.superficie_libre:
        raise ValueError("Abstención: con superficie libre gobierna la gravedad; use el criterio de Froude")
    nu_p, nu_m = (x.viscosidad_dinamica_pa_s / x.densidad_kg_m3 for x in (p, m))
    if s.criterio == "froude":
        ev = math.sqrt(p.gravedad_m_s2 / m.gravedad_m_s2 * lam)
    else:
        ev = nu_p / nu_m / lam
    vp, lp = s.velocidad_prototipo_m_s, s.longitud_prototipo_m
    vm, lm = vp / ev, lp / lam
    fr_p, fr_m = vp / math.sqrt(p.gravedad_m_s2 * lp), vm / math.sqrt(m.gravedad_m_s2 * lm)
    re_p, re_m = vp * lp / nu_p, vm * lm / nu_m
    if s.criterio == "froude" and re_p >= 4000 and re_m < 2000:
        raise ValueError(f"Abstención: el prototipo es turbulento (Re = {re_p:.3g}) y el modelo sería laminar "
                         f"(Re = {re_m:.3g}); use una escala menor")
    er = p.densidad_kg_m3 / m.densidad_kg_m3
    # fórmulas usuales
    eq, ef, ep, ew = ev * lam ** 2, er * ev ** 2 * lam ** 2, er * ev ** 2, er * ev ** 3 * lam ** 2
    # camino independiente: escalas de M, L y T
    eT, eM = lam / ev, er * lam ** 3
    otras = (lam ** 3 / eT, eM * lam / eT ** 2, eM / (lam * eT ** 2), eM * lam ** 2 / eT ** 3)
    res = max(abs(a - b) / a for a, b in zip((eq, ef, ep, ew), otras))
    res = max(res, abs(fr_p - fr_m) / fr_p if s.criterio == "froude" else abs(re_p - re_m) / re_p)
    if res > TOL:
        raise ValueError(f"Abstención: las escalas no son coherentes ({res:.2e})")
    razon = re_m / re_p
    if abs(razon - 1) <= 1e-6:
        viscosos = "a_escala"
    elif s.reynolds_minimo_modelo is None:
        viscosos = "no_evaluados"
    else:
        viscosos = "criterio_declarado_cumple" if min(re_m, re_p) >= s.reynolds_minimo_modelo else "criterio_declarado_no_cumple"
    we_p = we_m = None
    if s.tension_superficial_modelo_n_m is not None:
        we_p = p.densidad_kg_m3 * vp ** 2 * lp / s.tension_superficial_prototipo_n_m
        we_m = m.densidad_kg_m3 * vm ** 2 * lm / s.tension_superficial_modelo_n_m
    pasos = (f"Longitud característica: {s.que_longitud}",
             f"Criterio de {s.criterio.capitalize()}: λv = {ev:.6g}, λt = λ/λv = {eT:.6g}",
             f"λQ = λv·λ² = {eq:.6g}; λF = λρ·λv²·λ² = {ef:.6g}; λp = {ep:.6g}; λP = {ew:.6g}",
             f"Froude: {fr_p:.4g} prototipo, {fr_m:.4g} modelo; Reynolds: {re_p:.4g} y {re_m:.4g}",
             f"Escalas rehechas con masa, longitud y tiempo: residuo {res:.1e}")
    return ResultadoSimilitud(longitud_modelo_m=lm, velocidad_modelo_m_s=vm, escala_velocidad=ev, escala_tiempo=eT,
                              escala_caudal=eq, escala_fuerza=ef, escala_presion=ep, escala_potencia=ew,
                              froude_prototipo=fr_p, froude_modelo=fr_m, reynolds_prototipo=re_p, reynolds_modelo=re_m,
                              razon_reynolds=razon, weber_prototipo=we_p, weber_modelo=we_m, efectos_viscosos=viscosos,
                              residuo_relativo=res, pasos=pasos)
