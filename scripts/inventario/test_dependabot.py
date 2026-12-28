"""#1375: todo manifiesto Python con dependencias está en dependabot.yml o excluido con motivo."""
import re
import tomllib
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
CONFIG = RAIZ / ".github" / "dependabot.yml"


def _con_dependencias():
    """Carpetas de packages/ cuyo requirements*.txt o pyproject.toml declara al menos una dependencia."""
    carpetas = set()
    for f in (RAIZ / "packages").glob("*/requirements*.txt"):
        if any(linea.split("#")[0].strip() for linea in f.read_text(encoding="utf-8").splitlines()):
            carpetas.add(f.parent)
    for f in (RAIZ / "packages").glob("*/pyproject.toml"):
        if tomllib.loads(f.read_text(encoding="utf-8")).get("project", {}).get("dependencies"):
            carpetas.add(f.parent)
    return {"/" + c.relative_to(RAIZ).as_posix() for c in carpetas}


def _configuradas():
    rutas = []
    for u in yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["updates"]:
        if u["package-ecosystem"] == "pip":
            rutas += u.get("directories", []) + ([u["directory"]] if "directory" in u else [])
    return rutas


def test_cada_manifiesto_esta_cubierto_o_excluido_con_motivo():
    rutas, excluidas = _configuradas(), dict(re.findall(r"# excluido: (\S+) — (.+)", CONFIG.read_text(encoding="utf-8")))
    assert len(rutas) == len(set(rutas)) and not set(rutas) & set(excluidas)
    assert all(motivo.strip() for motivo in excluidas.values())
    assert {r for r in rutas if r.startswith("/packages/")} | set(excluidas) == _con_dependencias()
    assert "/apps/api" in rutas


def test_lo_cubierto_tiene_suite_en_ci():
    ci = (RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    matriz = {p.strip() for p in re.search(r"paquete:\s*\[([^\]]+)\]", ci).group(1).split(",")}
    assert {r.split("/")[-1] for r in _configuradas() if r.startswith("/packages/")} <= matriz
