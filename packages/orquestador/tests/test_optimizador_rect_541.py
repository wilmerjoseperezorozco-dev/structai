"""#541 F1 paso 4: el optimizador busca también columnas rectangulares (brazo B del F0).

Las pruebas de la búsqueda usan un motor falso (patrón de test_optimizar_busqueda_334) para controlar el costo de
cada forma; una prueba con el motor real confirma que el valor por defecto sigue siendo solo cuadradas.
"""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_edificio_3d as de
from src import optimizar_edificio_3d as opt


def test_largo_redondea_a_50_hacia_arriba():
    assert opt._largo(300, 1.0) == 300
    assert opt._largo(300, 1.5) == 450
    assert opt._largo(300, 2.5) == 750
    assert opt._largo(350, 1.5) == 550      # 525 → 550
    assert opt._largo(400, 2.0) == 800


def test_forma_valida_des_exige_300_y_proporcion_04():
    assert opt._forma_valida(300, 2.5, "DES")            # 300/750 = 0,40 justo
    assert not opt._forma_valida(250, 1.5, "DES")        # lado corto < 300 (C.21.6.1.1)
    assert not opt._forma_valida(350, 2.5, "DES")        # 350/900 = 0,389 < 0,4 (C.21.6.1.2)
    assert opt._forma_valida(250, 2.5, "DMO")            # DMO: solo ≥ 250 (C.21.3.5.1)
    assert not opt._forma_valida(200, 1.5, "DMO")
    assert not opt._forma_valida(700, 2.5, "DES")        # largo 1750 > COLUMNAS[-1]


def test_proyecto_orienta_el_lado_largo():
    base = de.ProyectoEdificio3D(luces_x_m=(5.0,), luces_y_m=(5.0,), alturas_piso_m=(3.0, 3.0),
                                 columnas_mm=(400.0,) * 2, vigas_mm=((300.0, 450.0),) * 2, carga_muerta_kpa=6.0,
                                 carga_viva_kpa=1.8, aa=0.15, av=0.15, perfil_suelo="D", capacidad="DES")
    px = opt._proyecto(base, 2, 400.0, 0.0, 450, 1.5, "x")
    py = opt._proyecto(base, 2, 400.0, 0.0, 450, 1.5, "y")
    pc = opt._proyecto(base, 2, 400.0, 0.0, 450, 1.0, "x")
    assert px.columnas_mm == (600.0, 600.0) and px.columnas_y_mm == (400.0, 400.0)
    assert py.columnas_mm == (400.0, 400.0) and py.columnas_y_mm == (600.0, 600.0)
    assert pc.columnas_mm == (400.0, 400.0) and pc.columnas_y_mm is None


@pytest.fixture
def motor(monkeypatch):
    """Motor falso: la deriva siempre cumple; el costo depende de la forma vía `costo(cx, cy)`."""
    monkeypatch.setattr(opt.dataclasses, "replace", lambda base, **kw: SimpleNamespace(**kw))
    monkeypatch.setattr(opt, "_uso_deriva", lambda p: 0.5)

    def instalar(costo):
        vistos = []

        def disenar(p):
            cx, cy = p.columnas_mm[0], (p.columnas_y_mm or p.columnas_mm)[0]
            vistos.append((cx, cy))
            return SimpleNamespace(cumple=True, fallas=[], columnas=[], proyecto=p,
                                   cantidades={"costo_cop": costo(cx, cy)})
        monkeypatch.setattr(opt.de, "disenar_edificio", disenar)
        return vistos
    return instalar


BASE = SimpleNamespace(alturas_piso_m=(3.0, 3.0), capacidad="DES")


def test_por_defecto_solo_cuadradas(motor):
    vistos = motor(lambda cx, cy: cx * cy)
    r = opt.optimizar(BASE, (450,))
    assert all(cx == cy for cx, cy in vistos)
    assert all("proporcion" not in c for c in r.candidatos)


def test_brazo_b_encuentra_la_rectangular_si_es_mas_barata(motor):
    # costo artificial: premia un lado x largo (como un edificio con mucha más rigidez pedida en x)
    vistos = motor(lambda cx, cy: 1e6 + 1e3 * cy - 200.0 * cx)
    r = opt.optimizar(BASE, (450,), proporciones=opt.PROPORCIONES_RECT)
    assert any(cx != cy for cx, cy in vistos)
    p = r.mejor.proyecto
    assert p.columnas_y_mm is not None and p.columnas_mm[0] > p.columnas_y_mm[0]
    # ninguna forma evaluada viola los límites de la NSR-10 en DES
    for cx, cy in vistos:
        corto, largo = min(cx, cy), max(cx, cy)
        assert corto >= 300 and corto / largo >= 0.4 - 1e-9


def test_brazo_b_nunca_peor_que_a_con_el_mismo_motor(motor):
    motor(lambda cx, cy: cx * cy + 50.0 * abs(cx - cy))
    a = opt.optimizar(BASE, (450,))
    motor(lambda cx, cy: cx * cy + 50.0 * abs(cx - cy))
    b = opt.optimizar(BASE, (450,), proporciones=opt.PROPORCIONES_RECT)
    assert b.mejor.cantidades["costo_cop"] <= a.mejor.cantidades["costo_cop"]
