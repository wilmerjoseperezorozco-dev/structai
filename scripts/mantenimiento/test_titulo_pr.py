import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import titulo_pr as t  # noqa: E402


@pytest.mark.parametrize("titulo", [
    "feat(api): esquema de salida en los 20 endpoints de Vías (#356)",
    "fix: rate limit por la IP real",
    "research(licuacion): v2 medida contra NGL",
    "feat(api)!: /v1 como única ruta",
    "docs(readme): portada",
])
def test_titulos_validos(titulo):
    assert t.problemas(titulo) == []


@pytest.mark.parametrize("titulo,parte", [
    ("E0b (#397): precios unitarios", "forma"),
    ("Actualizar README", "forma"),
    ("feat:sin espacio", "forma"),
    ("feat(): vacío", "forma"),
    ("Feat: mayúscula", "forma"),
    ("wip(api): algo", "no es válido"),
    ("feat: " + "x" * 130, "máximo"),
])
def test_titulos_invalidos(titulo, parte):
    assert any(parte in p for p in t.problemas(titulo))


def test_main_lee_variable_de_entorno(monkeypatch):
    monkeypatch.setenv("TITULO_PR", "fix: algo")
    assert t.main([]) == 0
    monkeypatch.setenv("TITULO_PR", "algo")
    assert t.main([]) == 1
