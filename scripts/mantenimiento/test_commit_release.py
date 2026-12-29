import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parent))
import commit_release as cr  # noqa: E402

SHA = "a" * 40


def _run(**kw):
    return {"head_sha": SHA, "event": "push", "head_branch": "master", "run_number": 5, "status": "completed", "conclusion": "success", **kw}


def test_commit_de_master_con_ci_verde_pasa():
    assert cr.problemas(SHA, True, [_run()]) == []
    assert cr.problemas(SHA, True, [_run(conclusion="failure"), _run(run_number=6)]) == []      # se repitió y pasó


@pytest.mark.parametrize("en_master,runs,texto", [
    (False, [_run()], "no está en master"),
    (True, [], "no hay ejecución"),
    (True, [_run(head_sha="b" * 40)], "no hay ejecución"),
    (True, [_run(event="pull_request", head_branch="rama")], "no hay ejecución"),
    (True, [_run(conclusion="failure")], "failure"),
    (True, [_run(conclusion="cancelled")], "cancelled"),
    (True, [_run(status="in_progress", conclusion=None)], "aún no termina"),
    (True, [_run(), _run(run_number=6, conclusion="failure")], "failure")])
def test_lo_demas_se_rechaza(en_master, runs, texto):
    assert any(texto in p for p in cr.problemas(SHA, en_master, runs))


def test_si_la_consulta_falla_no_pasa(monkeypatch, capsys):
    def falla(*a, **k):
        raise subprocess.CalledProcessError(1, a[0], stderr="sin red")
    monkeypatch.setattr(cr.subprocess, "run", falla)
    assert cr.main("v1.0.0", "x/y") == 1 and "no se pudo comprobar" in capsys.readouterr().err


def test_el_workflow_comprueba_antes_de_crear_el_borrador():
    w = yaml.safe_load((Path(__file__).resolve().parents[2] / ".github/workflows/release.yml").read_text(encoding="utf-8"))
    pasos = w["jobs"]["release"]["steps"]
    corre = [p.get("run", "") for p in pasos]
    i, j = (next(k for k, r in enumerate(corre) if t in r) for t in ("commit_release.py", "gh release create"))
    assert i < j and not any(p.get("continue-on-error") for p in pasos) and pasos[0]["with"]["fetch-depth"] == 0
    assert w["permissions"]["actions"] == "read"
