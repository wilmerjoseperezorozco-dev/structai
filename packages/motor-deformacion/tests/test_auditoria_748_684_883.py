"""#748 (Q máximo en secciones asimétricas), #684 (régimen de pandeo por muestra), #883/#884 (probabilidades no calculadas)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import math

import numpy as np
import pytest

from src import uncertainty as u
from src.clasificador import elemento_desde_deteccion
from src.engine import MotorDeformacion
from src.geometry import seccion_desde_poligono
from src.models import CargaAplicada, TipoCarga


@pytest.mark.parametrize("vertices, q_exacto", [
    ([(0, 0), (1, 0), (0.5, 1)], 4 / 81),                 # triángulo b = h = 1 con la base abajo: ∫ y·b(y) dy sobre el eje neutro
    ([(0, 1), (1, 1), (0.5, 0)], 4 / 81),                 # el mismo invertido: Q no depende del lado que se integre
    ([(0, 0), (2, 0), (2, 3), (0, 3)], 2 * 9 / 8),        # rectángulo b·h²/8
])
def test_primer_momento_exacto(vertices, q_exacto):
    assert seccion_desde_poligono("s", vertices).Q_max == pytest.approx(q_exacto, rel=1e-3)


def test_seccion_t_por_los_dos_lados():
    t = [(-0.1, 0), (0.1, 0), (0.1, 0.5), (0.4, 0.5), (0.4, 0.6), (-0.4, 0.6), (-0.4, 0.5), (-0.1, 0.5)]
    yc = (0.1 * 0.25 + 0.08 * 0.55) / 0.18
    assert seccion_desde_poligono("T", t).Q_max == pytest.approx(0.2 * yc ** 2 / 2, rel=5e-3)   # alma bajo el eje neutro


def test_ninguna_muestra_supera_su_curva_de_pandeo():
    E, fy, A = 200e9, 250e6, 1e-3
    lc = math.sqrt(2 * math.pi ** 2 * E / fy)
    for lam, reg in ((lc * 0.98, "johnson"), (lc * 1.02, "euler")):
        r = u.propagar_pandeo(math.pi ** 2 * E / lam ** 2 * A, lam, reg, E, 0.05, fy, 0.10, A, 0.02, [(5e4, 0.1, None)])
        rng = u._rng()
        d = u.muestrear_normal(1.0, 0.02, u.N_SIMULATIONS, rng)
        Es = u.muestrear_normal(E, 0.05, u.N_SIMULATIONS, rng)
        fs = u.muestrear_normal(fy, 0.10, u.N_SIMULATIONS, rng)
        p = []
        for di, e, f in zip(d, Es, fs):
            li = lam / di
            p.append(A * di * (math.pi ** 2 * e / li ** 2 if li > math.sqrt(2 * math.pi ** 2 * e / f)
                               else f * (1 - f * li ** 2 / (4 * math.pi ** 2 * e))))
        assert r.carga_critica.mean == pytest.approx(np.mean(p), rel=1e-12)
        assert r.carga_critica.p05 == pytest.approx(np.percentile(p, 5), rel=1e-12)


def test_sin_monte_carlo_no_hay_ceros_y_con_el_hay_dos_estados_limite():
    e = elemento_desde_deteccion("viga")
    c = [CargaAplicada(tipo=TipoCarga.DISTRIBUIDA_UNIFORME, magnitud=5000.0)]
    r = MotorDeformacion().analizar_elemento(e, c, run_montecarlo=False)
    assert r.probabilidad_falla is None and r.indice_confiabilidad is None and r.esfuerzo_p95 is None
    r = MotorDeformacion().analizar_elemento(e, c, run_montecarlo=True)
    assert 0 <= r.probabilidad_falla <= 1 and 0 <= r.probabilidad_falla_deflexion <= 1
    assert r.indice_confiabilidad_deflexion != r.indice_confiabilidad
