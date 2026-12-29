"""#547 F4a: envolventes de asentamiento de la FHWA GEC 4 (Fig. 59). Criterios Z1 y Z3 de la enmienda F4 de #547."""
import numpy as np
import pytest

from src.movimientos_vecinos import (AVISO, RANKIN_ASENTAMIENTO_M, RANKIN_PENDIENTE, asentamiento, efecto_vecino,
                                     pendiente_maxima, tamizado_rankin, WAHLS, distorsion_columnas, umbrales_wahls)

H = 8.0


@pytest.mark.parametrize("clase,puntos", [
    # (x/H, s/H) a mano desde la figura: I 0,3 % → 0 en 2H; II 0,3 % → 0 en 3H; III 1 % hasta 0,75H → 0 en 2H
    ("arena", [(0.0, 0.003), (1.0, 0.0015), (1.5, 0.00075), (2.0, 0.0), (2.5, 0.0)]),
    ("arcilla_firme", [(0.0, 0.003), (1.0, 0.002), (1.5, 0.0015), (3.0, 0.0), (4.0, 0.0)]),
    ("arcilla_blanda", [(0.0, 0.010), (0.5, 0.010), (0.75, 0.010), (1.375, 0.005), (1.75, 0.002), (2.0, 0.0)]),
])
def test_z1_perfil_a_mano(clase, puntos):
    for xr, sr in puntos:
        assert asentamiento(xr * H, H, clase) == pytest.approx(sr * H, rel=1e-9, abs=1e-15)


@pytest.mark.parametrize("clase,quiebres", [("arena", [2.0]), ("arcilla_firme", [3.0]), ("arcilla_blanda", [0.75, 2.0])])
def test_z1_continuidad_y_monotonia(clase, quiebres):
    for q in quiebres:
        e = 1e-9
        assert asentamiento((q - e) * H, H, clase) == pytest.approx(asentamiento((q + e) * H, H, clase), abs=1e-9)
    xs = np.linspace(0.0, 5.0 * H, 2001)
    s = asentamiento(xs, H, clase)
    assert np.all(np.diff(s) <= 1e-15) and s[-1] == 0.0


def test_escala_con_asentamiento_dado_conserva_la_forma():
    xs = np.linspace(0.0, 3.0 * H, 50)
    a = asentamiento(xs, H, "arcilla_firme")
    b = asentamiento(xs, H, "arcilla_firme", asentamiento_pared_m=0.012)
    assert np.allclose(b, a * 0.012 / (0.003 * H), rtol=1e-12)


@pytest.mark.parametrize("clase,d1,d2", [("arena", 2.0, 10.0), ("arcilla_firme", 0.0, 30.0), ("arcilla_blanda", 3.0, 12.0)])
def test_z3_pendiente_media_a_mano(clase, d1, d2):
    r = efecto_vecino(H, clase, d1, d2)
    s1, s2 = asentamiento(d1, H, clase), asentamiento(d2, H, clase)
    assert r.asentamiento_diferencial_m == pytest.approx(s1 - s2, rel=1e-9)
    assert r.pendiente_media == pytest.approx((s1 - s2) / (d2 - d1), rel=1e-9)
    assert r.asentamiento_maximo_m == pytest.approx(s1, rel=1e-12)


def test_fuera_de_zona_y_referencias():
    r = efecto_vecino(H, "arena", 20.0, 30.0)
    assert not r.en_zona and r.asentamiento_maximo_m == 0.0 and r.alcance_m == pytest.approx(16.0)
    assert r.referencia_lateral_m == pytest.approx((0.016, 0.04)) and r.referencia_asentamiento_m == pytest.approx((0.012, 0.04))
    b = efecto_vecino(H, "arcilla_blanda", 1.0, 5.0)
    assert b.referencia_lateral_m is None and any("fondo" in a for a in b.advertencias)


def test_advertencias_de_fondo_y_de_valor_dado():
    r = efecto_vecino(H, "arcilla_firme", 1.0, 6.0, fs_fondo=1.2, fs_fondo_requerido=1.4, asentamiento_pared_m=0.05)
    assert len(r.advertencias) == 3 and r.tamizado.categoria == 2                   # fondo, valor dado y Rankin ≥ 2
    a = efecto_vecino(H, "arcilla_firme", 1.0, 6.0, fs_fondo=1.6, fs_fondo_requerido=1.4).advertencias
    assert len(a) == 1 and "Rankin" in a[0]                   # FS de fondo cumple; queda solo el tamizado (23 mm → 2)
    assert efecto_vecino(H, "arena", 20.0, 30.0, fs_fondo=1.6, fs_fondo_requerido=1.4).advertencias == ()


def test_aviso_orienta_y_no_garantiza():
    r = efecto_vecino(H, "arena", 1.0, 4.0)
    assert r.aviso == AVISO and "monitoreo" in AVISO and "segur" not in AVISO.lower()


@pytest.mark.parametrize("args", [(0.0, "arena", 1.0, 2.0), (H, "roca", 1.0, 2.0), (H, "arena", 3.0, 2.0), (H, "arena", -1.0, 2.0)])
def test_entradas_invalidas(args):
    with pytest.raises(ValueError):
        efecto_vecino(*args)


# ---------------------------------------------------------------- F4b: tamizado de Rankin (FHWA-NHI-10-034, Tabla 7-9)
@pytest.mark.parametrize("bordes,arg", [(RANKIN_PENDIENTE, "p"), (RANKIN_ASENTAMIENTO_M, "s")])
def test_z2_bordes_exactos_van_a_la_categoria_superior(bordes, arg):
    assert bordes == ((1 / 500, 1 / 200, 1 / 50) if arg == "p" else (0.010, 0.050, 0.075))
    f = (lambda v: tamizado_rankin(v, 0.0)) if arg == "p" else (lambda v: tamizado_rankin(0.0, v))
    assert f(0.0).categoria == 1
    for k, b in enumerate(bordes):
        assert f(b - 1e-9).categoria == k + 1
        assert f(b).categoria == k + 2
        assert f(b + 1e-9).categoria == k + 2


def test_z2_combina_con_la_mas_severa():
    t = tamizado_rankin(1 / 300, 0.080)                       # pendiente → 2, asentamiento → 4
    assert (t.por_pendiente, t.por_asentamiento, t.categoria) == (2, 4, 4)
    t = tamizado_rankin(1 / 40, 0.005)
    assert (t.por_pendiente, t.por_asentamiento, t.categoria) == (4, 1, 4)


def test_z3b_pendiente_maxima_curva_iii_cruzando_la_meseta():
    # meseta hasta 0,75H = 6 m; tramo inclinado de 6 a 16 m: pendiente = 0,01·8 / 10
    assert pendiente_maxima(H, "arcilla_blanda", 4.0, 9.0) == pytest.approx(0.08 / 10.0, rel=1e-9)
    assert pendiente_maxima(H, "arcilla_blanda", 1.0, 5.0) == 0.0               # solo meseta
    assert pendiente_maxima(H, "arcilla_blanda", 17.0, 20.0) == 0.0             # fuera de zona
    r = efecto_vecino(H, "arcilla_blanda", 4.0, 9.0)
    assert r.pendiente_maxima > r.pendiente_media > 0


def test_tamizado_en_el_vecino_usa_pendiente_maxima_y_asentamiento_maximo():
    r = efecto_vecino(H, "arena", 1.0, 10.0)                  # s0 = 24 mm, pendiente 0,024/16 = 1/667
    assert r.tamizado == tamizado_rankin(r.pendiente_maxima, r.asentamiento_maximo_m)
    assert r.tamizado.por_pendiente == 1 and r.tamizado.por_asentamiento == 2 and r.tamizado.categoria == 2


# ---------------------------------------------------------------- F4c: distorsión angular (FHWA-NHI-10-034, p. 7-24, Tabla 7-8)
def test_z5_tramo_lineal_distorsion_igual_a_pendiente_y_beta_cero():
    r = distorsion_columnas(H, "arena", (2.0, 6.0, 9.0, 14.0))     # todo en el tramo 0–16 m: pendiente 0,024/16
    assert all(d == pytest.approx(0.024 / 16.0, rel=1e-9) for d in r.distorsion_por_vano)
    assert r.giro_rigido == pytest.approx(0.024 / 16.0, rel=1e-9) and r.beta_sin_giro_maxima == pytest.approx(0.0, abs=1e-15)


def test_z5_cruzando_el_quiebre_de_la_curva_iii_a_mano():
    # s0 = 0,08 m; meseta hasta 6 m; luego baja 0,008 por m hasta 16 m
    r = distorsion_columnas(H, "arcilla_blanda", (2.0, 5.0, 8.0, 12.0))
    s = [0.08, 0.08, 0.08 - 0.008 * 2.0, 0.08 - 0.008 * 6.0]
    assert r.asentamientos_m == pytest.approx(tuple(s), rel=1e-9)
    assert r.distorsion_por_vano == pytest.approx((0.0, (0.08 - s[2]) / 3.0, (s[2] - s[3]) / 4.0), rel=1e-9, abs=1e-15)
    assert r.distorsion_maxima == pytest.approx(0.008, rel=1e-9) and r.vano_critico == (8.0, 12.0)
    giro = (0.08 - s[3]) / 10.0
    assert r.giro_rigido == pytest.approx(giro, rel=1e-9)
    assert r.beta_sin_giro_maxima == pytest.approx(max(abs(0.0 - giro), abs((0.08 - s[2]) / 3.0 - giro), abs(0.008 - giro)),
                                                   rel=1e-9)


@pytest.mark.parametrize("u", sorted({u for u, _ in WAHLS}))
def test_z6_umbrales_de_wahls_en_el_borde(u):
    def contar(d):
        # vecino con dos columnas a 1 m sobre un tramo lineal de pendiente d (arena: pendiente = s0/(2H))
        return len(distorsion_columnas(H, "arena", (1.0, 2.0), asentamiento_pared_m=d * 2.0 * H).umbrales_wahls_alcanzados)
    esperado = sum(v <= u for v, _ in WAHLS)
    assert contar(u * (1 + 1e-12)) == esperado
    assert contar(u * (1 - 1e-12)) == esperado - sum(v == u for v, _ in WAHLS)
    assert len(umbrales_wahls(u)) == esperado                           # borde exacto: alcanzado


def test_wahls_etiquetas_no_dicen_seguro_y_entradas_invalidas():
    assert all("segur" not in e.lower() or "factor de seguridad" in e.lower() for _, e in WAHLS)
    for cols in ((1.0,), (2.0, 2.0), (-1.0, 3.0)):
        with pytest.raises(ValueError):
            distorsion_columnas(H, "arena", cols)
