"""Las llamadas reales del despliegue deben cuadrar con los motores (se prueban aquí en proceso, sin red)."""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "apps" / "api"))
sys.path.insert(0, str(RAIZ / "packages" / "structai"))
sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import llamadas_reales as lr  # noqa: E402
from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers import aquai, concreto, geotecnia, licuacion, redes  # noqa: E402


@pytest.fixture()
def en_proceso(monkeypatch):
    limiter.reset()
    app = FastAPI()
    for r in (concreto, redes, geotecnia, licuacion, aquai):
        app.include_router(r.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    c = TestClient(app)

    def _post(url, ruta, cuerpo, token):
        r = c.post(ruta, json=cuerpo)
        assert r.status_code == 200, r.text
        return r.json()
    monkeypatch.setattr(lr, "_post", _post)


@pytest.mark.parametrize("motor", sorted(lr.MOTORES))
def test_calculo_a_mano_coincide_con_el_motor(en_proceso, motor):
    assert lr.MOTORES[motor]("", "x")


def test_sin_token_dice_que_no_verifico(monkeypatch, capsys):
    monkeypatch.delenv("TOKEN_PRUEBA", raising=False)
    monkeypatch.setattr(sys, "argv", ["x", "https://ejemplo"])
    assert lr.main() == lr.SIN_VERIFICAR == 3 and "NO queda verificada" in capsys.readouterr().out


def _main_con(monkeypatch, *errores):
    """main() con motores de mentira: cada error se lanza en uno; None es una llamada correcta."""
    def motor(e):
        def f(url, token):
            if e:
                raise e
            return "bien"
        return f
    monkeypatch.setenv("TOKEN_PRUEBA", "x")
    monkeypatch.setattr(sys, "argv", ["x", "https://ejemplo"])
    monkeypatch.setattr(lr, "MOTORES", {f"m{i}": motor(e) for i, e in enumerate(errores)})
    return lr.main()


def test_codigos_de_salida_1060(monkeypatch, capsys):
    assert _main_con(monkeypatch, None, None) == 0
    assert _main_con(monkeypatch, None, lr.TokenRechazado("HTTP 401")) == lr.SIN_VERIFICAR
    assert _main_con(monkeypatch, lr.TokenRechazado("HTTP 401"), AssertionError("0.9 ≠ 1.0")) == 1   # una discrepancia manda


def test_el_despliegue_no_dice_ok_si_un_calculo_no_coincide_1060(tmp_path):
    """Corre el bloque final de desplegar.sh con un verificador que devuelve 0, 3 y 1."""
    import shutil
    import subprocess
    bash = shutil.which("bash")
    if os.name == "nt" or not bash:
        pytest.skip("necesita bash de Linux")
    texto = (RAIZ / "infra" / "aws" / "desplegar.sh").read_text(encoding="utf-8")
    bloque = texto[texto.index("REAL=0;"):]
    falso = tmp_path / "py"
    falso.write_text("#!/bin/sh\nexit $CODIGO\n")
    falso.chmod(0o755)
    esperado = {0: (0, "llamadas reales correctas"), 3: (0, "SIN VERIFICAR"), 1: (1, "X abc")}
    for codigo, (salida, frase) in esperado.items():
        r = subprocess.run([bash, "-euo", "pipefail", "-c", bloque], capture_output=True, text=True, env={
            **os.environ, "CODIGO": str(codigo), "PY": str(falso), "SHA": "abc", "DIGEST": "d", "URL_API": "u", "AWS": "aws",
            "REGION": "r", "FUNCION": "f", "ANTERIOR": "a"})
        assert r.returncode == salida and frase in r.stdout and "Para revertir" in r.stdout, (codigo, r.stdout, r.stderr)
        assert ("OK" in r.stdout) == (codigo != 1)
