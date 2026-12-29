"""#1224: `true` en un campo numérico se convertía en 1 y daba un resultado con apariencia válida."""
import inspect
import os
import sys
import typing

import pytest
from pydantic import BaseModel, ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import schemas, schemas_hidraulica_avanzada, schemas_saneamiento, schemas_tarifario  # noqa: E402

SOLICITUDES = sorted({c for m in (schemas, schemas_hidraulica_avanzada, schemas_saneamiento, schemas_tarifario)
                      for c in vars(m).values()
                      if inspect.isclass(c) and issubclass(c, BaseModel) and c.__name__.endswith("Request")},
                     key=lambda c: c.__name__)
CASOS = [(c, n) for c in SOLICITUDES for n, f in c.model_fields.items()
         if {int, float} & set(typing.get_args(f.annotation) or (f.annotation,))]


def test_hay_solicitudes_que_revisar():
    assert len(SOLICITUDES) >= 10 and len(CASOS) >= 50


@pytest.mark.parametrize("clase,campo", CASOS, ids=lambda x: getattr(x, "__name__", x))
def test_un_booleano_no_entra_como_numero(clase, campo):
    with pytest.raises(ValidationError, match="verdadero/falso"):
        clase(**{campo: True})


def test_un_campo_logico_si_admite_booleano():
    assert schemas.VerificacionRes0330Request(suds_viable=False).suds_viable is False


def test_poblacion_normal_sigue_entrando():
    r = schemas.PoblacionRequest(poblacion_censal=12000, anio_censo=2018, anio_diseno=2045, nivel_complejidad="medio")
    assert r.poblacion_censal == 12000
