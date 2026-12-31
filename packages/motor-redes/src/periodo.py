"""Simulación en periodo extendido con tanques cilíndricos de nivel variable.

En cada paso se resuelve la red en estado permanente con la carga de cada tanque fija en (cota de fondo + nivel); con el
caudal neto del tanque al inicio del paso se actualiza su nivel por Euler explícito (como EPANET): V' = Q_entrada.
Si en un paso el tanque cruzaría su nivel mínimo o máximo, ese paso se repite dividido en 4, 16 y 64 partes (#559): con un paso
largo, Euler mantiene el caudal inicial y puede anunciar un vaciado que no ocurre. El error de los pasos ANTERIORES también puede
llevar el tanque al límite, así que un evento se comprueba además repitiendo toda la simulación con 8 subpasos por paso y el método
del punto medio (segundo orden); vale ese resultado. Si el evento se confirma, la simulación se detiene y se informa; no se simula el
cierre de tuberías ni la inversión de flujo que ocurriría después."""
import math
import time
from typing import Any, Dict, List, Optional

from .gradiente import BombaNoVence, _exigir, _finito, resolver_red

_MAX_PASOS = 2000
_MAX_TRABAJO = 200_000       # pasos × (nudos + tramos + bombas + válvulas): acota CPU y memoria (se guarda el estado de cada paso)
_PLAZO_S = 25.0              # tiempo de cómputo máximo de una simulación
_RAZON_OSCILACION = -0.3     # cociente de caudales de tanque entre pasos consecutivos; dos seguidos por debajo = oscilación numérica
_DIVISIONES = (4, 16, 64)    # partes en que se repite un paso que cruzaría un límite de nivel
_SUBPASOS = 8                # subpasos por paso con que se repite toda la simulación si aparece un evento
_CLAVES_TANQUE = ("id", "cota_fondo_m", "area_m2", "nivel_inicial_m", "nivel_min_m", "nivel_max_m")


class PlazoAgotado(ValueError):
    """Se acabó el tiempo de cómputo de la simulación."""


def _validar_tanques(nodos: List[dict], tanques: List[dict]) -> None:
    if not tanques:
        raise ValueError("la simulación en periodo extendido necesita al menos un tanque")
    por_id = {n["id"]: n for n in nodos if isinstance(n, dict) and "id" in n}
    vistos = set()
    for t in tanques:
        _exigir(t, _CLAVES_TANQUE, "tanque")
        if t["id"] in vistos:
            raise ValueError(f"tanque duplicado: {t['id']}")
        vistos.add(t["id"])
        if t["id"] not in por_id:
            raise ValueError(f"el tanque {t['id']} no corresponde a ningún nudo")
        n = por_id[t["id"]]
        if n.get("carga_fija_m") is not None or n.get("demanda_m3s", 0.0) != 0:
            raise ValueError(f"el nudo del tanque {t['id']} debe ser libre y sin demanda: el tanque fija su carga")
        for campo in _CLAVES_TANQUE[1:]:
            _finito(t[campo], f"{campo} del tanque {t['id']}")
        if t["area_m2"] <= 0:
            raise ValueError(f"el área del tanque {t['id']} debe ser positiva")
        if not (0 <= t["nivel_min_m"] <= t["nivel_inicial_m"] <= t["nivel_max_m"]):
            raise ValueError(f"el tanque {t['id']} necesita 0 ≤ nivel mínimo ≤ nivel inicial ≤ nivel máximo")


def _validar_tiempo(paso_s: Any, n_pasos: Any, patron: Optional[List[float]]) -> List[float]:
    if _finito(paso_s, "paso_s") <= 0:
        raise ValueError("paso_s debe ser positivo")
    if isinstance(n_pasos, bool) or not isinstance(n_pasos, int) or not (1 <= n_pasos <= _MAX_PASOS):
        raise ValueError(f"n_pasos debe ser un entero entre 1 y {_MAX_PASOS}")
    if patron is None:
        return [1.0]
    if not patron:
        raise ValueError("el patrón de demanda no puede estar vacío")
    for f in patron:
        if _finito(f, "factor del patrón de demanda") < 0:
            raise ValueError("los factores del patrón de demanda no pueden ser negativos")
    return [float(f) for f in patron]


def _cruces(niveles: Dict[str, float], por_tanque: Dict[str, dict]) -> List[tuple]:
    """(tanque, nivel, «vacía» o «llena») de los que quedan fuera de su recorrido."""
    out = []
    for tid, nivel in niveles.items():
        t = por_tanque[tid]
        if nivel < t["nivel_min_m"] - 1e-12:
            out.append((tid, nivel, "vacía"))
        elif nivel > t["nivel_max_m"] + 1e-12:
            out.append((tid, nivel, "llena"))
    return out


def _paso_dividido(niveles: Dict[str, float], paso_s: float, partes: int, por_tanque: Dict[str, dict], entrada_en) -> tuple:
    """Euler con el paso partido. Devuelve (niveles, cruces, instante dentro del paso en que cruza)."""
    dt, n = paso_s / partes, dict(niveles)
    for i in range(partes):
        q = entrada_en(n)
        n = {tid: n[tid] + q[tid] * dt / por_tanque[tid]["area_m2"] for tid in n}
        cruces = _cruces(n, por_tanque)
        if cruces:
            return n, cruces, (i + 1) * dt
    return n, [], None


def simular_periodo(nodos: List[dict], tramos: List[dict], *, tanques: List[dict], paso_s: float, n_pasos: int,
                    patron_demanda: Optional[List[float]] = None, bombas: Optional[List[dict]] = None,
                    valvulas: Optional[List[dict]] = None) -> Dict[str, Any]:
    """Devuelve estados en t = 0, Δt, …, n_pasos·Δt (o hasta el evento que detenga la simulación).

    `subpasos_por_paso` > 1: con el paso pedido salía un evento que al afinar el paso desde el inicio no ocurre."""
    patron = _validar_tiempo(paso_s, n_pasos, patron_demanda)
    _validar_tanques(nodos, tanques)
    trabajo = n_pasos * (len(nodos) + len(tramos) + len(bombas or []) + len(valvulas or []))
    if trabajo > _MAX_TRABAJO:
        raise ValueError(f"la simulación pide un trabajo de {trabajo} (pasos × elementos), sobre el máximo de {_MAX_TRABAJO}: "
                         "reduzca n_pasos o el tamaño de la red")
    datos = (nodos, tramos, tanques, float(paso_s), n_pasos, patron, bombas, valvulas, time.monotonic())
    sim = _correr(*datos, sub=1)
    if not sim["completo"]:
        try:
            return _correr(*datos, sub=_SUBPASOS)
        except ValueError:                          # sin plazo, o un estado intermedio sin solución: queda el evento ya hallado
            sim["eventos"].append("no se pudo confirmar con un paso de tiempo más fino")
    return sim


def _correr(nodos, tramos, tanques, paso_pedido_s: float, n_pasos_pedidos: int, patron: List[float], bombas, valvulas,
            inicio: float, *, sub: int) -> Dict[str, Any]:
    """Una pasada con `sub` subpasos por paso pedido (con sub > 1, por punto medio); solo guarda los estados de los instantes pedidos."""
    paso_s, n_pasos = paso_pedido_s / sub, n_pasos_pedidos * sub
    factor_en = lambda k: patron[(k // sub) % len(patron)]  # noqa: E731
    previo: Dict[str, float] = {}
    racha: Dict[str, int] = {}
    niveles = {t["id"]: float(t["nivel_inicial_m"]) for t in tanques}
    por_tanque = {t["id"]: t for t in tanques}
    pasos: List[Dict[str, Any]] = []
    eventos: List[str] = []
    completo = True
    pasos_divididos: List[float] = []

    def resolver_en(nivel: Dict[str, float], factor: float, k: int) -> Dict[str, Any]:
        nodos_k = []
        for n in nodos:
            copia = dict(n)
            if n["id"] in por_tanque:
                copia["carga_fija_m"] = por_tanque[n["id"]]["cota_fondo_m"] + nivel[n["id"]]
            else:
                copia["demanda_m3s"] = n.get("demanda_m3s", 0.0) * factor
            nodos_k.append(copia)
        if time.monotonic() - inicio > _PLAZO_S:
            raise PlazoAgotado(f"la simulación superó el plazo de cómputo de {_PLAZO_S:g} s en el paso {k}: reduzca la red o n_pasos")
        return resolver_red(nodos_k, tramos, bombas=bombas, valvulas=valvulas)

    for k in range(n_pasos + 1):
        factor = factor_en(k)
        try:
            res = resolver_en(niveles, factor, k)
        except PlazoAgotado:
            raise
        except BombaNoVence as e:
            if k == 0:
                raise
            eventos.append(f"{e}; en el paso {k} (t = {k * paso_s:g} s) el sistema empujaría agua en sentido inverso por la bomba, "
                           "lo que exigiría una válvula de retención, que no se modela")
            completo = False
            break
        except ValueError as e:
            raise ValueError(f"paso {k} (t = {k * paso_s:g} s): {e}") from e
        entrada = {tid: -res["nodos"][tid]["caudal_neto_m3s"] for tid in niveles}
        for tid, q_in in entrada.items():
            q_prev = previo.get(tid)
            patron_estable = k >= 2 and factor == factor_en(k - 1) == factor_en(k - 2)
            if q_prev is not None and abs(q_prev) > 1e-12 and patron_estable and q_in / q_prev < _RAZON_OSCILACION:
                racha[tid] = racha.setdefault(tid, 0) + 1
                if racha[tid] >= 2:
                    raise ValueError(f"oscilación numérica en el tanque {tid} en el paso {k}: el caudal cambia de signo en pasos "
                                     "consecutivos, señal de que el paso de tiempo es demasiado grande para Euler explícito; reduzca paso_s")
            else:
                racha[tid] = 0
            previo[tid] = q_in
        if k % sub == 0:
            pasos.append({"t_s": k // sub * paso_pedido_s, "factor_demanda": factor, "nodos": res["nodos"], "tramos": res["tramos"],
                          "bombas": res.get("bombas", {}), "valvulas": res.get("valvulas", {}),
                          "tanques": {tid: {"nivel_m": niveles[tid], "caudal_entrada_m3s": entrada[tid]} for tid in niveles}})
        if k == n_pasos:
            break
        nuevos = {tid: niveles[tid] + entrada[tid] * paso_s / por_tanque[tid]["area_m2"] for tid in niveles}
        if sub > 1:
            try:
                r = resolver_en({tid: (niveles[tid] + nuevos[tid]) / 2 for tid in niveles}, factor, k)
                nuevos = {tid: niveles[tid] - r["nodos"][tid]["caudal_neto_m3s"] * paso_s / por_tanque[tid]["area_m2"] for tid in niveles}
            except PlazoAgotado:
                raise
            except ValueError:
                pass                                 # sin solución a medio paso: se queda con Euler
        cruces, cuando = _cruces(nuevos, por_tanque), None
        if cruces:
            def entrada_en(nivel: Dict[str, float], factor=factor, k=k) -> Dict[str, float]:
                r = resolver_en(nivel, factor, k)
                return {tid: -r["nodos"][tid]["caudal_neto_m3s"] for tid in nivel}
            try:
                for partes in _DIVISIONES:
                    finos, cruces, cuando = _paso_dividido(niveles, paso_s, partes, por_tanque, entrada_en)
            except PlazoAgotado:
                raise
            except ValueError:                       # el estado intermedio no se puede resolver: vale el aviso del paso entero
                cruces, cuando = _cruces(nuevos, por_tanque), None
            if not cruces:
                nuevos = finos
                pasos_divididos.append(k * paso_s)
        for tid, nivel, que in cruces:
            t = por_tanque[tid]
            limite = (f"bajo su nivel mínimo ({t['nivel_min_m']:g} m)" if que == "vacía"
                      else f"sobre su nivel máximo ({t['nivel_max_m']:g} m)")
            eventos.append(f"el tanque {tid} se {que}: alcanzaría {nivel:.3f} m, {limite}, entre t = {k * paso_s:g} s y "
                           f"t = {(k + 1) * paso_s:g} s" + (f" (hacia t = {k * paso_s + cuando:.4g} s)" if cuando else ""))
        if eventos:
            completo = False
            break
        niveles = nuevos
    return {"pasos": pasos, "eventos": eventos, "completo": completo, "paso_s": paso_pedido_s,
            "pasos_divididos_s": pasos_divididos, "subpasos_por_paso": sub}
