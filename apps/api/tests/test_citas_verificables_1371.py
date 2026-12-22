"""#1371: cada fuente llega al cliente con qué comprobarla: fragmento, huella y estado de vigencia."""
import hashlib
import sys
from pathlib import Path

import pytest

API = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API))
sys.path.insert(0, str(API.parents[1] / "packages" / "construdata"))

import rag_multi_norma as r  # noqa: E402
from main import FuenteChunk  # noqa: E402

TEXTO = "La resistencia no debe ser menor de 17 MPa. " * 20


def _chunk(**kw):
    return r.ChunkResult(**{**dict(chunk_id=7, norma="NSR-10", seccion="C.1", contenido=TEXTO, score=0.73219), **kw})


def _publica(**kw):
    return FuenteChunk.de_resultado(r.fuente_citable(_chunk(**kw)))


def test_la_fuente_publica_identifica_el_fragmento_y_su_texto_completo():
    f = _publica(estado_vigencia="vigente")
    assert (f.chunk_id, f.norma, f.seccion, f.score) == ("7", "NSR-10", "C.1", 0.7322)
    assert f.huella == hashlib.sha256(TEXTO.encode()).hexdigest()[:16]
    assert f.contenido_preview == TEXTO[:200]               # antes llegaba vacío en normativa general
    assert _publica(contenido=TEXTO + "x").huella != f.huella and _publica(chunk_id=99).huella == f.huella


@pytest.mark.parametrize("registro,estado,en_aviso", [
    (dict(estado_vigencia="vigente"), "vigente", None),
    (dict(estado_vigencia=None), "no_confirmada", "NO CONFIRMADA"),
    (dict(estado_vigencia="desconocido"), "no_confirmada", "NO CONFIRMADA"),
    (dict(estado_vigencia="derogada_total"), "no_confirmada", "NO CONFIRMADA"),     # sin respaldo no se afirma (#261)
    (dict(estado_vigencia="derogada_total", derogada_por="Resolución 0330 de 2017"), "derogada_total", "Resolución 0330 de 2017"),
    (dict(estado_vigencia="derogada_parcial", alcance_derogacion="Capítulo 2"), "derogada_parcial", "Capítulo 2"),
    (dict(estado_vigencia="modificada", derogada_por="Decreto 945 de 2017"), "modificada", "Decreto 945 de 2017"),
])
def test_el_estado_de_vigencia_acompana_a_la_fuente(registro, estado, en_aviso):
    f = _publica(**registro)
    assert f.estado_vigencia == estado
    assert f.aviso_vigencia is None if en_aviso is None else en_aviso in f.aviso_vigencia


def test_una_fuente_que_no_sale_del_corpus_no_inventa_referencia():
    f = FuenteChunk.de_resultado({"norma": "SGC", "seccion": "Barranquilla", "score": 1.0})
    assert f.chunk_id is f.huella is f.estado_vigencia is f.aviso_vigencia is None and f.contenido_preview == ""


def test_el_contrato_dice_que_el_score_no_es_una_probabilidad():
    assert "no es una probabilidad" in FuenteChunk.model_json_schema()["properties"]["score"]["description"]
