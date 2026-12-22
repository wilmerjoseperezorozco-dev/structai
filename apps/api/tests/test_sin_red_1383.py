"""#1383: el bloqueo de red de la suite de Dependabot bloquea de verdad."""
import os
import socket

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("STRUCTAI_SIN_RED") != "1", reason="solo con STRUCTAI_SIN_RED=1")


def test_una_conexion_externa_falla_y_una_local_no():
    with pytest.raises(OSError, match="STRUCTAI_SIN_RED"):
        socket.create_connection(("api.groq.com", 443), timeout=1)
    with pytest.raises(OSError, match="STRUCTAI_SIN_RED"):
        socket.socket().connect(("8.8.8.8", 53))
    with socket.socket() as servidor:
        servidor.bind(("127.0.0.1", 0))
        servidor.listen()
        socket.create_connection(servidor.getsockname(), timeout=2).close()


def test_no_hay_credenciales_reales_en_el_entorno():
    assert os.environ["SUPABASE_URL"].endswith(".invalid")
    assert {os.environ.get(k) for k in ("SUPABASE_SERVICE_KEY", "GROQ_API_KEY")} == {"sin-secretos"}
