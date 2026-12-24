"""#1540: preguntas de la NSR-10 que el chat mandaba a precios o a un motor donde esa norma no está.

Casos de la captura de producción del 2026-12-24. Sin modelo de lenguaje ni red."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(API_DIR.parents[1] / "packages" / "structai"))

import motor_router_contrastivo  # noqa: E402
import rag_multi_norma as r  # noqa: E402

MUROS = "¿Cuál es la cuantía de refuerzo ρ mínima en muros de concreto?"
COLUMNAS = "¿Cuál es la cuantía de refuerzo ρ mínima y máxima en columnas de concreto?"


@pytest.fixture
def parecido(monkeypatch):
    def fijar(motor, score=0.58):
        monkeypatch.setattr(motor_router_contrastivo, "route_motores_contrastivo", lambda q, top_k=1: [(motor, score)])
    return fijar


@pytest.mark.parametrize("q", [MUROS, COLUMNAS])
@pytest.mark.parametrize("motor", ["apu_precios", "geopot", "vias", "aquai", "gerencia", "vulnerabilidad_vivienda",
                                   "peru_e030", "ecuador_nec_se_ds"])
def test_una_suposicion_no_saca_la_pregunta_de_la_norma(parecido, q, motor):
    parecido(motor)
    assert r.route_motores_multiples(q) == []


@pytest.mark.parametrize("motor,q", [
    ("apu_precios", "¿Qué tan caro está el saco esta semana?"),
    ("apu_precios", "¿Cuánto cobra un capataz por día?"),
    ("peru_e030", "Edificio en Arequipa, ¿qué norma peruana sigo?"),
    ("ecuador_nec_se_ds", "¿Qué exige la normativa ecuatoriana?"),
])
def test_una_suposicion_confirmada_se_respeta(parecido, motor, q):
    parecido(motor)
    assert r._route_con_metodo(q) == ([motor], "contrastivo", 0.58)


def test_quien_pide_precio_va_a_precios_aunque_se_parezca_a_otro_tema(parecido):
    parecido("aquai")
    assert r.route_motores_multiples("mejor precio nacional de tubo sanitario de 3 pulgadas") == ["apu_precios"]


@pytest.mark.parametrize("q", ["caudal del hidrante de un hospital", "ablandamiento de la aleación 6082",
                               "deformación potencial de hidrocolapso", "reactores nucleares"])
def test_una_sigla_no_cuenta_dentro_de_otra_palabra(q):
    assert not {"gerencia", "geopot"} & set(r._score_motores(q))


@pytest.mark.parametrize("q,motor", [("¿Qué es el SPI?", "gerencia"), ("el EAC del proyecto", "gerencia"),
                                     ("revisión del POT de Barranquilla", "geopot"), ("los POTs municipales", "geopot"),
                                     ("índices CPI, SPI", "gerencia")])
def test_la_sigla_completa_si_cuenta(q, motor):
    assert motor in r._score_motores(q)


def test_citar_la_nsr10_manda_sobre_las_palabras_de_los_motores():
    q = "¿Cuál es el espesor mínimo de un muro de mampostería no reforzada según el Título D?"
    assert "vulnerabilidad_vivienda" in r._score_motores(q)
    assert r._route_con_metodo(q) == ([], "cita_nsr10", None)


@pytest.mark.parametrize("q", [
    "¿Cuál es el recubrimiento mínimo contra el suelo según el Título C y cuánto cuesta el saco de cemento?",
    "¿Cuál es la deriva máxima de una estructura de concreto, y cuánto cuesta el saco de cemento?"])
def test_norma_y_precio_se_responden_las_dos(q):
    assert r.route_motores_multiples(q) == ["apu_precios", "normativa_general"]


@pytest.mark.parametrize("q", ["¿Cuánto cuesta el concreto de 21 MPa y cuánto vale el acero?", "¿Cuánto cuesta el cemento?"])
def test_dos_precios_no_son_una_pregunta_de_norma(q):
    assert r.route_motores_multiples(q) == ["apu_precios"]


def test_la_pregunta_doble_busca_en_la_norma(monkeypatch):
    chunk = r.ChunkResult(**{**{c: None for c in r.ChunkResult.__dataclass_fields__}, "norma": "NSR-10", "contenido": "C.7.7.1", "score": 1.0})
    vistos = []
    monkeypatch.setattr(r, "buscar_precios_apu", lambda *a, **k: [])
    monkeypatch.setattr(r, "_recuperar_candidatos_normativa", lambda q, h, k: ([], [chunk]))
    monkeypatch.setattr(r, "_fusionar_candidatos", lambda c, limite: c[0])
    monkeypatch.setattr(r, "_rerank_chunks", lambda q, c, k: c)
    monkeypatch.setattr(r, "_format_chunk_context", lambda c: c.contenido)
    monkeypatch.setattr(r, "fuente_citable", lambda c: {"norma": c.norma})
    monkeypatch.setattr(r, "_generar_respuesta", lambda ctx, q, system_prompt=None: vistos.append(ctx) or "ok")
    d = r._ask_delegado_compuesto("recubrimiento y precio", ["apu_precios", "normativa_general"], 10)
    assert "C.7.7.1" in vistos[0] and d["normas_citadas"] == ["NSR-10"] and "None" not in d["dominio_label"]


@pytest.mark.parametrize("mala,buena", [
    ("revisar la normativa NSR‑10 (Título II, capítulo 4) o consultar", "revisar la normativa NSR‑10 o consultar"),
    ("la **NSR-10** (Título II, Capítulo 3 – Diseño de elementos) y", "la **NSR-10** y"),
    ("según el Título IV de la NSR-10.", "según la NSR-10."),
    ("NSR-10, Título 4, capítulo 2.", "NSR-10."),
])
def test_quita_titulos_que_la_nsr10_no_tiene(mala, buena):
    assert r._quitar_titulo_inventado(mala) == buena


@pytest.mark.parametrize("t", ["NSR-10 (Título C, C.10.9.1)", "Título I de la NSR-10", "Título II de la Ley 80 de 1993",
                               "NSR-10, Título C, capítulo C.21", "La NSR-10 rige. La Ley 9 (Título II) también."])
def test_no_toca_referencias_validas(t):
    assert r._quitar_titulo_inventado(t) == t


def test_la_palabra_clave_busca_en_el_motor_y_en_las_normas(monkeypatch):
    def c(i):
        return r.ChunkResult(**{**{k: None for k in r.ChunkResult.__dataclass_fields__}, "norma": i, "contenido": i, "score": 1.0})
    monkeypatch.setattr(r, "search", lambda q, top_k, motor_filter=None: [c("motor " + motor_filter)])
    monkeypatch.setattr(r, "_recuperar_candidatos_normativa", lambda q, h, k: ([], [c("NSR-10")]))
    monkeypatch.setattr(r, "_fusionar_candidatos", lambda g, limite: [x for y in g for x in y])
    monkeypatch.setattr(r, "_rerank_chunks", lambda q, x, k: x[:k])
    assert [x.norma for x in r._buscar_en_motor_y_normas("q", "geopot", 10)] == ["motor geopot", "NSR-10"]
    assert [x.norma for x in r._buscar_en_motor_y_normas("q", "normativa_general", 10)] == ["NSR-10"]


def test_precio_en_sentido_legal_no_va_a_precios(parecido):
    parecido("gerencia")
    assert r.route_motores_multiples("¿Qué dispone la sentencia sobre el precio indemnizatorio reconocido?") == []


# ── Artículos fijos de cuantía ───────────────────────────────────────────────────────────────────────────────────────
import articulos_fijos as af  # noqa: E402
import indice_local as il  # noqa: E402


@pytest.mark.parametrize("q,esperado", [
    (COLUMNAS, ["C.10.9.1", "C.21.3.5.2", "C.21.6.3.1"]),
    (MUROS, ["C.14.3.2", "C.14.3.3", "C.21.9.2.1"]),
    ("cuantía máxima en vigas", ["C.10.5.1", "C.21.3.4.3", "C.21.5.2.1"]),
    ("acero mínimo en muros de mampostería reforzada", ["D.6.3.2", "D.7.3.1", "D.8.3.1"]),
])
def test_cada_cuantia_trae_los_articulos_de_su_elemento(q, esperado):
    assert list(af.numerales_para(q)) == esperado


@pytest.mark.parametrize("q", ["cuantía de estribos en columnas", "cuantía en columnas de confinamiento de mampostería",
                               "cuantía de pilotes", "¿cuánto cuesta el acero mínimo de una columna?", "deriva máxima en columnas",
                               "cuantía mínima", "", "acero mínimo en muros de contención", "muros de mampostería no reforzada, cuantía"])
def test_no_fija_articulos_fuera_de_su_caso(q):
    assert af.numerales_para(q) == {}


def test_los_articulos_fijos_van_primero_con_su_continuacion_y_sin_repetir(tmp_path, monkeypatch):
    textos = ["NSR-10 Título C C.10.9.1 — no menor que 0.01Ag ni mayor", "que 0.04Ag", "NSR-10 Título C C.10.9.2 — otro",
              "NSR-10 Título C C.14.3.3 — 0.0020 en muros"]
    filas = [{"corpus": "nsr10", "id": str(i), "norma": "NSR-10 Título C", "seccion": "s", "contenido": t, "motor": None,
              "norma_id": None, "embedding": [1.0, 0.0]} for i, t in enumerate(textos)]
    il.construir_archivo(filas, {}, tmp_path / "i.npz", {})
    ix = il.IndiceLocal.cargar(tmp_path / "i.npz")
    monkeypatch.setattr(r, "_indice_local", lambda: ix)
    previos = [r._chunk_de_fila(il.Fila(str(i), "NSR-10 Título C", "s", textos[i], .5, {})) for i in (3, 0)]
    d = r._con_articulos_fijos(COLUMNAS, previos, 10)
    assert [c.chunk_id for c in d] == ["0", "3"]                          # la continuación queda pegada a su artículo
    assert d[0].contenido.endswith("ni mayor que 0.04Ag")
    assert d[1].contenido.startswith("[Aplica a: muros de concreto, caso general, refuerzo HORIZONTAL]")
    assert d[0].contenido.startswith("[Aplica a: columnas, caso general] NSR-10")
    assert r._con_articulos_fijos("deriva máxima", previos, 10) is previos
    monkeypatch.setattr(r, "_indice_local", lambda: None)
    assert r._con_articulos_fijos(COLUMNAS, previos, 10) is previos


def test_el_ejemplo_del_asistente_no_afirma_datos_falsos():
    # Barranquilla está en amenaza sísmica BAJA (Aa = Av = 0,10); el ejemplo anterior decía «alta».
    assert "sísmica alta como Barranquilla" not in " ".join(r.SYSTEM_PROMPT.split())


def test_las_formulas_legibles_son_de_articulos_fijos_y_dan_el_minimo_de_vigas():
    numerales = {n for d in af.ARTICULOS.values() for n in d}
    assert set(af.FORMULAS) <= numerales
    assert "0.25·√f'c / fy" in af.FORMULAS["C.10.5.1"] and "1.4 / fy" in af.FORMULAS["C.10.5.1"]
    assert max(0.25 * 21 ** 0.5 / 420, 1.4 / 420) == pytest.approx(0.00333, abs=1e-5)   # f'c 21, fy 420
