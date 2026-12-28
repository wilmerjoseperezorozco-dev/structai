"""Invariantes de seguridad del workflow «Desplegar» (#1202): si alguien los afloja, el CI falla."""
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
WF = yaml.safe_load((RAIZ / ".github/workflows/desplegar.yml").read_text(encoding="utf-8"))
TEXTO = (RAIZ / ".github/workflows/desplegar.yml").read_text(encoding="utf-8")
JOB = WF["jobs"]["desplegar"]


def test_solo_a_mano_y_solo_master():
    disparadores = WF[True] if True in WF else WF["on"]          # PyYAML lee la clave `on` como True
    assert set(disparadores) == {"workflow_dispatch"}
    assert JOB["if"] == "github.ref == 'refs/heads/master'"


def test_corre_en_el_environment_con_aprobacion():
    assert JOB["environment"] == "produccion"                    # la condición `sub` del rol exige este nombre


def test_permisos_minimos():
    assert WF["permissions"] == {"contents": "read"}
    assert JOB["permissions"] == {"contents": "read", "actions": "read", "id-token": "write"}


def test_sin_claves_de_aws_ni_acciones_de_terceros_para_aws():
    assert "AWS_ACCESS_KEY_ID: ${{ secrets" not in TEXTO and "aws-actions/" not in TEXTO
    usos = [p["uses"] for p in JOB["steps"] if "uses" in p]
    assert all(u.startswith("actions/") for u in usos), usos


def test_exige_ci_verde_y_usa_el_script_de_siempre():
    nombres = [p.get("name", "") for p in JOB["steps"]]
    assert any("CI de este commit" in n for n in nombres)
    assert "bash infra/aws/desplegar.sh" in TEXTO
    assert JOB["defaults"]["run"]["shell"] == "bash"            # pipefail: el `| tee` no oculta un fallo


def test_un_solo_despliegue_a_la_vez():
    assert WF["concurrency"] == {"group": "desplegar-produccion", "cancel-in-progress": False}


def test_dependencias_fijadas_como_la_api():
    req = (RAIZ / "apps/api/requirements.txt").read_text(encoding="utf-8").lower()
    for paquete in ("httpx==", "python-dotenv==", "numpy==", "snowballstemmer=="):
        assert paquete in req, paquete                         # el índice RAG importa snowballstemmer
    assert "apps/api/requirements.txt" in TEXTO and "snowballstemmer" in TEXTO


def test_la_imagen_no_lleva_herramientas_de_prueba():
    """#1384: pruebas y carga van en requirements-dev.txt; los Dockerfile instalan solo requirements.txt."""
    lineas = [x.split("#")[0].strip().lower() for x in (RAIZ / "apps/api/requirements.txt").read_text(encoding="utf-8").splitlines()]
    assert not [x for x in lineas if x.startswith(("pytest", "locust", "-r"))]
    for nombre in ("Dockerfile", "Dockerfile.lambda"):
        assert "requirements-dev" not in (RAIZ / "apps/api" / nombre).read_text(encoding="utf-8"), nombre
