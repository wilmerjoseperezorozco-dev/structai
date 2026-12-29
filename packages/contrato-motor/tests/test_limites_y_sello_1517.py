"""La compuerta mira los límites del esquema (#1515) y lo aprobado no puede cambiar antes de ejecutar (#1517)."""
import sys
from pathlib import Path

import pytest
from pydantic import BaseModel, Field, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from contrato_motor.compuerta import revisar_invocacion  # noqa: E402
from contrato_motor.expediente import Preparacion, _sello, ejecutar  # noqa: E402


class _M(BaseModel):
    x: float = Field(gt=0, le=10)
    y: list[int] = Field(default=[1], min_length=1, max_length=2)
    z: float | None = Field(default=None, ge=0, lt=5)
    s: str = Field(default="a", max_length=3)


@pytest.mark.parametrize("d", [dict(x=v) for v in (-1, 0, 1e-9, 10, 10.001, 11)] + [dict(x=1, y=v) for v in ([], [1, 2], [1, 2, 3])]
                         + [dict(x=1, z=v) for v in (None, -1, 0, 4.99, 5)] + [dict(x=1, s=v) for v in ("abc", "abcd")])
def test_igual_que_pydantic_en_las_fronteras(d):
    try:
        _M(**d)
        esperado = "LISTA"
    except ValidationError:
        esperado = "RECHAZADA"
    r = revisar_invocacion(_M.model_json_schema(), d)
    assert r.estado == esperado and bool(r.fuera_de_limite) == (esperado == "RECHAZADA") and not r.tipo_invalido


class _H:
    nombre, ruta = "caudal", "/x"


def _p(args):
    return Preparacion(herramienta="caudal", estado="LISTA", argumentos=args, usados=[], faltantes=[], por_confirmar=[], asumidos=[],
                       problemas=[], sello=_sello(_H, args))


def test_un_argumento_cambiado_despues_de_aprobar_no_llega_al_motor():
    llamadas = []
    motor = lambda ruta, a: llamadas.append(a)  # noqa: E731
    p = _p({"q": 10, "capas": [{"e": 2.0}]})
    ejecutar(p, _H, motor)
    p.argumentos["capas"][0]["e"] = -20
    with pytest.raises(ValueError, match="cambiaron"):
        ejecutar(p, _H, motor)
    assert len(llamadas) == 1


def test_otra_ruta_con_el_mismo_nombre_no_sirve():
    class Otra(_H):
        ruta = "/otra"
    with pytest.raises(ValueError, match="ruta"):
        ejecutar(_p({"q": 1}), Otra, lambda *a: None)
