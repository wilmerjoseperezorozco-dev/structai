"""Verificación (no validación) de motor-columnas F0 (#490): cálculos a mano independientes, fronteras de régimen y
la cota de Euler (la capacidad nunca supera la carga crítica elástica)."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import familias as f
from src import secciones as s


# ------------------------------------------------------------------ secciones

def test_radio_de_giro_de_un_culmo_coincide_con_g_12_9_4():
    de, t = 100.0, 10.0
    r = s.culmos(de, t, [(0, 0)], unidos=False).r_min
    assert r == pytest.approx(math.sqrt(de ** 2 + (de - 2 * t) ** 2) / 4)


def test_culmos_unidos_suman_steiner_y_sueltos_no():
    c = s.tubo_circular(100, 10)
    sueltos = s.culmos(100, 10, [(0, 0), (100, 0)], unidos=False)
    unidos = s.culmos(100, 10, [(0, 0), (100, 0)], unidos=True)
    assert sueltos.i_min == pytest.approx(2 * c.i_min)
    assert unidos.i_max == pytest.approx(2 * (c.i_min + c.area * 50 ** 2))
    assert unidos.i_min == pytest.approx(2 * c.i_min)                 # alrededor del eje que pasa por los centros


def test_perfil_i_y_tubos_a_mano():
    p = s.perfil_i(300, 200, 15, 10)
    assert p.area == pytest.approx(2 * 200 * 15 + 270 * 10)
    assert p.i_min == pytest.approx(2 * 15 * 200 ** 3 / 12 + 270 * 10 ** 3 / 12)
    t = s.tubo_rectangular(200, 200, 10)
    assert t.area == pytest.approx(200 ** 2 - 180 ** 2)
    with pytest.raises(ValueError):
        s.tubo_circular(100, 60)


# ------------------------------------------------------------------ acero laminado F.2.5.3

def _hss(l_mm, fy=350.0, b=200.0, t=10.0):
    return f.acero_laminado(s.tubo_rectangular(b, b, t), "tubo_rectangular", {"pared": (b - 3 * t) / t}, fy, 1.0, l_mm)


def test_acero_f_2_5_3_inelastico_a_mano():
    sec = s.tubo_rectangular(200, 200, 10)
    r = _hss(3000)
    klr = 3000 / sec.r_min
    fe = math.pi ** 2 * 200000 / klr ** 2
    assert fe >= 0.44 * 350
    assert r.regimen == "inelastico"
    assert r.capacidad_kN == pytest.approx(0.9 * 0.658 ** (350 / fe) * 350 * sec.area / 1e3)


def test_acero_f_2_5_3_elastico_y_frontera_4_71():
    sec = s.tubo_rectangular(200, 200, 10)
    lim = 4.71 * math.sqrt(200000 / 350)                               # frontera en KL/r
    l_frontera = lim * sec.r_min
    a, b = _hss(l_frontera * 0.999), _hss(l_frontera * 1.001)
    assert (a.regimen, b.regimen) == ("inelastico", "elastico")
    assert a.capacidad_kN == pytest.approx(b.capacidad_kN, rel=5e-3)   # las dos ramas empalman en Fe = 0,44Fy
    assert b.nominal_kN == pytest.approx(0.877 * b.pcr_euler_kN)


def test_acero_rechaza_elementos_esbeltos_f_2_2_4():
    with pytest.raises(ValueError, match="F.2.5.7"):
        _hss(3000, b=400, t=6)


def test_acero_corto_tiende_a_fluencia():
    r = _hss(50)
    assert r.nominal_kN == pytest.approx(350 * r.area_mm2 / 1e3, rel=2e-3)


# ------------------------------------------------------------------ CFST F.2.9.2.2

def _cfst_circ(l_mm, d=300.0, t=8.0, fy=350.0, fc=28.0):
    return f.cfst("tubo_circular", s.tubo_circular(d, t), s.circular(d - 2 * t), d / t, fy, fc, 2300, 1.0, l_mm)


def test_cfst_compacto_a_mano():
    d, t, fy, fc, wc = 300.0, 8.0, 350.0, 28.0, 2300.0
    ac_, cc = s.tubo_circular(d, t), s.circular(d - 2 * t)
    assert d / t <= 0.15 * 200000 / fy
    r = _cfst_circ(4000)
    ec = 0.043 * wc ** 1.5 * math.sqrt(fc)
    pno = ac_.area * fy + 0.95 * fc * cc.area
    c3 = min(0.6 + 2 * ac_.area / (cc.area + ac_.area), 0.9)
    pe = math.pi ** 2 * (200000 * ac_.i_min + c3 * ec * cc.i_min) / 4000 ** 2
    assert r.clase_seccion == "compacta" and r.regimen == "inelastico"
    assert r.capacidad_kN == pytest.approx(0.75 * pno * 0.658 ** (pno / pe) / 1e3)


def test_cfst_no_compacto_y_esbelto_reducen_pno():
    base = dict(fy=350.0, fc=28.0, wc=2300, k=1.0, l_mm=500.0)
    def r(t):
        d = 400.0
        return f.cfst("tubo_circular", s.tubo_circular(d, t), s.circular(d - 2 * t), d / t, **base)
    compacto, no_comp, esbelto = r(10.0), r(400 / 100), r(400 / 150)   # D/t = 40, 100, 150 (λp 85,7; λr 108,6)
    assert (compacto.clase_seccion, no_comp.clase_seccion, esbelto.clase_seccion) == ("compacta", "no_compacta", "esbelta")
    with pytest.raises(ValueError, match="máximo permitido"):
        r(400 / 200)


def test_cfst_limites_de_material_f_2_9_1_3():
    with pytest.raises(ValueError, match="F.2.9.1.3"):
        _cfst_circ(3000, fc=17.5)
    with pytest.raises(ValueError, match="525"):
        _cfst_circ(3000, fy=550)


def test_cfst_relleno_supera_al_tubo_solo():
    tubo = f.acero_laminado(s.tubo_circular(300, 8), "tubo_circular", {"D/t": 300 / 8}, 350, 1.0, 4000)
    assert _cfst_circ(4000).nominal_kN > tubo.nominal_kN


# ------------------------------------------------------------------ madera G.4.3

def test_madera_cp_a_mano_g_4_3_3():
    sec = s.rectangular(150, 150)
    r = f.madera(sec, "aserrada", 10.0, 5000.0, 1.0, 3000)
    lam = 3000 / 150
    fce = 0.822 * 5000 / lam ** 2
    a = (1 + fce / 10) / 1.6
    cp = a - math.sqrt(a ** 2 - fce / 10 / 0.8)
    assert r.esbeltez == pytest.approx(lam)
    assert r.capacidad_kN == pytest.approx(cp * 10 * 150 * 150 / 1e3)
    assert r.base == "ASD" and r.nominal_kN is None


def test_madera_rolliza_esbeltez_0_866d_y_limite_50():
    r = f.madera(s.circular(200), "rolliza", 10.0, 5000.0, 1.0, 3000)
    assert r.esbeltez == pytest.approx(3000 / (0.866 * 200), rel=1e-3)
    with pytest.raises(ValueError, match="G.4.3.4"):
        f.madera(s.rectangular(50, 50), "aserrada", 10.0, 5000.0, 1.0, 3000)


# ------------------------------------------------------------------ guadua G.12.9.2

FC_G, E05 = 14.0, 7500.0                                               # valores de ejemplo, el ingeniero los fija


def _g(l_mm, de=100.0, t=10.0):
    return f.guadua(s.culmos(de, t, [(0, 0)], unidos=False), 1, FC_G, E05, 1.0, l_mm)


def test_guadua_tres_rangos_g_12_9_2_7():
    sec = s.culmos(100, 10, [(0, 0)], unidos=False)
    ck = f.ck_guadua(E05, FC_G)
    corta, inter, larga = _g(25 * sec.r_min), _g(0.5 * (30 + ck) * sec.r_min), _g(1.1 * ck * sec.r_min)
    assert (corta.regimen, inter.regimen, larga.regimen) == ("corta", "intermedia", "larga")
    assert corta.capacidad_kN == pytest.approx(FC_G * sec.area / 1e3)
    lam = 0.5 * (30 + ck)
    assert inter.capacidad_kN == pytest.approx(FC_G * (1 - 0.4 * (lam / ck) ** 3) * sec.area / 1e3)
    assert larga.capacidad_kN == pytest.approx(3.3 * E05 / (1.1 * ck) ** 2 * sec.area / 1e3)


def test_guadua_salto_en_ck_se_declara():
    """Hallazgo: en λ = Ck la fórmula intermedia da 0,60·F'c y la larga ≈ 0,50·F'c. Se aplica tal cual y se avisa."""
    sec = s.culmos(100, 10, [(0, 0)], unidos=False)
    ck = f.ck_guadua(E05, FC_G)
    antes, despues = _g(ck * 0.9999 * sec.r_min), _g(ck * 1.0001 * sec.r_min)
    assert antes.capacidad_kN / despues.capacidad_kN == pytest.approx(0.6 / (3.3 / 2.565 ** 2), rel=1e-3)
    assert any("salto" in x for x in despues.supuestos)


def test_guadua_esbeltez_maxima_150():
    sec = s.culmos(100, 10, [(0, 0)], unidos=False)
    with pytest.raises(ValueError, match="G.12.9.2.6"):
        _g(151 * sec.r_min)


# ------------------------------------------------------------------ Euler como cota y monotonía

@pytest.mark.parametrize("fam", ["acero", "cfst", "madera", "guadua"])
def test_capacidad_nunca_supera_euler_y_baja_con_la_altura(fam):
    calc = {
        "acero": lambda l: _hss(l),
        "cfst": lambda l: _cfst_circ(l),
        "madera": lambda l: f.madera(s.rectangular(200, 200), "aserrada", 10.0, 5000.0, 1.0, l),
        "guadua": lambda l: _g(l),
    }[fam]
    previo = math.inf
    for l in range(500, 10001, 250):
        try:
            r = calc(float(l))
        except ValueError:
            break                                                     # superó la esbeltez máxima de la familia
        assert r.fraccion_euler < 1.0
        assert r.capacidad_kN <= previo + 1e-9
        previo = r.capacidad_kN


def test_salida_tipada_rechaza_campos_extra():
    from pydantic import ValidationError
    r = _hss(3000)
    with pytest.raises(ValidationError):
        type(r)(**{**r.model_dump(), "otro": 1})


def _acero_frio():
    """Carga motor-acero-frio (otro paquete del repositorio, implementación independiente de F.4.3.4.1)."""
    import importlib
    import importlib.util
    ruta = os.path.join(os.path.dirname(__file__), "..", "..", "motor-acero-frio", "src")
    if "af_src" not in sys.modules:
        spec = importlib.util.spec_from_file_location("af_src", os.path.join(ruta, "__init__.py"),
                                                      submodule_search_locations=[ruta])
        mod = importlib.util.module_from_spec(spec)
        sys.modules["af_src"] = mod
        spec.loader.exec_module(mod)
    return importlib.import_module("af_src.miembros")


@pytest.mark.parametrize("klr", [20, 60, 100, 160, 220])
def test_acero_f_2_5_3_coincide_con_la_curva_de_acero_frio_f_4_3_4(klr):
    """La curva de pandeo por flexión de F.2.5.3 y la de F.4.3.4 (acero formado en frío) son la misma; las dos
    implementaciones, escritas por separado, deben dar el mismo Fcr lejos de la frontera (que difiere en 0,1 %)."""
    fy = 350.0
    fe = math.pi ** 2 * 200000 / klr ** 2
    fn_frio, _ = _acero_frio().esfuerzo_nominal_compresion(fy, fe)
    fcr, _ = f.fcr_flexion_acero(fy, klr)
    assert fcr == pytest.approx(fn_frio, rel=1e-9)
