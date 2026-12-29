"""
Cada ejemplo de examples/ (#358) se ejecuta contra la app y debe dar la salida
esperada dentro de su tolerancia. La salida esperada viene de una referencia
independiente (ejemplo publicado o cálculo a mano escrito en el archivo), nunca
de la salida del código (docs/PROTOCOLO_CALIDAD.md, R4).

Sin red ni escrituras: se apaga el cliente de Supabase de main.py.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[1]
RAIZ = API_DIR.parents[1]
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(RAIZ / "examples"))
os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")

import main as main_module  # noqa: E402
from auth import AuthenticatedUser, get_current_user  # noqa: E402
from comparar import comparar, ejemplos, leer  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from rate_limit import limiter  # noqa: E402

EJEMPLOS = ejemplos()


@pytest.fixture(scope="module")
def cliente():
    limiter.enabled = False
    sb = main_module._uso_sb
    main_module._uso_sb = None
    main_module.app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-ejemplos", email=None)
    try:
        yield TestClient(main_module.app)
    finally:
        main_module.app.dependency_overrides.pop(get_current_user, None)
        main_module._uso_sb = sb
        limiter.enabled = True


def test_hay_ejemplos():
    assert len(EJEMPLOS) >= 4


@pytest.mark.parametrize("carpeta", EJEMPLOS, ids=[p.name for p in EJEMPLOS])
def test_ejemplo_da_la_salida_esperada(cliente, carpeta):
    entrada, esperado = leer(carpeta)
    assert esperado.get("fuente"), "cada ejemplo cita su referencia"
    assert all(v.get("calculo") for v in esperado["valores"]), "cada valor esperado dice de dónde sale"
    assert (carpeta / "README.md").exists()
    r = cliente.post(entrada["endpoint"], json=entrada["cuerpo"])
    assert r.status_code == 200, r.text
    fallos = comparar(r.json(), esperado)
    assert not fallos, "\n".join(fallos)
