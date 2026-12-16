"""#783: dependencia entre cargas en el Monte Carlo de flexión."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import uncertainty as u  # noqa: E402
from src.clasificador import elemento_desde_deteccion  # noqa: E402
from src.engine import MotorDeformacion  # noqa: E402
from src.models import CargaAplicada, TipoCarga  # noqa: E402

N = 40_000


def _std_dos_iguales(grupo_a, grupo_b):
    # E, fy y dimensión sin dispersión: solo varían las cargas
    cargas = [u.ContribucionCarga(v_det=1.0, M_det=1.0, carga_mean=10.0, cov_carga=0.2, grupo=grupo_a),
              u.ContribucionCarga(v_det=1.0, M_det=1.0, carga_mean=10.0, cov_carga=0.2, grupo=grupo_b)]
    r = u.propagar_flexion(cargas, S_det=1.0, E_mean=1.0, cov_E=0.0, fy_mean=1e9, cov_fy=0.0,
                           deflexion_admisible=10.0, cov_dimension=0.0, N=N)
    return r.deflexion.std, r


def test_extremos_analiticos_independiente_y_perfecta():
    s_ind, r_ind = _std_dos_iguales(None, None)
    s_cor, r_cor = _std_dos_iguales("viva", "viva")
    sigma = 0.2   # v = Σ v_det·q/μ: cada término tiene σ = COV
    assert s_ind == pytest.approx(np.sqrt(2) * sigma, rel=0.03)      # Var = 2σ²
    assert s_cor == pytest.approx(2 * sigma, rel=0.03)               # Var = 4σ²
    assert s_cor / s_ind == pytest.approx(np.sqrt(2), rel=0.04)
    assert "independientes" in r_ind.supuesto_dependencia and "supuesto" in r_ind.supuesto_dependencia
    assert "ρ = 1" in r_cor.supuesto_dependencia and "«viva» (2 cargas)" in r_cor.supuesto_dependencia


def test_grupos_distintos_equivalen_a_independencia():
    s_ind, _ = _std_dos_iguales(None, None)
    s_dist, _ = _std_dos_iguales("a", "b")
    assert s_dist == pytest.approx(s_ind, rel=0.03)


def test_viga_beta_baja_si_las_cargas_son_de_la_misma_fuente():
    viga = elemento_desde_deteccion("viga")
    def cargas(g):
        return [CargaAplicada(tipo=TipoCarga.PUNTUAL, magnitud=20_000, posicion=0.3, cov_carga=0.25, grupo_correlacion=g),
                CargaAplicada(tipo=TipoCarga.PUNTUAL, magnitud=20_000, posicion=0.7, cov_carga=0.25, grupo_correlacion=g)]
    ind = MotorDeformacion().analizar_elemento(viga, cargas(None))
    cor = MotorDeformacion().analizar_elemento(viga, cargas("equipo"))
    assert cor.esfuerzo_std > ind.esfuerzo_std
    assert cor.indice_confiabilidad < ind.indice_confiabilidad
    assert "independientes" in ind.supuesto_dependencia_cargas
    assert any("ρ = 1" in n for n in cor.notas)


def test_sin_grupos_el_muestreo_no_cambia():
    """Mismo flujo de números aleatorios que antes de #783 cuando nadie declara grupos."""
    cargas = [u.ContribucionCarga(v_det=1.0, M_det=2.0, carga_mean=5.0, cov_carga=0.1),
              u.ContribucionCarga(v_det=0.5, M_det=1.0, carga_mean=3.0, cov_carga=0.3)]
    r = u.propagar_flexion(cargas, 1.0, 1.0, 0.05, 1e9, 0.0, 100.0, N=2000)
    rng = u._rng()
    f = u.muestrear_normal(1.0, 0.02, 2000, rng); E = u.muestrear_normal(1.0, 0.05, 2000, rng)
    u.muestrear_normal(1e9, 0.0, 2000, rng)
    v = sum(c.v_det * u.muestrear_normal(c.carga_mean, c.cov_carga, 2000, rng, piso_relativo=0.0) / c.carga_mean
            for c in cargas) * (1.0 / E) / f ** 3
    assert r.deflexion.mean == pytest.approx(float(np.mean(np.abs(v))), rel=1e-12)
