"""
Generador LLM local opcional para las pruebas marcadas con @pytest.mark.llm
(issues #172 y #178).

El modelo local NO va a producción: solo sirve para que estas pruebas corran
en el PC de desarrollo o en el proceso nocturno local, sin gastar la cuota de
Groq de producción ni depender del crédito de OpenAI.

Activación (solo si se define la variable; sin ella no cambia nada):
    STRUCTAI_LLM_LOCAL=qwen2.5:7b  pytest -m llm
    STRUCTAI_OLLAMA_URL=http://127.0.0.1:11434   (opcional)

Qué hace: reemplaza rag_multi_norma._llamar_llm_con_respaldo, el único punto
del código que llama a un LLM, por una llamada a Ollama con los mismos
mensajes. Enrutamiento, recuperación y prompts quedan idénticos. También
apaga el caché de respuestas, que vive en el Supabase de producción: sin
eso, ask() devolvería respuestas viejas de Groq y no se mediría el modelo
local (el mismo criterio que el CI con RAG_CACHE_DISABLED).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

MODELO_LOCAL = os.environ.get("STRUCTAI_LLM_LOCAL", "").strip()

if MODELO_LOCAL:
    os.environ["RAG_CACHE_DISABLED"] = "true"


_keepalive = None


def _mantener_despierto() -> None:
    """Mientras corren las pruebas: un proceso hijo dentro de WSL (la distro se apaga ~16 s después de su último
    proceso, y con ella Ollama) y, en Windows, impedir la suspensión. Antes dependía de un keepalive externo de 8 h:
    al vencer, la corrida del 2026-11-13 pasó de ~5 h a 27 h esperando a Ollama (#178)."""
    global _keepalive
    import atexit
    import subprocess
    if _keepalive is None or _keepalive.poll() is not None:
        try:
            _keepalive = subprocess.Popen(["wsl.exe", "-d", os.environ.get("STRUCTAI_WSL_DISTRO", "Ubuntu"), "--",
                                           "sleep", "infinity"], stdin=subprocess.DEVNULL,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            atexit.register(lambda: _keepalive and _keepalive.poll() is None and _keepalive.terminate())
        except FileNotFoundError:          # sin WSL (Linux nativo): Ollama corre directo
            return
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def _esperar_ollama(url: str, segundos: int = 600) -> None:
    import time

    import httpx
    t = time.time()
    while time.time() - t < segundos:
        _mantener_despierto()
        try:
            if httpx.get(f"{url}/api/version", timeout=5).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(10)
    raise RuntimeError(f"Ollama sin respuesta en {url} tras {segundos} s")


def pytest_configure(config):
    if not MODELO_LOCAL:
        return
    import httpx
    from dotenv import load_dotenv

    api_dir = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(api_dir))
    sys.path.insert(0, str(api_dir.parents[1] / "packages" / "structai"))
    load_dotenv(api_dir / ".env")
    import rag_multi_norma

    url = os.environ.get("STRUCTAI_OLLAMA_URL", "http://127.0.0.1:11434")
    _mantener_despierto()

    def llamar_ollama(messages: list, max_tokens_groq: int = 700) -> str:
        _esperar_ollama(url)
        cuerpo = {
            "model": MODELO_LOCAL, "messages": messages, "stream": False,
            # num_ctx explícito: el valor por defecto de Ollama (2048) truncaría
            # en silencio el contexto del RAG. 16384 desde el hallazgo E3 (#172): con
            # 8192 los contextos > ~18.000 caracteres se recortaban a 4.098 tokens.
            "options": {"temperature": 0.1, "num_predict": max_tokens_groq,
                        "num_ctx": int(os.environ.get("STRUCTAI_NUM_CTX", "16384"))},
        }
        # Modelos con razonamiento (qwen3.5, por ejemplo): STRUCTAI_OLLAMA_THINK=false lo apaga para que el
        # razonamiento no se coma num_predict. Sin la variable no se envía nada y queda el comportamiento por defecto.
        pensar = os.environ.get("STRUCTAI_OLLAMA_THINK", "").strip().lower()
        if pensar in ("true", "false"):
            cuerpo["think"] = pensar == "true"
        r = httpx.post(f"{url}/api/chat", timeout=3600, json=cuerpo)
        r.raise_for_status()
        return r.json()["message"]["content"]

    rag_multi_norma._llamar_llm_con_respaldo = llamar_ollama
    config.issue_config_time_warning(
        __import__("pytest").PytestWarning(f"LLM local activo para las pruebas: {MODELO_LOCAL} ({url})"), stacklevel=2)


# ── #1383: suite sin red ─────────────────────────────────────────────────────────────────────────────────────────
# Con STRUCTAI_SIN_RED=1 toda conexión que no sea a este equipo falla en el acto. Es lo que demuestra que la suite de los PR
# de Dependabot no usa servicios externos: si una prueba nueva los necesita, falla y hay que marcarla `servicio`.
if os.environ.get("STRUCTAI_SIN_RED") == "1":
    import socket as _socket

    _LOCALES = {"127.0.0.1", "::1", "localhost", "testserver", "", None}
    _BLOQUEADOS: set = set()
    _connect, _connect_ex, _getaddrinfo = _socket.socket.connect, _socket.socket.connect_ex, _socket.getaddrinfo

    def _exigir_local(destino):
        destino = destino.decode() if isinstance(destino, bytes) else destino
        if destino not in _LOCALES:
            _BLOQUEADOS.add(str(destino))
            raise _socket.gaierror(f"STRUCTAI_SIN_RED: conexión externa bloqueada ({destino})")

    def _solo_local(original):
        def conectar(self, direccion):
            if isinstance(direccion, tuple):
                _exigir_local(direccion[0])
            return original(self, direccion)
        return conectar

    def _resolver_solo_local(host, *args, **kwargs):
        _exigir_local(host)
        return _getaddrinfo(host, *args, **kwargs)

    _socket.socket.connect, _socket.socket.connect_ex = _solo_local(_connect), _solo_local(_connect_ex)
    _socket.getaddrinfo = _resolver_solo_local

    def pytest_terminal_summary(terminalreporter):
        terminalreporter.write_line("Sin red: conexiones externas intentadas y bloqueadas: " + (", ".join(sorted(_BLOQUEADOS)) or "ninguna"))


# ── #1246: prueba de determinismo ───────────────────────────────────────────────────────────────────────────────
# Con STRUCTAI_DETERMINISMO=1 cada POST de las pruebas se repite y las dos respuestas deben coincidir (código y JSON
# completo). Así toda prueba de router es también una prueba de idempotencia, sin escribir casos nuevos.
# Se excluyen solo los campos que registran CUÁNDO se calculó, no QUÉ se calculó (lista cerrada; la primera corrida del
# 2026-12-18 encontró exactamente estos): `timestamp` (normas NTC de vías), `generado` (memoria del edificio 3D) y los
# tiempos de pared. Los PDF llevan la fecha de emisión impresa: de ellos se compara código y tipo, no los bytes.
# El limitador de tasa se apaga en la repetición: la segunda llamada no es un usuario nuevo y no debe gastar cupo.
CAMPOS_TIEMPO = {"timestamp", "generado", "tiempo_s", "duracion_s", "tiempo_busqueda_s", "tiempo_biblioteca_s"}


def _sin_tiempo(x):
    if isinstance(x, dict):
        return {k: _sin_tiempo(v) for k, v in x.items() if k not in CAMPOS_TIEMPO}
    if isinstance(x, list):
        return [_sin_tiempo(v) for v in x]
    return x


if os.environ.get("STRUCTAI_DETERMINISMO") == "1":
    from starlette.testclient import TestClient as _TC

    _post_original = _TC.post

    _ESTADO = {"doble": True}

    def _post_dos_veces(self, *args, **kwargs):
        from rate_limit import limiter
        r1 = _post_original(self, *args, **kwargs)
        if not _ESTADO["doble"]:
            return r1
        antes, limiter.enabled = limiter.enabled, False
        try:
            r2 = _post_original(self, *args, **kwargs)
        finally:
            limiter.enabled = antes
        ruta = args[0] if args else kwargs.get("url")
        assert r1.status_code == r2.status_code, f"{ruta}: código {r1.status_code} y luego {r2.status_code}"
        if "application/json" in r1.headers.get("content-type", ""):
            a, b = _sin_tiempo(r1.json()), _sin_tiempo(r2.json())
            assert a == b, f"{ruta}: la misma solicitud dio dos respuestas distintas (no idempotente, #1246)"
        elif "application/pdf" in r1.headers.get("content-type", ""):
            assert r2.headers.get("content-type") == r1.headers.get("content-type")
        else:
            assert r1.content == r2.content, f"{ruta}: la misma solicitud dio dos cuerpos distintos (#1246)"
        return r1

    _TC.post = _post_dos_veces

    import pytest as _pytest

    @_pytest.fixture(autouse=True)
    def _determinismo_por_prueba(request):
        """Las pruebas que cuentan llamadas (aciertos de caché, cupos) se marcan `cuenta_llamadas`: repetir el POST
        cambiaría lo que miden, no lo que calcula el motor."""
        _ESTADO["doble"] = request.node.get_closest_marker("cuenta_llamadas") is None
        yield
        _ESTADO["doble"] = True

