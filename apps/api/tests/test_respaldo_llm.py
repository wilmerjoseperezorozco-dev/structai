"""Prueba de contrato del respaldo del LLM (#255). Sin red: los clientes de Groq y OpenAI se reemplazan por dobles.

Comprueba que:
- un 429 o un timeout de Groq se reintenta con espera y, si se recupera, responde Groq;
- si Groq sigue fallando, responde el respaldo;
- un 429 que pide esperar mucho (cuota diaria agotada) no se reintenta;
- un 413 va directo al respaldo y un 400 no se enmascara;
- cada llamada recibe como timeout lo que queda del plazo total;
- el costo se registra por proveedor y la alerta de tope sale una sola vez.

Ejecutar: pytest apps/api/tests/test_respaldo_llm.py -v
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from dotenv import load_dotenv
from openai import APIStatusError, APITimeoutError, InternalServerError, RateLimitError

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(API_DIR.parents[1] / "packages" / "structai"))
load_dotenv(API_DIR / ".env")

import politica_llm as pol  # noqa: E402
import rag_multi_norma as r  # noqa: E402

PETICION = httpx.Request("POST", "https://api.ejemplo/v1/chat/completions")
MENSAJES = [{"role": "user", "content": "¿Qué es el coeficiente de importancia?"}]


def _http(estado: int, encabezados: dict | None = None) -> httpx.Response:
    return httpx.Response(estado, headers=encabezados or {}, request=PETICION)


def error_429(retry_after: str | None = None) -> RateLimitError:
    return RateLimitError("límite", response=_http(429, {"retry-after": retry_after} if retry_after else None), body=None)


def error_timeout() -> APITimeoutError:
    return APITimeoutError(request=PETICION)


def error_500() -> InternalServerError:
    return InternalServerError("caído", response=_http(500), body=None)


def error_estado(estado: int) -> APIStatusError:
    return APIStatusError("rechazo", response=_http(estado), body=None)


def respuesta(texto: str, entrada: int = 100, salida: int = 50, fin: str = "stop"):
    uso = SimpleNamespace(prompt_tokens=entrada, completion_tokens=salida, total_tokens=entrada + salida)
    return SimpleNamespace(usage=uso, choices=[SimpleNamespace(message=SimpleNamespace(content=texto), finish_reason=fin)])


class ClienteDoble:
    """Devuelve o lanza, en orden, lo que se le dé; guarda los argumentos de cada llamada."""

    def __init__(self, *resultados):
        self.resultados = list(resultados)
        self.llamadas: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._crear))

    def _crear(self, **kwargs):
        self.llamadas.append(kwargs)
        resultado = self.resultados.pop(0)
        if isinstance(resultado, Exception):
            raise resultado
        return resultado


class Reloj:
    """Reloj falso: dormir avanza el tiempo sin esperar de verdad."""

    def __init__(self):
        self.t = 0.0
        self.esperas: list[float] = []

    def __call__(self) -> float:
        return self.t

    def dormir(self, segundos: float) -> None:
        self.esperas.append(segundos)
        self.t += segundos


@pytest.fixture
def entorno(monkeypatch):
    reloj = Reloj()
    monkeypatch.setattr(pol, "reloj", reloj)
    monkeypatch.setattr(pol, "dormir", reloj.dormir)
    monkeypatch.setattr(pol, "REINTENTOS_GROQ", 2)
    monkeypatch.setattr(pol, "ESPERA_BASE_SEGUNDOS", 0.5)
    monkeypatch.setattr(pol, "ESPERA_MAXIMA_SEGUNDOS", 4.0)
    monkeypatch.setattr(pol, "ESPERA_SIN_RESPALDO_SEGUNDOS", 12.0)
    monkeypatch.setattr(pol, "PLAZO_SOLICITUD_SEGUNDOS", 25.0)
    monkeypatch.setattr(pol, "TOPE_COSTO_DIARIO_USD", 1.0)
    monkeypatch.setattr(pol, "_uso", pol._UsoDia())
    monkeypatch.setattr(r, "LLM_FORZAR_OPENAI", False)
    monkeypatch.setattr(r, "GROQ_TIMEOUT_SEGUNDOS", 8.0)
    monkeypatch.setattr(r, "_registrar_uso_groq", lambda tokens: None)
    monkeypatch.setattr(r, "_registrar_uso_openai", lambda entrada, salida: None)

    def instalar(groq: ClienteDoble, openai: ClienteDoble | None):
        monkeypatch.setattr(r, "groq_client", groq)
        monkeypatch.setattr(r, "openai_client", openai)
        return reloj

    return instalar


@pytest.mark.parametrize("fallo", [error_429, error_timeout, error_500])
def test_groq_se_recupera_tras_reintentar(entorno, fallo):
    groq, openai = ClienteDoble(fallo(), respuesta("de groq")), ClienteDoble()
    reloj = entorno(groq, openai)
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de groq"
    assert len(groq.llamadas) == 2 and openai.llamadas == []
    assert len(reloj.esperas) == 1 and 0 <= reloj.esperas[0] <= 0.5


def test_groq_persistente_pasa_al_respaldo(entorno):
    groq = ClienteDoble(error_429(), error_timeout(), error_500())
    openai = ClienteDoble(respuesta("de openai"))
    reloj = entorno(groq, openai)
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de openai"
    assert len(groq.llamadas) == 3  # 1 intento + 2 reintentos
    assert len(reloj.esperas) == 2 and reloj.esperas[1] <= 1.0  # base·2^1


def test_cuota_diaria_agotada_no_se_reintenta(entorno):
    groq, openai = ClienteDoble(error_429(retry_after="3600")), ClienteDoble(respuesta("de openai"))
    reloj = entorno(groq, openai)
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de openai"
    assert len(groq.llamadas) == 1 and reloj.esperas == []


def test_retry_after_corto_se_respeta(entorno):
    groq, openai = ClienteDoble(error_429(retry_after="2"), respuesta("de groq")), ClienteDoble()
    reloj = entorno(groq, openai)
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de groq"
    assert reloj.esperas[0] >= 2.0


def test_sin_respaldo_espera_el_limite_por_minuto(entorno):
    """Groq pidió 7,8 s (tokens por minuto) en una pregunta real de precios y el chat devolvió error (2026-12-27)."""
    groq = ClienteDoble(error_429(retry_after="7.8"), respuesta("de groq"))
    reloj = entorno(groq, None)
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de groq"
    assert reloj.esperas == [7.8]


def test_con_respaldo_no_hace_esperar_al_usuario(entorno):
    groq, openai = ClienteDoble(error_429(retry_after="7.8")), ClienteDoble(respuesta("de openai"))
    reloj = entorno(groq, openai)
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de openai" and reloj.esperas == []


def test_respuesta_de_groq_recortada_lleva_aviso(entorno):
    entorno(ClienteDoble(respuesta("a medias", fin="length")), None)
    assert r._llamar_llm_con_respaldo(MENSAJES).endswith(r.AVISO_RESPUESTA_RECORTADA)


def test_413_va_directo_al_respaldo(entorno):
    groq, openai = ClienteDoble(error_estado(413)), ClienteDoble(respuesta("de openai"))
    reloj = entorno(groq, openai)
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de openai"
    assert len(groq.llamadas) == 1 and reloj.esperas == []


def test_400_no_se_enmascara(entorno):
    groq, openai = ClienteDoble(error_estado(400)), ClienteDoble(respuesta("no debe usarse"))
    entorno(groq, openai)
    with pytest.raises(APIStatusError):
        r._llamar_llm_con_respaldo(MENSAJES)
    assert openai.llamadas == []


def test_sin_respaldo_configurado_lanza_indisponible(entorno):
    entorno(ClienteDoble(error_500(), error_500(), error_500()), None)
    with pytest.raises(r.RespuestaIAIndisponibleError):
        r._llamar_llm_con_respaldo(MENSAJES)


def test_respaldo_tambien_falla_lanza_indisponible(entorno):
    entorno(ClienteDoble(error_estado(413)), ClienteDoble(error_429()))
    with pytest.raises(r.RespuestaIAIndisponibleError):
        r._llamar_llm_con_respaldo(MENSAJES)


def test_timeout_de_cada_llamada_respeta_el_plazo_total(entorno, monkeypatch):
    monkeypatch.setattr(pol, "PLAZO_SOLICITUD_SEGUNDOS", 10.0)
    groq = ClienteDoble(error_timeout(), respuesta("de groq"))
    reloj = entorno(groq, ClienteDoble())

    crear = groq._crear

    def crear_que_consume_tiempo(**kwargs):
        reloj.t += kwargs["timeout"]  # el timeout se consume entero antes de fallar
        return crear(**kwargs)

    groq.chat.completions.create = crear_que_consume_tiempo
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de groq"
    primero, segundo = (ll["timeout"] for ll in groq.llamadas)
    assert primero == 8.0  # límite propio de Groq, menor que el plazo
    assert segundo <= 10.0 - 8.0 and segundo >= pol.MARGEN_MINIMO_SEGUNDOS


def test_sin_plazo_no_llama_a_nadie(entorno, monkeypatch):
    monkeypatch.setattr(pol, "PLAZO_SOLICITUD_SEGUNDOS", 0.5)
    groq, openai = ClienteDoble(), ClienteDoble()
    entorno(groq, openai)
    with pytest.raises(r.RespuestaIAIndisponibleError):
        r._llamar_llm_con_respaldo(MENSAJES)
    assert groq.llamadas == [] and openai.llamadas == []


def test_forzar_openai_no_toca_groq(entorno, monkeypatch):
    groq, openai = ClienteDoble(), ClienteDoble(respuesta("de openai"))
    entorno(groq, openai)
    monkeypatch.setattr(r, "LLM_FORZAR_OPENAI", True)
    assert r._llamar_llm_con_respaldo(MENSAJES) == "de openai"
    assert groq.llamadas == []


def test_costo_por_proveedor(entorno):
    entorno(ClienteDoble(error_estado(413)), ClienteDoble(respuesta("de openai", entrada=1_000_000, salida=1_000_000)))
    r._llamar_llm_con_respaldo(MENSAJES)
    uso = pol.uso_hoy()
    assert uso["por_proveedor"]["openai"]["llamadas"] == 1
    assert uso["costo_usd"] == pytest.approx(0.75)


def test_groq_gratuito_cuenta_tokens_sin_costo(entorno):
    entorno(ClienteDoble(respuesta("de groq", entrada=300, salida=200)), None)
    r._llamar_llm_con_respaldo(MENSAJES)
    groq = pol.uso_hoy()["por_proveedor"]["groq"]
    assert (groq["tokens_entrada"], groq["tokens_salida"], groq["costo_usd"]) == (300, 200, 0.0)


def test_alerta_de_tope_diario_una_sola_vez(entorno, monkeypatch):
    entorno(ClienteDoble(), None)
    alertas: list[str] = []
    monkeypatch.setattr(pol, "_alertar", alertas.append)
    for _ in range(3):
        pol.registrar_uso("openai", 2_000_000, 1_000_000)  # 0.90 USD cada una
    assert len(alertas) == 1 and "tope diario" in alertas[0]


@pytest.mark.parametrize("valor,esperado", [("7", 7.0), ("Wed, 21 Oct 2015 07:28:00 GMT", None), (None, None)])
def test_lectura_de_retry_after(valor, esperado):
    assert pol.retry_after(error_429(retry_after=valor)) == esperado
