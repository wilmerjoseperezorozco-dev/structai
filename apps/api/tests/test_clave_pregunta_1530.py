"""#1530: la memoria de respuestas no confunde símbolos ni unidades que solo difieren en la mayúscula."""
import pytest

import main
from clave_pregunta import clave_pregunta
from test_robustez_entradas import cliente  # noqa: F401  (fixture)

DISTINTAS = [
    ("Calcula la viga con M = 5 kN·m", "Calcula la viga con m = 5 kN·m"),    # momento y masa
    ("Carga de 2 MN", "Carga de 2 mN"),
    ("Γ = 2", "γ = 2"),
    ("Δ = 3 mm", "δ = 3 mm"),
    ("Vmax = 3", "vmax = 3"),                                                # cortante y velocidad
    ("k = 2,5 × 10⁻⁵ m/s", "k = 2,5 × 10-5 m/s"),
    ("área de 5 m²", "área de 5 m2"),                                        # no se unen, y no hace falta
]
IGUALES = [
    ("¿Cuál es el Aa de Barranquilla?", "¿cuál es el Aa de Barranquilla?"),
    ("  Calcula   una zapata\n de 2 m ", "calcula una zapata de 2 m"),
]


@pytest.mark.parametrize("a,b", DISTINTAS)
def test_lo_que_significa_otra_cosa_no_comparte_clave(a, b):
    assert clave_pregunta(a) != clave_pregunta(b)


@pytest.mark.parametrize("a,b", IGUALES)
def test_la_misma_pregunta_comparte_clave(a, b):
    assert clave_pregunta(a) == clave_pregunta(b)


@pytest.mark.parametrize("ruta,motor", [("/consultar", "ask_delegado"), ("/ask", "rag_ask")])
def test_el_chat_no_responde_con_la_pregunta_de_otro(cliente, monkeypatch, ruta, motor):  # noqa: F811
    hechas = []

    def responde(question, **_):
        hechas.append(question)
        return {"respuesta": f"respuesta a: {question}"}
    monkeypatch.setattr(main, motor, responde, raising=False)
    monkeypatch.setattr(main, "RAG_AVAILABLE", True)
    monkeypatch.setattr(main, "verificar_limite_chat_mes", lambda *_: False)
    monkeypatch.setattr(main, "registrar_consulta", lambda *_a, **_k: None)
    main._cache_ask.clear()
    main._cache_consultar.clear()
    momento, masa = DISTINTAS[0]
    for pregunta in (momento, masa, momento):
        r = cliente.post(ruta, json={"pregunta": pregunta})
        assert r.status_code == 200, r.text[:300]
        assert r.json()["respuesta"] == f"respuesta a: {pregunta}"
    assert hechas == [momento, masa]                                         # la tercera sale de la memoria
    main._cache_ask.clear()
    main._cache_consultar.clear()
