"""#1234: la masa sísmica (A.5.2.2, A.13) y la carga vertical Pi de P-Delta (A.6.2-2) son dos datos distintos."""
import math

import pytest

from src.contrato_3d import SolicitudEspectral3D, edificio_3d_espectral_contrato
from src.modal3d import G, espectral, masas_piso, modos
from src.sismo3d import Piso
from tests.test_modal3d import _cortante, _solicitud, h, k

SA = 0.3


def _piso(P, W):
    return [Piso("P1", h, 6.0, 4.0, P, W)]


def _bodega(D=100.0, L=40.0):
    """Caso del issue: masa con D + 0,25·L = 110 kN; Pi = D + L = 140 kN."""
    return _piso(D + L, D + 0.25 * L)


def test_bodega_el_modal_usa_110_y_qi_usa_140():
    m, pisos = _cortante(), _bodega()
    assert masas_piso(pisos)[0][0] == pytest.approx(110.0 / G, rel=1e-12)
    T = float(max(modos(m, masas_piso(pisos)).periodos))
    assert T == pytest.approx(2 * math.pi * math.sqrt(110.0 / G / (4 * k)), rel=1e-9)
    f = espectral(m, pisos, lambda _: SA, (1.0, 1.0), "regular", "general", False)["direcciones"]["x"]["pisos"][0]
    # un modo por dirección: V = Sa·W, Δ = V/K, así que Qi = Pi·Δ/(V·h) = Pi/(K·h), y no depende de la masa
    assert f["deriva_cm_m"] == pytest.approx(SA * 110.0 / (4 * k), rel=1e-9)
    assert f["Qi"] == pytest.approx(140.0 / (4 * k * h), rel=1e-9)


def test_sin_carga_viva_las_dos_rutas_coinciden():
    m, r = _cortante(), {}
    for nombre, pisos in (("sin_viva", _bodega(L=0.0)), ("igual", _piso(100.0, 100.0))):
        r[nombre] = espectral(m, pisos, lambda _: SA, (1.0, 1.0), "regular", "general", False)
    assert r["sin_viva"] == r["igual"]


def test_sin_peso_sismico_se_abstiene_y_no_toma_la_carga_vertical():
    with pytest.raises(ValueError, match="peso_sismico_kn"):
        masas_piso([Piso("P1", h, 6.0, 4.0, 140.0)])
    s = _solicitud()
    pisos = [p.model_copy(update={"peso_sismico_kn": None}) for p in s.edificio.pisos]
    s = s.model_copy(update={"edificio": s.edificio.model_copy(update={"pisos": pisos})})
    with pytest.raises(ValueError, match="peso_sismico_kn"):
        edificio_3d_espectral_contrato(s)


def test_masa_mayor_que_muerta_mas_viva_se_rechaza():
    with pytest.raises(ValueError, match="supera la carga vertical"):
        masas_piso(_piso(100.0, 101.0))


def _con_pisos(cambio, **kw):
    base = _solicitud().model_dump()
    base["edificio"]["pisos"] = [{**p, **cambio} for p in base["edificio"]["pisos"]]
    return SolicitudEspectral3D(**{**base, **kw})


def test_el_contrato_expone_masa_pi_y_masa_total_con_la_base():
    sin = edificio_3d_espectral_contrato(_con_pisos({"carga_vertical_kn": 800.0}))
    con = edificio_3d_espectral_contrato(_con_pisos({"carga_vertical_kn": 800.0}, peso_base_kn=90.0))
    v = con["modal"].valor
    assert v["peso_total_kn"] == pytest.approx(3 * 600.0 + 90.0) and v["peso_base_kn"] == 90.0
    for f in v["masa_por_piso"]:
        assert (f["peso_sismico_kn"], f["carga_vertical_kn"]) == (600.0, 800.0)
        assert f["masa_mg"] == pytest.approx(600.0 / G)
        assert f["inercia_rotacional_mg_m2"] == pytest.approx(600.0 / G * (10.0**2 + 6.0**2) / 12)
    # A.4.3: la base sube Vs en proporción a la masa total y no toca los periodos
    assert v["periodos_s"] == sin["modal"].valor["periodos_s"]
    vs = lambda r: r["espectral"].valor["direcciones"]["x"]["Vs_kn"]  # noqa: E731
    assert vs(con) / vs(sin) == pytest.approx(1890.0 / 1800.0, rel=1e-12)


def test_pi_mayor_sube_qi_sin_mover_el_periodo_ni_el_cortante():
    a = edificio_3d_espectral_contrato(_con_pisos({}))
    b = edificio_3d_espectral_contrato(_con_pisos({"carga_vertical_kn": 900.0}))
    assert b["modal"].valor["periodos_s"] == a["modal"].valor["periodos_s"]
    da, db = (x["espectral"].valor["direcciones"]["x"] for x in (a, b))
    assert db["Vs_kn"] == da["Vs_kn"] and db["Vt_sin_ajuste_kn"] == da["Vt_sin_ajuste_kn"]
    assert b["espectral"].valor["Qi_max"] == pytest.approx(1.5 * a["espectral"].valor["Qi_max"], rel=1e-9)


def test_centro_de_masa_corrido_advierte_que_la_inercia_uniforme_no_vale():
    aviso = lambda r: any("no es uniforme" in x for x in r["espectral"].advertencias)  # noqa: E731
    assert not aviso(edificio_3d_espectral_contrato(_con_pisos({"x_cm": 5.0})))         # centro de los nudos
    assert aviso(edificio_3d_espectral_contrato(_con_pisos({"x_cm": 6.0})))          # corrido 10 % de la planta
