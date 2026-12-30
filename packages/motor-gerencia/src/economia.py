"""Ingeniería económica (#1244 F1): tasas y factores, comparación de alternativas, sensibilidad y depreciación.

Toda tasa la declara el usuario con su periodo: no hay tasas de descuento, de impuesto ni de reinversión por defecto.

Verificación independiente (#1245):
- factores: la fórmula cerrada contra la suma periodo a periodo;
- VPN: suma de flujos descontados contra la capitalización hasta el final (Horner) traída a hoy;
- vidas distintas por MCM: el valor anual equivalente del ciclo repetido debe ser el de una sola vida;
- TIR: solo con un cambio de signo (única por la regla de Descartes); el VPN a esa tasa debe ser cero;
- punto de equilibrio: el VPN recalculado con la variable en su valor crítico debe ser cero;
- depreciación: el valor en libros acumulado periodo a periodo contra su expresión directa.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

TOL = 1e-9
TOL_FACTOR = 1e-6
MAX_PERIODOS = 1200
Periodo = Literal["dia", "mes", "bimestre", "trimestre", "semestre", "anio"]
Dinero = Annotated[float, Field(ge=0, le=1e15)]


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


# ───────── tasas y factores ─────────
class Tasa(_Modelo):
    valor: float = Field(ge=0, le=10, description="En fracción: 0,12 = 12 %")
    tipo: Literal["efectiva", "nominal"]
    periodo: Periodo = Field(description="Periodo al que se refiere el valor (12 % anual → anio)")
    capitalizacion: Optional[Periodo] = Field(None, description="Obligatoria si es nominal")
    modalidad: Literal["vencida", "anticipada"]

    @model_validator(mode="after")
    def _cap(self):
        if (self.tipo == "nominal") != (self.capitalizacion is not None):
            raise ValueError("La tasa nominal exige capitalizacion; la efectiva no la lleva")
        return self


class SolicitudTasas(_Modelo):
    tasa: Tasa
    periodo_objetivo: Periodo = Field(description="Periodo de los flujos")
    base_dias_anio: Optional[Literal[360, 365]] = Field(None, description="Obligatoria si interviene el día")
    numero_periodos: int = Field(ge=1, le=MAX_PERIODOS, description="n, en periodos objetivo")

    @model_validator(mode="after")
    def _dias(self):
        if "dia" in (self.tasa.periodo, self.tasa.capitalizacion, self.periodo_objetivo) and self.base_dias_anio is None:
            raise ValueError("Con periodos en días declare base_dias_anio (360 o 365)")
        return self


class Factores(_Modelo):
    f_p: float = Field(description="F/P: valor futuro de un pago hoy")
    p_f: float
    p_a: float = Field(description="P/A: valor presente de una serie uniforme vencida")
    a_p: float
    f_a: float
    a_f: float
    p_g: float = Field(description="P/G: gradiente aritmético que empieza en el periodo 2")
    a_g: float


class ResultadoTasas(_Modelo):
    tasa_efectiva_objetivo: float
    tasa_efectiva_anual: float
    tasa_nominal_anual_equivalente: float = Field(description="Capitalizable en el periodo objetivo, vencida")
    factores: Factores
    f_p_interes_simple: float = Field(description="1 + i·n, para comparar")
    residuo_relativo: float
    pasos: tuple[str, ...]


def _por_anio(p: Periodo, base: Optional[int]) -> float:
    if p == "dia":
        return float(base)
    return {"mes": 12.0, "bimestre": 6.0, "trimestre": 4.0, "semestre": 2.0, "anio": 1.0}[p]


def _efectiva(t: Tasa, objetivo: Periodo, base: Optional[int]) -> tuple[float, float]:
    """(efectiva vencida por periodo objetivo, efectiva anual)."""
    cap = t.capitalizacion or t.periodo
    m = _por_anio(cap, base)
    i = t.valor * _por_anio(t.periodo, base) / m if t.tipo == "nominal" else t.valor
    if t.modalidad == "anticipada":
        if i >= 1:
            raise ValueError("Abstención: una tasa anticipada de 100 % o más por periodo no tiene equivalente vencida")
        i = i / (1 - i)
    ln = m * math.log1p(i)
    if ln > 200:
        raise ValueError("Abstención: la tasa efectiva anual sale del rango numérico; revise el periodo de la tasa")
    return math.expm1(ln / _por_anio(objetivo, base)), math.expm1(ln)


def factores(i: float, n: int) -> tuple[Factores, float]:
    if n * math.log1p(i) > 600:
        raise ValueError("Abstención: (1 + i)^n sale del rango numérico; revise la tasa y el número de periodos")
    fp = (1 + i) ** n
    pa_s = sum((1 + i) ** -k for k in range(1, n + 1))
    pg_s = sum((k - 1) * (1 + i) ** -k for k in range(1, n + 1))
    if i < 1e-6:
        pa, pg, res = pa_s, pg_s, 0.0          # el límite de la fórmula cerrada pierde cifras
    else:
        pa = -math.expm1(-n * math.log1p(i)) / i
        pg = (pa - n / fp) / i
        res = max(abs(pa - pa_s) / pa_s, abs(pg - pg_s) / max(pg_s, 1.0))
    if res > TOL_FACTOR:
        raise ValueError(f"Abstención: los factores no coinciden con la suma periodo a periodo ({res:.2e})")
    return Factores(f_p=fp, p_f=1 / fp, p_a=pa, a_p=1 / pa, f_a=pa * fp, a_f=1 / (pa * fp), p_g=pg, a_g=pg / pa), res


def resolver_tasas(s: SolicitudTasas) -> ResultadoTasas:
    i, ea = _efectiva(s.tasa, s.periodo_objetivo, s.base_dias_anio)
    f, res = factores(i, s.numero_periodos)
    m = _por_anio(s.periodo_objetivo, s.base_dias_anio)
    pasos = (f"Tasa {s.tasa.tipo} {s.tasa.modalidad} de {100 * s.tasa.valor:g} % por {s.tasa.periodo}"
             + (f", capitalizable por {s.tasa.capitalizacion}" if s.tasa.capitalizacion else ""),
             f"Efectiva anual = {100 * ea:.6g} %; efectiva por {s.periodo_objetivo} = {100 * i:.6g} %",
             f"n = {s.numero_periodos}: F/P = {f.f_p:.6g}, P/A = {f.p_a:.6g}, A/P = {f.a_p:.6g}, P/G = {f.p_g:.6g}",
             f"Suma periodo a periodo: residuo {res:.1e}")
    return ResultadoTasas(tasa_efectiva_objetivo=i, tasa_efectiva_anual=ea, tasa_nominal_anual_equivalente=i * m,
                          factores=f, f_p_interes_simple=1 + i * s.numero_periodos, residuo_relativo=res, pasos=pasos)


# ───────── alternativas ─────────
class Alternativa(_Modelo):
    nombre: str = Field(min_length=1, max_length=80)
    inversion_inicial: Dinero = Field(description="Desembolso en el periodo 0")
    ingresos: tuple[Dinero, ...] = Field(min_length=1, max_length=600, description="Uno por periodo; 0 si no hay")
    costos: tuple[Dinero, ...] = Field(min_length=1, max_length=600, description="Uno por periodo, en positivo")
    valor_residual: Dinero = Field(description="Al final de la vida; 0 si no hay")
    valor_residual_horizonte: Optional[Dinero] = Field(None, description="Al cortar en el horizonte común")

    @model_validator(mode="after")
    def _vida(self):
        if len(self.ingresos) != len(self.costos):
            raise ValueError(f"{self.nombre}: ingresos y costos deben tener el mismo número de periodos")
        if not self.inversion_inicial and not any(self.ingresos) and not any(self.costos):
            raise ValueError(f"{self.nombre}: todos los flujos son cero")
        return self


class SolicitudAlternativas(_Modelo):
    alternativas: tuple[Alternativa, ...] = Field(min_length=1, max_length=20)
    tasa_descuento: float = Field(ge=0, le=10, description="Efectiva por periodo de los flujos, en fracción")
    periodo: Periodo = Field(description="Periodo de los flujos y de la tasa")
    base_precios: Literal["corrientes", "constantes"] = Field(
        description="corrientes: tasa con inflación; constantes: tasa real")
    metodo_vidas: Optional[Literal["repeticion_mcm", "horizonte_comun"]] = Field(
        None, description="Obligatorio si las vidas son distintas")
    horizonte_periodos: Optional[int] = Field(None, ge=1, le=600)
    permite_no_hacer: bool = Field(description="true si es válido no elegir ninguna alternativa")
    tasa_reinversion: Optional[float] = Field(None, ge=0, le=10, description="Para la TIR modificada")
    tasa_financiacion: Optional[float] = Field(None, ge=0, le=10, description="Para la TIR modificada")

    @model_validator(mode="after")
    def _coherencia(self):
        n = [a.nombre for a in self.alternativas]
        if len(set(n)) != len(n):
            raise ValueError("Hay alternativas con el mismo nombre")
        if (self.tasa_reinversion is None) != (self.tasa_financiacion is None):
            raise ValueError("La TIR modificada exige las dos tasas: reinversión y financiación")
        if (self.metodo_vidas == "horizonte_comun") != (self.horizonte_periodos is not None):
            raise ValueError("horizonte_periodos va solo con metodo_vidas = horizonte_comun, y es obligatorio con él")
        return self


class EvaluacionAlternativa(_Modelo):
    nombre: str
    vida_periodos: int
    vpn: float = Field(description="De una vida")
    vpn_horizonte: float = Field(description="Sobre el horizonte de comparación")
    valor_periodico_equivalente: float = Field(description="VPN·(A/P) de una vida; si es negativo, su magnitud es el CAUE")
    cambios_de_signo: int
    tir: Optional[float] = None
    motivo_sin_tir: Optional[str] = None
    tir_modificada: Optional[float] = None
    relacion_beneficio_costo: Optional[float] = Field(None, description="VP(ingresos + residual)/VP(inversión + costos); None si no hay costos o el residual deja los beneficios negativos")
    recuperacion_simple_periodos: Optional[float] = Field(None, description="None: no se recupera")
    recuperacion_descontada_periodos: Optional[float] = None


class ResultadoAlternativas(_Modelo):
    horizonte_periodos: int
    evaluaciones: tuple[EvaluacionAlternativa, ...]
    orden_por_vpn: tuple[str, ...]
    seleccion: Optional[str] = Field(None, description="None: ninguna conviene, o hay empate")
    motivo_seleccion: str
    tir_ordena_distinto: bool
    residuo_relativo: float
    pasos: tuple[str, ...]


def _flujos(a: Alternativa) -> list[float]:
    f = [-a.inversion_inicial] + [b - c for b, c in zip(a.ingresos, a.costos)]
    f[-1] += a.valor_residual
    return f


def _vp(flujos, i: float) -> float:
    return math.fsum(x * (1 + i) ** -k for k, x in enumerate(flujos))


def _vpn_verificado(flujos, i: float) -> tuple[float, float]:
    if len(flujos) * math.log1p(i) > 600:
        raise ValueError("Abstención: (1 + i)^n sale del rango numérico; revise que la tasa sea la del periodo")
    v = _vp(flujos, i)
    futuro = 0.0
    for x in flujos:
        futuro = futuro * (1 + i) + x
    escala = max(_vp([abs(x) for x in flujos], i), 1e-12)
    res = abs(v - futuro * (1 + i) ** -(len(flujos) - 1)) / escala
    if res > TOL:
        raise ValueError(f"Abstención: el VPN no coincide con la capitalización al final ({res:.2e})")
    return v, res


def _cambios(flujos) -> int:
    s = [x > 0 for x in flujos if x]
    return sum(a != b for a, b in zip(s, s[1:]))


def _tir(flujos) -> tuple[Optional[float], Optional[str]]:
    c = _cambios(flujos)
    if c == 0:
        return None, "Los flujos no cambian de signo: no hay TIR."
    if c > 1:
        return None, (f"Abstención: {c} cambios de signo; puede haber varias TIR. Use el VPN, o declare las tasas de "
                      "reinversión y financiación para la TIR modificada.")
    signo = 1 if next(x for x in flujos if x) < 0 else -1
    lo, hi = -0.99, 1000.0
    n = len(flujos) - 1

    # misma raíz que el VPN, sin desbordar: se divide por la mayor potencia de (1 + i)
    def g(i):
        r = 1 + i
        if r >= 1:
            return signo * math.fsum(x * r ** -k for k, x in enumerate(flujos))
        return signo * math.fsum(x * r ** (n - k) for k, x in enumerate(flujos))

    if not g(lo) >= 0 >= g(hi):
        return None, "La TIR queda fuera de −99 % a 100 000 % por periodo."
    for _ in range(200):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if g(m) > 0 else (lo, m)
    i = (lo + hi) / 2
    r = 1 + i
    escala = math.fsum(abs(x) * (r ** -k if r >= 1 else r ** (n - k)) for k, x in enumerate(flujos))
    if abs(g(i)) > 1e-8 * escala:
        return None, "Abstención: el VPN a la tasa hallada no es cero."
    return i, None


def _recuperacion(flujos, i: float) -> Optional[float]:
    """Periodo desde el que el acumulado deja de ser negativo hasta el final, interpolado."""
    acum, saldos = 0.0, []
    for k, x in enumerate(flujos):
        acum += x * (1 + i) ** -k
        saldos.append(acum)
    if saldos[-1] < 0:
        return None
    ult = max((k for k, v in enumerate(saldos) if v < 0), default=None)
    if ult is None:
        return 0.0
    return ult + -saldos[ult] / (saldos[ult + 1] - saldos[ult])


def _tirm(flujos, reinv: float, fin: float) -> Optional[float]:
    n = len(flujos) - 1

    def log_vp(signo: int, tasa: float) -> Optional[float]:
        # #1244: con logaritmos ni (1 + i)^n desborda ni un cobro lejano se vuelve cero
        t = [math.log(signo * x) - k * math.log1p(tasa) for k, x in enumerate(flujos) if signo * x > 0]
        return max(t) + math.log(math.fsum(math.exp(v - max(t)) for v in t)) if t else None

    pos, neg = log_vp(1, reinv), log_vp(-1, fin)
    return None if pos is None or neg is None else math.expm1(math.log1p(reinv) + (pos - neg) / n)


def resolver_alternativas(s: SolicitudAlternativas) -> ResultadoAlternativas:
    i, alts = s.tasa_descuento, s.alternativas
    vidas = [len(a.ingresos) for a in alts]
    if len(set(vidas)) > 1 and s.metodo_vidas is None:
        raise ValueError("Abstención: las alternativas tienen vidas distintas; declare metodo_vidas (repeticion_mcm u "
                         "horizonte_comun). Comparar sus VPN directamente sesga la decisión")
    if s.metodo_vidas == "horizonte_comun":
        H = s.horizonte_periodos
        if H > min(vidas):
            raise ValueError(f"Abstención: el horizonte ({H}) supera la vida más corta ({min(vidas)}); falta declarar con "
                             "qué se reemplaza. Use un horizonte menor o la repetición por MCM")
        sin = [a.nombre for a, n in zip(alts, vidas) if n != H and a.valor_residual_horizonte is None]
        if sin:
            raise ValueError(f"Declare valor_residual_horizonte de: {', '.join(sin)}")
    else:
        H = math.lcm(*vidas)
        if H > MAX_PERIODOS:
            raise ValueError(f"Abstención: el MCM de las vidas es {H} periodos; use un horizonte común")

    evs, residuo = [], 0.0
    for a, n in zip(alts, vidas):
        f = _flujos(a)
        v, r = _vpn_verificado(f, i)
        residuo = max(residuo, r)
        ap = factores(i, n)[0].a_p
        if s.metodo_vidas == "horizonte_comun":
            fh = f if n == H else f[:H + 1]
            if n != H:
                fh[-1] += a.valor_residual_horizonte
        else:
            fh = [0.0] * (H + 1)
            for c in range(H // n):
                for k, x in enumerate(f):
                    fh[c * n + k] += x
        vh, r = _vpn_verificado(fh, i)
        residuo = max(residuo, r)
        if s.metodo_vidas != "horizonte_comun":
            r = abs(vh * factores(i, H)[0].a_p - v * ap) / max(_vp([abs(x) for x in f], i) * ap, 1e-12)
            residuo = max(residuo, r)
            if r > TOL_FACTOR:
                raise ValueError(f"Abstención: {a.nombre}: el equivalente periódico cambia al repetir el ciclo ({r:.2e})")
        tir, motivo = _tir(f)
        benef = _vp([0.0, *a.ingresos], i) + a.valor_residual * (1 + i) ** -n
        costo = a.inversion_inicial + _vp([0.0, *a.costos], i)
        evs.append(EvaluacionAlternativa(
            nombre=a.nombre, vida_periodos=n, vpn=v, vpn_horizonte=vh, valor_periodico_equivalente=v * ap,
            cambios_de_signo=_cambios(f), tir=tir, motivo_sin_tir=motivo,
            tir_modificada=_tirm(f, s.tasa_reinversion, s.tasa_financiacion) if s.tasa_reinversion is not None else None,
            relacion_beneficio_costo=benef / costo if benef >= 0 and costo > 0 else None,
            recuperacion_simple_periodos=_recuperacion(f, 0.0), recuperacion_descontada_periodos=_recuperacion(f, i)))

    orden = sorted(evs, key=lambda e: -e.vpn_horizonte)
    escala = max(max(abs(e.vpn_horizonte) for e in evs), 1.0)
    if s.permite_no_hacer and orden[0].vpn_horizonte < 0:
        sel, motivo = None, "Ninguna: todas tienen VPN negativo y no hacer nada es válido."
    elif len(orden) > 1 and orden[0].vpn_horizonte - orden[1].vpn_horizonte <= 1e-9 * escala:
        sel, motivo = None, f"Empate en VPN entre {orden[0].nombre} y {orden[1].nombre}."
    else:
        sel, motivo = orden[0].nombre, f"Mayor VPN en {H} periodos: {orden[0].vpn_horizonte:.6g}."
    con_tir = [e for e in orden if e.tir is not None]
    distinto = len(con_tir) > 1 and max(con_tir, key=lambda e: e.tir).nombre != con_tir[0].nombre
    pasos = (f"i = {100 * i:g} % por {s.periodo}, precios {s.base_precios}; horizonte de comparación {H} periodos",
             *(f"{e.nombre}: VPN = {e.vpn:.6g} en {e.vida_periodos} periodos; {e.vpn_horizonte:.6g} en el horizonte; "
               f"equivalente por periodo {e.valor_periodico_equivalente:.6g}" for e in evs),
             f"VPN contra capitalización al final: residuo {residuo:.1e}", motivo)
    return ResultadoAlternativas(horizonte_periodos=H, evaluaciones=tuple(evs), orden_por_vpn=tuple(e.nombre for e in orden),
                                 seleccion=sel, motivo_seleccion=motivo, tir_ordena_distinto=distinto,
                                 residuo_relativo=residuo, pasos=pasos)


# ───────── sensibilidad y punto de equilibrio ─────────
Variable = Literal["inversion", "ingresos", "costos", "valor_residual"]


class SolicitudSensibilidad(_Modelo):
    alternativa: Alternativa
    tasa_descuento: float = Field(ge=0, le=10)
    periodo: Periodo
    variaciones: tuple[Annotated[float, Field(ge=-1, le=10)], ...] = Field(
        min_length=1, max_length=21, description="En fracción: −0,2 = 20 % menos")


class SensibilidadVariable(_Modelo):
    variable: Variable
    valor_presente: float
    vpn_por_variacion: tuple[float, ...]
    variacion_de_equilibrio: Optional[float] = Field(None, description="Cambio en fracción que lleva el VPN a cero")
    residuo_equilibrio: Optional[float] = None


class ResultadoSensibilidad(_Modelo):
    vpn_base: float
    variaciones: tuple[float, ...]
    variables: tuple[SensibilidadVariable, ...]
    variable_mas_critica: Optional[Variable] = Field(None, description="La que con menor cambio anula el VPN")
    pasos: tuple[str, ...]


def _escalar(a: Alternativa, var: Variable, k: float) -> list[float]:
    inv = a.inversion_inicial * (k if var == "inversion" else 1)
    ing, cos = (k if var == "ingresos" else 1), (k if var == "costos" else 1)
    f = [-inv] + [b * ing - c * cos for b, c in zip(a.ingresos, a.costos)]
    f[-1] += a.valor_residual * (k if var == "valor_residual" else 1)
    return f


def resolver_sensibilidad(s: SolicitudSensibilidad) -> ResultadoSensibilidad:
    a, i = s.alternativa, s.tasa_descuento
    base, _ = _vpn_verificado(_flujos(a), i)
    vps = {"inversion": -a.inversion_inicial, "ingresos": _vp([0.0, *a.ingresos], i),
           "costos": -_vp([0.0, *a.costos], i), "valor_residual": a.valor_residual * (1 + i) ** -len(a.ingresos)}
    escala = sum(abs(v) for v in vps.values())
    filas = []
    for var, vp in vps.items():
        if vp == 0:
            continue
        eq = -base / vp                                   # el VPN es lineal en cada variable
        res = None
        if eq < -1:
            eq = None                                     # la variable tendría que cambiar de signo
        else:
            res = abs(_vp(_escalar(a, var, 1 + eq), i)) / escala
            if res > 1e-9:
                raise ValueError(f"Abstención: el VPN no se anula en el equilibrio de {var} ({res:.2e})")
        filas.append(SensibilidadVariable(variable=var, valor_presente=abs(vp), variacion_de_equilibrio=eq,
                                          residuo_equilibrio=res,
                                          vpn_por_variacion=tuple(_vp(_escalar(a, var, 1 + x), i) for x in s.variaciones)))
    con = [f for f in filas if f.variacion_de_equilibrio is not None]
    critica = min(con, key=lambda f: abs(f.variacion_de_equilibrio)).variable if con else None
    pasos = (f"VPN base = {base:.6g} al {100 * i:g} % por {s.periodo}",
             *(f"{f.variable}: VPN = 0 si cambia {100 * f.variacion_de_equilibrio:+.4g} %" if f.variacion_de_equilibrio
               is not None else f"{f.variable}: por sí sola no lleva el VPN a cero" for f in filas))
    return ResultadoSensibilidad(vpn_base=base, variaciones=s.variaciones, variables=tuple(filas),
                                 variable_mas_critica=critica, pasos=pasos)


# ───────── depreciación ─────────
class SolicitudDepreciacion(_Modelo):
    metodo: Literal["linea_recta", "saldo_decreciente", "unidades_produccion"]
    costo: float = Field(gt=0, le=1e15)
    valor_residual: Dinero
    vida_periodos: int = Field(ge=1, le=600)
    factor_saldo_decreciente: Optional[float] = Field(None, gt=0, le=3, description="d = factor/vida; 2 = doble")
    cambiar_a_linea_recta: Optional[bool] = Field(None, description="Solo saldo decreciente")
    unidades_por_periodo: Optional[tuple[Annotated[float, Field(ge=0, le=1e12)], ...]] = Field(None, max_length=600)
    capacidad_total_unidades: Optional[float] = Field(None, gt=0, le=1e15)
    tasa_impuesto: Optional[float] = Field(None, ge=0, le=1, description="La declara el usuario")
    tasa_descuento: Optional[float] = Field(None, ge=0, le=10, description="Para el valor presente del ahorro fiscal")

    @model_validator(mode="after")
    def _datos(self):
        if self.valor_residual >= self.costo:
            raise ValueError("El valor residual debe ser menor que el costo")
        sd = self.metodo == "saldo_decreciente"
        if any((x is not None) != sd for x in (self.factor_saldo_decreciente, self.cambiar_a_linea_recta)):
            raise ValueError("factor_saldo_decreciente y cambiar_a_linea_recta van juntos y solo con saldo_decreciente")
        up = self.metodo == "unidades_produccion"
        if any((x is not None) != up for x in (self.unidades_por_periodo, self.capacidad_total_unidades)):
            raise ValueError("unidades_por_periodo y capacidad_total_unidades van juntas y solo con unidades_produccion")
        if up and len(self.unidades_por_periodo) != self.vida_periodos:
            raise ValueError("unidades_por_periodo debe tener un valor por cada periodo de vida")
        if up and sum(self.unidades_por_periodo) > self.capacidad_total_unidades * (1 + 1e-12):
            raise ValueError("Las unidades producidas superan la capacidad total declarada")
        if sd and self.factor_saldo_decreciente > self.vida_periodos:
            raise ValueError("La tasa de saldo decreciente (factor/vida) no puede superar 1")
        if (self.tasa_impuesto is None) != (self.tasa_descuento is None):
            raise ValueError("El ahorro fiscal exige tasa_impuesto y tasa_descuento")
        return self


class FilaDepreciacion(_Modelo):
    periodo: int
    depreciacion: float
    acumulada: float
    valor_en_libros: float


class ResultadoDepreciacion(_Modelo):
    tabla: tuple[FilaDepreciacion, ...]
    depreciacion_total: float
    saldo_sin_depreciar: float = Field(description="Valor en libros final menos valor residual")
    ahorro_fiscal_valor_presente: Optional[float] = None
    residuo_relativo: float
    pasos: tuple[str, ...]


def resolver_depreciacion(s: SolicitudDepreciacion) -> ResultadoDepreciacion:
    C, R, n = s.costo, s.valor_residual, s.vida_periodos
    base, deps, directo = C - R, [], []
    if s.metodo == "linea_recta":
        deps = [base / n] * n
        directo = [C - base * k / n for k in range(1, n + 1)]
        regla = f"D = (C − R)/n = {base / n:.6g}"
    elif s.metodo == "unidades_produccion":
        u = base / s.capacidad_total_unidades
        deps = [u * x for x in s.unidades_por_periodo]
        directo = [C - u * math.fsum(s.unidades_por_periodo[:k]) for k in range(1, n + 1)]
        regla = f"D = (C − R)/capacidad · unidades = {u:.6g} por unidad"
    else:
        d = s.factor_saldo_decreciente / n
        libros, cambio = C, None
        for k in range(1, n + 1):
            x = d * libros
            if s.cambiar_a_linea_recta:
                lr = (libros - R) / (n - k + 1)
                if cambio is not None or lr >= x:
                    if cambio is None:
                        cambio, base_c = k, libros
                    x = lr
            x = min(x, libros - R)
            deps.append(x)
            libros -= x
            if cambio is None:
                directo.append(max(C * (1 - d) ** k, R))
            else:
                directo.append(base_c - (base_c - R) * (k - cambio + 1) / (n - cambio + 1))
        regla = f"D = d·VL con d = {d:.6g}" + (f"; línea recta desde el periodo {cambio}" if cambio else "")
    tabla, acum, res = [], 0.0, 0.0
    for k, (x, vl) in enumerate(zip(deps, directo), 1):
        acum += x
        res = max(res, abs(C - acum - vl) / C)
        tabla.append(FilaDepreciacion(periodo=k, depreciacion=x, acumulada=acum, valor_en_libros=C - acum))
    if res > TOL:
        raise ValueError(f"Abstención: el valor en libros no coincide con su expresión directa ({res:.2e})")
    ahorro = None
    if s.tasa_impuesto is not None:
        ahorro = s.tasa_impuesto * _vp([0.0, *deps], s.tasa_descuento)
    pasos = (regla, f"Depreciación total = {acum:.6g}; valor en libros final = {C - acum:.6g} (residual {R:.6g})",
             f"Valor en libros por expresión directa: residuo {res:.1e}")
    if ahorro is not None:
        pasos += (f"Ahorro fiscal: VP(t·D) = {ahorro:.6g}",)
    return ResultadoDepreciacion(tabla=tuple(tabla), depreciacion_total=acum, saldo_sin_depreciar=C - acum - R,
                                 ahorro_fiscal_valor_presente=ahorro, residuo_relativo=res, pasos=pasos)


# ───────── contrato ─────────
_REF = "Ingeniería económica elemental (equivalencia con interés compuesto); sin norma técnica"
_AVISO = "Apoya la decisión; no es asesoría financiera ni tributaria."


class ResultadoTasasMotor(ResultadoMotor):
    valor: ResultadoTasas


class ResultadoAlternativasMotor(ResultadoMotor):
    valor: ResultadoAlternativas


class ResultadoSensibilidadMotor(ResultadoMotor):
    valor: ResultadoSensibilidad


class ResultadoDepreciacionMotor(ResultadoMotor):
    valor: ResultadoDepreciacion


def _env(cls, v, unidad, ecuacion, supuestos, adv):
    return cls(valor=v, unidad_si=unidad, ecuacion=ecuacion, referencia_normativa=_REF, supuestos=supuestos,
               en_borde_dominio=False, advertencias=adv + [_AVISO])


def tasas_contrato(s: SolicitudTasas) -> ResultadoTasasMotor:
    return _env(ResultadoTasasMotor, resolver_tasas(s), "tasas en fracción por periodo; factores adimensionales",
                "EA = (1 + i)^m − 1; i = r/m; i vencida = ia/(1 − ia); P/A = (1 − (1 + i)^−n)/i",
                ["Series vencidas; gradiente aritmético desde el periodo 2."], [])


def alternativas_contrato(s: SolicitudAlternativas) -> ResultadoAlternativasMotor:
    v = resolver_alternativas(s)
    adv = []
    if v.tir_ordena_distinto:
        adv.append("La mayor TIR no es la del mayor VPN: entre alternativas excluyentes decide el VPN (o la TIR "
                   "incremental), no la TIR más alta.")
    if any(e.cambios_de_signo > 1 for e in v.evaluaciones):
        adv.append("Hay flujos con varios cambios de signo: no se da TIR porque puede haber varias.")
    if s.metodo_vidas == "repeticion_mcm":
        adv.append("Repetir por MCM supone que cada ciclo se repite con los mismos costos e ingresos.")
    if s.base_precios == "constantes":
        adv.append("Precios constantes: la tasa debe ser real (sin inflación).")
    else:
        adv.append("Precios corrientes: los flujos y la tasa deben incluir la inflación.")
    return _env(ResultadoAlternativasMotor, v, "moneda de la entrada; tasas en fracción por periodo",
                "VPN = Σ Fk/(1 + i)^k; VAE = VPN·(A/P); TIR: VPN(TIR) = 0; B/C = VP(beneficios)/VP(costos)",
                ["Alternativas mutuamente excluyentes, flujos al final de cada periodo y sin incertidumbre.",
                 "Una misma moneda en todos los flujos."], adv)


def sensibilidad_contrato(s: SolicitudSensibilidad) -> ResultadoSensibilidadMotor:
    return _env(ResultadoSensibilidadMotor, resolver_sensibilidad(s), "moneda de la entrada; variaciones en fracción",
                "ΔVPN = VP(variable)·Δ; equilibrio: Δ = −VPN/VP(variable)",
                ["Se mueve una variable a la vez, en todos los periodos por igual."],
                ["Las variables reales pueden moverse juntas (p. ej. costos e ingresos): esto no mide ese efecto."])


def depreciacion_contrato(s: SolicitudDepreciacion) -> ResultadoDepreciacionMotor:
    v = resolver_depreciacion(s)
    adv = ["La vida útil y el método admitidos para impuestos los fija la norma tributaria vigente: confírmelos con el "
           "contador."]
    if v.saldo_sin_depreciar > 1e-9 * s.costo:
        adv.append(f"Quedan {v.saldo_sin_depreciar:.6g} sin depreciar al final de la vida.")
    return _env(ResultadoDepreciacionMotor, v, "moneda de la entrada",
                "Línea recta: (C − R)/n; saldo decreciente: d·VL; unidades: (C − R)·u/U",
                ["El valor en libros nunca baja del valor residual."], adv)
