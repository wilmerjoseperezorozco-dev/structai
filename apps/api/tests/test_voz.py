"""Dictado (#210): formato, tamaño, cupo, silencio y fallos del proveedor. Sin red: Groq es un doble."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import voz  # noqa: E402
from auth import AuthenticatedUser  # noqa: E402

cliente = TestClient(main.app)
WEBM = b"\x1a\x45\xdf\xa3" + b"0" * 50


def tramo(texto, silencio=0.01):
    return SimpleNamespace(text=texto, no_speech_prob=silencio)


@pytest.fixture
def groq(monkeypatch):
    # Otra prueba recarga main y el límite queda registrado varias veces: cada petición contaría de más.
    monkeypatch.setattr(main.limiter, "enabled", False)
    doble = MagicMock()
    doble.crear = doble.with_options.return_value.audio.transcriptions.create
    doble.crear.return_value = SimpleNamespace(duration=4.26, segments=[tramo(" Vaciamos columnas."), tramo(" Concreto de 21 MPa.")])
    doble.liberado = []
    monkeypatch.setattr(main, "RAG_AVAILABLE", True)
    monkeypatch.setattr(main, "groq_client", doble, raising=False)
    monkeypatch.setattr(main, "get_current_user", lambda r: AuthenticatedUser(id="u1", email=None))
    monkeypatch.setattr(main, "_reservar_cupo_estricto", lambda *a: 1)
    monkeypatch.setattr(main, "liberar_cupo", lambda *a: doble.liberado.append(a))
    return doble


def enviar(datos=WEBM):
    return cliente.post("/voz/transcribir", files={"audio": ("cualquiera.txt", datos, "text/plain")})


def test_transcribe_en_espanol_y_no_devuelve_el_cupo(groq):
    r = enviar()
    assert r.status_code == 200 and r.json() == {"texto": "Vaciamos columnas. Concreto de 21 MPa.", "duracion_s": 4.3}
    k = groq.crear.call_args.kwargs
    assert k["language"] == "es" and k["file"] == ("nota.webm", WEBM) and groq.liberado == []


def test_sin_sesion_no_llega_al_proveedor():
    main.limiter.reset()
    assert enviar().status_code == 401


@pytest.mark.parametrize("datos,codigo", [(b"MZ" + b"0" * 50, 422), (b"", 422), (WEBM + b"0" * voz.MAX_BYTES, 413)], ids=["ejecutable", "vacio", "grande"])
def test_archivo_que_no_sirve(groq, datos, codigo):
    assert enviar(datos).status_code == codigo and not groq.crear.called


@pytest.mark.parametrize("datos,ext", [(b"OggS" + b"0" * 9, "ogg"), (b"0000ftypmp42", "mp4"), (b"RIFF0000WAVE", "wav"), (b"RIFF0000AVI ", None)])
def test_formato_por_los_bytes(datos, ext):
    assert voz.extension(datos) == ext


def test_el_silencio_no_se_vuelve_texto(groq):
    groq.crear.return_value = SimpleNamespace(duration=3, segments=[tramo("Gracias por ver el video.", 0.9)])
    r = enviar()
    assert r.status_code == 422 and "voz" in r.json()["detail"]


def test_cupo_agotado_o_no_verificable(groq, monkeypatch):
    monkeypatch.setattr(main, "_reservar_cupo_estricto", lambda *a: 0)
    assert enviar().status_code == 402

    def caida(*a):
        raise main.CupoNoVerificable("caída")
    monkeypatch.setattr(main, "_reservar_cupo_estricto", caida)
    assert enviar().status_code == 503 and not groq.crear.called


def test_fallo_del_proveedor_devuelve_el_cupo_y_no_filtra_el_error(groq, caplog):
    groq.crear.side_effect = RuntimeError("secreto dictado")
    r = enviar()
    assert r.status_code == 503 and groq.liberado == [("u1", "voz", 1)]
    assert "secreto" not in r.text and "secreto" not in caplog.text


def test_tiene_limite_por_minuto():
    limites = main.limiter._route_limits[f"{main.transcribir_voz.__module__}.transcribir_voz"]
    assert {str(x.limit) for x in limites} == {"6 per 1 minute"}
