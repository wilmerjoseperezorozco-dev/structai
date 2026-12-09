"""Indicador R_piso (teoría E, #642): casos a mano, igualdad con la validación, ámbito y abstención."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validacion"))
import he5b_muros_607 as hm  # noqa: E402
import teoria_e3_irregular as e3  # noqa: E402

from src.diafragma_r_piso import (R_ESTRELLA, MuroIn, SolicitudRPiso, deriva_muro_max, ec_kn_m2,  # noqa: E402
                                  flecha_viga, r_piso, verificar_r_piso)


def _muros_extremos(L, ny, tw=0.20):
    lx, ly = 3 * L, ny * L
    return [MuroIn(direccion="x", posicion_m=0.0, longitud_m=L, espesor_m=tw),
            MuroIn(direccion="x", posicion_m=ly, longitud_m=L, espesor_m=tw),
            MuroIn(direccion="y", posicion_m=0.0, longitud_m=L, espesor_m=tw),
            MuroIn(direccion="y", posicion_m=lx, longitud_m=L, espesor_m=tw)]


def _sol(L=6.0, ny=4, N=6, t=0.10, fe=0.5, irr=(), muros=None, H=3.0):
    return SolicitudRPiso(largo_x_m=3 * L, largo_y_m=ny * L, espesor_losa_m=t, fc_mpa=28.0, factor_rigidez_losa=fe,
                          n_pisos=N, altura_entrepiso_m=H, muros=muros or _muros_extremos(L, ny),
                          irregularidades_planta=list(irr))


def test_flecha_viga_simplemente_apoyada_a_mano():
    # w = 1, S = 18, B = 24, t = 0,1, E = 10⁷: 5wS⁴/(384EI) + wS²/(8·κGA), κ = 5/6, G = E/2,4.
    S, B, t, E = 18.0, 24.0, 0.10, 1.0e7
    EI, kGA = E * t * B**3 / 12, 5 / 6 * E / 2.4 * t * B
    a_mano = 5 * S**4 / (384 * EI) + S**2 / (8 * kGA)
    assert flecha_viga(S, B, t, E, [0.0, S]) == pytest.approx(a_mano, rel=1e-3)


def test_deriva_voladizo_un_piso_a_mano():
    # Un piso, F = 1 en la punta: Δ = F·H³/(3EI).
    assert deriva_muro_max(1, 2.0e6, [1.0], 3.0) == pytest.approx(27.0 / (3 * 2.0e6))


@pytest.mark.parametrize("d", ["x", "y"])
@pytest.mark.parametrize("ny", [4, 5])
def test_igual_a_la_regla_validada(d, ny):
    L = 6.0
    muros = hm.muros_de("extremos", [L * i for i in range(4)], [L * j for j in range(ny + 1)])
    esperado = e3.r_piso_general(muros, d, 6, L, ny, 0.10, 0.5, 0.20)
    obtenido, lineas = r_piso(_sol(L=L, ny=ny), d)
    assert lineas == 2
    assert obtenido == pytest.approx(esperado, rel=1e-9)


def test_r_estrella_del_ajuste_congelado():
    import json
    aj = json.loads((Path(__file__).resolve().parents[1] / "validacion" / "teoria_e3_ajuste.json").read_text(encoding="utf-8"))
    assert R_ESTRELLA == aj["R_estrella"]


def test_losa_mas_gruesa_baja_r_piso():
    r1, _ = r_piso(_sol(t=0.08), "x")
    r2, _ = r_piso(_sol(t=0.12), "x")
    assert r2 < r1


def test_recomendaciones_a_ambos_lados_del_umbral():
    # ny = 8 (luz 48 m sobre 2 apoyos en X) da R_piso alto; ny = 3 con losa gruesa, bajo.
    alto = verificar_r_piso(_sol(ny=8, t=0.08))
    bajo = verificar_r_piso(_sol(ny=3, t=0.12, L=5.0))
    rx = {d.direccion_carga: d for d in alto.direcciones}["x"]
    assert rx.r_piso > R_ESTRELLA and rx.recomendacion == "MODELAR_SEMIRRIGIDO"
    assert all(d.recomendacion == "SIN_INDICIO_DE_ERROR" for d in bajo.direcciones if d.r_piso <= R_ESTRELLA)
    assert any(d.recomendacion == "SIN_INDICIO_DE_ERROR" for d in bajo.direcciones)


def test_planta_irregular_se_abstiene():
    v = verificar_r_piso(_sol(irr=["2P"]))
    assert all(d.recomendacion == "NO_APLICA" and d.r_piso is None for d in v.direcciones)
    assert all("semirrígido" in d.motivo and "2P" in d.motivo for d in v.direcciones)


def test_una_sola_linea_de_muros_no_aplica():
    L, ny = 6.0, 4
    muros = [MuroIn(direccion="x", posicion_m=0.0, longitud_m=L, espesor_m=0.2),
             MuroIn(direccion="x", posicion_m=0.0, longitud_m=L, espesor_m=0.2),
             MuroIn(direccion="y", posicion_m=0.0, longitud_m=L, espesor_m=0.2),
             MuroIn(direccion="y", posicion_m=3 * L, longitud_m=L, espesor_m=0.2)]
    v = {d.direccion_carga: d for d in verificar_r_piso(_sol(muros=muros)).direcciones}
    assert v["x"].recomendacion == "NO_APLICA" and v["x"].lineas_de_muros == 1
    assert v["y"].r_piso is not None


def test_fuera_de_dominio_avisa():
    v = verificar_r_piso(_sol(N=20, H=3.5))
    assert v.en_borde_dominio
    assert any("número de pisos = 20" in a and "altura de entrepiso" in a for a in v.advertencias)
    assert not verificar_r_piso(_sol()).en_borde_dominio


def test_lenguaje():
    v = verificar_r_piso(_sol())
    texto = " ".join([*v.advertencias, *(d.motivo for d in v.direcciones)]).lower()
    assert "segur" not in texto and "habitable" not in texto
    assert v.estado == "CANDIDATA"


def test_rechaza_campos_extra_y_muro_fuera():
    with pytest.raises(Exception):
        SolicitudRPiso(**_sol().model_dump(), extra=1)
    with pytest.raises(Exception):
        _sol(muros=[MuroIn(direccion="y", posicion_m=99.0, longitud_m=6.0, espesor_m=0.2)])


def test_ec():
    assert ec_kn_m2(28.0) == pytest.approx(4700 * 28**0.5 * 1000)
