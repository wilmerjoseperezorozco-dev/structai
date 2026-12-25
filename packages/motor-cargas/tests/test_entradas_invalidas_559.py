"""Un booleano no es una magnitud (#699)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pydantic import ValidationError  # noqa: E402
from src import solicitudes as s  # noqa: E402

MALOS = [True, False, float("nan"), float("inf"), "150"]


@pytest.mark.parametrize("v", MALOS)
def test_una_magnitud_mal_tipada_se_rechaza(v):
    with pytest.raises(ValidationError):
        s.LosaMaciza(tipo="maciza", espesor_mm=v)


def test_un_entero_sigue_valiendo_como_magnitud():
    assert s.LosaMaciza(tipo="maciza", espesor_mm=150).espesor_mm == 150.0


def test_ningun_campo_numerico_de_entrada_acepta_booleanos():
    from pydantic import BaseModel
    malos = []
    for c in vars(s).values():
        if isinstance(c, type) and issubclass(c, BaseModel):
            for n, f in c.model_fields.items():
                if f.annotation in (int, float) or any(a in (int, float) for a in getattr(f.annotation, "__args__", ())):
                    if "Strict" not in repr(f):
                        malos.append(f"{c.__name__}.{n}")
    assert malos == []
