"""Las vigas también llevan δs (C.10.10.7.1, A.6.2.3.2): antes solo se amplificaban las columnas (#559)."""
import dataclasses
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import diseno_edificio_3d as de  # noqa: E402
from src import diseno_por_pisos as pp  # noqa: E402
from src import diseno_portico as dp  # noqa: E402
from src import segundo_orden as so  # noqa: E402


def test_q_y_delta_a_mano():
    # 2 pisos de 3 m; V = 30 y 20 kN; Δ = 10 y 5 mm; ΣP = 1800 y 800 kN → Q = 0,20 y 0,0667
    q = so.q_entrepisos([1800.0, 800.0], [10.0, 20.0], [0.010, 0.015], [3.0, 3.0])
    assert q == pytest.approx([0.20, 800 * 0.005 / 60])
    assert so.delta_s(0.20) == pytest.approx(1.25) and so.delta_s(0.05) == 1.0 and math.isinf(so.delta_s(0.34))
    assert so.delta_nudo(list(q), 1) == pytest.approx(1.25)                   # nudo entre los dos pisos: manda el mayor
    assert so.delta_nudo(list(q), 2) == pytest.approx(1 / (1 - 800 * 0.005 / 60))
    assert so.q_entrepisos([[1.0, 1.0]], [[0.0, 0.0]], [[0.0, 0.0]], [3.0, 3.0]).tolist() == [[0.0, 0.0]]


def _portico(**k):
    return dp.ProyectoPortico(**{**dict(luces_m=(6.0, 6.0), alturas_piso_m=(3.5,) * 6, carga_muerta_kn_m=30.0, carga_viva_kn_m=10.0,
                                        columna_mm=(400.0, 400.0), calidad_concreto="3000", capacidad="DMO",
                                        fuerzas_laterales_kn=(10.0, 20.0, 30.0, 40.0, 50.0, 60.0)), **k})


def test_el_portico_plano_amplifica_solo_el_sismo_y_las_dos_rutas_coinciden():
    p = _portico()
    b, h = 300.0, 500.0
    lote, _tpl, nid, nx, ny, *_ = dp._lote_vectorizado(p, None, np.array([b]), np.array([h]))
    modelo, vigas, res, w = dp._analizar(p, b, h)
    q = max(dp._q_escalar(p, res, p.fuerzas_laterales_kn, nid, nx, ny))
    assert lote.q_max[0] == pytest.approx(q, rel=1e-9) and 0.05 < q < so.Q_MAX
    sin, _ = dp._demanda(p, modelo, vigas, res, w, h)
    con, _ = dp._demanda(p, modelo, vigas, res, w, h, so.delta_s(q))
    assert lote.m_neg[0] == pytest.approx(con.M_neg_apoyo, rel=1e-9) and con.M_neg_apoyo > sin.M_neg_apoyo
    assert lote.v_max[0] == pytest.approx(con.V_max, rel=1e-9) and con.V_gravedad == sin.V_gravedad
    solo_e, _ = dp._demanda(p, modelo, vigas, {**res, "D": res["D"], "L": res["L"]}, w, h, 1.0)
    assert solo_e.M_neg_apoyo == sin.M_neg_apoyo


def test_por_pisos_da_el_mismo_q_que_el_portico_de_seccion_unica():
    p = _portico()
    asign = tuple(pp.Seccion(400.0, 300.0, 500.0) for _ in p.alturas_piso_m)
    a = pp._analizar_asignacion(p, asign, None)
    lote, *_ = dp._lote_vectorizado(p, None, np.array([300.0]), np.array([500.0]))
    assert max(pp.q_pisos(p, asign, a)) == pytest.approx(lote.q_max[0], rel=1e-9)


@pytest.fixture(scope="module")
def edificio():
    """El de la auditoría: 15 pisos, 2×2 vanos de 6×5 m, Aa = Av = 0,25, suelo D."""
    p = de.ProyectoEdificio3D(luces_x_m=(6.0, 6.0), luces_y_m=(5.0, 5.0), alturas_piso_m=(3.0,) * 15, columnas_mm=(500.0,) * 15,
                              vigas_mm=((300.0, 500.0),) * 15, carga_muerta_kpa=6.0, carga_viva_kpa=2.0, aa=0.25, av=0.25,
                              perfil_suelo="D", capacidad="DES")
    m = de.construir_modelo(p)
    sis = de.analisis_sismico(p, m)
    der = de._s3.analizar_fhe(m.portico, m.pisos, sis["x"]["Fs_deriva_kn"], sis["y"]["Fs_deriva_kn"], "general", True)
    F, res = de._resolver_casos(p, m, sis, der["Ax"])
    return p, m, sis, F, res


def test_en_el_edificio_3d_la_viga_recibe_el_mismo_delta_que_la_columna(edificio):
    p, m, sis, F, res = edificio
    _n, C, es_e = de.combinaciones()
    q = [de._q_entrepiso(p, m, F, res, k, sis) for k in range(15)]
    nivel = int(np.argmax(q)) + 1
    ds = so.delta_nudo(q, nivel)
    assert ds > 1.1
    dem_col, _e, q_col = de._demanda_columnas(p, m, F, C, es_e, res, nivel - 1, de._vg.Materiales(fc=p.fc_mpa, fy=p.fy_mpa, fyt=p.fy_mpa), sis)
    assert q_col == q[nivel - 1] and dem_col.delta_s == pytest.approx(so.delta_s(q_col))
    sin, _ = de._demanda_vigas(p, m, F, C, nivel)
    con, _ = de._demanda_vigas(p, m, F, C, nivel, delta_s=ds)
    grav, _ = de._demanda_vigas(p, m, F, C[~es_e], nivel)
    assert con.M_neg_apoyo > 1.05 * sin.M_neg_apoyo and con.V_gravedad == sin.V_gravedad
    assert de._demanda_vigas(p, m, F, C[~es_e], nivel, delta_s=ds)[0].M_neg_apoyo == grav.M_neg_apoyo      # la gravedad no se amplifica


def test_el_diseno_3d_usa_la_demanda_amplificada(edificio, monkeypatch):
    p, m, sis, F, res = edificio
    visto = []
    original = de._demanda_vigas
    monkeypatch.setattr(de, "_demanda_vigas", lambda *a, **k: visto.append(a[8]) or original(*a, **k))
    de.disenar_edificio(dataclasses.replace(p))
    q = [de._q_entrepiso(p, m, F, res, k, sis) for k in range(15)]
    assert visto == pytest.approx([so.delta_s(min(max(q[n - 1:n + 1]), so.Q_MAX)) for n in range(1, 16)])
