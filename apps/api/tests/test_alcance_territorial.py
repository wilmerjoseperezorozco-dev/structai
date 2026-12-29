"""Una norma municipal solo compite en la búsqueda si la pregunta nombra ese municipio o esa norma."""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "packages" / "structai"))
sys.path.insert(0, str(RAIZ / "scripts" / "ingesta" / "pot"))
import alcance_territorial as at  # noqa: E402
import indice_local as il  # noqa: E402
import pot_barranquilla as pot  # noqa: E402

POT = "Decreto 0212 de 2014 (POT de Barranquilla)"


@pytest.mark.parametrize("pregunta", [
    "¿Qué antejardín debo dejar en Barranquilla?", "usos del antejardín en BARRANQUILLA", "norma para los barranquilleros",
    "¿Qué deroga el Decreto 0212 de 2014?", "decreto 212 del 2014"])
def test_entra_si_se_nombra(pregunta):
    assert at.normas_fuera_de_alcance(pregunta) == ()


@pytest.mark.parametrize("pregunta", ["¿Qué antejardín debo dejar en Soledad?", "¿Qué es un plan parcial?", "",
                                      "Decreto 1212 de 2014"])
def test_no_entra_si_no_se_nombra(pregunta):
    assert at.normas_fuera_de_alcance(pregunta) == (POT,)


def test_el_nombre_del_ingestor_es_el_del_filtro():
    assert pot.NORMA_REF in at.NORMAS_LOCALES


def _fila(id_, contenido, emb, norma, motor="geopot"):
    return {"corpus": "motor", "id": id_, "norma": norma, "seccion": "s", "contenido": contenido, "motor": motor,
            "norma_id": None, "embedding": emb}


def test_excluir_equivale_a_no_tener_la_norma(tmp_path):
    nacionales = [_fila("1", "antejardín y espacio público", [1.0, 0.2, 0.0], "Ley 388 de 1997"),
                  _fila("2", "cesiones de suelo", [0.0, 1.0, 0.0], "Ley 388 de 1997")]
    il.construir_archivo(nacionales, {}, tmp_path / "a.npz", {})
    il.construir_archivo(nacionales + [_fila("3", "antejardín mínimo", [1.0, 0.0, 0.0], POT)], {}, tmp_path / "b.npz", {})
    sin, con = (il.IndiceLocal.cargar(tmp_path / f) for f in ("a.npz", "b.npz"))
    consulta = ([1.0, 0.0, 0.0], "antejardín")
    assert con.search_knowledge(*consulta, None, 10)[0].chunk_id == "3"
    assert con.search_knowledge(*consulta, None, 10, excluir_normas=(POT,)) == sin.search_knowledge(*consulta, None, 10)


def test_respaldo_por_rpc_filtra_y_completa(monkeypatch):
    import rag_multi_norma as rmn

    class _Sb:
        def rpc(self, nombre, args):
            self.args = args
            return self

        def execute(self):
            filas = [{"chunk_id": str(i), "norma": POT if i % 2 else "Ley 388 de 1997", "seccion": "s", "contenido": "c",
                      "score": 1.0, "metadata": None} for i in range(self.args["match_count"])]
            return type("R", (), {"data": filas})()
    sb = _Sb()
    monkeypatch.setattr(rmn, "sb", sb)
    monkeypatch.setattr(rmn, "embed_query", lambda q: [0.0])
    monkeypatch.setattr(rmn, "_indice_local", lambda: None)
    r = rmn.search("antejardín en Soledad", top_k=4)
    assert len(r) == 4 and all(x.norma != POT for x in r)
    assert any(x.norma == POT for x in rmn.search("antejardín en Barranquilla", top_k=4)) and sb.args["match_count"] == 4


@pytest.mark.parametrize("pregunta,local", [
    ("¿Qué usos se permiten en el antejardín en Barranquilla?", True),
    ("¿Se pueden sustituir zonas de uso público en Barranquilla?", True),
    ("¿Qué deroga el Decreto 0212 de 2014?", True),
    ("¿Qué usos se permiten en el antejardín en Soledad?", False),
    ("¿Qué Aa y Av tiene Barranquilla?", False)])
def test_enruta_el_urbanismo_local_a_geopot(pregunta, local):
    import rag_multi_norma as rmn
    assert at.es_urbanismo_local(pregunta) is local
    if local:
        assert rmn._route_con_metodo(pregunta) == (["geopot"], "norma_local", None)


def test_una_palabra_clave_manda_sobre_la_norma_local():
    import rag_multi_norma as rmn
    assert rmn._route_con_metodo("precio de un voladizo en Barranquilla")[1] == "keyword"


# ─── partición del decreto ────────────────────────────────────────────────────────────────────────────────────────────
def _contar(s):
    return len(s.split()) + 2


def test_articulos_repetidos_y_citas(monkeypatch):
    monkeypatch.setattr(pot, "ULTIMO_ARTICULO", 3)
    texto = ("Artículo 1. OBJETO DEL PLAN. Este plan ordena el territorio del Distrito.\n"
             "Artículo 2. ALCANCE GENERAL. Se aplica con lo dispuesto en el\nartículo 1 de este plan y sus normas.\n"
             "Artículo 3. DEFINICIONES BÁSICAS. Son las siguientes definiciones del plan.\n"
             "Artículo 2. OTRA MATERIA DISTINTA. Texto de la segunda serie del decreto.\n")
    chunks, resumen = pot.fragmentos(texto, _contar)
    assert [c["seccion"] for c in chunks] == ["Artículo 1", "Artículo 2", "Artículo 3", "Artículo 2 (segunda numeración)"]
    assert "artículo 1 de este plan" in chunks[1]["contenido"]
    monkeypatch.setattr(pot, "ULTIMO_ARTICULO", 5)
    with pytest.raises(SystemExit, match=r"\[4, 5\]"):
        pot.fragmentos(texto, _contar)


def test_tabla_no_se_carga_y_se_avisa(monkeypatch):
    monkeypatch.setattr(pot, "ULTIMO_ARTICULO", 1)
    celdas = "\n".join(["Uso", "Cupos", "Vivienda", "1 x 70", "Oficina", "1 x 50", "Hotel"])
    chunks, _ = pot.fragmentos(f"Artículo 1. CUPOS DE PARQUEO. Los cupos exigidos son los de la tabla.\n{celdas}\n", _contar)
    assert not any("1 x 70" in c["contenido"] for c in chunks)
    assert chunks[-1]["contenido"].endswith(pot.AVISO_TABLA)


def test_ninguna_pieza_pasa_del_limite():
    largo = "palabra " * 400 + ". 4. El inciso cuarto conserva su número."
    piezas = pot.partir("Art. 1. ", largo, _contar)
    assert all(_contar("Art. 1. " + p) <= pot.MAX_TOKENS for p in piezas)
    assert " ".join(piezas).split() == largo.split()
    assert any("4. El inciso" in p for p in piezas)


@pytest.mark.parametrize("pregunta, fuera", [
    ("Diseñar en Soledad, no en Barranquilla: altura máxima", (POT,)), ("antejardín fuera de Barranquilla", (POT,)),
    ("¿En Barranquilla no se permite el voladizo?", ()), ("No en Barranquilla sino en Soledad; ¿qué deroga el decreto 212 de 2014?", ())])
def test_un_municipio_nombrado_para_descartarlo_no_entra(pregunta, fuera):
    assert at.normas_fuera_de_alcance(pregunta) == fuera


def test_respaldo_por_rpc_amplia_si_la_norma_excluida_lleno_la_lista(monkeypatch):
    """#32: con los primeros 3·k resultados del POT, la búsqueda nacional quedaba vacía."""
    import rag_multi_norma as rmn
    pedidos = []

    class _Sb:
        def rpc(self, nombre, args):
            pedidos.append(args["match_count"])
            return self

        def execute(self):
            filas = [{"chunk_id": str(i), "norma": POT if i < 6 else "Ley 388 de 1997", "seccion": "s", "contenido": "c",
                      "score": 1.0, "metadata": None} for i in range(8)][:pedidos[-1]]
            return type("R", (), {"data": filas})()
    monkeypatch.setattr(rmn, "sb", _Sb())
    monkeypatch.setattr(rmn, "embed_query", lambda q: [0.0])
    monkeypatch.setattr(rmn, "_indice_local", lambda: None)
    assert [c.chunk_id for c in rmn.search("cesiones de suelo", top_k=2)] == ["6", "7"]
    assert pedidos == [6, 24]


@pytest.mark.parametrize("q", ["POT de Soledad, no aplica Barranquilla", "POT de Soledad y no el de Barranquilla",
                               "usos del suelo en Soledad, no los de Barranquilla"])
def test_otras_formas_de_descartar_un_municipio_32(q):
    assert at.normas_fuera_de_alcance(q)
    assert not at.normas_fuera_de_alcance(q.replace("no ", "y también "))
