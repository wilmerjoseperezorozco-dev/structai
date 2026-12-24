"""El muro se diseña en unas pocas secciones: aquí se revisa entre ellas (#1357, regla R21)."""
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import src.muro_contrafuerte as mc  # noqa: E402
import src.muro_pantalla as mp  # noqa: E402
from src.muro_contencion import GeometriaMuro, Relleno  # noqa: E402
from src.viga import DIAMETRO_MM, Materiales  # noqa: E402


def test_la_pantalla_aprobada_resiste_en_toda_su_altura():
    rnd, mat, aprobados = random.Random(5), Materiales(28.0, 420.0), 0
    for _ in range(200):
        h = rnd.uniform(2.5, 8)
        base = max(0.25, h * rnd.uniform(0.06, 0.12))
        bandeja = dict(bandeja_y=h * rnd.uniform(0.35, 0.7), bandeja_vuelo=rnd.uniform(0.5, 1.5)) if rnd.random() < 0.4 else {}
        g = GeometriaMuro(h, 0.5, rnd.uniform(0.2, base), base, 0.6, 2.6, perfil=rnd.choice(["lineal", "parabolico"]), **bandeja)
        r, kh = Relleno(18.0, rnd.uniform(26, 38), 0.0, rnd.choice([0, 10, 20])), rnd.choice([None, 0.1, 0.2])
        f, _sec = mp.disenar_pantalla(g, r, mat, kh)
        if not f.cumple:
            continue
        aprobados += 1
        for y in np.linspace(0, h * 0.97, 90):
            mu, vu = mp.acciones_pantalla(g, r, float(y), kh)
            d = float(g.espesor_pantalla(y)) * 1000 - mp.recubrimiento(f.dia) - DIAMETRO_MM[f.dia] / 2
            phi_mn, _ = mp.phi_mn_knm(f.as_prov_mm2_m, d, mat)
            assert max(mu / phi_mn, vu / mp.phi_vc_kn(d, mat)) <= 1.0005, (h, y, kh)
    assert aprobados > 100  # que el barrido sí haya revisado muros


def test_la_presion_de_cada_franja_del_contrafuerte_es_la_mayor_de_la_franja():
    rnd = random.Random(7)
    for _ in range(200):
        h = rnd.uniform(3, 9)
        g = GeometriaMuro(h, 0.6, 0.3, 0.3, 0.6, 3.0, contrafuerte_sep=3.0)
        r, kh = Relleno(18.0, rnd.uniform(26, 38), 0.0, rnd.choice([0, 10, 30])), rnd.choice([0.1, 0.2, 0.3])
        z = np.linspace(0.001, h, 200)
        franja = np.minimum((z / h * 8).astype(int), 7)
        diseno = mc._w_mayorada(g, r, h * np.arange(1, 9) / 8, kh, 24.0)[franja]
        assert (mc._w_mayorada(g, r, z, kh, 24.0) <= diseno * (1 + 1e-9)).all()
