"""Respaldo del adaptador de Lambda: AWS simulado, sin red."""

import hashlib
import io
import json
import os
import re
import sys
import tarfile

import pytest

sys.path.insert(0, os.path.dirname(__file__))
import adaptador_desde_ecr as a

RAIZ = os.path.join(os.path.dirname(__file__), "..", "..")
BINARIO = b"binario de prueba"


def capa(nombre: str, datos: bytes) -> bytes:
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        m = tarfile.TarInfo(nombre)
        m.size = len(datos)
        t.addfile(m, io.BytesIO(datos))
    return b.getvalue()


@pytest.fixture
def falso(monkeypatch):
    """AWS de mentira con tres capas: una ajena, la del adaptador y una enorme que no debe bajarse."""
    capas = {"sha256:a": capa("etc/x", b"x"), "sha256:b": capa(a.RUTA, BINARIO), "sha256:c": b""}
    tam = {"sha256:a": 10, "sha256:b": 20, "sha256:c": a.MAX_CAPA + 1}
    bajadas = []

    def aws(*args):
        if args[0] == "lambda":
            return json.dumps("1.dkr.ecr.us-east-2.amazonaws.com/structai-api@sha256:f00")
        if args[1] == "batch-get-image":
            assert "imageDigest=sha256:f00" in args
            manifiesto = {"layers": [{"digest": d, "size": tam[d]} for d in ("sha256:c", "sha256:b", "sha256:a")]}
            return json.dumps({"images": [{"imageManifest": json.dumps(manifiesto)}]})
        return json.dumps({"downloadUrl": args[-1]})

    def bajar(url):
        bajadas.append(url)
        return capas[url]

    monkeypatch.setenv("REPO_ECR", "structai-api")
    monkeypatch.setenv("FUNCION", "structai-api")
    monkeypatch.setattr(a, "aws", aws)
    monkeypatch.setattr(a, "bajar", bajar)
    return capas, bajadas


def test_escribe_el_binario_si_la_huella_coincide(falso, monkeypatch, tmp_path):
    monkeypatch.setattr(a, "SHA256", hashlib.sha256(BINARIO).hexdigest())
    a.main(str(tmp_path))
    assert (tmp_path / "lambda-adapter").read_bytes() == BINARIO
    assert falso[1] == ["sha256:a", "sha256:b"]


def test_huella_distinta_no_se_usa(falso, tmp_path):
    with pytest.raises(SystemExit, match="no es el oficial"):
        a.main(str(tmp_path))
    assert not list(tmp_path.iterdir())


def test_sin_adaptador_en_la_imagen(falso, tmp_path):
    falso[0]["sha256:b"] = capa("otra/cosa", b"y")
    with pytest.raises(SystemExit, match="no contiene"):
        a.main(str(tmp_path))
    assert "sha256:c" not in falso[1]


def test_la_version_es_la_del_dockerfile():
    with open(os.path.join(RAIZ, "apps", "api", "Dockerfile.lambda"), encoding="utf-8") as f:
        assert re.search(r"aws-lambda-adapter:(\S+)", f.read()).group(1) == a.VERSION
