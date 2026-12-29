"""#541 F1 paso 2: columnas rectangulares en el edificio 3D (rigidez, k·ℓu, nudos y diseño por eje).

Referencias: geometría escrita a mano (inercias, caras de nudo) y simetría: girar 90° la columna en una planta cuadrada
debe intercambiar exactamente lo que pasa en X y en Y.
"""
import dataclasses
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_edificio_3d as de


def proyecto(cx, cy, cap="DES", luces_x=(5.0, 5.0), luces_y=(5.0, 5.0), n=3):
    a = 0.25 if cap == "DES" else 0.20          # Tabla A.3-3: DMO solo hasta amenaza intermedia
    return de.ProyectoEdificio3D(luces_x_m=luces_x, luces_y_m=luces_y, alturas_piso_m=(3.0,) * n,
                                 columnas_mm=(float(cx),) * n, columnas_y_mm=(float(cy),) * n,
                                 vigas_mm=((350.0, 500.0),) * n, carga_muerta_kpa=6.0, carga_viva_kpa=1.8,
                                 aa=a, av=a, perfil_suelo="D", capacidad=cap)


def _periodos(p):
    s = de.analisis_sismico(p, de.construir_modelo(p))
    return s["x"]["T_modelo_s"], s["y"]["T_modelo_s"]


def test_lados_y_validacion():
    assert de.lados_columna(proyecto(600, 300), 0) == (600.0, 300.0)
    p = dataclasses.replace(proyecto(500, 500), columnas_y_mm=None)
    assert de.lados_columna(p, 1) == (500.0, 500.0)
    with pytest.raises(ValueError):
        dataclasses.replace(proyecto(600, 300), columnas_y_mm=(300.0,))


def test_el_lado_largo_en_x_rigidiza_x_y_girar_90_intercambia_los_ejes():
    """Planta simétrica 2×2 vanos de 5 m: 600 (x) × 300 (y) es más rígida en X; la girada (300 × 600) da los mismos
    periodos con X e Y intercambiados."""
    tx, ty = _periodos(proyecto(600, 300))
    tx2, ty2 = _periodos(proyecto(300, 600))
    assert tx < ty
    assert tx == pytest.approx(ty2, rel=1e-6) and ty == pytest.approx(tx2, rel=1e-6)


def test_klu_usa_la_inercia_de_cada_eje():
    """Con el lado largo en x la columna es más rígida en los pórticos de x: ψ mayor → k·ℓu mayor en x que en y."""
    p = proyecto(600, 300)
    m = de.construir_modelo(p)
    kx, ky = de._klu(p, m, 1, "x"), de._klu(p, m, 1, "y")
    assert kx > ky
    assert de._klu(p, m, 1) == pytest.approx(max(kx, ky))


def test_nudo_des_usa_hc_y_bc_de_cada_direccion(monkeypatch):
    """En la dirección x el nudo tiene hc = 600 (lado paralelo a x) y bc = 300; en y, al revés. Las vigas en x (bw 350)
    confinan las caras de ancho 300 (350 ≥ 225) pero no las de 600 (350 < 450)."""
    vistos = []

    def falso(**kw):
        vistos.append((kw["hc"], kw["bc"], kw["confinamiento"]))
        return SimpleNamespace(utilizacion=0.1, gamma=1.0)
    monkeypatch.setattr(de._nudo, "chequear_nudo", falso)
    d = SimpleNamespace(dia="6", n_sup=4, n_inf=3, h=500.0, b=350.0, estribo_dia="3")
    de.nudos_des_3d(d, 600.0, SimpleNamespace(fc=28.0, fy=420.0), 40.0, 3.0, 3, 3, c_y=300.0)
    assert {(hc, bc) for hc, bc, _ in vistos} == {(600.0, 300.0), (300.0, 600.0)}
    # nudo interior: las 2 caras opuestas en x confinadas, las de y no → "tres_caras_o_dos_opuestas", nunca 4 caras
    assert "cuatro_caras" not in {c for *_, c in vistos}


def test_edificio_rectangular_se_disena_y_reporta_los_dos_lados():
    inf = de.disenar_edificio(proyecto(600, 400, cap="DMO"))
    assert all(f.get("c_y") == 400.0 for f in inf.columnas)
    for f in inf.columnas:
        if f["diseno"] is not None:
            assert (f["diseno"].h, f["diseno"].b) == (600.0, 400.0)
    assert inf.cantidades["concreto_m3"] > 0


def test_cuadrada_explicita_igual_a_sin_lado_y():
    a = de.disenar_edificio(proyecto(450, 450, cap="DMO"))
    b = de.disenar_edificio(dataclasses.replace(proyecto(450, 450, cap="DMO"), columnas_y_mm=None))
    assert a.cantidades == b.cantidades and a.fallas == b.fallas


def test_cimentacion_rectangular_se_rechaza_hasta_implementarla():
    from src import cimentacion_edificio_3d as ce
    with pytest.raises(ValueError, match="#541"):
        ce.disenar_zapatas(proyecto(600, 300), 150.0)


def test_memoria_reporta_la_seccion_rectangular_870():
    inf = de.disenar_edificio(proyecto(300, 500, cap="DMO"))
    secs = [e.seccion for e in inf.memoria.diseno if e.tipo == "columna"]
    assert secs and all(s.startswith("300×500 mm") for s in secs)
    cuad = de.disenar_edificio(dataclasses.replace(proyecto(450, 450, cap="DMO"), columnas_y_mm=None))
    assert all(e.seccion == "450×450 mm" for e in cuad.memoria.diseno if e.tipo == "columna")
