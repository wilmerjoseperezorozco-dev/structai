"""El respaldo copia todas las filas, con decimales exactos, y detecta archivos dañados o incompletos."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import respaldar_proyecto as rp


def _tabla(n):
    datos = [{"id": i, "v": "x"} for i in range(1, n + 1)]

    def pedir(_, params):
        filas = datos
        if "id" in params:
            filas = [d for d in filas if d["id"] > int(params["id"].removeprefix("gt."))]
        return filas[int(params.get("offset", 0)):][:int(params["limit"])]
    return datos, pedir


def test_recorre_todas_las_paginas_con_clave_simple_y_sin_clave():
    datos, pedir = _tabla(2 * rp.PAGINA + 7)
    assert list(rp.filas(pedir, "t", ["id"])) == datos
    assert list(rp.filas(pedir, "t", [])) == datos


def test_los_decimales_se_copian_exactos():
    texto = '{"a": 60362994.4438155480577001794, "b": {"c": [0.10]}, "d": "1.50", "e": null, "f": 3}'
    assert rp.linea(rp.leer_exacto(texto)) == texto


def test_solo_tablas_y_su_clave():
    api = {"definitions": {"t": {"properties": {"id": {"description": "Note:\nThis is a Primary Key.<pk/>"}, "v": {}}},
                           "vista": {"properties": {"x": {}}}},
           "paths": {"/t": {"get": {}, "post": {}}, "/vista": {"get": {}}}}
    assert rp.tablas_y_claves(api) == {"t": ["id"]}


def test_verificar_detecta_dano_y_faltantes(tmp_path):
    d = rp.escribir(tmp_path / "t.jsonl.gz", iter([{"id": 1}, {"id": 2}]))
    m = tmp_path / "manifiesto.json"
    m.write_text(json.dumps({"tablas": {"t": {**d, "filas_en_la_base": 2}}}), encoding="utf-8")
    assert rp.verificar(tmp_path) == []
    m.write_text(json.dumps({"tablas": {"t": {**d, "filas_en_la_base": 3}}}), encoding="utf-8")
    assert "2 de 3" in rp.verificar(tmp_path)[0]
    (tmp_path / "t.jsonl.gz").write_bytes(b"otra cosa")
    assert "cambió" in rp.verificar(tmp_path)[0]
