"""#1342: el máximo de VQ/(I·b) es exacto. #1335: pandeo con carga nula."""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import SolicitudFlexionSeccion, SolicitudPandeo, flexion_contrato, pandeo_contrato


def _sec(*r, v=50.0):
    return flexion_contrato(SolicitudFlexionSeccion(
        rectangulos=[dict(b_mm=b, h_mm=h, x_mm=0, y_mm=y, hueco=hu, **({"e_mpa": e} if e else {})) for b, h, y, hu, e in r],
        mx_knm=0, my_knm=0, n_kn=0, vy_kn=v, cortes_y_mm=[])).valor


def _denso(r, v, n=20001):
    """Búsqueda independiente: Q por suma directa sobre n alturas, sin usar el motor."""
    w = lambda hu, e: (-1 if hu else 1) * (e or 1.0)  # noqa: E731
    A = sum(w(hu, e) * b * h for b, h, y, hu, e in r)
    yc = sum(w(hu, e) * b * h * y for b, h, y, hu, e in r) / A
    I = sum(w(hu, e) * (b * h ** 3 / 12 + b * h * (y - yc) ** 2) for b, h, y, hu, e in r)
    lo, hi = min(y - h / 2 for b, h, y, hu, e in r), max(y + h / 2 for b, h, y, hu, e in r)
    m = 0.0
    for k in range(1, n):
        z = lo + (hi - lo) * k / n
        ancho = sum((-1 if hu else 1) * b for b, h, y, hu, e in r if y - h / 2 < z < y + h / 2)
        q = sum(w(hu, e) * b * (y + h / 2 - max(z, y - h / 2)) * ((y + h / 2 + max(z, y - h / 2)) / 2 - yc)
                for b, h, y, hu, e in r if y + h / 2 > z)
        if ancho > 0:
            m = max(m, abs(v * 1e3 * q / (I * ancho)))
    return m


def test_rectangulo_y_te_a_mano():
    """Rectángulo: 1,5·V/A en el centro. T de ala 200×50 y alma 50×200: ȳ = 162,5; I = 1,1354e8; Qmáx = 50·162,5²/2."""
    v = _sec((100, 300, 0, False, None))
    assert v.tau_max_mpa == pytest.approx(1.5 * 50e3 / 3e4) and v.y_tau_max_mm == pytest.approx(0)
    t = _sec((50, 200, 100, False, None), (200, 50, 225, False, None))
    I = 50 * 200 ** 3 / 12 + 1e4 * 62.5 ** 2 + 200 * 50 ** 3 / 12 + 1e4 * 62.5 ** 2
    assert t.yc_mm == pytest.approx(162.5)
    assert t.tau_max_mpa == pytest.approx(50e3 * 50 * 162.5 ** 2 / 2 / (I * 50))


def test_maximo_contra_busqueda_densa():
    """40 secciones apiladas al azar, unas con dos materiales: la búsqueda densa nunca supera al motor."""
    rng = random.Random(3)
    for k in range(40):
        y, r = 0.0, []
        for _ in range(rng.randint(1, 5)):
            h = rng.uniform(5, 200)
            r.append((rng.uniform(8, 300), h, y + h / 2, False, rng.choice([2e5, 2.5e4]) if k % 2 else None))
            y += h
        v = rng.choice([-80.0, 80.0])
        m, d = _sec(*r, v=v).tau_max_mpa, _denso(r, v, 4001)
        assert d <= m * (1 + 1e-9) and d >= 0.97 * m


def test_seccion_cortada_por_un_hueco_se_abstiene():
    with pytest.raises(ValueError, match="no tiene material"):
        _sec((100, 300, 0, False, None), (100, 20, 40, True, None))


@pytest.mark.parametrize("p,fs", [(0.0, None), (1e-3, 1e5), (10.0, 10.0)])
def test_pandeo_con_carga_nula_y_pequena(p, fs):
    v = pandeo_contrato(SolicitudPandeo(e_mpa=200000, fy_mpa=250, area_mm2=5000, inercia_mm4=5e6, longitud_m=4,
                                        apoyos="articulado_articulado", p_kn=p)).valor
    assert v.abstencion is None and v.carga_critica_kn > 0
    if fs is None:
        assert v.factor_seguridad is None and v.factor_amplificacion == 1 and "sin demanda" in " ".join(v.pasos)
    else:
        assert v.factor_seguridad == pytest.approx(v.carga_critica_kn / p) and v.factor_seguridad > fs
