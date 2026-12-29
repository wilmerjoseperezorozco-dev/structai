"""Espectro A.2.6 por municipio (#135). Valores calculados a mano con las tablas A.2.4-3/-4 y A.2.5-1."""
import pytest
from pydantic import ValidationError

from src import a4
from src.espectro import EspectroRequest, espectro_diseno


def _sa(r, T):
    return next(p for p in r.curva if abs(p.T_s - T) < 1e-9)


def test_bogota_perfil_d_a_mano_y_advierte_microzonificacion():
    """Bogotá: Aa = 0,15, Av = 0,20 (A-4). Perfil D: Fa entre 1,6 (0,1) y 1,4 (0,2) → 1,5; Fv en Av = 0,2 → 2,0. I = 1,0.
    T0 = 0,1·0,2·2,0/(0,15·1,5) = 0,17778; TC = 0,48·0,4/0,225 = 0,85333; TL = 2,4·2,0 = 4,8 s.
    Meseta = 2,5·0,15·1,5 = 0,5625; Sa(1,0) = 1,2·0,2·2,0/1,0 = 0,48; Sa(6,0) = 0,48/6 = 0,08 y mínimo A.2.6-5
    = 1,2·0,2·2,0·4,8/36 = 0,064."""
    r = espectro_diseno(EspectroRequest(municipio="Bogotá", perfil_suelo="D", grupo_uso="I", periodos_s=[6.0]))
    assert (r.aa, r.av, r.codigo_dane, r.origen_coeficientes) == (0.15, 0.2, "11001", "apendice_a4")
    assert r.fa == pytest.approx(1.5) and r.fv == pytest.approx(2.0) and r.coef_importancia == 1.0
    assert r.t0_s == pytest.approx(0.17778, abs=1e-4) and r.tc_s == pytest.approx(0.85333, abs=1e-4)
    assert r.tl_s == pytest.approx(4.8) and r.sa_meseta_g == pytest.approx(0.5625)
    assert _sa(r, 0.5).sa_g == pytest.approx(0.5625)
    assert _sa(r, 1.0).sa_g == pytest.approx(0.48) and _sa(r, 1.0).sa_minimo_permitido_g is None
    p6 = r.periodos_consultados[0]
    assert p6.sa_g == pytest.approx(0.08, abs=1e-5) and p6.sa_minimo_permitido_g == pytest.approx(0.064, abs=1e-5)
    assert r.microzonificacion.estado == "verificada"
    assert any("REEMPLAZA" in a and "523" in a for a in r.advertencias)


def test_manual_perfil_c_grupo_iii_a_mano():
    """Aa = Av = 0,25, perfil C: Fa entre 1,2 y 1,1 → 1,15; Fv entre 1,6 y 1,5 → 1,55. Grupo III: I = 1,25.
    Meseta = 2,5·0,25·1,15·1,25 = 0,8984375; TC = 0,48·0,25·1,55/(0,25·1,15) = 0,64696; Sa(1,0) = 1,2·0,25·1,55·1,25
    = 0,58125."""
    r = espectro_diseno(EspectroRequest(aa=0.25, av=0.25, perfil_suelo="C", grupo_uso="III"))
    assert r.origen_coeficientes == "dato_del_usuario" and r.coef_importancia == 1.25
    assert r.fa == pytest.approx(1.15) and r.fv == pytest.approx(1.55)
    assert r.sa_meseta_g == pytest.approx(0.8984375, abs=1e-5)
    assert r.tc_s == pytest.approx(0.64696, abs=1e-4)
    assert _sa(r, 1.0).sa_g == pytest.approx(0.58125, abs=1e-5)
    assert r.microzonificacion.estado == "no_registrada"
    assert any("no se verificaron" in a for a in r.advertencias)


def test_barranquilla_sin_microzonificacion_y_curva_ordenada():
    r = espectro_diseno(EspectroRequest(codigo_dane="08001", perfil_suelo="D", grupo_uso="I"))
    assert (r.aa, r.av) == (0.1, 0.1) and r.microzonificacion.estado == "no_registrada"
    ts = [p.T_s for p in r.curva]
    assert ts == sorted(ts) and ts[0] == 0.0 and ts[-1] >= 4.0
    assert all(b.sa_g <= a.sa_g + 1e-12 for a, b in zip(r.curva, r.curva[1:]))  # no crece con T


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        EspectroRequest(perfil_suelo="D", grupo_uso="I")                          # sin lugar ni coeficientes
    with pytest.raises(ValueError):
        EspectroRequest(municipio="Cali", aa=0.25, av=0.25, perfil_suelo="D", grupo_uso="I")
    with pytest.raises(ValueError):
        EspectroRequest(aa=0.25, perfil_suelo="D", grupo_uso="I")                 # falta Av
    with pytest.raises(ValueError):
        EspectroRequest(municipio="Cali", perfil_suelo="F", grupo_uso="I")        # F exige estudio particular
    with pytest.raises(a4.MunicipioNoEncontrado):
        espectro_diseno(EspectroRequest(codigo_dane="99999", perfil_suelo="D", grupo_uso="I"))


def test_grupo_de_uso_es_obligatorio_869():
    # Omitirlo daba I = 1,00 sin avisar; en un grupo IV el espectro quedaba 33 % abajo
    with pytest.raises(ValidationError, match="grupo_uso"):
        EspectroRequest(aa=0.25, av=0.25, perfil_suelo="C")
    sa = {g: espectro_diseno(EspectroRequest(aa=0.25, av=0.25, perfil_suelo="C", grupo_uso=g)).sa_meseta_g
          for g in ("I", "IV")}
    assert sa["IV"] == pytest.approx(1.5 * sa["I"], abs=1e-4)


# ── #838: períodos finitos, no booleanos ──────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("t", [float("nan"), float("inf"), float("-inf"), True, False])
def test_periodo_no_finito_o_booleano_se_rechaza(t):
    with pytest.raises(ValidationError):
        EspectroRequest(aa=0.15, av=0.2, perfil="D", grupo_uso="I", periodos_s=[t])


def test_punto_directo_rechaza_nan():
    from src.espectro import _punto
    with pytest.raises(ValueError, match="real finito"):
        _punto(float("nan"), 0.15, 0.2, 1.3, 2.0, 1.0, 4.8)


def test_perfil_e_con_tl_largo_no_pide_mas_de_diez_segundos_1629():
    """Av = 0,1 y perfil E: Fv = 3,5, TL = 8,4 s y 1,25·TL = 10,5 s, más que el tope de 10 s de los periodos consultables."""
    r = espectro_diseno(EspectroRequest(aa=0.1, av=0.1, perfil_suelo="E", grupo_uso="I"))
    assert r.tl_s == pytest.approx(8.4) and max(p.T_s for p in r.curva) == 10.0
    assert any(p.T_s == pytest.approx(8.4) for p in r.curva)
