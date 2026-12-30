"""#447: quien consuma solo `para_motores` debe ver las mismas reservas del ensayo que ve el laboratorio."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import src as g  # noqa: E402


def test_discrepancia_de_metodos_viaja_con_sigma_p():
    pares = zip([10, 25, 50, 100, 200, 400], [.9233971132, .9064432356, .8606784140, .8386351290, .7748604335, .7179590733])
    r = g.consolidacion(g.SolicitudConsolidacion(e0=1, puntos=[dict(sigma_v_kpa=s, e=e) for s, e in pares]))
    pm = r.valor.para_motores
    assert max(pm.sigma_p_rango_kpa) / min(pm.sigma_p_rango_kpa) > 1.25
    assert any("difieren más de 25 %" in a for a in pm.advertencias) and any("Cr se estimó" in a for a in pm.advertencias)
    assert set(pm.advertencias) <= set(r.advertencias) and len(r.advertencias) == len(set(r.advertencias))


def _cd(u):
    ens = [dict(sigma3_kpa=s, desviador_falla_kpa=2 * s, **({} if u is None else {"u_falla_kpa": u})) for s in (50, 100, 200)]
    return g.triaxial(g.SolicitudTriaxial(tipo="CD", cohesion_nula=True, ensayos=ens))


def test_supuesto_de_contrapresion_viaja_con_c_y_phi():
    r = _cd(None)
    assert round(r.valor.para_motores.phi_deg, 6) == 30.0                       # sen φ = d/(2σ3 + d) = 0,5
    assert any("se tomó u = 0" in a for a in r.valor.para_motores.advertencias)
    assert not any("se tomó u = 0" in a for a in _cd(0.0).valor.para_motores.advertencias)


def test_corte_directo_no_arrastra_avisos_del_residual():
    r = g.corte_directo(g.SolicitudCorteDirecto(probetas=[
        dict(sigma_normal_kpa=s, tau_pico_kpa=t, tau_residual_kpa=q) for s, t, q in ((50, 30, 20), (100, 60, 20.5), (200, 120, 90))]))
    assert any(a.startswith("Residual") for a in r.advertencias)
    assert not any(a.startswith("Residual") for a in r.valor.para_motores.advertencias)
