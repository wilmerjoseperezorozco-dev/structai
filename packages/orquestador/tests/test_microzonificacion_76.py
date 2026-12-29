"""#76: en una ciudad con microzonificación adoptada, el diseño avisa que el espectro nacional no es el exigido (A.2.9)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_api import avisos_microzonificacion  # noqa: E402


@pytest.mark.parametrize("datos,texto", [
    (dict(codigo_dane="11001"), "REEMPLAZA"), (dict(municipio="Medellín"), "REEMPLAZA"),
    (dict(codigo_dane="76001"), "aún no está verificada"), (dict(codigo_dane="08001"), None), ({}, None)])
def test_aviso_por_ciudad(datos, texto):
    av = avisos_microzonificacion(SimpleNamespace(**{**dict(municipio=None, departamento=None, codigo_dane=None), **datos}))
    assert (av == []) if texto is None else (len(av) == 1 and texto in av[0])
