"""Medición de zapatas bajo el edificio 3D (#324-C): reacciones, combinaciones B.2.3/B.2.4 y gobierno."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import cimentacion_edificio_3d as ci, diseno_edificio_3d as de  # noqa: E402


def proyecto(**kw):
    base = dict(luces_x_m=(5.0, 5.0), luces_y_m=(5.0, 5.0), alturas_piso_m=(3.0, 3.0), columnas_mm=(350, 350),
                vigas_mm=((300, 400), (300, 400)), carga_muerta_kpa=5.0, carga_viva_kpa=2.0, aa=0.05, av=0.05,
                perfil_suelo="D", divipola="08001")
    base.update(kw)
    return de.ProyectoEdificio3D(**base)


def test_reacciones_de_d_suman_el_peso_y_hay_casos_de_viento():
    p = proyecto(viento=de.VientoB6(v_m_s=36.0, exposicion="D"))
    nodos, r = ci.reacciones_por_caso(p)
    assert len(nodos) == 9
    m = de.construir_modelo(p)
    peso = de.analisis_sismico(p, m)["W_kn"]
    # #1049: W es la masa total de la estructura (A.4.3), así que coincide con la reacción de D
    assert sum(r["D"][n["k"]][0] for n in nodos) == pytest.approx(peso, rel=1e-6)
    assert sum(abs(r["Ex+e"][n["k"]][0]) for n in nodos) < 1e9 and any(c.startswith("W") for c in r)


def test_combinaciones_de_servicio_y_ultimas_de_la_nsr10():
    cs = {n: (s, u) for n, s, u in ci.combinaciones(["D", "L", "Ex+e", "Ex-e", "Ey+e", "Ey-e", "Wx+,GCpi+"])}
    assert cs["D+W[Wx+,GCpi+]"] == ({"D": 1, "Wx+,GCpi+": 1}, {"D": 1.2, "L": 1.0, "Wx+,GCpi+": 1.6})       # B.2.3-5 / B.2.4-4
    assert cs["0.6D+W[Wx+,GCpi+]"] == ({"D": 0.6, "Wx+,GCpi+": 1}, {"D": 0.9, "Wx+,GCpi+": 1.6})            # B.2.3-9 / B.2.4-6
    s, u = cs["0.6D+0.7E[Ex+e+0.3Ey+e+]"]
    assert s == pytest.approx({"D": 0.6, "Ex+e": 0.7, "Ey+e": 0.21}) and u == {"D": 0.9, "Ex+e": 1, "Ey+e": 0.3}  # B.2.3-10


def test_momento_grande_hace_gobernar_la_excentricidad():
    p = proyecto()
    nodos = [{"k": 0, "x": 0.0, "y": 0.0}]
    r = {"D": {0: np.array([1000.0, 0.0, 0.0])}, "L": {0: np.zeros(3)}, "Wx+,GCpi+": {0: np.array([0.0, 0.0, 500.0])}}
    res = ci.disenar_zapatas(p, 500.0, reac=(nodos, r))
    z = res.zapatas[0]
    # 0,6D+W: P = 600 kN, My = 500 kN·m → e = 0,83 m → núcleo L ≥ 6e = 5,0 m (el peso propio y del relleno lo bajan)
    assert z.cumple and z.gobierna == "excentricidad" and z.L_nucleo_mm > z.L_portante_mm
    assert 3000 <= z.L_nucleo_mm <= 5000 and z.L_mm >= z.L_nucleo_mm


def test_sin_momento_gobierna_la_capacidad_portante():
    p = proyecto()
    nodos = [{"k": 0, "x": 0.0, "y": 0.0}]
    r = {"D": {0: np.array([1500.0, 0.0, 0.0])}, "L": {0: np.array([500.0, 0.0, 0.0])}}
    z = ci.disenar_zapatas(p, 200.0, reac=(nodos, r)).zapatas[0]
    assert z.cumple and z.gobierna in ("portante", "estructural") and z.L_nucleo_mm <= z.L_portante_mm
    assert z.L_portante_mm == pytest.approx(math.ceil(math.sqrt(2000 / (200 - 25)) * 20) * 50, abs=150)


def _una(D, E, My_D=0.0, viva=0.0):
    """Una columna con D, L y un caso de viento de axial E (positivo comprime)."""
    return ([{"k": 0, "x": 0.0, "y": 0.0}],
            {"D": {0: np.array([D, 0.0, My_D])}, "L": {0: np.array([viva, 0.0, 0.0])}, "W": {0: np.array([E, 0.0, 0.0])}})


def test_ultima_en_traccion_con_servicio_comprimido_no_cumple():
    """#1385: D = 1000, W = −590. Servicio 0,6D + W = +10 kN; última 0,9D + 1,6W = 900 − 944 = −44 kN. Antes se cambiaba por
    P_u ≈ 0 y la zapata salía «cumple»."""
    res = ci.disenar_zapatas(proyecto(), 200.0, reac=_una(1000.0, -590.0))
    z = res.zapatas[0]
    assert not z.cumple and res.sin_solucion == 1 and res.costo_cop == 0
    assert z.traccion_ultima and not z.traccion_neta
    assert z.p_traccion_kn == pytest.approx(-44.0) and z.comb_traccion == "0.6D+W[W]"
    assert "levantamiento" in z.motivo and "-44.0 kN" in z.motivo


def test_servicio_en_traccion_tampoco_se_salta():
    # 0,6D + W = 600 − 700 = −100 kN: antes la combinación se omitía y la zapata podía salir «cumple»
    z = ci.disenar_zapatas(proyecto(), 200.0, reac=_una(1000.0, -700.0)).zapatas[0]
    assert not z.cumple and z.traccion_neta and z.traccion_ultima


def test_p_u_exactamente_cero_no_se_evalua_y_un_poco_mas_si():
    # 0,9·1600 = 1,6·900: P_u = 0 exacto, con servicio 0,6·1600 − 900 = 60 kN
    z = ci.disenar_zapatas(proyecto(), 200.0, reac=_una(1600.0, -900.0)).zapatas[0]
    assert not z.cumple and z.traccion_ultima and z.p_traccion_kn == pytest.approx(0.0, abs=1e-9)
    z = ci.disenar_zapatas(proyecto(), 200.0, reac=_una(1600.0, -895.0)).zapatas[0]       # P_u = +8 kN
    assert z.cumple and not z.traccion_ultima and z.comb_traccion == ""


def test_peso_que_equilibra_el_levantamiento_por_equilibrio_de_fuerzas():
    """Zapata de 2 × 2 × 0,5 m a 1,5 m: 0,9·(γc·0,5 + 17·1,0)·4 m² es el levantamiento que anula la presión. Se compara el
    signo de q_mín,u de la recta con ΣFz a mano, a los dos lados de ese umbral."""
    gc = ci._zp.PESO_CONCRETO_KN_M3
    W = 0.9 * (gc * 0.5 + 17.0 * 1.0) * 4.0
    from src import transicion_cimentacion_3d as tr
    for P in (-W - 1.0, -W + 1.0):
        q = tr.presiones_losa([(P, 0.0, 0.0)], 2.0, 2.0)[1] + 0.9 * (gc * 0.5 + 17.0)
        assert q * 4.0 == pytest.approx(P + W) and (q < 0) == (P < -W)


def test_troncopiramidal_rechaza_el_despegue_ultimo():
    """P_serv = 1000 sin momento y P_u = 900 con M_u = 900 kN·m en L = 3 m: q_mín,u = 100 + 0,9·peso − 200 < 0 (peso ≈ 29)."""
    suelo, mat = ci._zp.Suelo(q_adm_kpa=300.0), de._vg.Materiales(fc=28.0, fy=420.0, fyt=420.0)
    ok = ci._zp.CargasZapata(P_serv=1000.0, P_u=900.0, My_u=300.0)
    mal = ci._zp.CargasZapata(P_serv=1000.0, P_u=900.0, My_u=900.0)
    assert ci._zt.verificar(3000.0, 700.0, 700.0, 400.0, ok, suelo, mat).cumple
    r = ci._zt.verificar(3000.0, 700.0, 700.0, 400.0, mal, suelo, mat)
    assert not r.cumple and "C.15.4" in r.motivo_fallo
    prism = ci._zp.verificar(3.0, 3.0, 700.0, 400.0, 400.0, mal, suelo, mat)                # el mismo veredicto que la prismática
    assert not prism.cumple and prism.q_min_ult < 0
    with pytest.raises(ValueError, match="tracción"):
        ci._zt.verificar(3000.0, 700.0, 700.0, 400.0, ci._zp.CargasZapata(P_serv=10.0, P_u=-5.0), suelo, mat)
