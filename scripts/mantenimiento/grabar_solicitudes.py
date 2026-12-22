"""Graba solicitudes válidas para los endpoints de cálculo que aún no tienen una (#1341).

Plugin de pytest: mira los POST que las pruebas de la API hacen con respuesta 200 y agrega a
`apps/api/tests/datos/solicitudes_validas.json` la más corta de cada endpoint nuevo. No cambia las que ya están. Desde apps/api:

    PYTHONPATH=../../scripts/mantenimiento python -m pytest -p grabar_solicitudes tests/test_router_X.py

Si ninguna prueba envía una solicitud válida, se escribe a mano en ese archivo. Revise el diff: son datos de prueba, sin secretos.
"""
from __future__ import annotations

import json
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parents[2] / "apps" / "api" / "tests" / "datos" / "solicitudes_validas.json"
_vistos: dict[str, dict] = {}


def escribir(datos: dict[str, list[dict]], archivo: Path = ARCHIVO) -> None:
    filas = (json.dumps(p) + ": [\n" + ",\n".join("  " + json.dumps(b, ensure_ascii=False, sort_keys=True) for b in v) + "\n]"
             for p, v in sorted(datos.items()))
    archivo.write_text("{\n" + ",\n".join(filas) + "\n}\n", encoding="utf-8", newline="\n")


def pytest_configure(config):
    from starlette.testclient import TestClient
    original = TestClient.request

    def request(self, method, url, **kw):
        r = original(self, method, url, **kw)
        cuerpo = kw.get("json")
        if str(method).upper() == "POST" and r.status_code == 200 and isinstance(cuerpo, dict):
            previo = _vistos.get(str(url))
            if previo is None or len(json.dumps(cuerpo)) < len(json.dumps(previo)):
                _vistos[str(url)] = cuerpo
        return r
    TestClient.request = request


def pytest_sessionfinish(session):
    import sys
    sys.path.insert(0, str(ARCHIVO.parents[1]))
    from test_robustez_entradas import CASOS
    datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    nuevos = {c[0]: [_vistos[c[0]]] for c in CASOS if c[0] not in datos and c[0] in _vistos}
    if nuevos:
        escribir({**datos, **nuevos})
    print(f"\nsolicitudes válidas agregadas: {sorted(nuevos)}")
