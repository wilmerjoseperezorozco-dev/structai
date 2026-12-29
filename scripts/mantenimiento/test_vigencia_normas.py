import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import vigencia_normas as vn


def test_extrae_decretos_resoluciones_y_rm_con_distintas_grafias():
    t = "DECRETO\xa0926 DE 2010; Decreto  945 de 2017; R.M. N� 183-2026-VIVIENDA; Resolución Ministerial N° 217-2026-VIVIENDA; Resolución 0017 de 2017"
    assert vn.identificadores(t) == {"decreto-926-2010", "decreto-945-2017", "rm-183-2026-vivienda", "rm-217-2026-vivienda", "resolucion-17-2017"}


def test_solo_en_contexto_de_modificacion_ignora_listados_laterales():
    t = "Modificado por el Decreto 945 de 2017. " + "x " * 200 + "Normas recientes: Decreto 1402 de 2010, Decreto 985 de 2010."
    assert vn.identificadores_en_modificacion(t) == {"decreto-945-2017"}


def test_sin_foto_anterior_no_hay_comparacion_ni_alerta():
    assert vn.comparar(None, {"decreto-1-2020"}) == ([], [])


def test_comparar_reporta_nuevos_y_desaparecidos():
    assert vn.comparar(["decreto-1-2020", "decreto-2-2020"], {"decreto-2-2020", "decreto-3-2021"}) == (["decreto-3-2021"], ["decreto-1-2020"])


def test_fuente_ilegible_se_reporta_y_no_se_toma_por_sin_cambios(monkeypatch):
    def falla(url):
        raise OSError("sin red")
    monkeypatch.setattr(vn, "descargar", falla)
    informe, _, alguna_ok, hay_novedad = vn.vigilar({"fuentes": [{"id": "f", "norma": "n", "url": "u"}]}, {})
    assert alguna_ok is False and hay_novedad is False and "no se pudo leer" in informe[0]


def test_pendiente_conocido_siempre_se_reporta(monkeypatch):
    monkeypatch.setattr(vn, "descargar", lambda u: b"<p>Decreto 1 de 2020</p>")
    cfg = {"fuentes": [{"id": "f", "norma": "n", "url": "u"}], "pendientes_conocidos": [{"id": "p", "norma": "n", "nota": "x"}]}
    informe, _, _, hay_novedad = vn.vigilar(cfg, {})
    assert hay_novedad is True and any("PENDIENTE CONOCIDO p" in l for l in informe)


def _dos_fuentes(monkeypatch, fallan, pagina=b"<p>Decreto 1 de 2020</p>"):
    def descargar(url):
        if url in fallan:
            raise OSError("sin red")
        return pagina
    monkeypatch.setattr(vn, "descargar", descargar)
    base = {"fuentes": {"a": ["decreto-1-2020"], "b": ["decreto-9-2019"]}}
    fuentes = [{"id": "a", "norma": "n", "url": "a"}, {"id": "b", "norma": "n", "url": "b"}]
    informe, estado, alguna_ok, novedad = vn.vigilar({"fuentes": fuentes if fallan else fuentes[:1]}, base)
    return vn.codigo_salida(alguna_ok, novedad, vn.fuentes_ilegibles(informe)), estado


def test_vigilancia_parcial_no_se_confunde_con_completa(monkeypatch):
    codigo, estado = _dos_fuentes(monkeypatch, {"b"})
    assert codigo == 4 and estado["fuentes"]["b"] == ["decreto-9-2019"]       # conserva la última línea base


def test_parcial_con_novedad_sigue_siendo_parcial(monkeypatch):
    assert _dos_fuentes(monkeypatch, {"b"}, b"<p>Decreto 2 de 2021</p>")[0] == 4


def test_codigos_de_vigilancia_completa_y_nula(monkeypatch):
    assert _dos_fuentes(monkeypatch, set())[0] == 0
    assert _dos_fuentes(monkeypatch, set(), b"<p>Decreto 2 de 2021</p>")[0] == 3
    assert _dos_fuentes(monkeypatch, {"a", "b"})[0] == 2


@pytest.mark.parametrize("cuerpo", [b"", b"<h1>Access denied</h1>"])
def test_bloqueo_o_pagina_vacia_no_reemplaza_la_foto(monkeypatch, cuerpo):
    monkeypatch.setattr(vn, "descargar", lambda u: cuerpo)
    estado = {"fuentes": {"a": ["decreto-945-2017"]}}
    informe, nuevo, alguna_ok, _ = vn.vigilar({"fuentes": [{"id": "a", "norma": "N", "url": "u"}]}, estado)
    assert not alguna_ok and nuevo["fuentes"] == estado["fuentes"] and informe[0].startswith("- [ERROR]")


def test_una_pagina_mas_larga_que_el_limite_no_se_lee_cortada(monkeypatch):
    import io
    monkeypatch.setattr(vn, "MAX_BYTES", 10)
    monkeypatch.setattr(vn.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"x" * cuantos))
    cuantos = 10
    assert len(vn.descargar("http://x")) == 10
    cuantos = 11
    with pytest.raises(ValueError, match="incompleta"):
        vn.descargar("http://x")
