"""#559 lote 2b (auditoría de Codex con GPT-6.2-Astra, verificada por Claude): losa maciza L-02, L-05 y L-07."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import losa_maciza as u
from src.viga import DIAMETRO_MM

BASE = dict(apoyo_extremo="simple", fc_mpa=28, fy_mpa=420, carga_viva_kn_m2=2, carga_muerta_adicional_kn_m2=1)


class _S:
    barra, recubrimiento_mm, fc_mpa, fy_mpa = "3", 20.0, 28.0, 420.0


def test_l02_capa_interior_descuenta_la_barra_exterior():
    """Caso de Codex: #5 exterior y #3 interior, h = 250. Antes d = 250 − 20 − 1,5·9,5 = 215,75 (la propia barra)."""
    _, d, *_ = u._diseno_seccion(10.0, 250, _S, 450, 300, capa_interior=True, db_exterior=DIAMETRO_MM["5"])
    assert d == pytest.approx(250 - 20 - 15.9 - 9.5 / 2)
    _, d_igual, *_ = u._diseno_seccion(10.0, 250, _S, 450, 300, capa_interior=True)
    assert d_igual == pytest.approx(250 - 20 - 1.5 * 9.5)          # sin db_exterior: misma barra en ambas capas


def test_l05_sin_peralte_no_divide_por_cero():
    """Caso de Codex: h = 60, recubrimiento 55,25 y #3 ⇒ d ≤ 0; antes ZeroDivisionError."""
    r = u.losa_una_direccion(u.SolicitudLosaUnaDireccion(**BASE, luces_libres_m=[1], espesor_mm=60, recubrimiento_mm=55.25))
    assert not r.valor.factible


def test_l07_luz_efectiva_no_excede_la_distancia_entre_centros():
    """C.8.9.1: ℓ = ℓn + h sin exceder la distancia entre centros. Vano de 3 m, apoyos de 100 mm, h = 400:
    ℓn + h = 3,4 m, entre centros 3,1 m ⇒ ℓ = 3,1 m (antes 3,4)."""
    r = u.losa_una_direccion(u.SolicitudLosaUnaDireccion(
        luces_libres_m=[3], apoyo_extremo="simple", ancho_apoyos_mm=100, espesor_mm=400, carga_muerta_adicional_kn_m2=1,
        carga_viva_kn_m2=2, fc_mpa=28, fy_mpa=420)).valor
    sec = r.secciones[0]
    assert sec.luz_m == pytest.approx(3.1)
    assert sec.mu_kn_m_por_m == pytest.approx(r.wu_kn_m2 * 3.1 ** 2 / 8, rel=1e-9)
    # con h pequeño gobierna ℓn + h
    r2 = u.losa_una_direccion(u.SolicitudLosaUnaDireccion(
        luces_libres_m=[3], apoyo_extremo="simple", ancho_apoyos_mm=300, espesor_mm=150, carga_muerta_adicional_kn_m2=1,
        carga_viva_kn_m2=2, fc_mpa=28, fy_mpa=420)).valor
    assert r2.secciones[0].luz_m == pytest.approx(3.15)
