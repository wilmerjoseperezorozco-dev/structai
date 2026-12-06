"""#541 paso 3: costo del edificio 3D por ítems de obra (formaleta m², MO de concreto m³ y de acero kg, recargo de cara
ancha). Referencia: cálculo a mano sobre las cantidades que reporta el propio informe."""
import dataclasses
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_edificio_3d as de

CO = de.CostoObra3D


def proyecto(c=450.0, cy=None, **kw):
    n = 3
    return de.ProyectoEdificio3D(luces_x_m=(5.0, 5.0), luces_y_m=(5.0, 5.0), alturas_piso_m=(3.0,) * n,
                                 columnas_mm=(c,) * n, columnas_y_mm=None if cy is None else (cy,) * n,
                                 vigas_mm=((350.0, 500.0),) * n, carga_muerta_kpa=6.0, carga_viva_kpa=1.8, aa=0.25,
                                 av=0.25, perfil_suelo="D", capacidad="DMO", **kw)


def test_costo_por_items_calculo_a_mano():
    """1 m³, 100 kg, 10 m²: material de 1,05 m³ y 107 kg (costo_co2) + 105.000 + 100 × 900 + 10 × 45.000."""
    q = de._cc.Cantidades(1.0, 100.0, 10.0)
    mat = de._cc.costo_co2(de._cc.Cantidades(1.05, 107.0, 0.0), 28.0)[0]
    assert CO().costo(q, 28.0) == pytest.approx(mat + 105000 + 90000 + 450000)
    assert CO().costo(q, 28.0, recargo=True) - CO().costo(q, 28.0) == pytest.approx(0.15 * 450000)


def test_sin_costo_obra_el_informe_no_cambia():
    a = de.disenar_edificio(proyecto())
    assert "costo_material_cop" not in a.cantidades
    assert a.cantidades["costo_cop"] == pytest.approx(de._cc.costo_co2(
        de._cc.Cantidades(a.cantidades["concreto_m3"], a.cantidades["acero_kg"], a.cantidades["encofrado_m2"]), 28.0)[0])


def test_con_costo_obra_suma_por_elemento_y_conserva_el_de_material():
    """450 mm < 600: sin recargo; el total es el costo por ítems de las cantidades totales, y el de material se reporta
    con las mismas cantidades (el armado elegido puede cambiar al cambiar el costo, por eso no se compara con `a`)."""
    b = de.disenar_edificio(proyecto(costo_obra=CO()))
    q0 = de._cc.Cantidades(b.cantidades["concreto_m3"], b.cantidades["acero_kg"], b.cantidades["encofrado_m2"])
    assert b.cantidades["costo_material_cop"] == pytest.approx(de._cc.costo_co2(q0, 28.0)[0], rel=1e-9)
    q = de._cc.Cantidades(b.cantidades["concreto_m3"], b.cantidades["acero_kg"], b.cantidades["encofrado_m2"])
    assert b.cantidades["costo_cop"] == pytest.approx(CO().costo(q, 28.0), rel=1e-9)
    assert b.cantidades["costo_cop"] > b.cantidades["costo_material_cop"]


def test_recargo_solo_en_columnas_con_cara_de_600_o_mas():
    """Columna 600 × 400: lleva recargo del 15 % sobre la formaleta de las columnas (no de las vigas)."""
    b = de.disenar_edificio(proyecto(600.0, 400.0, costo_obra=CO()))
    sin = de.disenar_edificio(proyecto(600.0, 400.0, costo_obra=CO(recargo_cara_ancha=0.0)))
    enc_col = sum(f["cantidades"].encofrado_m2 * f["n"] for f in b.columnas if f["diseno"] is not None)
    assert enc_col > 0
    assert b.cantidades["costo_cop"] - sin.cantidades["costo_cop"] == pytest.approx(0.15 * 45000 * enc_col, rel=1e-6)


@pytest.mark.parametrize("kw", [dict(formaleta_cop_m2=0), dict(mo_acero_cop_kg=float("nan")),
                                dict(recargo_cara_ancha=1.0), dict(desperdicio_concreto=-0.1)])
def test_parametros_invalidos(kw):
    with pytest.raises(ValueError):
        CO(**kw)
