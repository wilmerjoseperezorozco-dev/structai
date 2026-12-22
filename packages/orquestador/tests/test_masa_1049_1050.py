"""#1049: W es la masa total de la edificación. #1050: el diafragma tiene su maestro en el centro de masa."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import diseno_edificio_3d as de  # noqa: E402

G = de.GAMMA_CONCRETO


def proyecto(**kw):
    base = dict(luces_x_m=(3.0, 6.0), luces_y_m=(5.0, 5.0), alturas_piso_m=(4.0, 3.0), columnas_mm=(500, 400),
                vigas_mm=((300, 400), (300, 400)), carga_muerta_kpa=5.0, carga_viva_kpa=2.0, aa=0.05, av=0.05,
                perfil_suelo="D", divipola="08001")
    return de.ProyectoEdificio3D(**{**base, **kw})


def test_balance_a_mano_de_uno_y_dos_pisos():
    """9 × 10 m, 9 columnas. Vigas: 3 líneas de 9 m y 3 de 10 m = 57 m de 0,3 × 0,4."""
    p = proyecto()
    m = de.construir_modelo(p)
    c1, c2 = 9 * 0.5 ** 2 * G * 4, 9 * 0.4 ** 2 * G * 3
    piso = 5 * 90 + 57 * 0.12 * G
    assert m.pesos == pytest.approx([piso + c1 / 2 + c2 / 2, piso + c2 / 2]) and m.peso_base == pytest.approx(c1 / 2)
    s = de.analisis_sismico(p, m)
    W = 2 * piso + c1 + c2
    assert s["W_kn"] == pytest.approx(W) and s["W_niveles_kn"] == pytest.approx(W - c1 / 2)
    assert s["x"]["Vs_kn"] == pytest.approx(s["x"]["Sa"] * W) and sum(s["x"]["Fs_kn"]) == pytest.approx(s["x"]["Vs_kn"])
    u = proyecto(alturas_piso_m=(4.0,), columnas_mm=(500,), vigas_mm=((300, 400),))
    assert de.analisis_sismico(u, de.construir_modelo(u))["W_kn"] == pytest.approx(piso + c1)


def test_centro_de_masa_a_mano():
    """Columnas en x = 0, 3 y 9: su centroide es 4, no 4,5. Vigas en Y: también en 4; vigas en X y losa: 4,5."""
    m = de.construir_modelo(proyecto())
    c = 9 * G * (0.5 ** 2 * 4 + 0.4 ** 2 * 3) / 2
    vx, vy, losa = 27 * 0.12 * G, 30 * 0.12 * G, 5 * 90
    x = (4.5 * (losa + vx) + 4 * (vy + c)) / (losa + vx + vy + c)
    assert m.cm[0] == pytest.approx((x, 5.0)) and x < 4.45
    assert (m.portico.diafragmas[0].x_cm, m.portico.diafragmas[0].y_cm) == pytest.approx(m.cm[0])


def test_inercia_rotacional_contra_suma_de_puntos():
    """J con una nube densa de masas puntuales, sin fórmulas de ejes paralelos."""
    p = proyecto()
    m = de.construir_modelo(p)
    n = 400
    gx, gy = np.meshgrid((np.arange(n) + 0.5) * 9 / n, (np.arange(n) + 0.5) * 10 / n)
    pts = [np.column_stack([gx.ravel(), gy.ravel(), np.full(n * n, 450 / n ** 2)])]
    pv, t = 0.12 * G, (np.arange(n) + 0.5) / n
    pts += [np.column_stack([9 * t, np.full(n, y), np.full(n, pv * 9 / n)]) for y in m.ys]
    pts += [np.column_stack([np.full(n, x), 10 * t, np.full(n, pv * 10 / n)]) for x in m.xs]
    wc = G * (0.5 ** 2 * 4 + 0.4 ** 2 * 3) / 2
    pts.append(np.array([[x, y, wc] for x in m.xs for y in m.ys]))
    q = np.vstack(pts)
    W = q[:, 2].sum()
    c = (q[:, :2] * q[:, 2:]).sum(axis=0) / W
    J = (((q[:, :2] - c) ** 2).sum(axis=1) * q[:, 2]).sum() / W
    assert W == pytest.approx(m.pesos[0]) and tuple(c) == pytest.approx(m.cm[0]) and m.inercia_m2[0] == pytest.approx(J, rel=1e-4)


def test_planta_regular_conserva_el_centro_geometrico():
    m = de.construir_modelo(proyecto(luces_x_m=(5.0, 5.0)))
    assert np.array(m.cm) == pytest.approx(np.full((2, 2), 5.0))


@pytest.mark.parametrize("alturas,exp", [((4.0, 3.0), "bajos"), ((3.0,) * 7, "general")])
def test_viento_no_cambia_al_mover_el_maestro(alturas, exp):
    """La resultante de viento es física: su momento respecto a la esquina no depende de dónde esté el nodo maestro."""
    n = len(alturas)
    p = proyecto(alturas_piso_m=alturas, columnas_mm=(500,) * n, vigas_mm=((300, 400),) * n,
                 viento=de.VientoB6(v_m_s=36.0, exposicion="D"))
    m = de.construir_modelo(p)
    casos, _ = de._casos_viento(p, m, de.analisis_sismico(p, m))
    geo = de.construir_modelo(p)
    geo.cm = [(4.5, 5.0)] * n
    ref, _ = de._casos_viento(p, geo, de.analisis_sismico(p, geo))
    assert len(casos) == len(ref) > 0
    distinto = 0
    for (_, a, _), (_, b, _) in zip(casos, ref):
        for k, (fx, fy, mz) in a.maestros.items():
            xc, yc = m.cm[int(k[1:]) - 1]
            gx, gy, gz = b.maestros[k]
            assert (fx, fy) == (gx, gy)
            assert mz + xc * fy - yc * fx == pytest.approx(gz + 4.5 * gy - 5.0 * gx, abs=1e-6)
            distinto += abs(mz - gz) > 1e-6
    assert distinto > 0
