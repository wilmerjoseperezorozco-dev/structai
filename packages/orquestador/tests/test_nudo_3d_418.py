"""#418 F3a: cortante de los nudos DES del edificio 3D (C.21.7.4.1, C.21.7.2.1, C.9.3.4(c)). Preregistro en el issue."""
import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_edificio_3d as de


def proyecto(**kw):
    base = dict(luces_x_m=(6.0, 6.0, 6.0), luces_y_m=(5.0, 5.0), alturas_piso_m=(3.0,) * 5, columnas_mm=(750,) * 5,
                vigas_mm=((400, 650),) * 5, carga_muerta_kpa=6.0, carga_viva_kpa=1.8, aa=0.25, av=0.25, perfil_suelo="D",
                divipola="08001")
    base.update(kw)
    return de.ProyectoEdificio3D(**base)


MAT = de._vg.Materiales(fc=28.0, fy=420.0, fyt=420.0)


def _viga(b=400.0, h=600.0, n_sup=4, n_inf=3, dia="6", est="3"):
    return SimpleNamespace(b=b, h=h, n_sup=n_sup, n_inf=n_inf, dia=dia, estribo_dia=est)


def _util(d, c, gamma, interior, h_m=3.0):
    """Cuenta a mano independiente (C.21.7.2.1 y C.21.7.4.1, φ = 0,85)."""
    a = de._vg.AREA_MM2[d.dia]
    an, ap = d.n_sup * a, d.n_inf * a
    dd = d.h - 40 - de._vg.DIAMETRO_MM[d.estribo_dia] - de._vg.DIAMETRO_MM[d.dia] / 2

    def mpr(As):
        aa = As * 525 / (0.85 * 28 * d.b)
        return As * 525 * (dd - aa / 2) / 1e6
    vu = 525 * (an + ap) - (mpr(an) + mpr(ap)) / h_m * 1000 if interior else 525 * max(an, ap) - max(mpr(an), mpr(ap)) / h_m * 1000
    return vu / (0.85 * gamma * math.sqrt(28) * c * c)


def test_malla_3x3_gobierna_el_peor_de_esquina_borde_e_interior_c_21_7_4_1():
    d = _viga()
    u, donde = de.nudos_des_3d(d, 500.0, MAT, 40.0, 3.0, 4, 3)
    # bw = 400 ≥ 0,75·500: esquina γ 1,0 exterior; borde con 3 vigas γ 1,2 (interior en una dirección); interior γ 1,7
    esperado = max(_util(d, 500, 1.0, False), _util(d, 500, 1.2, True), _util(d, 500, 1.2, False), _util(d, 500, 1.7, True))
    assert u == pytest.approx(esperado, rel=1e-9)
    assert "esquina" in donde or "borde" in donde


def test_viga_angosta_no_confina_c_21_7_4_1():
    d = _viga(b=300.0)                                                # 300 < 0,75·500 = 375: ninguna cara confinada
    u, _ = de.nudos_des_3d(d, 500.0, MAT, 40.0, 3.0, 4, 3)
    assert u == pytest.approx(max(_util(d, 500, 1.0, True), _util(d, 500, 1.0, False)), rel=1e-9)


def test_dos_caras_opuestas_en_malla_de_un_vano_c_21_7_4_1():
    d = _viga()
    # 3 ejes en x y 2 en y: el nudo central del borde tiene vigas a ambos lados en x y una en y → 3 caras (γ 1,2)
    u, _ = de.nudos_des_3d(d, 500.0, MAT, 40.0, 3.0, 3, 2)
    assert u == pytest.approx(max(_util(d, 500, 1.0, False), _util(d, 500, 1.2, True), _util(d, 500, 1.2, False)), rel=1e-9)


def test_edificio_des_reporta_el_nudo_en_columnas_y_memoria_c_21_7_4_1():
    inf = de.disenar_edificio(proyecto())
    con = [c for c in inf.columnas if c.get("diseno") is not None]
    assert con and all("nudo_utilizacion" in c for c in con)
    assert all(c["nudo_utilizacion"] <= 1.0 for c in con) == (not any("Nudos del nivel" in f for f in inf.fallas))
    vs = [v for e in inf.memoria.diseno for v in e.verificaciones if "C.21.7.4.1" in v.referencia]
    assert len(vs) == len(con)


def test_nudo_que_no_cumple_se_registra_como_falla_c_21_7_4_1(monkeypatch):
    monkeypatch.setattr(de, "nudos_des_3d", lambda *a, **k: (1.5, "nudo interior, dirección x, γ = 1.7"))
    inf = de.disenar_edificio(proyecto())
    assert any("Nudos del nivel" in f and "1.50" in f and "C.21.7.4.1" in f for f in inf.fallas)


def test_dmo_no_chequea_el_nudo():
    inf = de.disenar_edificio(proyecto(capacidad="DMO", aa=0.15, av=0.15))
    assert not any("nudo_utilizacion" in c for c in inf.columnas)
    assert not any("Nudos del nivel" in f for f in inf.fallas)


def test_no_verifica_declara_lo_que_falta_del_nudo():
    txt = " ".join(de.NO_VERIFICA)
    assert "C.21.7.5.2/.3" in txt and "DMI" in txt and "#418" in txt and "#516" in txt     # lo que sigue fuera
    assert "anclaje de barras en el nudo (C.21.7.5) y" not in txt                         # #516 ya lo verifica


# ── F3b: refuerzo transversal del nudo (C.21.7.3) ─────────────────────────────────────────────────────────────────────
def _col(c=500.0, n_cara=4, dia="6", est="3"):
    return SimpleNamespace(h=c, b=c, n_cara=n_cara, dia=dia, estribo=est, n_barras=4 * n_cara - 4)


def test_refuerzo_nudos_3d_cuenta_juegos_por_tipo_de_nudo_c_21_7_3():
    # caso A del preregistro: 8 juegos completos (s = 75) y 4 en los nudos interiores de cuatro caras (s = 150)
    kg, r = de.refuerzo_nudos_3d(_col(), _viga(b=400.0, h=600.0), MAT, 40.0, 4, 3)
    assert (r["s_mm"], r["juegos_por_nudo"], r["s_cuatro_caras_mm"], r["juegos_por_nudo_cuatro_caras"]) == (75, 8, 150, 4)
    assert r["nudos_cuatro_caras"] == 2                                   # malla 4×3: (4−2)·(3−2)
    assert r["juegos"] == 10 * 8 + 2 * 4
    assert kg == pytest.approx(r["juegos"] * de._cc.acero_juego_columna_kg(_col(), 40.0))


def test_viga_angosta_no_reduce_el_refuerzo_c_21_7_3_2():
    _, r = de.refuerzo_nudos_3d(_col(), _viga(b=300.0, h=600.0), MAT, 40.0, 4, 3)    # 300 < 0,75·500
    assert r["nudos_cuatro_caras"] == 0 and r["juegos"] == 12 * 8


def test_edificio_des_suma_el_acero_del_nudo_y_lo_reporta(monkeypatch):
    con = de.disenar_edificio(proyecto())
    filas = [c for c in con.columnas if c.get("diseno") is not None]
    assert filas and all("nudo_refuerzo" in c and c["nudo_refuerzo"]["juegos"] > 0 for c in filas)
    vs = [v for e in con.memoria.diseno for v in e.verificaciones if "C.21.7.3.1" in v.referencia]
    assert len(vs) == len(filas)
    monkeypatch.setattr(de, "refuerzo_nudos_3d", lambda *a, **k: (0.0, {"juegos": 0, "s_mm": 0, "juegos_por_nudo": 0,
                        "nudos_cuatro_caras": 0, "cumple": True, "ash_req_mm2": 0.0, "ash_prov_mm2": 0.0}))
    sin = de.disenar_edificio(proyecto())
    assert con.cantidades["acero_kg"] > sin.cantidades["acero_kg"]
    assert con.cantidades["costo_cop"] >= sin.cantidades["costo_cop"]


def test_dmo_agrega_el_refuerzo_de_c_11_10_2_516():
    # #516 reemplaza el «DMO no agrega refuerzo de nudo» de #418: C.21.3.5.12 → C.11.10.2
    inf = de.disenar_edificio(proyecto(capacidad="DMO", aa=0.15, av=0.15))
    filas = [c for c in inf.columnas if c.get("diseno") is not None]
    assert filas and all(c["nudo_refuerzo"]["nivel"] == "DMO" and c["nudo_refuerzo"]["juegos"] > 0 for c in filas)
    vs = [v for e in inf.memoria.diseno for v in e.verificaciones if "C.11.10.2" in v.referencia]
    assert len(vs) == len(filas)


def test_refuerzo_nudos_3d_dmo_caso_a_516():
    mat = de._vg.Materiales(fc=21.0, fy=420.0, fyt=420.0)
    kg, r = de.refuerzo_nudos_3d(_col(), _viga(b=400.0, h=500.0), mat, 40.0, 4, 3, "DMO")
    assert (r["s_mm"], r["juegos_por_nudo"], r["nudos_cuatro_caras"], r["juegos"]) == (150, 4, 0, 12 * 4)
    assert kg == pytest.approx(48 * de._cc.acero_juego_columna_kg(_col(), 40.0))


@pytest.mark.parametrize("cap,kw", [("DES", {}), ("DMO", dict(aa=0.15, av=0.15))])
def test_anclaje_del_gancho_en_memoria_y_fallas_516(cap, kw):
    inf = de.disenar_edificio(proyecto(capacidad=cap, **kw))
    filas = [c for c in inf.columnas if "nudo_anclaje" in c]
    assert filas
    for c in filas:
        a = c["nudo_anclaje"]
        assert a["disponible_mm"] == c["c"] - 40.0
        assert a["cumple"] == (a["ldh_mm"] <= a["disponible_mm"])
        assert any(f"Nudos exteriores del nivel {c['piso']} " in f for f in inf.fallas) == (not a["cumple"])
    vs = [v for e in inf.memoria.diseno for v in e.verificaciones if "gancho de 90°" in v.nombre]
    assert len(vs) == len([c for c in filas if c.get("diseno") is not None])


def test_anclaje_que_no_cabe_es_falla_516(monkeypatch):
    real = de._nudo.anclaje_gancho_nudo
    monkeypatch.setattr(de._nudo, "anclaje_gancho_nudo", lambda **k: real(**{**k, "hc": 100.0}))
    inf = de.disenar_edificio(proyecto())
    assert any("Nudos exteriores del nivel" in f and "C.21.7.5.1" in f for f in inf.fallas)
