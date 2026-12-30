"""#136: precisión en los bordes y aviso de estrato grueso."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.consolidacion import asentamiento_primario  # noqa: E402
from src.contrato_api import SolicitudAsentamiento, SolicitudMulticapa, asentamiento_contrato, multicapa_contrato  # noqa: E402
from src.portante import _factores_inclinacion, capacidad_portante_general  # noqa: E402

A = dict(cc=0.3, cr=0.05, e0=1.0, espesor_m=5.0, sigma0_kpa=100.0)


def test_incrementos_diminutos_y_continuidad_en_la_preconsolidacion():
    assert asentamiento_primario(**A, sigma_p_kpa=100.0, delta_kpa=1e-15) == pytest.approx(3.2572e-18, rel=1e-4)
    antes, despues = (asentamiento_primario(**A, sigma_p_kpa=150.0, delta_kpa=50.0 + d) for d in (-1e-9, 1e-9))
    assert despues == pytest.approx(antes, rel=1e-8)
    assert asentamiento_primario(**A, sigma_p_kpa=150.0, delta_kpa=100.0) == pytest.approx(
        2.5 * (0.05 * math.log10(1.5) + 0.3 * math.log10(200 / 150)), rel=1e-12)


def test_factores_de_profundidad_e_inclinacion_no_pierden_cifras_con_friccion_casi_nula():
    kw = dict(c_kpa=25.0, gamma_kn_m3=18.0, B_m=2.0, L_m=3.0, Df_m=1.0, nivel_freatico_m=None)
    assert capacidad_portante_general(phi_deg=1e-15, **kw)["dc"] == pytest.approx(1 + 1 / (math.pi + 2), rel=1e-9)
    r = capacidad_portante_general(phi_deg=30.0, **kw)
    assert r["dc"] == pytest.approx(r["dq"] - (1 - r["dq"]) / (r["Nc"] * math.tan(math.radians(30))), rel=1e-12)
    f = dict(c_kpa=25.0, V_kn=500.0, H_kn=50.0, area_ef_m2=6.0, nc=math.pi + 2, razon_ef=0.5)
    assert _factores_inclinacion(phi_deg=1e-12, **f)[0] == pytest.approx(_factores_inclinacion(phi_deg=0.0, **f)[0], rel=1e-6)


def _perfil(n):
    h = 5.0 / n
    capas = [dict(espesor_m=h, z_medio_m=1 + (j + 0.5) * h, sigma0_kpa=10 * (1 + (j + 0.5) * h), sigma_p_kpa=10 * (1 + (j + 0.5) * h),
                  cc=0.3, cr=0.05, e0=1.0, cv_m2_dia=0.01, hdr_m=h / 2) for j in range(n)]
    return asentamiento_contrato(SolicitudAsentamiento(q_kpa=100, B_m=2, L_m=3, estratos=capas, metodo="boussinesq", tipo_cimentacion="aislada"))


def test_un_estrato_grueso_avisa_y_subdividido_converge_a_la_integral():
    gruesa, fina = _perfil(1), _perfil(16)
    assert gruesa.valor["asentamiento_total_mm"] == pytest.approx(142.24, abs=0.05)
    assert fina.valor["asentamiento_total_mm"] == pytest.approx(214.262, rel=0.005)          # cuadratura independiente
    assert any("Estrato grueso" in a for a in gruesa.advertencias) and not any("Estrato grueso" in a for a in fina.advertencias)


def test_en_t_cero_el_grado_es_cero_y_no_acusa_a_la_malla():
    r = multicapa_contrato(SolicitudMulticapa(capas=[dict(espesor_m=5, cv_m2_dia=0.01, mv_kpa_inv=0.0002, delta_sigma_kpa=100)],
                                              tiempos_dias=[0, 100], drenaje_superior=True, drenaje_inferior=True, nodos_por_capa=40))
    assert r.valor["grado"][0] == 0.0 and not any("no resuelve" in a for a in r.advertencias)


def test_un_estrato_grueso_que_decide_el_limite_deja_el_cumplimiento_sin_evaluar():
    """Caso de la auditoría: 294,8 mm con un punto medio, más de 300 al dividir el estrato."""
    from src.contrato_api import SolicitudAsentamientoTotal, asentamiento_total_contrato
    campos = dict(q_kpa=260.0, B_m=2.0, L_m=3.0, es_kpa=100_000.0, nu=0.3, metodo="boussinesq", tipo_cimentacion="aislada",
                  huecos_no_compresibles="Relleno estructural compactado, sondeo 3", estratos=[dict(
        espesor_m=5.0, z_medio_m=3.5, sigma0_kpa=35.0, sigma_p_kpa=35.0, cc=0.3, cr=0.05, e0=1.0, cv_m2_dia=1.0, hdr_m=2.5, c_alfa=None,
        secundaria_no_aplicable="Arena limosa sin compresión secundaria apreciable, según el estudio")])
    campos = {k: v for k, v in campos.items() if k in SolicitudAsentamientoTotal.model_fields}
    r = asentamiento_total_contrato(SolicitudAsentamientoTotal(**campos))
    assert r.valor["asentamiento_total_20_anios_mm"] < 300 and r.valor["cumple_asentamiento_total"] is None
    assert any("sin evaluar hasta tener" in a for a in r.advertencias)
    menor = asentamiento_total_contrato(SolicitudAsentamientoTotal(**{**campos, "q_kpa": 100.0}))
    assert menor.valor["cumple_asentamiento_total"] is True
