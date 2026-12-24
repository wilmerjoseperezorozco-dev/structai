"""#709: en depósitos o bodegas la masa sísmica incluye el 25 % de la carga viva (NSR-10 Título A, definición de M)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src import diseno_portico as dp
from src import sismo_portico as sp

LUCES, ALTURAS, COL = (6.0, 6.0), (3.2, 3.0, 3.0), (450.0, 450.0)
CTX = sp.ContextoSismico(aa=0.25, av=0.25, perfil="D", grupo_uso="I", capacidad="DES")


def test_peso_por_nivel_suma_un_cuarto_de_la_viva_a_mano():
    """L = 8 kN/m sobre 12 m de vigas: cada nivel gana 0,25·8·12 = 24 kN, nada más."""
    sin = sp.pesos_nivel_kn(LUCES, ALTURAS, 3, 18.0, COL, 300.0, 500.0)
    con = sp.pesos_nivel_kn(LUCES, ALTURAS, 3, 18.0, COL, 300.0, 500.0, 0.25 * 8.0)
    assert np.allclose(con - sin, 24.0)


def test_cortante_y_fuerzas_crecen_y_mantienen_el_equilibrio():
    alt = sp.alturas_nivel_m(ALTURAS)
    par = sp.parametros_espectro(CTX, alt)
    sin = sp.pesos_nivel_kn(LUCES, ALTURAS, 3, 18.0, COL, 300.0, 500.0)[None, :]
    con = sp.pesos_nivel_kn(LUCES, ALTURAS, 3, 18.0, COL, 300.0, 500.0, 2.0)[None, :]
    f_sin, f_con = sp.fuerzas_vectorizadas(par, sin, alt, 0.0), sp.fuerzas_vectorizadas(par, con, alt, 0.0)
    assert f_con.sum() == pytest.approx(par["sa"] * con.sum() / par["r"])            # ΣF = Sa·W / R
    assert f_con.sum() / f_sin.sum() == pytest.approx(con.sum() / sin.sum())          # Vs proporcional a W
    esc = sp.fuerzas_escalar(CTX, tuple(con[0]), alt, 0.0)
    assert esc.vs_kn == pytest.approx(par["sa"] * con.sum(), rel=1e-9)                    # ruta escalar igual


def _p(**kw):
    return dp.ProyectoPortico(luces_m=LUCES, alturas_piso_m=ALTURAS, carga_muerta_kn_m=18.0, carga_viva_kn_m=8.0,
                              columna_mm=COL, capacidad="DES", perfil_suelo="D", aa=0.25, av=0.25, **kw)


def test_viva_sismica_y_supuestos():
    assert dp.viva_sismica_kn_m(_p(deposito_o_bodega=True)) == pytest.approx(2.0)
    assert dp.viva_sismica_kn_m(_p()) == 0.0 and dp.viva_sismica_kn_m(_p(deposito_o_bodega=False)) == 0.0
    assert "NO declarado" in dp.supuesto_bodega(None) and "25 %" in dp.supuesto_bodega(True)
    with pytest.raises(ValueError, match="deposito_o_bodega"):
        _p(deposito_o_bodega="sí")


def test_basal_del_portico_crece_en_bodega():
    _, w_sin = dp._basal_escalar(_p(), CTX, 300.0, 500.0)
    cb, w_con = dp._basal_escalar(_p(deposito_o_bodega=True), CTX, 300.0, 500.0)
    assert np.allclose(np.subtract(w_con, w_sin), 24.0)
    base = sp.peso_base_kn(ALTURAS[0], 3, COL)
    assert cb.vs_kn == pytest.approx((sum(w_con) + base) * cb.sa, rel=1e-9)
    assert cb.peso_total_kn == pytest.approx(sum(w_con) + base)


def test_edificio_3d_suma_un_cuarto_de_la_viva_en_pisos_no_en_cubierta():
    from src import diseno_edificio_3d as de
    sys.path.insert(0, os.path.dirname(__file__))
    from test_edificio_3d import proyecto
    sin, con = de.construir_modelo(proyecto()), de.construir_modelo(proyecto(deposito_o_bodega=True))
    p = proyecto()
    area = sum(p.luces_x_m) * sum(p.luces_y_m)
    n = len(p.alturas_piso_m)
    dif = [c - s for c, s in zip(con.pesos, sin.pesos)]
    for piso in range(n - 1):
        assert dif[piso] == pytest.approx(0.25 * de.cargas_nivel(p, piso + 1)[1] * area)
    assert dif[-1] == pytest.approx(0.0)                                  # la cubierta no es almacenamiento


def test_en_bodega_pi_es_muerta_mas_viva_sin_repetir_el_25_por_ciento():
    """#1234: la masa lleva D + 0,25·L; Pi (A.6.2-2) es D + L. Antes sumaba L completa a un peso que ya traía 0,25·L."""
    from src import diseno_edificio_3d as de
    from test_edificio_3d import proyecto
    sin, con = de.construir_modelo(proyecto()), de.construir_modelo(proyecto(deposito_o_bodega=True))
    assert [q.carga_vertical_kn for q in con.pisos] == pytest.approx([q.carga_vertical_kn for q in sin.pisos], rel=1e-12)
    for m in (sin, con):
        assert [q.peso_sismico_kn for q in m.pisos] == pytest.approx(m.pesos)
    assert con.pesos[0] > sin.pesos[0] and con.pesos[-1] == pytest.approx(sin.pesos[-1])      # la cubierta no la suma
