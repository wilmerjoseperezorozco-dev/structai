"""El edificio 3D de la portada (#210) es lo que responde hoy el motor, no una copia vieja."""
import importlib.util
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

RAIZ = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("edificio_portada", RAIZ / "scripts" / "web" / "edificio_portada.py")
ep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ep)


def test_el_archivo_de_la_portada_esta_al_dia():
    malas = ep.diferencias(json.loads(ep.SALIDA.read_text(encoding="utf-8")), ep.generar())
    assert not malas, "Corra `python scripts/web/edificio_portada.py`:\n" + "\n".join(malas[:10])


def test_la_comparacion_detecta_un_cambio():
    assert ep.diferencias({"a": [1.0, 2.0]}, {"a": [1.0, 2.1]}) and not ep.diferencias({"a": 1.0}, {"a": 1.0001})
    assert ep.diferencias({"a": 1}, {}) and ep.diferencias([1], [1, 2])
