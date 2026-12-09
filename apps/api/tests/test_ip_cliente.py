"""IP real para el rate limit detrás del proxy de producción: AWS Lambda y, antes, Cloud Run (#403, #664)."""
import pytest
from starlette.requests import Request

import ip_cliente as mod


def _req(xff: str | None = None, conexion: str = "169.254.1.1") -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff is not None else []
    return Request({"type": "http", "headers": headers, "client": (conexion, 1234)})


@pytest.fixture
def cloud_run(monkeypatch):
    monkeypatch.delenv("XFF_SALTOS_CONFIABLES", raising=False)
    monkeypatch.setenv("K_SERVICE", "structai-api")


def test_cloud_run_usa_la_ultima_entrada(cloud_run):
    assert mod.ip_cliente(_req("203.0.113.7")) == "203.0.113.7"


def test_ip_inventada_por_el_cliente_no_cambia_la_clave(cloud_run):
    real = "203.0.113.7"
    claves = {mod.ip_cliente(_req(f"{falsa}, {real}")) for falsa in ("1.1.1.1", "8.8.8.8", "10.0.0.1, 9.9.9.9")}
    assert claves == {real}


def test_dos_saltos_toma_la_penultima(monkeypatch):
    monkeypatch.setenv("XFF_SALTOS_CONFIABLES", "2")  # p. ej. balanceador + Cloud Run
    assert mod.ip_cliente(_req("1.1.1.1, 203.0.113.7, 35.191.0.1")) == "203.0.113.7"


def test_lambda_sin_variable_toma_la_ultima_entrada(monkeypatch):
    """#664: la Function URL de AWS deja en X-Forwarded-For solo la IP real del cliente (verificado en producción el
    2026-12-09 con un encabezado falsificado: 1 entrada). Lambda define AWS_LAMBDA_FUNCTION_NAME sola, así que sin
    XFF_SALTOS_CONFIABLES igual se usa esa IP y no la 127.0.0.1 del adaptador, que juntaría a todos los anónimos."""
    monkeypatch.delenv("XFF_SALTOS_CONFIABLES", raising=False)
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "structai-api")
    assert mod.ip_cliente(_req("203.0.113.7", conexion="127.0.0.1")) == "203.0.113.7"


def test_fuera_de_cloud_run_ignora_el_encabezado(monkeypatch):
    monkeypatch.delenv("XFF_SALTOS_CONFIABLES", raising=False)
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)
    assert mod.ip_cliente(_req("1.1.1.1", conexion="127.0.0.1")) == "127.0.0.1"


def test_sin_encabezado_usa_la_conexion(cloud_run):
    assert mod.ip_cliente(_req(None, conexion="198.51.100.4")) == "198.51.100.4"


@pytest.mark.parametrize("xff", ["", " , ", "no-es-una-ip", "203.0.113.7, basura"])
def test_encabezado_invalido_cae_a_la_conexion(cloud_run, xff):
    assert mod.ip_cliente(_req(xff, conexion="198.51.100.4")) == "198.51.100.4"


def test_menos_entradas_que_saltos_no_confia(monkeypatch):
    monkeypatch.setenv("XFF_SALTOS_CONFIABLES", "2")
    assert mod.ip_cliente(_req("203.0.113.7", conexion="198.51.100.4")) == "198.51.100.4"


def test_ipv6(cloud_run):
    assert mod.ip_cliente(_req("1.1.1.1, 2001:db8::5")) == "2001:db8::5"


@pytest.mark.parametrize("valor,esperado", [("0", 0), ("3", 3), ("-1", 0), ("x", 0)])
def test_valor_de_la_variable(monkeypatch, valor, esperado):
    monkeypatch.setenv("XFF_SALTOS_CONFIABLES", valor)
    assert mod.saltos_confiables() == esperado


def test_log_no_registra_ips(cloud_run, caplog, monkeypatch):
    monkeypatch.setattr(mod, "_forma_registrada", False)
    with caplog.at_level("INFO", logger="structai.ip_cliente"):
        mod.ip_cliente(_req("1.1.1.1, 203.0.113.7"))
    texto = " ".join(r.getMessage() for r in caplog.records)
    assert "2 entradas" in texto and "203.0.113.7" not in texto and "1.1.1.1" not in texto
