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


# ── Índice RAG de la imagen de producción (indice_desde_ecr.py) ──────────────────────────────────────────────────────
def capa_indice(npz: bytes, sha: str) -> bytes:
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for n, d in (("indice_rag.npz", npz), ("indice_rag.manifiesto.json", json.dumps({"sha256": sha}).encode())):
            m = tarfile.TarInfo("app/apps/api/datos_indice/" + n)
            m.size = len(d)
            t.addfile(m, io.BytesIO(d))
    return b.getvalue()


def test_indice_de_la_imagen_si_el_sha_coincide(falso, tmp_path):
    import indice_desde_ecr as i

    falso[0]["sha256:b"] = capa_indice(b"npz", hashlib.sha256(b"npz").hexdigest())
    i.main(str(tmp_path / "datos"))
    assert (tmp_path / "datos" / "indice_rag.npz").read_bytes() == b"npz"
    assert (tmp_path / "datos" / "indice_rag.manifiesto.json").exists()


@pytest.mark.parametrize("contenido", ["alterado", "sin_indice"])
def test_indice_dudoso_no_escribe_nada(falso, tmp_path, monkeypatch, contenido):
    import indice_desde_ecr as i

    monkeypatch.setattr(i, "MAX_CAPA", 100)
    falso[0]["sha256:b"] = capa_indice(b"npz", "0" * 64) if contenido == "alterado" else capa("otra/cosa", b"y")
    with pytest.raises(SystemExit):
        i.main(str(tmp_path / "datos"))
    assert not (tmp_path / "datos").exists()


def test_primera_capa_demasiado_grande_se_dice_sin_romperse(falso, tmp_path, monkeypatch):
    import indice_desde_ecr as i

    monkeypatch.setattr(i, "MAX_CAPA", 0)
    monkeypatch.setattr(i, "capas", lambda: [{"digest": "sha256:a", "size": 1}])
    with pytest.raises(SystemExit, match="no trae índice"):
        i.main(str(tmp_path / "datos"))
