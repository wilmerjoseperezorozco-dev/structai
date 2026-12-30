"""Paquete de evidencia (#613): criterio único de publicación de un motor."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from contrato_motor.evidencia import PaqueteEvidencia  # noqa: E402

RAIZ = Path(__file__).resolve().parents[3]
SCRIPT = RAIZ / "scripts" / "inventario" / "paquete_evidencia.py"
H = "0" * 64


def _base(**kw):
    d = dict(motor="motor-x/m", version="1.0.0", estado="CANDIDATA", hipotesis="H",
             codigo=[{"ruta": "a.py", "sha256": H}], norma_nota="literatura",
             evaluacion={"informe": {"ruta": "R.md", "sha256": H}, "metrica": "m", "valor": "v",
                         "linea_base": "b", "comparacion": "c"},
             ambito={"region": "x"})
    d.update(kw)
    return d


def test_vigente_exige_revision_humana_enlazada():
    with pytest.raises(ValidationError, match="revisión humana"):
        PaqueteEvidencia(**_base(estado="VIGENTE"))
    rev = {"revisor": "Wilmer", "fecha": "2026-12-07", "enlace": "https://github.com/o/r/issues/1#c", "alcance": "informe"}
    assert PaqueteEvidencia(**_base(estado="VIGENTE", revision_humana=rev)).estado == "VIGENTE"
    with pytest.raises(ValidationError):
        PaqueteEvidencia(**_base(estado="VIGENTE", revision_humana={**rev, "enlace": "en el chat"}))


def test_sin_norma_hay_que_explicar_y_retirada_congela_evidencia():
    with pytest.raises(ValidationError, match="norma_nota"):
        PaqueteEvidencia(**_base(norma_nota=""))
    with pytest.raises(ValidationError, match="git_ref"):
        PaqueteEvidencia(**_base(estado="RETIRADA", sustituido_por="motor-x/m@2.0.0"))
    with pytest.raises(ValidationError):
        PaqueteEvidencia(**_base(campo_inventado=1))


def _script():
    spec = importlib.util.spec_from_file_location("paquete_evidencia", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.skipif(not SCRIPT.exists(), reason="fuera del repositorio")
def test_los_paquetes_del_repositorio_verifican_y_un_hash_alterado_se_detecta():
    m = _script()
    assert m.verificar() == []
    p = next(p for p in m.paquetes().values() if p.estado == "VIGENTE")      # tampoco una versión revisada puede cambiar en silencio
    alterado = p.model_copy(update={"codigo": [p.codigo[0].model_copy(update={"sha256": H})]})
    assert any("cambió" in e for e in m.errores_de_hash(alterado))


@pytest.mark.parametrize("cambio", [{"revisor": ""}, {"alcance": "  "}, {"fecha": "2026-12-99"}])
def test_una_revision_humana_en_blanco_no_vale_613(cambio):
    rev = {"revisor": "Quien revisa", "fecha": "2026-12-07", "enlace": "https://github.com/x/y", "alcance": "ecuaciones"}
    assert PaqueteEvidencia(**_base(estado="VIGENTE", revision_humana=rev)).revision_humana
    with pytest.raises(ValidationError):
        PaqueteEvidencia(**_base(estado="VIGENTE", revision_humana={**rev, **cambio}))
    with pytest.raises(ValidationError):
        PaqueteEvidencia(**_base(ambito={"region": ""}))


def test_dos_archivos_con_la_misma_clave_se_detectan_613(monkeypatch):
    m = _script()
    p = next(iter(m.paquetes().values()))
    monkeypatch.setattr(m, "paquetes", lambda: {m.DIR / "a.json": p, m.DIR / "b.json": p})
    assert any("está en dos archivos" in e for e in m.verificar())


@pytest.mark.parametrize("estado", ["CANDIDATA", "VIGENTE"])
def test_git_ref_es_solo_para_retirada_613(estado):
    """Con git_ref se comparaba el commit viejo y el código publicado podía ser otro."""
    rev = {"revisor": "Wilmer", "fecha": "2026-12-07", "enlace": "https://github.com/o/r/issues/1#c", "alcance": "informe"}
    with pytest.raises(ValidationError, match="solo para RETIRADA"):
        PaqueteEvidencia(**_base(estado=estado, revision_humana=rev, git_ref="abcdef1"))


def test_una_suspendida_con_reemplazo_congela_su_evidencia():
    assert PaqueteEvidencia(**_base(estado="SUSPENDIDA", git_ref="abcdef1", sustituido_por="motor-x/m@2.0.0")).git_ref == "abcdef1"
    with pytest.raises(ValidationError, match="SUSPENDIDA con reemplazo"):
        PaqueteEvidencia(**_base(estado="SUSPENDIDA", git_ref="abcdef1"))


def test_la_hipotesis_tiene_que_ser_del_mismo_motor_613():
    m = _script()
    assert m.motor_coincide("motor-licuacion/spt", "packages/motor-licuacion/src/contrato_api.py")
    assert m.motor_coincide("motor-pilotes/x", "packages/motor-pilotes")
    for otro in ("packages/motor-otro/src/otro.py", "packages/motor-licuacion-2", None):
        assert not m.motor_coincide("motor-licuacion/spt", otro)
