"""El verificador de la matriz de cobertura (#473) detecta cada tipo de incoherencia."""
import copy
import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("cobertura_numerales", Path(__file__).with_name("cobertura_numerales.py"))
cn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cn)


def _con(monkeypatch, tmp_path, mutar):
    base = json.loads((cn.DIR / "numerales_viga_des.json").read_text(encoding="utf-8"))
    doc = copy.deepcopy(base)
    mutar(doc["numerales"])
    (tmp_path / "numerales_viga_des.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(cn, "DIR", tmp_path)
    return cn.errores()


def _fila(filas, n):
    return next(f for f in filas if f["numeral"] == n)


def test_la_matriz_real_es_coherente():
    assert cn.errores() == []


def test_detecta_test_inexistente_o_que_no_menciona_el_numeral(monkeypatch, tmp_path):
    e = _con(monkeypatch, tmp_path, lambda fs: _fila(fs, "C.21.5.1.2").update(test="packages/motor-concreto/tests/test_diseno_viga.py::no_existe"))
    assert any("no existe" in x for x in e)
    e = _con(monkeypatch, tmp_path, lambda fs: _fila(fs, "C.21.5.1.2").update(test="packages/motor-concreto/tests/test_diseno_viga.py::test_nivel_invalido"))
    assert any("no menciona" in x for x in e)


def test_detecta_omision_de_seguridad_sin_declarar(monkeypatch, tmp_path):
    e = _con(monkeypatch, tmp_path, lambda fs: _fila(fs, "C.21.7.4.1").update(declarado_en={"archivo": "packages/motor-concreto/src/contrato_elementos.py",
                                                                                              "texto": "frase que no está"}))
    assert any("no declarado" in x for x in e)
    e = _con(monkeypatch, tmp_path, lambda fs: _fila(fs, "C.21.7.4.1").pop("declarado_en"))
    assert any("no declarado" in x for x in e)


def test_detecta_pendiente_sin_issue_estado_invalido_y_repetido(monkeypatch, tmp_path):
    assert any("sin número de issue" in x for x in _con(monkeypatch, tmp_path, lambda fs: _fila(fs, "C.21.5.3.3").update(estado="pendiente")))   # pendiente sin issue
    assert any("no válido" in x for x in _con(monkeypatch, tmp_path, lambda fs: _fila(fs, "C.21.5.3.3").update(estado="ok")))
    assert any("repetido" in x for x in _con(monkeypatch, tmp_path, lambda fs: fs.append(dict(fs[0]))))
