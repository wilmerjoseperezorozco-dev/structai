"""Gerencia: programación de obra CPM/PDM y calendario colombiano (#446 F1 y F2).

Métodos fijados en el preregistro del issue antes de escribir este código:

- Duraciones y desfases en días laborables enteros; relaciones FC, CC, FF y CF con desfase positivo o negativo.
- Pasada adelante con IC ≥ 0 y T = máx TT; pasada atrás con TT ≤ T. Holgura total = IT − IC; holgura libre = holgura
  de la relación más restrictiva en las fechas tempranas, acotada por T − TC.
- Rutas críticas: cadenas de actividades con holgura total 0 unidas por relaciones con holgura 0, desde IC = 0 hasta
  TT = T (hasta 50).
- Ciclos: orden topológico de Kahn; si queda un ciclo se nombra.
- Calendario: días de la semana laborables y festivos de Colombia (Ley 51 de 1983), más los que declare el usuario.

Un cronograma orienta: el programa contractual lo firma el responsable de la obra.
"""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import date, timedelta
from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import schemas_salida as sal

MAX_RUTAS = 50
Tipo = Literal["FC", "CC", "FF", "CF"]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Relacion(_Entrada):
    predecesora: str = Field(..., min_length=1, max_length=40)
    tipo: Tipo = Field("FC", description="FC fin-comienzo, CC comienzo-comienzo, FF fin-fin, CF comienzo-fin")
    desfase_dias: int = Field(0, ge=-365, le=365, description="Días laborables; negativo = adelanto")


class Actividad(_Entrada):
    id: str = Field(..., min_length=1, max_length=40)
    nombre: str = Field("", max_length=200)
    duracion_dias: int = Field(..., ge=0, le=3650, description="Días laborables; 0 = hito")
    predecesoras: List[Relacion] = Field(default_factory=list, max_length=50)


class Calendario(_Entrada):
    fecha_inicio: date
    dias_laborables: List[int] = Field([0, 1, 2, 3, 4], min_length=1, max_length=7,
                                       description="0 = lunes … 6 = domingo")
    festivos_colombia: bool = Field(True, description="Descontar los festivos de la Ley 51 de 1983")
    festivos_adicionales: List[date] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def _dias(self):
        if any(not 0 <= d <= 6 for d in self.dias_laborables) or len(set(self.dias_laborables)) != len(self.dias_laborables):
            raise ValueError("dias_laborables: números de 0 (lunes) a 6 (domingo), sin repetir.")
        return self


class SolicitudProgramacion(_Entrada):
    actividades: List[Actividad] = Field(..., min_length=1, max_length=500)
    calendario: Optional[Calendario] = None

    @model_validator(mode="after")
    def _red(self):
        ids = [a.id for a in self.actividades]
        repetidos = sorted({i for i in ids if ids.count(i) > 1})
        if repetidos:
            raise ValueError(f"Identificadores repetidos: {', '.join(repetidos)}.")
        conocidos = set(ids)
        for a in self.actividades:
            vistos = set()
            for r in a.predecesoras:
                if r.predecesora not in conocidos:
                    raise ValueError(f"La actividad {a.id} tiene como predecesora a {r.predecesora}, que no existe.")
                if r.predecesora == a.id:
                    raise ValueError(f"La actividad {a.id} no puede ser predecesora de sí misma.")
                if (r.predecesora, r.tipo) in vistos:
                    raise ValueError(f"La relación {r.tipo} de {r.predecesora} a {a.id} está repetida.")
                vistos.add((r.predecesora, r.tipo))
        return self


# ── Festivos de Colombia (Ley 51 de 1983) ───────────────────────────────────

def pascua(anio: int) -> date:
    """Domingo de Pascua, algoritmo anónimo gregoriano (Meeus/Jones/Butcher)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes = (h + l_ - 7 * m + 114) // 31
    dia = (h + l_ - 7 * m + 114) % 31 + 1
    return date(anio, mes, dia)


def _lunes_siguiente(d: date) -> date:
    return d + timedelta(days=(7 - d.weekday()) % 7)


def festivos_colombia(anio: int) -> List[Tuple[date, str]]:
    fijos = [((1, 1), "Año Nuevo"), ((5, 1), "Día del Trabajo"), ((7, 20), "Día de la Independencia"),
             ((8, 7), "Batalla de Boyacá"), ((12, 8), "Inmaculada Concepción"), ((12, 25), "Navidad")]
    trasladables = [((1, 6), "Reyes Magos"), ((3, 19), "San José"), ((6, 29), "San Pedro y San Pablo"),
                    ((8, 15), "Asunción de la Virgen"), ((10, 12), "Día de la Raza"), ((11, 1), "Todos los Santos"),
                    ((11, 11), "Independencia de Cartagena")]
    p = pascua(anio)
    out = [(date(anio, m, d), n) for (m, d), n in fijos]
    out += [(_lunes_siguiente(date(anio, m, d)), n) for (m, d), n in trasladables]
    out += [(p - timedelta(days=3), "Jueves Santo"), (p - timedelta(days=2), "Viernes Santo"),
            (p + timedelta(days=43), "Ascensión del Señor"), (p + timedelta(days=64), "Corpus Christi"),
            (p + timedelta(days=71), "Sagrado Corazón")]
    agrupados: Dict[date, List[str]] = defaultdict(list)
    for d, n in out:
        agrupados[d].append(n)
    return [(d, " y ".join(agrupados[d])) for d in sorted(agrupados)]


def festivos_respuesta(anio: int) -> sal.FestivosColombia:
    return sal.FestivosColombia(anio=anio, festivos=[sal.Festivo(fecha=d, nombre=n) for d, n in festivos_colombia(anio)],
                                fuente="Ley 51 de 1983 (traslado al lunes) y fechas ligadas a la Pascua")


class _Calendario:
    def __init__(self, c: Calendario):
        self.c = c
        self._cache: Dict[int, set] = {}
        self.dias: List[date] = []
        self._cursor: Optional[date] = c.fecha_inicio
        self.festivos_usados: set = set()

    def _festivo(self, d: date) -> bool:
        if d in self.c.festivos_adicionales:
            return True
        if not self.c.festivos_colombia:
            return False
        if d.year not in self._cache:
            self._cache[d.year] = {x for x, _ in festivos_colombia(d.year)}
        return d in self._cache[d.year]

    def dia(self, k: int) -> date:
        """k-ésimo día laborable (0 = el primero en o después de la fecha de inicio)."""
        while len(self.dias) <= k:
            d = self._cursor
            if d is None:                                   # #446: antes, OverflowError y un error 500
                raise ValueError("Abstención: el programa pasa del 31 de diciembre de 9999; revise la fecha de inicio.")
            self._cursor = d + timedelta(days=1) if d < date.max else None
            if d.weekday() not in self.c.dias_laborables:
                continue
            if self._festivo(d):
                self.festivos_usados.add(d)
                continue
            self.dias.append(d)
        return self.dias[k]


# ── CPM/PDM ─────────────────────────────────────────────────────────────────

def requisito_ic(tipo: str, desfase: int, ic_i: int, d_i: int, d_j: int) -> int:
    """Inicio más temprano que la relación exige a la sucesora j, dadas las fechas de la predecesora i."""
    if tipo == "FC":
        return ic_i + d_i + desfase
    if tipo == "CC":
        return ic_i + desfase
    if tipo == "FF":
        return ic_i + d_i + desfase - d_j
    return ic_i + desfase - d_j  # CF


def tope_tt(tipo: str, desfase: int, it_j: int, d_i: int, d_j: int) -> int:
    """Fin más tardío que la relación permite a la predecesora i, dado el inicio tardío de la sucesora j."""
    tt_j = it_j + d_j
    if tipo == "FC":
        return it_j - desfase
    if tipo == "CC":
        return it_j - desfase + d_i
    if tipo == "FF":
        return tt_j - desfase
    return tt_j - desfase + d_i  # CF


def _orden_topologico(s: SolicitudProgramacion) -> List[str]:
    suc: Dict[str, List[str]] = defaultdict(list)
    grado = {a.id: 0 for a in s.actividades}
    for a in s.actividades:
        for r in a.predecesoras:
            suc[r.predecesora].append(a.id)
            grado[a.id] += 1
    cola = deque(a.id for a in s.actividades if grado[a.id] == 0)
    orden = []
    while cola:
        x = cola.popleft()
        orden.append(x)
        for y in suc[x]:
            grado[y] -= 1
            if grado[y] == 0:
                cola.append(y)
    if len(orden) < len(s.actividades):
        raise ValueError(f"La red tiene un ciclo: {' → '.join(_un_ciclo(s, set(grado) - set(orden)))}. "
                         "Una actividad no puede depender, directa o indirectamente, de sí misma.")
    return orden


def _un_ciclo(s: SolicitudProgramacion, restantes: set) -> List[str]:
    pred = {a.id: [r.predecesora for r in a.predecesoras if r.predecesora in restantes] for a in s.actividades
            if a.id in restantes}
    x = sorted(restantes)[0]
    visto: Dict[str, int] = {}
    camino: List[str] = []
    while x not in visto:
        visto[x] = len(camino)
        camino.append(x)
        x = pred[x][0]  # en el remanente de Kahn todo nodo tiene una predecesora también en el remanente
    ciclo = camino[visto[x]:] + [x]
    return list(reversed(ciclo))


def programar(s: SolicitudProgramacion) -> sal.ResultadoProgramacion:
    act = {a.id: a for a in s.actividades}
    orden = _orden_topologico(s)
    suc: Dict[str, List[Tuple[str, Relacion]]] = defaultdict(list)
    for a in s.actividades:
        for r in a.predecesoras:
            suc[r.predecesora].append((a.id, r))
    d = {k: a.duracion_dias for k, a in act.items()}
    ic: Dict[str, int] = {}
    for j in orden:
        ic[j] = max([0] + [requisito_ic(r.tipo, r.desfase_dias, ic[r.predecesora], d[r.predecesora], d[j])
                           for r in act[j].predecesoras])
    t = max(ic[k] + d[k] for k in act)
    tt: Dict[str, int] = {}
    for i in reversed(orden):
        tt[i] = min([t] + [tope_tt(r.tipo, r.desfase_dias, tt[j] - d[j], d[i], d[j]) for j, r in suc[i]])
    it = {k: tt[k] - d[k] for k in act}
    ht = {k: it[k] - ic[k] for k in act}

    def holgura_rel(i: str, j: str, r: Relacion) -> int:
        return ic[j] - requisito_ic(r.tipo, r.desfase_dias, ic[i], d[i], d[j])

    # Toda actividad precede también al fin del proyecto: T − TC acota la holgura libre aunque tenga sucesoras (con
    # relaciones CC o CF una actividad puede terminar en T y aun así tener sucesoras; la prueba de propiedad lo halló).
    hl = {i: min([holgura_rel(i, j, r) for j, r in suc[i]] + [t - (ic[i] + d[i])]) for i in act}
    rutas, truncadas = _rutas_criticas(s, act, suc, ic, d, ht, t, holgura_rel)

    cal = _Calendario(s.calendario) if s.calendario else None

    # #799: un solo convenio. El instante k es el cierre del día laborable k−1 y el comienzo del k. Las actividades se
    # fechan por sus días de trabajo; los hitos, por el día que cierran (el del inicio del proyecto, por su primer día).
    # Así el fin del proyecto nunca queda antes de un hito terminal.
    def fecha_inicio(k: int, dur: int) -> Optional[date]:
        return None if cal is None else cal.dia(k if dur > 0 else max(k - 1, 0))

    def fecha_fin(inicio: int, dur: int) -> Optional[date]:
        return None if cal is None else cal.dia(max(inicio + dur - 1, 0))

    filas = [sal.ActividadProgramada(
        id=k, nombre=act[k].nombre, duracion_dias=d[k], inicio_temprano=ic[k], fin_temprano=ic[k] + d[k],
        inicio_tardio=it[k], fin_tardio=tt[k], holgura_total=ht[k], holgura_libre=hl[k], critica=ht[k] == 0,
        fecha_inicio_temprano=fecha_inicio(ic[k], d[k]), fecha_fin_temprano=fecha_fin(ic[k], d[k]),
        fecha_inicio_tardio=fecha_inicio(it[k], d[k]), fecha_fin_tardio=fecha_fin(it[k], d[k])) for k in orden]
    fin_proyecto = None if cal is None else cal.dia(max(t - 1, 0))
    festivos = sorted(d_ for d_ in (cal.festivos_usados if cal else set()) if fin_proyecto and d_ <= fin_proyecto)
    avisos = []
    if truncadas:
        avisos.append(f"Hay más de {MAX_RUTAS} rutas críticas; se listan las primeras {MAX_RUTAS}.")
    negativos = [a.id for a in s.actividades for r in a.predecesoras if r.desfase_dias < 0]
    if negativos:
        avisos.append("Hay desfases negativos (adelantos): revise que el traslapo sea constructivamente posible.")
    if s.calendario is None:
        avisos.append("Sin calendario: las fechas van en días laborables contados desde 0.")
    valor = sal.ValorProgramacion(duracion_proyecto_dias=t, fecha_fin_proyecto=fin_proyecto, actividades=filas,
                                  rutas_criticas=rutas, rutas_truncadas=truncadas, festivos_en_el_periodo=festivos)
    return sal.ResultadoProgramacion(
        valor=valor, unidad_si="días laborables, fechas ISO",
        ecuacion="IC_j = máx(0, requisitos de cada relación); TT_i = mín(T, topes de cada sucesora); HT = IT − IC",
        referencia_normativa="Método de la ruta crítica con relaciones de precedencia (CPM/PDM); festivos según la "
                             "Ley 51 de 1983",
        supuestos=["Duraciones y desfases en días laborables enteros; las actividades no se interrumpen.",
                   "Sin restricciones de fecha impuestas ni nivelación de recursos.",
                   "La fecha de fin de cada actividad es su último día laborable de trabajo; un hito lleva la fecha del día "
                   "que cierra, y sus sucesoras empiezan el siguiente día laborable.",
                   "Un cronograma orienta: el programa contractual lo firma el responsable de la obra."],
        en_borde_dominio=bool(truncadas or negativos),
        advertencias=avisos)


def _rutas_criticas(s, act, suc, ic, d, ht, t, holgura_rel) -> Tuple[List[List[str]], bool]:
    inicios = [a.id for a in s.actividades if ht[a.id] == 0 and ic[a.id] == 0]
    rutas: List[List[str]] = []
    truncadas = False

    def dfs(x: str, camino: List[str]):
        nonlocal truncadas
        if len(rutas) >= MAX_RUTAS:
            truncadas = True
            return
        siguientes = [j for j, r in suc[x] if ht[j] == 0 and holgura_rel(x, j, r) == 0]
        if ic[x] + d[x] == t:
            rutas.append(camino)
        for j in dict.fromkeys(siguientes):
            if j not in camino:
                dfs(j, camino + [j])

    for x in inicios:
        dfs(x, [x])
    # quita rutas que son prefijo de otra que también termina en T (se conserva la más larga)
    rutas = [r for r in rutas if not any(o != r and o[:len(r)] == r for o in rutas)]
    return rutas, truncadas
