"""Pruebas del manifiesto de linaje de V1 (#1018). Uso: python -m pytest scripts/satelite/test_linaje.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import linaje  # noqa: E402


def _overpass(tmp_path, nombre, ts="2026-11-08T12:00:00Z", consulta=True):
    ruta = tmp_path / nombre
    ruta.write_text(json.dumps({"osm3s": {"timestamp_osm_base": ts} if ts else {}, "elements": [{"id": 1}]}), encoding="utf-8")
    if consulta:
        linaje.registrar_consulta(ruta, "[out:json];way;out;", "https://overpass.example/api")
    return ruta


def test_insumo_overpass_guarda_corte_consulta_y_hash(tmp_path):
    i = linaje.insumo_overpass(_overpass(tmp_path, "osm_vias_08.json"))
    assert i["timestamp_osm_base"] == "2026-11-08T12:00:00Z" and i["consulta"] == "[out:json];way;out;"
    assert len(i["sha256"]) == 64 and i["n_elementos"] == 1 and i["hora_consulta_utc"]


def test_mismo_insumo_mismo_hash_y_distinto_si_cambia(tmp_path):
    a = linaje.insumo_overpass(_overpass(tmp_path, "a.json"))
    b = linaje.insumo_overpass(_overpass(tmp_path, "b.json"))
    c = linaje.insumo_overpass(_overpass(tmp_path, "c.json", ts="2026-12-01T00:00:00Z"))
    assert a["sha256"] == b["sha256"] != c["sha256"]


def test_cache_antigua_sin_consulta_queda_marcada(tmp_path):
    i = linaje.insumo_overpass(_overpass(tmp_path, "viejo.json", consulta=False))
    assert i["consulta"] is None and i["hora_consulta_utc"] is None


def test_faltantes(tmp_path):
    ok = {k: {"timestamp_osm_base": "t"} for k in linaje.CAMPOS_DEPTO}
    man = {"departamentos": {"08": ok, "13": {**ok, "osm_vias": {"timestamp_osm_base": None}}, "20": {"osm_vias": {}}}}
    assert linaje.faltantes(man, ["08", "13", "20", "23", "08"]) == ["13", "20", "23"]
    assert linaje.faltantes(None, ["08"]) == ["08"]
    assert linaje.faltantes(man, ["08"]) == []
