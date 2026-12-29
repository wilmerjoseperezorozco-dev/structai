"""#844: el contexto de la imagen de Lambda es una lista blanca (commit + índice RAG verificado).

Prueba con un archivo centinela no versionado y uno ignorado por git: ninguno debe llegar al contexto. El índice RAG
autorizado sí llega, y solo si su sha256 coincide con su manifiesto. No usa Docker ni AWS.
  python -m pytest infra/aws/test_contexto_build.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "infra" / "aws" / "contexto_build.sh"
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash")


def _armar(destino: Path, **env) -> subprocess.CompletedProcess:
    import os
    entorno = {**os.environ, "PY": sys.executable, "PYTHONIOENCODING": "utf-8", **env}
    return subprocess.run([BASH, SCRIPT.as_posix(), destino.as_posix()], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=entorno, cwd=RAIZ)


def _versionados() -> set[str]:
    r = subprocess.run(["git", "ls-tree", "-r", "-z", "--name-only", "HEAD"], capture_output=True, cwd=RAIZ, check=True)
    return {n.decode("utf-8") for n in r.stdout.split(b"\0") if n}


@pytest.fixture
def centinelas():
    """Un archivo no versionado y uno ignorado (.env), creados en el checkout y borrados al terminar."""
    rutas = [RAIZ / "zz_centinela_844_no_versionado.txt", RAIZ / "apps" / "api" / "zz_centinela_844.env"]
    for r in rutas:
        assert not r.exists(), f"ya existe {r}: no se toca"
        r.write_text("centinela #844", encoding="utf-8")
    yield rutas
    for r in rutas:
        r.unlink(missing_ok=True)


def _indice_falso(carpeta: Path, *, sha_correcto: bool = True) -> None:
    carpeta.mkdir(parents=True)
    datos = b"indice de prueba #844"
    (carpeta / "indice_rag.npz").write_bytes(datos)
    sha = hashlib.sha256(datos).hexdigest() if sha_correcto else "0" * 64
    (carpeta / "indice_rag.manifiesto.json").write_text(json.dumps({"sha256": sha}), encoding="utf-8")


def test_contexto_es_exactamente_el_commit_sin_indice(tmp_path, centinelas):
    destino = tmp_path / "ctx"
    destino.mkdir()
    r = _armar(destino, INDICE_DIR=(tmp_path / "no_existe").as_posix())
    assert r.returncode == 0, r.stderr
    archivos = {p.relative_to(destino).as_posix() for p in destino.rglob("*") if p.is_file()}
    assert archivos == _versionados()
    assert "zz_centinela_844_no_versionado.txt" not in archivos
    assert "apps/api/zz_centinela_844.env" not in archivos
    assert "apps/api/Dockerfile.lambda" in archivos


def test_indice_autorizado_entra_y_nada_mas(tmp_path, centinelas):
    _indice_falso(tmp_path / "indice")
    destino = tmp_path / "ctx"
    destino.mkdir()
    r = _armar(destino, INDICE_DIR=(tmp_path / "indice").as_posix())
    assert r.returncode == 0, r.stderr
    archivos = {p.relative_to(destino).as_posix() for p in destino.rglob("*") if p.is_file()}
    extra = archivos - _versionados()
    assert extra == {"apps/api/datos_indice/indice_rag.npz", "apps/api/datos_indice/indice_rag.manifiesto.json"}
    assert hashlib.sha256(b"indice de prueba #844").hexdigest() in r.stdout


def test_indice_con_hash_incorrecto_detiene(tmp_path):
    _indice_falso(tmp_path / "indice", sha_correcto=False)
    destino = tmp_path / "ctx"
    destino.mkdir()
    r = _armar(destino, INDICE_DIR=(tmp_path / "indice").as_posix())
    assert r.returncode != 0
    assert "no coincide" in r.stderr


def test_indice_sin_manifiesto_detiene(tmp_path):
    (tmp_path / "indice").mkdir()
    (tmp_path / "indice" / "indice_rag.npz").write_bytes(b"x")
    destino = tmp_path / "ctx"
    destino.mkdir()
    r = _armar(destino, INDICE_DIR=(tmp_path / "indice").as_posix())
    assert r.returncode != 0 and "sin manifiesto" in r.stderr


def test_destino_no_vacio_detiene(tmp_path):
    (tmp_path / "algo.txt").write_text("x", encoding="utf-8")
    r = _armar(tmp_path)
    assert r.returncode != 0 and "vacía" in r.stderr


# ── #1345: desplegar sin índice lo deja fuera de la imagen, no lo borra del equipo ──────────────────────────────────
def test_sin_indice_lo_omite_y_conserva_el_archivo_local(tmp_path):
    _indice_falso(tmp_path / "indice")
    antes = {p.name: p.read_bytes() for p in (tmp_path / "indice").iterdir()}
    destino = tmp_path / "ctx"
    destino.mkdir()
    r = _armar(destino, INDICE_DIR=(tmp_path / "indice").as_posix(), SIN_INDICE_RAG="1")
    assert r.returncode == 0, r.stderr
    assert "omitido" in r.stdout and not (destino / "apps/api/datos_indice/indice_rag.npz").exists()
    assert {p.name: p.read_bytes() for p in (tmp_path / "indice").iterdir()} == antes


def test_el_despliegue_no_borra_el_indice_local():
    texto = (RAIZ / "infra" / "aws" / "desplegar.sh").read_text(encoding="utf-8")
    assert [l for l in texto.splitlines() if "rm " in l and "INDICE" in l] == []
