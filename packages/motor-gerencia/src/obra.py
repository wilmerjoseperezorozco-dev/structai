"""Flujo de caja de obra, curva S y recursos sobre el programa CPM (#1244 F2).

Forma de pago, plazos, costos y tasas los declara el usuario; no hay valores por defecto que cambien el resultado.

Verificación independiente (#1245):
- flujo de caja: lo facturado por periodo suma el contrato; anticipo, actas netas y retención devuelta más deducciones
  suman el contrato; el saldo final sin financiación es valor − deducciones − costos;
- curva S: la de fechas tempranas nunca va por debajo de la de fechas tardías;
- recursos: el programa obtenido se revisa aparte, relación por relación y día por día contra la capacidad.
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date
from typing import Annotated, Literal, Optional

from pydantic import Field, model_validator

from .economia import Dinero, ResultadoMotor, _Modelo
from .programacion import SolicitudProgramacion, _Calendario, programar, requisito_ic, tope_tt

TOL = 1e-9
MAX_PERIODOS_OBRA = 600
MAX_DIAS = 5000


# ───────── flujo de caja y curva S ─────────
class ValorActividad(_Modelo):
    id: str = Field(min_length=1, max_length=40)
    costo_directo: Dinero
    valor_contrato: Dinero = Field(description="Lo que se factura por la actividad (con AIU)")


class FormaPago(_Modelo):
    anticipo: float = Field(ge=0, lt=1, description="Fracción del contrato, pagada en el periodo 0")
    retencion_garantia: float = Field(ge=0, lt=1, description="Fracción retenida de cada acta")
    deducciones: float = Field(ge=0, lt=1, description="Impuestos y otros descuentos definitivos de cada acta")
    desfase_actas_periodos: int = Field(ge=0, le=36, description="Periodos entre el corte y el pago del acta")
    devolucion_retencion_periodos: int = Field(ge=0, le=60, description="Después del último periodo de obra")

    @model_validator(mode="after")
    def _suma(self):
        if self.anticipo + self.retencion_garantia + self.deducciones > 1:
            raise ValueError("Anticipo, retención y deducciones suman más del 100 % del acta")
        return self


class AvanceReal(_Modelo):
    valor_ganado_acumulado: Dinero = Field(description="EV, a costo directo presupuestado")
    costo_real_acumulado: Dinero = Field(description="AC")


class SolicitudFlujoObra(_Modelo):
    programacion: SolicitudProgramacion
    valores: tuple[ValorActividad, ...] = Field(min_length=1, max_length=500)
    dias_laborables_por_periodo: int = Field(ge=1, le=366, description="P. ej. los días laborables de un mes")
    fechas: Literal["tempranas", "tardias"] = Field(description="Con cuáles se calcula el flujo de caja")
    forma_pago: FormaPago
    costo_indirecto_por_periodo: Dinero
    desfase_pago_costos_periodos: int = Field(ge=0, le=36, description="Crédito de proveedores y nómina")
    tasa_financiacion: Optional[float] = Field(None, ge=0, le=10, description="Efectiva por periodo, sobre saldo negativo")
    avance_real: tuple[AvanceReal, ...] = Field((), max_length=MAX_PERIODOS_OBRA, description="Uno por periodo cerrado")

    @model_validator(mode="after")
    def _coherencia(self):
        ids = [v.id for v in self.valores]
        act = {a.id for a in self.programacion.actividades}
        if len(set(ids)) != len(ids):
            raise ValueError("Hay actividades repetidas en valores")
        if set(ids) != act:
            dif = sorted(set(ids) ^ act)[:5]
            raise ValueError(f"valores debe tener exactamente las actividades del programa; revise: {', '.join(dif)}")
        if sum(v.valor_contrato for v in self.valores) <= 0:
            raise ValueError("El valor del contrato es cero")
        for a, b in zip(self.avance_real, self.avance_real[1:]):
            if b.valor_ganado_acumulado < a.valor_ganado_acumulado or b.costo_real_acumulado < a.costo_real_acumulado:
                raise ValueError("El avance real es acumulado: no puede bajar de un periodo a otro")
        return self


class FilaFlujo(_Modelo):
    periodo: int
    acta: float
    ingreso: float
    egreso: float
    neto: float
    saldo_acumulado: float = Field(description="Sin costo de financiación")
    interes: float
    saldo_con_financiacion: float


class PuntoCurvaS(_Modelo):
    periodo: int
    planeado_temprano: float
    planeado_tardio: float
    fraccion_temprana: Optional[float] = None
    fraccion_tardia: Optional[float] = None


class PuntoAvance(_Modelo):
    periodo: int
    pv: float
    ev: float
    ac: float
    sv: float
    cv: float
    spi: Optional[float] = None
    cpi: Optional[float] = None


class ResultadoFlujoObra(_Modelo):
    duracion_dias: int
    periodos_de_obra: int
    valor_contrato: float
    costo_total: float
    margen: float = Field(description="Valor − deducciones − costos, antes de financiación")
    capital_de_trabajo_maximo: float = Field(description="Mayor saldo negativo, en positivo; 0 si nunca hay déficit")
    periodo_de_mayor_deficit: Optional[int] = None
    costo_financiacion: float
    margen_con_financiacion: float
    flujo: tuple[FilaFlujo, ...]
    curva_s: tuple[PuntoCurvaS, ...] = Field(description="Costo directo acumulado")
    avance: tuple[PuntoAvance, ...]
    residuo_relativo: float
    pasos: tuple[str, ...]


def _repartir(valor: float, inicio: int, dur: int, por_periodo: int, destino: list[float]) -> None:
    """Reparte uniforme en los días [inicio, inicio + dur); un hito cae en el día que cierra."""
    if dur == 0:
        destino[max(inicio - 1, 0) // por_periodo] += valor
        return
    k = inicio // por_periodo
    while k * por_periodo < inicio + dur:
        dias = min(inicio + dur, (k + 1) * por_periodo) - max(inicio, k * por_periodo)
        destino[k] += valor * dias / dur
        k += 1


def resolver_flujo_obra(s: SolicitudFlujoObra) -> ResultadoFlujoObra:
    prog, P, fp = programar(s.programacion).valor, s.dias_laborables_por_periodo, s.forma_pago
    T = prog.duracion_proyecto_dias
    n = max(1, math.ceil(T / P))
    if n > MAX_PERIODOS_OBRA:
        raise ValueError(f"Abstención: la obra ocupa {n} periodos (máximo {MAX_PERIODOS_OBRA}); use periodos más largos")
    if len(s.avance_real) > n:
        raise ValueError(f"Hay avance de {len(s.avance_real)} periodos y el programa tiene {n}")
    val = {v.id: v for v in s.valores}
    c_temp, c_tard, ventas, costos = ([0.0] * n for _ in range(4))
    for a in prog.actividades:
        v = val[a.id]
        ini = a.inicio_temprano if s.fechas == "tempranas" else a.inicio_tardio
        _repartir(v.costo_directo, a.inicio_temprano, a.duracion_dias, P, c_temp)
        _repartir(v.costo_directo, a.inicio_tardio, a.duracion_dias, P, c_tard)
        _repartir(v.costo_directo, ini, a.duracion_dias, P, costos)
        _repartir(v.valor_contrato, ini, a.duracion_dias, P, ventas)

    contrato = math.fsum(v.valor_contrato for v in s.valores)
    directo = math.fsum(v.costo_directo for v in s.valores)
    m = n + max(fp.desfase_actas_periodos, fp.devolucion_retencion_periodos, s.desfase_pago_costos_periodos)
    ingreso, egreso = [0.0] * (m + 1), [0.0] * (m + 1)
    ingreso[0] = fp.anticipo * contrato
    for k in range(1, n + 1):
        ingreso[k + fp.desfase_actas_periodos] += ventas[k - 1] * (1 - fp.anticipo - fp.retencion_garantia - fp.deducciones)
        egreso[k + s.desfase_pago_costos_periodos] += costos[k - 1] + s.costo_indirecto_por_periodo
    ingreso[n + fp.devolucion_retencion_periodos] += fp.retencion_garantia * contrato

    # #1244: el horizonte llega hasta el último movimiento; una devolución de retención de 0 pesos no alarga los intereses
    while m > n and ingreso[m] == 0 and egreso[m] == 0:
        m -= 1

    i = s.tasa_financiacion or 0.0
    filas, saldo, saldo_f, intereses = [], 0.0, 0.0, 0.0
    for k in range(m + 1):
        interes = max(-saldo_f, 0.0) * i
        neto = ingreso[k] - egreso[k]
        saldo += neto
        saldo_f += neto - interes
        intereses += interes
        filas.append(FilaFlujo(periodo=k, acta=ventas[k - 1] if 1 <= k <= n else 0.0, ingreso=ingreso[k], egreso=egreso[k],
                               neto=neto, saldo_acumulado=saldo, interes=interes, saldo_con_financiacion=saldo_f))
    costo_total = directo + n * s.costo_indirecto_por_periodo
    deduc = fp.deducciones * contrato
    margen = contrato - deduc - costo_total
    escala = max(contrato, costo_total)
    res = max(abs(math.fsum(ventas) - contrato), abs(math.fsum(ingreso) + deduc - contrato),
              abs(math.fsum(egreso) - costo_total), abs(saldo - margen), abs(saldo_f - (margen - intereses))) / escala

    curva, at, al = [], 0.0, 0.0
    for k in range(n + 1):
        if k:
            at += c_temp[k - 1]
            al += c_tard[k - 1]
        if al > at + 1e-9 * escala:
            raise ValueError("Abstención: la curva S tardía supera a la temprana; el programa no es coherente")
        curva.append(PuntoCurvaS(periodo=k, planeado_temprano=at, planeado_tardio=al,
                                 fraccion_temprana=at / directo if directo else None,
                                 fraccion_tardia=al / directo if directo else None))
    res = max(res, abs(at - directo) / escala, abs(al - directo) / escala)
    if res > TOL:
        raise ValueError(f"Abstención: el flujo de caja no cierra con el contrato y los costos ({res:.2e})")

    avance = []
    for k, r in enumerate(s.avance_real, 1):
        pv = curva[k].planeado_temprano if s.fechas == "tempranas" else curva[k].planeado_tardio
        ev, ac = r.valor_ganado_acumulado, r.costo_real_acumulado
        if ev > directo * (1 + 1e-9):
            raise ValueError(f"Periodo {k}: el valor ganado supera el costo directo presupuestado ({directo:g})")
        avance.append(PuntoAvance(periodo=k, pv=pv, ev=ev, ac=ac, sv=ev - pv, cv=ev - ac, spi=ev / pv if pv else None,
                                  cpi=ev / ac if ac else None))
    peor = min(filas, key=lambda f: f.saldo_con_financiacion)
    deficit = max(-peor.saldo_con_financiacion, 0.0)
    if deficit <= 1e-9 * escala:
        deficit = 0.0
    pasos = (f"Programa de {T} días laborables = {n} periodos de {P} días, con fechas {s.fechas}",
             f"Contrato {contrato:.6g}; anticipo {ingreso[0]:.6g}; actas netas al "
             f"{100 * (1 - fp.anticipo - fp.retencion_garantia - fp.deducciones):.4g} %",
             f"Costos {costo_total:.6g} (directos {directo:.6g}); margen {margen:.6g}; financiación {intereses:.6g}",
             f"Mayor déficit: {deficit:.6g}" + (f" en el periodo {peor.periodo}" if deficit else ""),
             f"Cierre con el contrato y los costos: residuo {res:.1e}")
    if saldo_f < -1e-9 * escala:
        pasos += (f"La obra cierra debiendo {-saldo_f:.6g}: los intereses se cuentan solo hasta el último movimiento (periodo {m}).",)
    return ResultadoFlujoObra(
        duracion_dias=T, periodos_de_obra=n, valor_contrato=contrato, costo_total=costo_total, margen=margen,
        capital_de_trabajo_maximo=deficit, periodo_de_mayor_deficit=peor.periodo if deficit else None,
        costo_financiacion=intereses, margen_con_financiacion=margen - intereses, flujo=tuple(filas), curva_s=tuple(curva),
        avance=tuple(avance), residuo_relativo=res, pasos=pasos)


# ───────── recursos ─────────
class DemandaRecurso(_Modelo):
    actividad: str = Field(min_length=1, max_length=40)
    recurso: str = Field(min_length=1, max_length=40)
    cantidad: float = Field(gt=0, le=1e6, description="Unidades simultáneas durante toda la actividad")


class CapacidadRecurso(_Modelo):
    recurso: str = Field(min_length=1, max_length=40)
    capacidad: float = Field(gt=0, le=1e6)


class SolicitudRecursos(_Modelo):
    programacion: SolicitudProgramacion
    demandas: tuple[DemandaRecurso, ...] = Field(min_length=1, max_length=2000)
    modo: Literal["nivelacion", "limitada"] = Field(
        description="nivelacion: suaviza sin alargar la obra; limitada: respeta la capacidad aunque se alargue")
    capacidades: tuple[CapacidadRecurso, ...] = Field((), max_length=50)

    @model_validator(mode="after")
    def _coherencia(self):
        act = {a.id for a in self.programacion.actividades}
        fuera = sorted({d.actividad for d in self.demandas} - act)
        if fuera:
            raise ValueError(f"Demandas de actividades que no existen: {', '.join(fuera[:5])}")
        pares = [(d.actividad, d.recurso) for d in self.demandas]
        if len(set(pares)) != len(pares):
            raise ValueError("Una actividad tiene el mismo recurso dos veces: sume las cantidades")
        rec = {d.recurso for d in self.demandas}
        cap = [c.recurso for c in self.capacidades]
        if len(set(cap)) != len(cap):
            raise ValueError("Hay capacidades repetidas")
        if self.modo == "limitada" and set(cap) != rec:
            raise ValueError("La asignación limitada exige la capacidad de cada recurso demandado, y solo de esos")
        if self.modo == "nivelacion" and cap:
            raise ValueError("La nivelación no usa capacidades; con capacidades use el modo limitada")
        return self


class ActividadAsignada(_Modelo):
    id: str
    inicio: int
    fin: int
    desplazamiento: int = Field(description="Días respecto al inicio temprano")
    fecha_inicio: Optional[date] = None
    fecha_fin: Optional[date] = None


class PerfilRecurso(_Modelo):
    recurso: str
    capacidad: Optional[float] = None
    pico_inicial: float = Field(description="Con fechas tempranas")
    pico_final: float
    suma_cuadrados_inicial: float
    suma_cuadrados_final: float
    uso_diario: tuple[float, ...]


class ResultadoRecursos(_Modelo):
    duracion_cpm: int
    duracion_final: int
    cota_inferior_duracion: int
    optimo_demostrado: bool = Field(description="Solo limitada: la duración alcanza la cota inferior")
    actividades: tuple[ActividadAsignada, ...]
    recursos: tuple[PerfilRecurso, ...]
    pasos: tuple[str, ...]


def _perfil(ini, dur, dem, dias) -> list[float]:
    u = [0.0] * dias
    for a, q in dem.items():
        for t in range(ini[a], ini[a] + dur[a]):
            u[t] += q
    return u


def _limitada(act, dur, prioridad, demandas, cap, horizonte):
    """Esquema serial: por prioridad, cada actividad en el primer día que cumple relaciones y capacidad."""
    uso = {r: [0.0] * horizonte for r in cap}
    ini, pendientes = {}, set(act)
    while pendientes:
        x = min((k for k in pendientes if all(r.predecesora in ini for r in act[k].predecesoras)), key=prioridad)
        t = max([0] + [requisito_ic(r.tipo, r.desfase_dias, ini[r.predecesora], dur[r.predecesora], dur[x])
                       for r in act[x].predecesoras])
        if dur[x]:
            while True:
                choque = max((d for r, dem in demandas.items() if x in dem for d in range(t, t + dur[x])
                              if uso[r][d] + dem[x] > cap[r] * (1 + TOL)), default=None)
                if choque is None:
                    break
                t = choque + 1
            for r, dem in demandas.items():
                if x in dem:
                    for d in range(t, t + dur[x]):
                        uso[r][d] += dem[x]
        ini[x] = t
        pendientes.remove(x)
    return ini


def _nivelar(orden, act, suc, dur, ini, demandas, T):
    """Burgess: del final al inicio, cada actividad al día de su ventana que menos sube Σ(uso²), hasta no mejorar."""
    uso = {r: _perfil(ini, dur, dem, T) for r, dem in demandas.items()}
    peso = {r: 1 / max(max(u), 1e-12) ** 2 for r, u in uso.items()}
    for _ in range(50):
        cambio = False
        for x in reversed(orden):
            mios = [(r, dem[x]) for r, dem in demandas.items() if x in dem]
            if not mios or not dur[x]:
                continue
            lo = max([0] + [requisito_ic(r.tipo, r.desfase_dias, ini[r.predecesora], dur[r.predecesora], dur[x])
                            for r in act[x].predecesoras])
            hi = min([T] + [tope_tt(r.tipo, r.desfase_dias, ini[j], dur[x], dur[j]) for j, r in suc[x]]) - dur[x]
            for r, q in mios:
                for d in range(ini[x], ini[x] + dur[x]):
                    uso[r][d] -= q
            costo = [0.0] * (hi - lo + 1)
            for r, q in mios:
                acum = [0.0]
                for v in uso[r]:
                    acum.append(acum[-1] + v)
                for k in range(hi - lo + 1):
                    costo[k] += 2 * q * peso[r] * (acum[lo + k + dur[x]] - acum[lo + k])
            actual = costo[ini[x] - lo]
            mejor = min(costo)
            if mejor < actual - 1e-9 * max(actual, 1.0):
                ini[x] = lo + max(k for k, c in enumerate(costo) if c <= mejor + 1e-12)
                cambio = True
            for r, q in mios:
                for d in range(ini[x], ini[x] + dur[x]):
                    uso[r][d] += q
        if not cambio:
            break
    return ini


def resolver_recursos(s: SolicitudRecursos) -> ResultadoRecursos:
    prog = programar(s.programacion).valor
    act = {a.id: a for a in s.programacion.actividades}
    dur = {k: a.duracion_dias for k, a in act.items()}
    fila = {a.id: a for a in prog.actividades}
    orden, T0 = [a.id for a in prog.actividades], prog.duracion_proyecto_dias
    suc = defaultdict(list)
    for a in act.values():
        for r in a.predecesoras:
            suc[r.predecesora].append((a.id, r))
    demandas: dict[str, dict[str, float]] = defaultdict(dict)
    for d in s.demandas:
        demandas[d.recurso][d.actividad] = d.cantidad
    cap = {c.recurso: c.capacidad for c in s.capacidades}
    horizonte = T0 + sum(dur.values()) + sum(abs(r.desfase_dias) for a in act.values() for r in a.predecesoras) + 1
    if horizonte > MAX_DIAS * (4 if s.modo == "limitada" else 10) or T0 > MAX_DIAS:
        raise ValueError("Abstención: el programa es demasiado largo para asignar recursos día a día; divídalo en frentes")
    temp = {k: fila[k].inicio_temprano for k in act}
    cota = T0
    if s.modo == "limitada":
        for r, dem in demandas.items():
            for a, q in dem.items():
                if q > cap[r] * (1 + TOL):
                    raise ValueError(f"Abstención: {a} necesita {q:g} de {r} y la capacidad es {cap[r]:g}; ningún programa "
                                     "lo cumple")
            cota = max(cota, math.ceil(sum(q * dur[a] for a, q in dem.items()) / cap[r] - 1e-9))
        pos = {k: i for i, k in enumerate(orden)}
        reglas = (lambda k: (fila[k].inicio_tardio, pos[k]), lambda k: (fila[k].fin_tardio, pos[k]),
                  lambda k: (fila[k].holgura_total, pos[k]), lambda k: (-dur[k], pos[k]))
        ini = min((_limitada(act, dur, p, demandas, cap, horizonte) for p in reglas),
                  key=lambda x: max(x[k] + dur[k] for k in x))
    else:
        ini = _nivelar(orden, act, suc, dur, dict(temp), demandas, T0)
    T = max(ini[k] + dur[k] for k in act)

    # revisión aparte del programa obtenido
    for a in act.values():
        for r in a.predecesoras:
            if ini[a.id] < requisito_ic(r.tipo, r.desfase_dias, ini[r.predecesora], dur[r.predecesora], dur[a.id]):
                raise ValueError(f"Abstención: el programa obtenido incumple la relación {r.predecesora} → {a.id}")
    if min(ini.values()) < 0 or (s.modo == "nivelacion" and T > T0):
        raise ValueError("Abstención: el programa obtenido se sale del plazo")
    perfiles = []
    for r, dem in demandas.items():
        u0, u1 = _perfil(temp, dur, dem, T0), _perfil(ini, dur, dem, T)
        if s.modo == "limitada" and u1 and max(u1) > cap[r] * (1 + 1e-6):
            raise ValueError(f"Abstención: el programa obtenido supera la capacidad de {r}")
        if abs(math.fsum(u0) - math.fsum(u1)) > 1e-9 * max(math.fsum(u0), 1.0):
            raise ValueError(f"Abstención: el trabajo total de {r} cambió al mover actividades")
        perfiles.append(PerfilRecurso(
            recurso=r, capacidad=cap[r] if r in cap else None, pico_inicial=max(u0, default=0.0),
            pico_final=max(u1, default=0.0), suma_cuadrados_inicial=math.fsum(x * x for x in u0),
            suma_cuadrados_final=math.fsum(x * x for x in u1), uso_diario=tuple(u1)))
    cal = _Calendario(s.programacion.calendario) if s.programacion.calendario else None
    filas = tuple(ActividadAsignada(
        id=k, inicio=ini[k], fin=ini[k] + dur[k], desplazamiento=ini[k] - temp[k],
        fecha_inicio=cal.dia(ini[k] if dur[k] else max(ini[k] - 1, 0)) if cal else None,
        fecha_fin=cal.dia(max(ini[k] + dur[k] - 1, 0)) if cal else None) for k in orden)
    pasos = (f"CPM sin límite de recursos: {T0} días",
             f"{'Asignación limitada' if s.modo == 'limitada' else 'Nivelación en las holguras'}: {T} días"
             + (f" (cota inferior {cota})" if s.modo == "limitada" else ""),
             *(f"{p.recurso}: pico de {p.pico_inicial:g} a {p.pico_final:g}" for p in perfiles),
             "Relaciones y capacidad revisadas una por una en el programa final")
    return ResultadoRecursos(duracion_cpm=T0, duracion_final=T, cota_inferior_duracion=cota,
                             optimo_demostrado=s.modo == "limitada" and T == cota, actividades=filas,
                             recursos=tuple(perfiles), pasos=pasos)


# ───────── contrato ─────────
_REF = "Ruta crítica (CPM/PDM), curva S y valor ganado (PMI); sin norma técnica"


class ResultadoFlujoObraMotor(ResultadoMotor):
    valor: ResultadoFlujoObra


class ResultadoRecursosMotor(ResultadoMotor):
    valor: ResultadoRecursos


def flujo_obra_contrato(s: SolicitudFlujoObra) -> ResultadoFlujoObraMotor:
    v = resolver_flujo_obra(s)
    adv = []
    if v.capital_de_trabajo_maximo:
        adv.append(f"La obra necesita {v.capital_de_trabajo_maximo:,.0f} de capital de trabajo en el periodo "
                   f"{v.periodo_de_mayor_deficit}.")
        if s.tasa_financiacion is None:
            adv.append("Hay déficit y no se declaró tasa de financiación: el margen no incluye su costo.")
    if v.margen < 0:
        adv.append("El margen es negativo: el contrato no cubre los costos declarados.")
    if s.fechas == "tardias":
        adv.append("Con fechas tardías no queda holgura: cualquier atraso mueve el fin de la obra.")
    adv.append("No es asesoría financiera ni tributaria: las deducciones las confirma el contador.")
    return ResultadoFlujoObraMotor(
        valor=v, unidad_si="moneda de la entrada; días laborables", referencia_normativa=_REF, en_borde_dominio=False,
        ecuacion="Pago de acta = V·(1 − anticipo − retención − deducciones); saldo_k = saldo_(k−1) + ingresos − egresos",
        supuestos=["Costo y valor repartidos uniformes en la duración de cada actividad.",
                   "El anticipo se amortiza en cada acta con el mismo porcentaje; entra en el periodo 0.",
                   "Periodos de igual número de días laborables: no coinciden exactamente con el mes calendario.",
                   "Precios sin reajuste."], advertencias=adv)


def recursos_contrato(s: SolicitudRecursos) -> ResultadoRecursosMotor:
    v = resolver_recursos(s)
    adv = []
    if s.modo == "limitada":
        if v.duracion_final > v.duracion_cpm:
            adv.append(f"Con esos recursos la obra pasa de {v.duracion_cpm} a {v.duracion_final} días.")
        if not v.optimo_demostrado:
            adv.append("Es una heurística: puede existir un programa más corto (la cota inferior es "
                       f"{v.cota_inferior_duracion} días).")
    else:
        adv.append("Es una heurística: suaviza el uso, pero no garantiza el mejor reparto. Mover actividades consume su "
                   "holgura.")
    return ResultadoRecursosMotor(
        valor=v, unidad_si="días laborables; recursos en las unidades de la entrada", referencia_normativa=_REF,
        en_borde_dominio=False, ecuacion="nivelación: mín Σ uso²; limitada: Σ demanda(t) ≤ capacidad en cada día",
        supuestos=["Las actividades no se interrumpen y su demanda es constante.",
                   "Capacidad constante durante toda la obra."], advertencias=adv)
