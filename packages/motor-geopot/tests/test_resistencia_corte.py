"""Corte directo y triaxial (#447 F1–F2). Criterios preregistrados en el issue antes de implementar.

1. Identidad: puntos generados sobre una envolvente conocida se recuperan con error ≤ 1e-6 (500 casos por ensayo).
2. Casos a mano (≤ 1 kPa y ≤ 0,5°), calculados aquí con las sumas de la regresión, no con el motor.
3. Rechazos de entradas imposibles.
4. Advertencias obligatorias: < 3 probetas, R² < 0,9, c negativo, φ fuera de 0°–50°.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import schemas_salida as sal
from src.resistencia_corte import SolicitudCorteDirecto, SolicitudTriaxial, corte_directo, triaxial


def _cd(pares, **kw):
    return SolicitudCorteDirecto(probetas=[dict(sigma_normal_kpa=s, tau_pico_kpa=t) for s, t in pares], **kw)


def _tx(tipo, filas, **kw):
    ens = [dict(sigma3_kpa=a, desviador_falla_kpa=d, **({} if u is None else {"u_falla_kpa": u})) for a, d, u in filas]
    return SolicitudTriaxial(tipo=tipo, ensayos=ens, **kw)


def _desviador(s3_ef, c, phi):
    """σ1' − σ3' en la falla sobre la envolvente: σ1' = σ3'·Kp + 2c·√Kp."""
    kp = math.tan(math.radians(45 + phi / 2)) ** 2
    return s3_ef * kp + 2 * c * math.sqrt(kp) - s3_ef


# ── 1. Identidad ────────────────────────────────────────────────────────────

def test_identidad_corte_directo_500():
    rnd = random.Random(447)
    for _ in range(500):
        c, phi = rnd.uniform(0, 80), rnd.uniform(5, 45)
        sig = sorted(rnd.sample(range(20, 800), rnd.randint(2, 6)))
        r = corte_directo(_cd([(s, c + s * math.tan(math.radians(phi))) for s in sig]))
        assert abs(r.valor.pico.c_kpa - c) < 1e-6 and abs(r.valor.pico.phi_grados - phi) < 1e-6


@pytest.mark.parametrize("tipo", ["CU", "CD"])
def test_identidad_triaxial_efectivos_500(tipo):
    rnd = random.Random(4470)
    for _ in range(500):
        c, phi = rnd.uniform(0, 60), rnd.uniform(10, 42)
        filas = []
        for s3 in sorted(rnd.sample(range(50, 600), rnd.randint(2, 5))):
            u = rnd.uniform(0, 0.8 * s3) if tipo == "CU" else 0.0
            filas.append((s3, _desviador(s3 - u, c, phi), u))
        r = triaxial(_tx(tipo, filas))
        e = r.valor.envolvente_efectiva
        assert abs(e.c_kpa - c) < 1e-6 and abs(e.phi_grados - phi) < 1e-6


# ── 2. Casos a mano ─────────────────────────────────────────────────────────

def test_corte_directo_a_mano():
    sig, tau = [100, 200, 300], [70, 125, 185]
    mx, my = sum(sig) / 3, sum(tau) / 3
    b = sum((x - mx) * (y - my) for x, y in zip(sig, tau)) / sum((x - mx) ** 2 for x in sig)
    assert b == pytest.approx(0.575)
    a = my - b * mx
    r = corte_directo(_cd(list(zip(sig, tau))))
    assert abs(r.valor.pico.c_kpa - 11.67) <= 1 and abs(r.valor.pico.c_kpa - a) < 1e-9
    assert abs(r.valor.pico.phi_grados - math.degrees(math.atan(0.575))) <= 0.5
    assert abs(r.valor.pico.phi_grados - 29.9) <= 0.5
    assert r.valor.pico.se_c_kpa is not None and r.valor.pico.r2 > 0.99


def test_cd_un_ensayo_con_cohesion_nula_da_30_grados():
    r = triaxial(_tx("CD", [(100, 200, 0)], cohesion_nula=True))
    e = r.valor.envolvente_efectiva
    assert abs(e.phi_grados - 30.0) <= 1e-9 and e.c_kpa == 0 and e.cohesion_impuesta
    assert math.isclose(math.sin(math.radians(e.phi_grados)), 200 / 400)


def test_uu_su_promedio():
    r = triaxial(_tx("UU", [(50, 96, None), (100, 104, None), (150, 100, None)]))
    assert r.valor.su_kpa == pytest.approx(50.0) and r.valor.su_desviacion_kpa == pytest.approx(2.0)
    assert r.valor.envolvente_efectiva is None and not r.advertencias


def test_cu_totales_y_efectivos_separados():
    c, phi = 8.0, 26.0
    filas = [(s3, _desviador(s3 - u, c, phi), u) for s3, u in [(100, 40), (200, 90), (300, 140)]]
    r = triaxial(_tx("CU", filas))
    assert r.valor.envolvente_total is not None and r.valor.envolvente_efectiva is not None
    assert r.valor.envolvente_total.phi_grados < r.valor.envolvente_efectiva.phi_grados
    assert [x.sigma3_kpa for x in r.valor.circulos_efectivos] == [60, 110, 160]


def test_cu_sin_presion_de_poros_solo_totales():
    r = triaxial(_tx("CU", [(100, 120, None), (200, 190, None), (300, 260, None)]))
    assert r.valor.envolvente_efectiva is None and r.valor.circulos_efectivos is None
    assert any("sin presión de poros" in a for a in r.advertencias)


# ── 3. Rechazos ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("hacer", [
    lambda: _cd([(100, 60)]),
    lambda: _cd([(100, 60), (100, 70)]),
    lambda: _cd([(-10, 60), (100, 70)]),
    lambda: SolicitudCorteDirecto(probetas=[dict(sigma_normal_kpa=100, tau_pico_kpa=60, tau_residual_kpa=70),
                                            dict(sigma_normal_kpa=200, tau_pico_kpa=110, tau_residual_kpa=90)]),
    lambda: SolicitudCorteDirecto(probetas=[dict(sigma_normal_kpa=100, tau_pico_kpa=60, tau_residual_kpa=40),
                                            dict(sigma_normal_kpa=200, tau_pico_kpa=110)]),
    lambda: _tx("CD", [(100, 200, 0)]),
    lambda: _tx("CU", [(100, 200, 150), (200, 300, 50)]),
    lambda: _tx("CU", [(100, 200, 50), (200, 300, None)]),
    lambda: _tx("CD", [(100, 0, 0), (200, 300, 0)]),
    lambda: SolicitudTriaxial(tipo="CD", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=200)], campo_nuevo=1),
    lambda: SolicitudTriaxial(tipo="XX", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=200)]),
])
def test_rechazos(hacer):
    with pytest.raises(ValidationError):
        hacer()


def test_centros_iguales_se_rechazan():
    with pytest.raises(ValueError, match="mismo centro"):
        triaxial(_tx("CD", [(100, 200, 0), (100, 200, 0)]))


# ── 4. Advertencias ─────────────────────────────────────────────────────────

def test_advertencias_obligatorias():
    r = corte_directo(_cd([(100, 60), (200, 110)]))
    assert any("Solo 2 probeta" in a for a in r.advertencias) and r.en_borde_dominio
    r = corte_directo(_cd([(100, 30), (200, 110), (300, 200)]))
    assert r.valor.pico.c_kpa < 0 and r.valor.pico_por_origen is not None
    assert any("negativa" in a for a in r.advertencias)
    r = corte_directo(_cd([(100, 100), (200, 40), (300, 160), (400, 60)]))
    assert any("R²" in a for a in r.advertencias)
    r = corte_directo(_cd([(100, 200), (200, 500), (300, 800)]))
    assert any("fuera de 0°" in a for a in r.advertencias)


def test_residual_y_errores_estandar():
    p = [dict(sigma_normal_kpa=s, tau_pico_kpa=10 + 0.6 * s + e, tau_residual_kpa=0.45 * s + e)
         for s, e in [(100, 1), (200, -2), (300, 1.5), (400, -0.5)]]
    r = corte_directo(SolicitudCorteDirecto(probetas=p))
    assert r.valor.residual is not None and r.valor.residual.phi_grados < r.valor.pico.phi_grados
    assert r.valor.pico.se_phi_grados > 0 and r.valor.pico.se_c_kpa > 0


def test_salida_tipada_rechaza_claves_no_declaradas():
    d = corte_directo(_cd([(100, 70), (200, 125), (300, 185)])).model_dump()
    d["valor"]["pico"]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoCorteDirecto.model_validate(d)
    d = triaxial(_tx("UU", [(50, 100, None)])).model_dump()
    d["valor"]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoTriaxial.model_validate(d)


def test_cd_no_mezcla_contrapresion_medida_con_ausente_y_avisa_si_falta_559():
    import pytest as _pt
    from pydantic import ValidationError

    from src.resistencia_corte import SolicitudTriaxial, triaxial
    e = lambda s3, d, **u: dict(sigma3_kpa=s3, desviador_falla_kpa=d, **u)  # noqa: E731
    with _pt.raises(ValidationError, match="todos los ensayos"):
        SolicitudTriaxial(tipo="CD", ensayos=[e(200, 200, u_falla_kpa=100), e(300, 400), e(400, 600, u_falla_kpa=100)])
    sin = triaxial(SolicitudTriaxial(tipo="CD", ensayos=[e(200, 200), e(300, 400), e(400, 600)]))
    con = triaxial(SolicitudTriaxial(tipo="CD", ensayos=[e(200, 200, u_falla_kpa=0), e(300, 400, u_falla_kpa=0), e(400, 600, u_falla_kpa=0)]))
    assert any("contrapresión" in a for a in sin.advertencias) and not any("sin contrapresión" in a for a in con.advertencias)
