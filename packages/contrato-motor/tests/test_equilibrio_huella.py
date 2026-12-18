"""#1245 equilibrio global y #1246 huella canónica, contra cálculo a mano."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from contrato_motor.equilibrio import equilibrio_2d  # noqa: E402
from contrato_motor.huella import cuerpo_canonico, huella  # noqa: E402


def test_viga_simple_cierra():
    """Viga de 6 m con 10 kN/m: resultante −60 kN en x = 3; reacciones 30 + 30 kN."""
    e = equilibrio_2d([(3.0, 0.0, 0.0, -60.0, 0.0)], [(0.0, 0.0, 0.0, 30.0, 0.0), (6.0, 0.0, 0.0, 30.0, 0.0)])
    assert e.cierra and e.suma_fy_kn == pytest.approx(0) and e.suma_m_knm == pytest.approx(0)


def test_reaccion_mal_repartida_no_cierra():
    """ΣFy = 0 pero ΣM = 6·40 − 3·60 = 60 kN·m: el chequeo de momento lo detecta aunque la suma vertical cierre."""
    e = equilibrio_2d([(3.0, 0.0, 0.0, -60.0, 0.0)], [(0.0, 0.0, 0.0, 20.0, 0.0), (6.0, 0.0, 0.0, 40.0, 0.0)])
    assert e.suma_fy_kn == pytest.approx(0) and e.suma_m_knm == pytest.approx(60.0) and not e.cierra


def test_voladizo_con_momento_de_empotramiento():
    """Voladizo de 2 m con 5 kN en la punta: R = 5 kN y M = +10 kN·m en el empotramiento (antihorario)."""
    e = equilibrio_2d([(2.0, 0.0, 0.0, -5.0, 0.0)], [(0.0, 0.0, 0.0, 5.0, 10.0)])
    assert e.cierra


def test_huella_no_depende_del_orden_ni_del_espaciado_ni_de_v1():
    a = huella("post", "/v1/analisis/portico", "1.16.0", b'{"b": 1, "a": [1, 2]}')
    b = huella("POST", "/analisis/portico", "1.16.0", b'{"a":[1,2],"b":1}')
    assert a == b and a.startswith("sha256:")
    assert huella("POST", "/analisis/portico", "1.16.1", b'{"a":[1,2],"b":1}') != a     # otra versión, otra huella
    assert huella("POST", "/analisis/portico", "1.16.0", b'{"a":[1,2],"b":2}') != a     # otro dato, otra huella
    assert cuerpo_canonico(b"no es json") == b"no es json"
