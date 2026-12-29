"""
Chat en producción, 2026-12-11. Sin LLM ni red: el enrutador contrastivo y los clientes de Groq/OpenAI se sustituyen.

1. Enrutamiento: "¿cuándo conviene engrosar columnas antes que peraltar vigas para evitar piso débil?" no tenía palabra
   clave y el enrutador contrastivo la mandaba a "vias" (vigas de puentes del corpus de vías); "peralte" es palabra
   clave de vías (curvas), así que "peralte de la viga" también caía allí. Ahora las preguntas de estructuras de
   edificación van a normativa_general (NSR-10), sin quitarle preguntas a otros motores.
2. Recorte: con max_tokens = 700 (500 en OpenAI) las respuestas con tablas terminaban a mitad de frase sin aviso. El tope
   sube a MAX_TOKENS_RESPUESTA (1600 por defecto, igual en ambos proveedores) y, si aun así el modelo se queda sin
   tokens (finish_reason = "length"), la respuesta lo dice.

Ejecutar: pytest apps/api/tests/test_chat_enrutamiento_y_recorte.py -v
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest
from dotenv import load_dotenv

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(API_DIR.parents[1] / "packages" / "structai"))
load_dotenv(API_DIR / ".env")

import motor_router_contrastivo  # noqa: E402
import rag_multi_norma as r  # noqa: E402

COLUMNAS = ("¿cuándo conviene engrosar columnas antes que peraltar vigas para evitar mecanismos de piso débil "
            "y cambios de rigidez indeseados?")


@pytest.fixture
def contrastivo(monkeypatch):
    """El enrutador contrastivo devuelve lo que diga la prueba (sin cargar embeddings)."""
    def fijar(motor, score=0.54):
        monkeypatch.setattr(motor_router_contrastivo, "route_motores_contrastivo", lambda q, top_k=1: [(motor, score)])
    return fijar


# ── 1. Enrutamiento ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_pregunta_de_produccion_va_a_normativa_general_aunque_el_contrastivo_diga_vias(contrastivo):
    contrastivo("vias", 0.543)
    assert r._route_con_metodo(COLUMNAS) == ([], "contrastivo_corregido_estructural", 0.543)


@pytest.mark.parametrize("q", ["¿qué peralte le doy a una viga de 6 m de luz?", "Peralte mínimo de vigas según la NSR-10"])
def test_peralte_de_viga_no_es_peralte_de_curva(q):
    assert r._score_motores(q) == {"vias": 1}
    assert r._route_con_metodo(q) == ([], "keyword_estructural", None)


@pytest.mark.parametrize("q", [
    "¿qué peralte necesita la curva horizontal para 80 km/h?",
    "¿cómo diseño la viga del tablero de un puente con CCP-14?",
    "peralte de la viga cajón del puente vehicular",
])
def test_vias_explicitas_siguen_en_vias(q):
    assert r._route_con_metodo(q)[0][0] == "vias"


def test_contrastivo_hacia_vias_va_al_camino_general_que_tambien_busca_en_vias(contrastivo):
    # #1540: el parecido solo es una suposición; el camino general busca en vías y en las normas a la vez.
    contrastivo("vias", 0.61)
    assert r._route_con_metodo("¿cada cuánto se hace mantenimiento a una berma?") == ([], "contrastivo_sin_confirmar", 0.61)


@pytest.mark.parametrize("motor", ["vulnerabilidad_vivienda", "geopot", "gerencia"])
def test_la_vivienda_con_columnas_va_al_camino_general(contrastivo, motor):
    contrastivo(motor, 0.5)
    q = "¿Qué tan preparada está mi vivienda de dos pisos para un terremoto si tiene columnas delgadas?"
    assert r._route_con_metodo(q) == ([], "contrastivo_sin_confirmar", 0.5)


def test_palabra_clave_de_otro_motor_gana_sobre_la_regla():
    q = "precio de la columna de concreto por metro lineal en Barranquilla"
    assert r._route_con_metodo(q)[0] == ["apu_precios"]


@pytest.mark.parametrize("q", ["", "   ", "¿?", "VIGA", "c o l u m n a"])
def test_entradas_limite_no_rompen_la_deteccion(q):
    assert isinstance(r._es_estructura_de_edificacion(q), bool)


# ── 2. Recorte por longitud ──────────────────────────────────────────────────────────────────────────────────────────
def _respuesta(contenido, finish_reason):
    return types.SimpleNamespace(
        choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=contenido), finish_reason=finish_reason)],
        usage=None)


class _Cliente:
    def __init__(self, respuesta=None, error=None):
        self.llamadas = []
        self._respuesta, self._error = respuesta, error
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._crear))

    def _crear(self, **kw):
        self.llamadas.append(kw)
        if self._error:
            raise self._error
        return self._respuesta


@pytest.fixture
def sin_forzar_openai(monkeypatch):
    monkeypatch.setattr(r, "LLM_FORZAR_OPENAI", False)


def test_tope_por_defecto_ya_no_es_700():
    assert r.MAX_TOKENS_RESPUESTA >= 1600


def test_respuesta_recortada_por_groq_lo_avisa(monkeypatch, sin_forzar_openai):
    groq = _Cliente(_respuesta("| Factor | Control |\n|---|---|\n| Despiece | Verificar contra", "length"))
    monkeypatch.setattr(r, "groq_client", groq)
    out = r._llamar_llm_con_respaldo([{"role": "user", "content": "x"}], max_tokens_groq=r.MAX_TOKENS_RESPUESTA)
    assert out.endswith(r.AVISO_RESPUESTA_RECORTADA) and "Verificar contra" in out
    assert groq.llamadas[0]["max_tokens"] == r.MAX_TOKENS_RESPUESTA


def test_respuesta_completa_no_lleva_aviso(monkeypatch, sin_forzar_openai):
    monkeypatch.setattr(r, "groq_client", _Cliente(_respuesta("Respuesta completa.", "stop")))
    assert r._llamar_llm_con_respaldo([{"role": "user", "content": "x"}]) == "Respuesta completa."


def test_respaldo_openai_usa_el_mismo_tope_y_tambien_avisa(monkeypatch):
    monkeypatch.setattr(r, "LLM_FORZAR_OPENAI", True)
    openai = _Cliente(_respuesta("Texto cortado a mitad", "length"))
    monkeypatch.setattr(r, "openai_client", openai)
    out = r._llamar_llm_con_respaldo([{"role": "user", "content": "x"}], max_tokens_groq=1600)
    assert openai.llamadas[0]["max_tokens"] == 1600 and out.endswith(r.AVISO_RESPUESTA_RECORTADA)


@pytest.mark.parametrize("razon", [None, "stop", "content_filter", "tool_calls", ""])
def test_solo_length_agrega_el_aviso(razon):
    assert r._con_aviso_si_recortada("ok", razon) == "ok"


def test_generar_respuesta_pide_el_tope_nuevo(monkeypatch):
    pedidos = []
    monkeypatch.setattr(r, "_llamar_llm_con_respaldo", lambda m, max_tokens_groq=700: pedidos.append(max_tokens_groq) or "ok")
    r._generar_respuesta("contexto", "pregunta")
    assert pedidos == [r.MAX_TOKENS_RESPUESTA]
