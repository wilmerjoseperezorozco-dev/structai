"""Medición de latencia por paso (#221, fase 1, paso 2), sin tocar el código de producción.

En vez de decorar funciones en el repositorio, `instrumentar()` envuelve en tiempo de ejecución las funciones que el inventario
estático (`docs/cadenas_ejecucion.json`) declara como pasos de una cadena, y reemplaza cada referencia a la función original en
todos los módulos cargados (así también se miden los `from x import f`). `deshacer()` lo deja todo como estaba.

Por cada (cadena, paso) se registran:
  - tiempo inclusivo (con lo que el paso llama) y propio (sin los pasos instrumentados anidados);
  - llamadas por petición (frecuencia) y tasa de error (la excepción se registra y se vuelve a lanzar: nada se oculta).

`sin_red_externa()` prohíbe toda conexión que no sea a la propia máquina: la medición local nunca alcanza producción.
"""
from __future__ import annotations

import contextlib
import contextvars
import functools
import inspect
import os
import socket
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable, Iterable, Optional

import numpy as np


class Registro:
    def __init__(self) -> None:
        self.llamadas: list[tuple[str, str, float, float, bool]] = []     # (cadena, paso, inclusivo_s, propio_s, error)
        self.peticiones: dict[str, list[tuple[float, bool]]] = defaultdict(list)
        # Por petición: segundos cubiertos por al menos un paso. Un paso en otro hilo no ve a su padre (la variable de contexto no pasa al
        # hilo) y los dos cuentan como propios: restando la suma, lo no atribuido salía negativo (#221).
        self.cubierto: dict[str, list[float]] = defaultdict(list)
        self._raices: list[tuple[float, float]] = []
        # Intervalos de los pasos hijos del paso en curso. Es una variable de contexto, no una pila por hilo: dos corrutinas hermanas
        # del mismo hilo comparten al padre, pero ninguna es hija de la otra (#221).
        self._hijos: contextvars.ContextVar[Optional[list]] = contextvars.ContextVar("hijos", default=None)
        # La cadena activa es GLOBAL, no por hilo: el endpoint corre en el hilo del servidor de pruebas (TestClient) y en el
        # threadpool de Starlette, no en el hilo que abre la petición. Por eso la medición es secuencial (una petición a la vez).
        self._cadena: Optional[str] = None

    @contextlib.contextmanager
    def _paso(self, nombre: str):
        """Mide un paso. El tiempo propio descuenta la unión de los intervalos de sus hijos: dos hijos a la vez no restan doble."""
        padre, hijos = self._hijos.get(), []
        ficha = self._hijos.set(hijos)
        t0, error = time.perf_counter(), False
        try:
            yield
        except BaseException:
            error = True
            raise
        finally:
            t1 = time.perf_counter()
            self._hijos.reset(ficha)
            if padre is not None:
                padre.append((t0, t1))
            else:
                self._raices.append((t0, t1))
            if self.cadena is not None:
                self.llamadas.append((self.cadena, nombre, t1 - t0, max(t1 - t0 - _union(hijos), 0.0), error))

    @property
    def cadena(self) -> Optional[str]:
        return self._cadena

    @contextlib.contextmanager
    def peticion(self, cadena: str):
        """Una petición completa de la cadena: fija la cadena activa y mide el total."""
        if self._cadena is not None:
            raise RuntimeError(f"Petición anidada ({cadena} dentro de {self._cadena}): la medición es una petición a la vez")
        self._cadena = cadena
        self._raices = []
        t0, error = time.perf_counter(), False
        try:
            yield
        except BaseException:
            error = True
            raise
        finally:
            t1 = time.perf_counter()
            self.peticiones[cadena].append((t1 - t0, error))
            self.cubierto[cadena].append(_union([(max(a, t0), min(b, t1)) for a, b in list(self._raices) if b > t0]))
            self._cadena = None

    def envolver(self, nombre: str, fn: Callable) -> Callable:
        reg = self

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def envuelta(*a, **k):
                with reg._paso(nombre):
                    return await fn(*a, **k)
        else:
            @functools.wraps(fn)
            def envuelta(*a, **k):
                with reg._paso(nombre):
                    return fn(*a, **k)
        envuelta.__paso_original__ = fn
        return envuelta

    def resumen(self) -> dict:
        """{cadena: {"peticiones": {...}, "pasos": [{paso, llamadas_por_peticion, p50_ms, p95_ms, propio_p50_ms, ...}]}}"""
        salida = {}
        for cadena, pets in self.peticiones.items():
            tot = np.array([t for t, _ in pets]) * 1000
            n_pet = len(pets)
            grupos: dict[str, list] = defaultdict(list)
            for c, paso, inc, prop, err in self.llamadas:
                if c == cadena:
                    grupos[paso].append((inc, prop, err))
            pasos = []
            for paso, xs in grupos.items():
                inc = np.array([x[0] for x in xs]) * 1000
                prop = np.array([x[1] for x in xs]) * 1000
                pasos.append({"paso": paso, "llamadas": len(xs), "llamadas_por_peticion": round(len(xs) / n_pet, 3),
                              "tasa_error": round(sum(x[2] for x in xs) / len(xs), 4),
                              "p50_ms": _r(np.percentile(inc, 50)), "p95_ms": _r(np.percentile(inc, 95)),
                              "propio_p50_ms": _r(np.percentile(prop, 50)), "propio_p95_ms": _r(np.percentile(prop, 95)),
                              "propio_total_por_peticion_ms": _r(prop.sum() / n_pet)})
            pasos.sort(key=lambda p: -p["propio_total_por_peticion_ms"])
            cubierto = float(np.mean(self.cubierto[cadena])) * 1000
            salida[cadena] = {"peticiones": {"n": n_pet, "tasa_error": round(sum(e for _, e in pets) / n_pet, 4),
                                             "p50_ms": _r(np.percentile(tot, 50)), "p95_ms": _r(np.percentile(tot, 95)),
                                             "media_ms": _r(tot.mean())},
                              # media con media: el p50 menos una suma de medias daba negativo con una petición lenta (#221)
                              "no_atribuido_ms": _r(tot.mean() - cubierto),
                              # trabajo hecho a la vez en varios hilos: la suma de tiempos propios supera al reloj en esto
                              "solape_ms": _r(max(0.0, sum(p["propio_total_por_peticion_ms"] for p in pasos) - cubierto)),
                              "pasos": pasos}
        return salida


def _union(intervalos: list) -> float:
    """Tiempo cubierto por al menos uno de los intervalos."""
    total, fin = 0.0, float("-inf")
    for a, b in sorted(intervalos):
        total += max(0.0, b - max(a, fin))
        fin = max(fin, b)
    return total


def _r(x: float) -> float:
    return round(float(x), 3)


def _modulos_de(ruta: Path) -> list:
    ruta = ruta.resolve()
    salida = []
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if not f:
            continue
        try:
            if Path(f).resolve() == ruta:
                salida.append(m)
        except OSError:
            continue
    return salida


class Instrumentacion:
    """Plan de reemplazos calculado UNA vez (recorrer todos los módulos es caro); `aplicar()`/`deshacer()` lo alternan barato."""

    def __init__(self, registro: Registro, pasos: Iterable[str], raiz: Path) -> None:
        self.cambios: list[tuple[object, str, object, object]] = []         # (objeto, atributo, original, envuelta)
        self.hechos: list[str] = []
        self.omitidos: list[str] = []
        self.aplicada = False
        originales: dict[int, tuple[object, Callable]] = {}                 # id(función) -> (función, envuelta)
        for paso in dict.fromkeys(pasos):
            ruta_txt, sep, nombre = paso.partition("::")
            if not sep or not ruta_txt.endswith(".py"):
                self.omitidos.append(paso)
                continue
            hecho = False
            for m in _modulos_de(raiz / ruta_txt):
                partes = nombre.split(".")
                dueno = m
                for parte in partes[:-1]:
                    dueno = getattr(dueno, parte, None)
                original = getattr(dueno, partes[-1], None) if dueno is not None else None
                if original is None or not callable(original) or isinstance(original, type):
                    continue
                original = getattr(original, "__paso_original__", original)
                if inspect.isclass(dueno):
                    crudo = inspect.getattr_static(dueno, partes[-1])
                    if isinstance(crudo, (staticmethod, classmethod)):
                        continue                                  # no se envuelven (cambia el enlace); quedan como omitidos
                    _f, envuelta = originales.setdefault(id(original), (original, registro.envolver(paso, original)))
                    self.cambios.append((dueno, partes[-1], crudo, envuelta))
                else:
                    originales.setdefault(id(original), (original, registro.envolver(paso, original)))
                hecho = True
            (self.hechos if hecho else self.omitidos).append(paso)
        # toda referencia a una función original en cualquier módulo cargado (cubre los `from x import f`): un solo recorrido
        for otro in list(sys.modules.values()):
            d = getattr(otro, "__dict__", None)
            if not isinstance(d, dict):
                continue
            for k, v in list(d.items()):
                par = originales.get(id(v))
                if par is not None and par[0] is v:
                    self.cambios.append((otro, k, v, par[1]))

    def aplicar(self) -> None:
        if not self.aplicada:
            for obj, k, _orig, env in self.cambios:
                setattr(obj, k, env)
            self.aplicada = True

    def deshacer(self) -> None:
        if self.aplicada:
            for obj, k, orig, _env in reversed(self.cambios):
                setattr(obj, k, orig)
            self.aplicada = False


def instrumentar(registro: Registro, pasos: Iterable[str], raiz: Path) -> tuple[Callable[[], None], list[str], list[str]]:
    """Envuelve cada paso «ruta.py::funcion» o «ruta.py::Clase.metodo» ya importado. Devuelve (deshacer, instrumentados, omitidos)."""
    inst = Instrumentacion(registro, pasos, raiz)
    inst.aplicar()
    return inst.deshacer, inst.hechos, inst.omitidos


_LOCALES = {"localhost", "127.0.0.1", "::1", "testserver"}


@contextlib.contextmanager
def sin_red_externa():
    """Prohíbe conexiones fuera de la máquina durante la medición (Supabase, LLM, APIs públicas). Lanza ConnectionRefusedError."""
    original_connect = socket.socket.connect
    original_cc = socket.create_connection
    original_gai = socket.getaddrinfo

    def _local(host) -> bool:
        h = host[0] if isinstance(host, tuple) else host
        if isinstance(h, bytes):
            h = h.decode("ascii", "replace")
        return isinstance(h, str) and (h in _LOCALES or h.startswith("127."))

    def connect(self, addr):
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _local(addr):
            raise ConnectionRefusedError(f"medición local: conexión externa bloqueada ({addr})")
        return original_connect(self, addr)

    def create_connection(addr, *a, **k):
        if not _local(addr):
            raise ConnectionRefusedError(f"medición local: conexión externa bloqueada ({addr})")
        return original_cc(addr, *a, **k)

    def getaddrinfo(host, *a, **k):
        if host is not None and not _local(host):
            raise socket.gaierror(f"medición local: resolución externa bloqueada ({host})")
        return original_gai(host, *a, **k)

    socket.socket.connect, socket.create_connection, socket.getaddrinfo = connect, create_connection, getaddrinfo
    try:
        yield
    finally:
        socket.socket.connect, socket.create_connection, socket.getaddrinfo = original_connect, original_cc, original_gai


def raiz_repo() -> Path:
    return Path(os.environ.get("STRUCTAI_RAIZ", Path(__file__).resolve().parents[2]))
