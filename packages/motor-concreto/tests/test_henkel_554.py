"""#554 F3b: Henkel (1971) según la FHWA GEC 4. Criterios H1–H3 preregistrados en #554."""
import math

import pytest

from src.pantalla_multinivel import (KA_TRANSICION, envolvente_arcilla_blanda, envolvente_arcilla_blanda_gec4, ka_gec4,
                                     ka_henkel)

G = 17.0


@pytest.mark.parametrize("h,su,sub,d", [(10.0, 25.0, 25.0, 3.0), (8.0, 20.0, 30.0, 8.0), (12.0, 30.0, 18.0, 1.5)])
def test_h1_ecuacion_12_a_mano(h, su, sub, d):
    esperado = 1 - 4 * su / (G * h) + 2 * math.sqrt(2) * d / h * (1 - 5.14 * sub / (G * h))
    assert ka_henkel(h, G, su, sub, d) == pytest.approx(esperado, rel=1e-12)


@pytest.mark.parametrize("ns,dh,leido", [(6.0, 0.1, 0.37), (8.0, 0.25, 0.75), (10.0, 0.5, 1.29), (10.0, 1.0, 1.97)])
def test_h2_figura_29(ns, dh, leido):
    h = 10.0
    su = G * h / ns
    ka, ns_c, reg = ka_gec4(h, G, su, su, dh * h)
    assert reg == "henkel" and ns_c == pytest.approx(ns)
    assert ka == pytest.approx(leido, abs=0.03)


def test_h3_salto_en_ns_5_14_se_reporta():
    h = 10.0
    su = G * h / 5.14
    assert ka_henkel(h, G, su, su, 0.5 * h) == pytest.approx(1 - 4 / 5.14, rel=1e-12)       # el término de d se anula
    salto = (1 - 4 / 5.14) - KA_TRANSICION
    assert 0 < salto < 0.003
    assert ka_gec4(h, G, G * h / 5.0, G * h / 5.0, 2.0)[0] == KA_TRANSICION
    with pytest.raises(ValueError):
        ka_gec4(h, G, G * h / 3.5, G * h / 3.5, 2.0)


def test_envolvente_forma_fig_23c_y_sin_piso():
    h, ns, dh = 10.0, 8.0, 0.5
    su = G * h / ns
    e = envolvente_arcilla_blanda_gec4(h, G, su, su, dh * h)
    ka = ka_henkel(h, G, su, su, dh * h)
    assert e.p_max_kpa == pytest.approx(ka * G * h, rel=1e-9)
    assert e.fuerza_kn_por_m == pytest.approx(ka * G * h * h * (1 - 0.125), rel=1e-6)     # trapecio
    # la función de Peck existente no cambia
    assert envolvente_arcilla_blanda(h, G, su, 0.0, 1.0).p_max_kpa == pytest.approx(max(G * h - 4 * su, 0.3 * G * h))
