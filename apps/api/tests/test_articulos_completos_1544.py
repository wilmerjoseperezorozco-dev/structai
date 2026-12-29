"""El chat recibe el artículo completo, no la frase hallada (#1544). Índice mínimo escrito aquí: no usa la base ni el modelo."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "structai"))
import indice_local as il  # noqa: E402
import rag_multi_norma as r  # noqa: E402

J = "NSR-10 Título J"
FILAS = [("J_1", "J.2.5.1.3", "J.2.5.1.3 — Se eximirán si el 90% está en una planta,"),
         ("J_10", "J.2.5.1.3", "y no hay zona habitable encima."), ("J_2", "J.2.5.1.3", "el 75% de su perímetro es fachada"),
         ("K_1", "K.3.3.4", "K.3.3.4 — Ancho mínimo 900 mm."),
         ("L_1", "L", "a" * 1500), ("L_2", "L", "b" * 1500), ("L_3", "L", "c" * 1500)]


def _indice(filas=FILAS):
    n = len(filas)
    return il.IndiceLocal(np.zeros(n, dtype=int), [f[0] for f in filas], [J] * n, [f[1] for f in filas], [f[2] for f in filas], [None] * n,
                          [None] * n, np.zeros((n, 2)), np.zeros(n, dtype=bool), [], np.zeros(1, dtype=int), np.zeros(0, dtype=int),
                          np.zeros(0), {}, {})


def _c(i, filas=FILAS):
    return r.ChunkResult(filas[i][0], J, filas[i][1], filas[i][2], 1.0)


def test_el_articulo_llega_entero_y_en_orden(monkeypatch):
    monkeypatch.setattr(r, "_indice_local", _indice)
    unico = r._articulos_completos([_c(0)], 10)
    t = unico[0].contenido
    assert len(unico) == 1 and t.index("90%") < t.index("75%") < t.index("habitable")       # r10 va después de r2
    assert r.AVISO_ARTICULO_PARCIAL not in t


def test_dos_fragmentos_del_mismo_articulo_son_una_fuente_y_el_puesto_se_llena(monkeypatch):
    monkeypatch.setattr(r, "_indice_local", _indice)
    d = r._articulos_completos([_c(0), _c(1), _c(3)], 2)
    assert [x.seccion for x in d] == ["J.2.5.1.3", "K.3.3.4"]
    assert "[…]" not in d[0].contenido


def test_lo_que_no_cabe_se_avisa_y_nunca_se_quita_lo_hallado(monkeypatch):
    monkeypatch.setattr(r, "_indice_local", _indice)
    d = r._articulos_completos([_c(5)], 10)[0].contenido
    assert "b" * 1500 in d and "c" * 1500 in d and "a" * 1500 not in d and d.endswith(r.AVISO_ARTICULO_PARCIAL)
    muchas = [(f"M{k}_{j}", f"M{k}", "x" * 900) for k in range(9) for j in range(2)]
    monkeypatch.setattr(r, "_indice_local", lambda: _indice(muchas))
    s = r._articulos_completos([_c(2 * k, muchas) for k in range(9)], 10)
    assert len(s) == 9 and sum(len(x.contenido) for x in s) <= 9 * 900 + r.EXTRA_TOTAL + 9 * (len(r.AVISO_ARTICULO_PARCIAL) + 1)


def test_sin_indice_o_fuera_de_la_nsr10_no_cambia(monkeypatch):
    monkeypatch.setattr(r, "_indice_local", lambda: None)
    assert r._articulos_completos([_c(0), _c(3)], 1)[0].contenido == FILAS[0][2]
    monkeypatch.setattr(r, "_indice_local", _indice)
    otra = r.ChunkResult("ntc", "NTC 673", "4.1", "texto", 1.0)
    assert r._articulos_completos([otra], 10) == [otra] and otra.contenido == "texto"


def test_otro_corpus_con_el_mismo_id_no_recibe_el_texto_de_la_nsr10(monkeypatch):
    monkeypatch.setattr(r, "_indice_local", _indice)
    otra = r.ChunkResult("J_1", "NTC 673", "4.1", "texto propio", 1.0)          # #925: mismo id, otra norma
    assert r._articulos_completos([otra], 10)[0].contenido == "texto propio"


def test_un_articulo_fijo_no_se_repite(monkeypatch):
    monkeypatch.setattr(r, "_indice_local", _indice)
    fijo = r.ChunkResult("J_1", J, "J.2.5.1.3", "[Aplica a: iglesias] texto", 1.0)
    d = r._articulos_completos([fijo, _c(2)], 10)
    assert [x.contenido for x in d] == ["[Aplica a: iglesias] texto"]
