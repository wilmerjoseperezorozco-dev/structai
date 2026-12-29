"""Raíces configurables (#1350) y vigencia normativa (#1351). Sin Qdrant, red ni carpetas del usuario."""
import ast
import importlib
import os
import re
import sys
from pathlib import Path

import pytest

PAQUETE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", autouse=True)
def _ruta():
    sys.path.insert(0, str(PAQUETE))
    yield
    sys.path.remove(str(PAQUETE))
    for m in [m for m in sys.modules if m == "src" or m.startswith("src.")]:
        del sys.modules[m]


@pytest.fixture
def projects():
    return importlib.import_module("src.ingest.projects")


@pytest.fixture
def raices(tmp_path, monkeypatch):
    for r, p in (("a", "uno"), ("b", "dos")):
        (tmp_path / r / p).mkdir(parents=True)
        (tmp_path / r / p / "pyproject.toml").write_text("x", encoding="utf-8")
    a, b, falta = tmp_path / "a", tmp_path / "b", tmp_path / "no_existe"
    monkeypatch.setenv("BIM_PROJECT_ROOTS", os.pathsep.join(map(str, (a, falta, b, a))))
    return a, b, falta


def test_varias_raices_sin_repetir_y_en_orden(projects, raices):
    a, b, falta = raices
    assert projects.scan_roots() == [a, falta, b]
    assert sorted(p.name for p in projects.discover_projects()) == ["dos", "uno"]


def test_sin_configurar_usa_la_carpeta_del_usuario(projects, monkeypatch):
    for valor in (None, "", " " + os.pathsep):
        monkeypatch.delenv("BIM_PROJECT_ROOTS", raising=False)
        if valor is not None:
            monkeypatch.setenv("BIM_PROJECT_ROOTS", valor)
        assert projects.scan_roots() == [Path.home() / ".claude" / "projects"]


def test_la_herramienta_avisa_que_raiz_falta(raices):
    filas = importlib.import_module("src.mcp.tools.files").listar_proyectos()
    assert [f["aviso"] for f in filas if "aviso" in f] == [f"Raíz no disponible: {raices[2]}. Revise BIM_PROJECT_ROOTS."]
    assert {f["nombre"] for f in filas if "nombre" in f} == {"uno", "dos"}


def test_ninguna_ruta_personal_en_el_codigo():
    for f in [*PAQUETE.glob("src/**/*.py"), *PAQUETE.glob("scripts/**/*.py")]:
        assert not re.search(r"[A-Z]:[\\/]+Users[\\/]", f.read_text(encoding="utf-8")), f


def test_lo_que_se_importa_entre_modulos_del_paquete_existe():
    """El planificador importaba SCAN_ROOTS de un módulo que no lo define y moría en el primer ciclo."""
    faltan = []
    for f in PAQUETE.glob("src/**/*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not (isinstance(n, ast.ImportFrom) and n.level and n.module):
                continue
            destino = f.parents[n.level - 1].joinpath(*n.module.split("."))
            origen = destino.with_suffix(".py") if destino.with_suffix(".py").is_file() else destino / "__init__.py"
            texto = origen.read_text(encoding="utf-8")
            faltan += [f"{f.name}: {n.module}.{a.name}" for a in n.names
                       if not re.search(rf"\b{re.escape(a.name)}\b", texto) and not (destino / f"{a.name}.py").is_file()]
    assert faltan == []


@pytest.mark.parametrize("payload, texto", [
    ({"norm_type": "RAS"}, "desconocida"),
    ({"norm_type": "RAS", "norm_act": "Resolución 0330"}, "desconocida"),
    ({"norm_type": "RAS", "norm_act": "Resolución 0330", "norm_year": 2017}, "sin comprobar: Resolución 0330 de 2017"),
    ({"norm_type": "RAS", "title": "RAS 2000 Título B"}, "no vigente"),
    ({"norm_type": "RAS", "norm_act": "Resolución 1096", "norm_year": 2000}, "no vigente"),
])
def test_la_vigencia_no_se_afirma_sin_respaldo(payload, texto):
    v = importlib.import_module("src.normativa").estado_normativo(payload)["vigencia"]
    assert v.startswith(texto) and not v.startswith("vigente")


def test_el_servidor_no_anuncia_el_marco_derogado():
    for f in ("src/mcp/server.py", "src/qdrant/collections.py", "src/mcp/tools/search.py"):
        assert "RAS 2000" not in (PAQUETE / f).read_text(encoding="utf-8")
