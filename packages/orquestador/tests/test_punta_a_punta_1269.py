"""#1269: pórtico de punta a punta (diseño por pisos → análisis final → cartilla → despiece) en una solicitud.

La cartilla se coteja con cuentas a mano hechas aquí con los diámetros nominales de la Tabla C.3.5.3-2, sin llamar a las
funciones de figuras que usa el código."""
import math
import os
import sys

import numpy as np

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import contrato_punta_a_punta as p2p  # noqa: E402
from src import cartilla_portico as cart  # noqa: E402
from src.contrato_punta_a_punta import SolicitudPuntaAPunta, punta_a_punta_contrato  # noqa: E402

# Barranquilla, perfil D: DMI. 2 pisos de 3 m, un vano de 5 m.
BASE = dict(luces_m=[5.0], alturas_piso_m=[3.0, 3.0], carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, calidad_concreto="4000",
            perfil_suelo="D", municipio="Barranquilla", departamento="Atlántico", columnas_mm=[400.0, 500.0],
            bases_mm=[300.0], alturas_viga_mm=[450.0, 550.0])
DB = {"3": 9.5, "4": 12.7, "5": 15.9, "6": 19.1, "8": 25.4}     # mm, Tabla C.3.5.3-2
REC = 40.0


@pytest.fixture(scope="module")
def resultado():
    return punta_a_punta_contrato(SolicitudPuntaAPunta(**BASE))


def _renglon(r, marca):
    return next(x for x in r.valor.cartilla if x.marca == marca)


def _deduccion_90(D, db):
    """2·ro·tan(45°) − (π/2)·rc, con ro = D/2 + db (exterior) y rc = D/2 + db/2 (eje)."""
    return 2 * (D / 2 + db) - math.pi / 2 * (D / 2 + db / 2)


def test_flujo_completo_con_las_cuatro_fases(resultado):
    v = resultado.valor
    assert v.completo and v.fase_detenida is None
    assert [f.fase for f in v.fases] == list(p2p.FASES) and all(f.estado == "completa" for f in v.fases)
    assert {c.caso for c in v.analisis.casos} == {"D", "L", "E"}
    assert all(c.equilibrio.cierra for c in v.analisis.casos)
    assert len(v.refuerzo_vigas) == len(v.refuerzo_columnas) == 2
    assert v.despiece is not None and v.despiece.kg_comprados_ilp <= v.despiece.kg_comprados_ffd + 1e-9


def test_barra_de_viga_corrida_con_ganchos_a_mano(resultado):
    v = resultado.valor
    rv, rc = v.refuerzo_vigas[0], v.refuerzo_columnas[0]
    db = DB[rv.barra]
    D = 6 * db                                       # Tabla C.7.2: #3 a #8, 6db
    pierna = 12 * db + D / 2 + db                    # C.7.1.2: 12db después del doblez, medida exterior
    alma = 5000 + rc.lado_mm - 2 * REC
    esperado = (alma + 2 * pierna - 2 * _deduccion_90(D, db)) / 1000
    s = _renglon(resultado, "V1-S")
    corte = resultado.valor.cortes_vigas[0]
    assert s.figura == "C" and s.cantidad == corte.continuas_superior          # las continuas van de cara a cara
    assert s.longitud_corte_m == pytest.approx(esperado, abs=1e-6)
    assert _renglon(resultado, "V1-I").cantidad == corte.continuas_inferior


def test_estribos_de_viga_dmi_a_mano(resultado):
    rv, rc = resultado.valor.refuerzo_vigas[0], resultado.valor.refuerzo_columnas[0]
    assert rv.nivel == "DMI"
    ln = 5000 - min(rc.lado_mm, resultado.valor.refuerzo_columnas[1].lado_mm)
    n = math.ceil(ln / rv.s_centro_mm) + 1           # sin zonas de confinamiento en DMI
    db = DB[rv.estribo]
    D = 4 * db                                       # C.7.2.2: estribos #5 y menores, 4db
    bo, ho = rv.b_mm - 2 * REC, rv.h_mm - 2 * REC
    L = 2 * (bo + ho) - 4 * _deduccion_90(D, db) + 2 * max(6 * db, 75.0)   # C.7.1.3: 135° + 6db ≥ 75 mm
    e = _renglon(resultado, "V1-E")
    assert e.cantidad == n and e.longitud_corte_m == pytest.approx(L / 1000, abs=1e-6)
    assert e.norma.endswith("C.11.4.5")


def _den_ld(rc, rec=REC):
    """Denominador de C.12.2.2 demostrado a mano con la sección: separación libre entre empalmes (las dos barras lado a
    lado) ≥ db y recubrimiento libre ≥ db → buenas condiciones (2,1 / 1,7); si no, otros casos (1,4 / 1,1)."""
    db, de = DB[rc.barra], DB[rc.estribo]
    n_cara = (rc.n_barras + 4) // 4
    libre = (rc.lado_mm - 2 * (rec + de + db / 2)) / (n_cara - 1) - 2 * db
    buenas = libre >= db and rec + de >= db
    pequena = rc.barra in ("3", "4", "5", "6")
    return (2.1 if pequena else 1.7) if buenas else (1.4 if pequena else 1.1)


def test_columna_con_traslapo_clase_b_y_gancho_arriba(resultado):
    v = resultado.valor
    rc = v.refuerzo_columnas[0]
    db = DB[rc.barra]
    fc, fy = 28.0, 420.0
    den = _den_ld(rc)                                           # C.12.2.2, fila demostrada a mano
    ld = max(fy / (den * math.sqrt(fc)) * db, 300.0)
    lap = max(1.3 * ld, 300.0)                                  # C.12.15.1 clase B
    c1 = _renglon(resultado, "C1-L")
    assert c1.figura == "recta" and c1.cantidad == 2 * rc.n_barras
    assert c1.longitud_corte_m == pytest.approx((3000 + lap) / 1000, abs=1e-6)
    c2 = _renglon(resultado, "C2-L")             # último piso: gancho de 90° bajo el recubrimiento
    D = 6 * db
    esperado = (3000 - REC + 12 * db + D / 2 + db - _deduccion_90(D, db)) / 1000
    assert c2.figura == "L" and c2.longitud_corte_m == pytest.approx(esperado, abs=1e-6)


def test_kg_de_la_cartilla_es_la_suma_de_sus_renglones(resultado):
    v = resultado.valor
    for x in v.cartilla:     # área nominal π/4·db² con el diámetro de la Tabla C.3.5.3-2; acero 7850 kg/m³
        assert x.kg == pytest.approx(math.pi / 4 * DB[x.barra] ** 2 * 1e-6 * 7850 * x.longitud_corte_m * x.cantidad, rel=1e-9)
    assert v.kg_cartilla == pytest.approx(sum(x.kg for x in v.cartilla))
    # el despiece corta exactamente las piezas de la cartilla, más los traslapos de las barras que no caben en 12 m
    util = sum(d.longitud_util_m for d in v.despiece.por_diametro)
    assert util >= sum(x.longitud_corte_m * x.cantidad for x in v.cartilla) - 0.01 * len(v.cartilla)


def _parar(monkeypatch, objetivo, nombre, error):
    def falla(*a, **k):
        raise ValueError(error)
    monkeypatch.setattr(objetivo, nombre, falla)


def test_sin_asignacion_factible_se_detiene_en_el_diseno():
    s = SolicitudPuntaAPunta(**{**BASE, "carga_muerta_kn_m": 150.0, "carga_viva_kn_m": 100.0, "columnas_mm": [250.0],
                                "bases_mm": [200.0], "alturas_viga_mm": [300.0]})
    v = punta_a_punta_contrato(s).valor
    assert not v.completo and v.fase_detenida == "diseno_por_pisos"
    assert [f.estado for f in v.fases] == ["abstencion", "no_ejecutada", "no_ejecutada", "no_ejecutada"]
    assert v.cartilla == [] and v.despiece is None and v.analisis is None


def test_equilibrio_que_no_cierra_detiene_antes_de_la_cartilla(monkeypatch):
    real = p2p.equilibrio_2d

    def roto(cargas, reacciones, **k):
        e = real(cargas, reacciones, **k)
        return e.model_copy(update={"cierra": False, "residuo_relativo": 1.0})
    monkeypatch.setattr(p2p, "equilibrio_2d", roto)
    v = punta_a_punta_contrato(SolicitudPuntaAPunta(**BASE)).valor
    assert v.fase_detenida == "analisis_final" and v.cartilla == [] and v.despiece is None
    assert "no cierra" in v.fases[1].motivo


def test_cartilla_que_se_abstiene_no_llega_al_despiece(monkeypatch):
    _parar(monkeypatch, cart, "cartilla", "barra #14: no admite traslapo")
    v = punta_a_punta_contrato(SolicitudPuntaAPunta(**BASE)).valor
    assert v.fase_detenida == "cartilla" and v.despiece is None and v.fases[3].estado == "no_ejecutada"
    assert v.refuerzo_vigas, "el refuerzo por elemento sí se entrega: es del diseño, no de la cartilla"


def test_despiece_que_no_cabe_se_declara(monkeypatch):
    monkeypatch.setattr(p2p._desp, "MAX_PIEZAS_TOTALES", 10)
    v = punta_a_punta_contrato(SolicitudPuntaAPunta(**BASE)).valor
    assert v.fase_detenida == "despiece" and v.despiece is None and v.cartilla
    assert "divida el proyecto" in v.fases[3].motivo


def test_dos_llamadas_iguales_dan_la_misma_respuesta(resultado):
    """#1246: fuera de los tiempos de reloj, la respuesta es determinista."""
    otra = punta_a_punta_contrato(SolicitudPuntaAPunta(**BASE))

    def sin_tiempo(x):
        if isinstance(x, dict):
            return {k: sin_tiempo(v) for k, v in x.items() if k not in ("tiempo_s", "duracion_s", "tiempo_biblioteca_s")}
        if isinstance(x, list):
            return [sin_tiempo(v) for v in x]
        return x
    assert sin_tiempo(otra.model_dump()) == sin_tiempo(resultado.model_dump())


# ---------------------------------------------------------------- #1295 arranques y #1296 nudos
DES = dict(BASE, luces_m=[5.0, 5.0], municipio="Cali", departamento="Valle del Cauca", columnas_mm=[450.0, 550.0])


@pytest.fixture(scope="module")
def des():
    return punta_a_punta_contrato(SolicitudPuntaAPunta(**DES))


def test_arranque_dmi_a_mano(resultado):
    v = resultado.valor
    rc = v.refuerzo_columnas[0]
    db = DB[rc.barra]
    fc, fy = 28.0, 420.0
    ldh = max(0.24 * fy / math.sqrt(fc) * db, 8 * db, 150.0)               # C.12.5
    ldc = max(0.24 * fy / math.sqrt(fc) * db, 0.043 * fy * db, 200.0)      # C.12.3.2 y C.12.3.1
    D = 6 * db
    emb = max(ldh, ldc + D / 2 + db)            # el gancho no cuenta en compresión (C.12.5.5)
    a = v.arranque
    assert a.embebido_mm == pytest.approx(emb) and a.altura_minima_cimentacion_mm == pytest.approx(emb + 75.0)
    den = _den_ld(rc)
    lap = max(1.3 * max(fy / (den * math.sqrt(fc)) * db, 300.0), 300.0)
    assert a.proyeccion_mm == pytest.approx(lap)                            # DMI: el traslapo empieza sobre la cimentación
    r = _renglon(resultado, "A-L")
    assert r.figura == "L" and r.cantidad == 2 * rc.n_barras
    esperado = (emb + lap + 12 * db + D / 2 + db - _deduccion_90(D, db)) / 1000
    assert r.longitud_corte_m == pytest.approx(esperado, abs=1e-6)
    assert any("altura de la cimentación" in x for x in resultado.advertencias)


def test_cimentacion_que_no_desarrolla_el_arranque_se_abstiene(resultado):
    h_min = resultado.valor.arranque.altura_minima_cimentacion_mm
    v = punta_a_punta_contrato(SolicitudPuntaAPunta(**{**BASE, "altura_cimentacion_mm": h_min - 10})).valor
    assert v.fase_detenida == "cartilla" and v.despiece is None and "no desarrolla el arranque" in v.fases[2].motivo
    ok = punta_a_punta_contrato(SolicitudPuntaAPunta(**{**BASE, "altura_cimentacion_mm": h_min + 200})).valor
    assert ok.completo and ok.arranque.embebido_mm == pytest.approx(h_min + 200 - 75)


def test_des_traslapo_en_la_mitad_central(des):
    v = des.valor
    rc = v.refuerzo_columnas[0]
    assert rc.nivel == "DES"
    db = DB[rc.barra]
    hp = 3000.0
    lap = max(1.3 * max(420 / (_den_ld(rc) * math.sqrt(28)) * db, 300.0), 300.0)
    assert hp / 4 + lap <= 3 * hp / 4                               # cabe en la mitad central (C.21.6.3.2)
    assert v.arranque.proyeccion_mm == pytest.approx(hp / 4 + lap)
    assert _renglon(des, "C1-L").longitud_corte_m == pytest.approx((hp + lap) / 1000, abs=1e-6)
    D = 6 * db
    arriba = (hp - hp / 4 - REC + 12 * db + D / 2 + db - _deduccion_90(D, db)) / 1000
    assert _renglon(des, "C2-L").longitud_corte_m == pytest.approx(arriba, abs=1e-6)


def test_traslapo_que_no_cabe_en_la_mitad_central_se_rechaza():
    with pytest.raises(ValueError, match="C.21.6.3.2"):
        cart._verificar_mitad_central("DES", 3000.0, 1600.0, 2, "8")
    cart._verificar_mitad_central("DMO", 3000.0, 1600.0, 2, "8")    # fuera de DES no aplica


def test_nudo_des_cortante_a_mano(des):
    """Vu = 1,25·fy·(As⁻ [+ As⁺]) − Vcol; Vcol = ΣMpr/h; φVn = 0,85·γ·√f'c·Aj (C.21.7.2.1, C.21.7.4.1)."""
    v = des.valor
    rv, rc = v.refuerzo_vigas[0], v.refuerzo_columnas[0]
    fc, fy = 28.0, 420.0
    a1 = math.pi / 4 * DB[rv.barra] ** 2
    d = rv.h_mm - 40.0 - DB[rv.estribo] - DB[rv.barra] / 2
    T, C = 1.25 * fy * rv.n_superior * a1, 1.25 * fy * rv.n_inferior * a1
    mpr = lambda f: f * (d - f / (0.85 * fc * rv.b_mm) / 2) / 1e6      # noqa: E731
    ext = next(n for n in v.nudos if n.piso == 1 and n.tipo == "exterior")
    inte = next(n for n in v.nudos if n.piso == 1 and n.tipo == "interior")
    assert ext.vu_kn == pytest.approx((T - max(mpr(T), mpr(C)) / 3.0 * 1000) / 1000, rel=1e-3)
    assert inte.vu_kn == pytest.approx((T + C - (mpr(T) + mpr(C)) / 3.0 * 1000) / 1000, rel=1e-3)
    for n in (ext, inte):
        assert n.gamma in (1.0, 1.2, 1.7) and n.phi_vn_kn <= 0.85 * n.gamma * math.sqrt(fc) * rc.lado_mm ** 2 / 1000 + 1e-6
        assert n.utilizacion_cortante == pytest.approx(n.vu_kn / n.phi_vn_kn) and n.utilizacion_cortante <= 1.0
        assert n.refuerzo_cumple and n.anclaje_cumple


def test_estribos_del_nudo_tienen_renglon_propio_y_no_se_pierden(des):
    v = des.valor
    for k, rc in enumerate(v.refuerzo_columnas, start=1):
        juegos = next(n.juegos_estribo for n in v.nudos if n.piso == k)
        ne, ce = _renglon(des, f"N{k}-E"), _renglon(des, f"C{k}-E")
        assert ne.elemento == "nudo" and ne.cantidad == 3 * juegos and ne.longitud_corte_m == ce.longitud_corte_m
        assert ce.cantidad + ne.cantidad == 3 * rc.estribos_por_columna    # lo mismo que costea el diseño


def test_dmi_no_trae_tabla_de_nudos(resultado):
    assert resultado.valor.nudos == [] and not any(x.elemento == "nudo" for x in resultado.valor.cartilla)


# ---------------------------------------------------------------- #1294 bastones por envolvente
import dataclasses  # noqa: E402

from src import bastones_viga as bast  # noqa: E402
from src import diseno_portico as _dp  # noqa: E402

_V = __import__("importlib").import_module("motor_concreto.viga")
_DV = _dp._dv


def _mn(n, dv, fc=28.0, fy=420.0):
    d = dv.h - REC - DB[dv.estribo_dia] - DB[dv.dia] / 2
    As = n * math.pi / 4 * DB[dv.dia] ** 2
    a = As * fy / (0.85 * fc * dv.b)
    return As * fy * (d - a / 2) / 1e6


def _crudo(r, sol):
    p = p2p.cpp.proyecto_por_pisos(sol)
    _ev = p2p.cpp.ejecutar_por_pisos(sol)[1].optimo
    return p, _ev, p2p._analisis(p, _ev.asignacion)[1]


def test_bastones_cubren_la_envolvente_y_ahorran(resultado, des):
    for r in (resultado, des):
        for c in r.valor.cortes_vigas:
            assert c.margen_superior_knm >= 0 and c.margen_inferior_knm >= 0
            assert c.kg_con_bastones <= c.kg_corridas + 1e-9


def test_continuidad_minima_des(des):
    """C.21.5.2.1: ≥ 2 barras continuas; C.21.5.2.2: ¼ de la mayor resistencia de cara y Mn⁺ ≥ ½·Mn⁻ en la cara."""
    for rv, c in zip(des.valor.refuerzo_vigas, des.valor.cortes_vigas):
        assert c.continuas_superior >= 2 and c.continuas_inferior >= 2
        dv = type("dv", (), {"h": rv.h_mm, "b": rv.b_mm, "dia": rv.barra, "estribo_dia": rv.estribo})
        cara = max(_mn(rv.n_superior, dv), _mn(rv.n_inferior, dv))
        assert _mn(c.continuas_superior, dv) >= cara / 4 - 1e-9 and _mn(c.continuas_inferior, dv) >= cara / 4 - 1e-9
        assert _mn(c.continuas_inferior, dv) >= _mn(rv.n_superior, dv) / 2 - 1e-9
        assert c.ld_superior_mm == pytest.approx(1.3 * c.ld_inferior_mm)         # ψt = 1,3 (C.12.2.4(a))


def test_baston_exterior_pasa_el_punto_de_inflexion_a_mano(des):
    """C.12.12.3: el bastón del apoyo exterior va más allá del punto de inflexión max(d, 12db, ln/16), y ≥ ℓd."""
    sol = SolicitudPuntaAPunta(**DES)
    p, ev, a = _crudo(des, sol)
    dv = ev.pisos[0].viga
    c = ev.pisos[0].seccion.c
    c_cara = min(c, ev.pisos[1].seccion.c)
    env = _dp._cb.envolvente(a["modelo"], a["res"], a["vigas_p"][0][0], n=4001)
    xi, xf = c_cara / 2000, 5.0 - c_cara / 2000
    xs = env.x[(env.x >= xi) & (env.x <= xf)]
    neg = -env.M_min[(env.x >= xi) & (env.x <= xf)]
    x_pi = xs[np.argmax(neg <= 1e-9)]
    d = dv.h - REC - DB[dv.estribo_dia] - DB[dv.dia] / 2
    db = DB[dv.dia]
    minimo = max(x_pi - xi + max(d, 12 * db, (xf - xi) * 1000 / 16) / 1000, des.valor.cortes_vigas[0].ld_superior_mm / 1000)
    sb = _renglon(des, "V1-SB1")
    assert sb.figura == "L" and sb.uso == "superior_baston"
    D = 6 * db
    tramo = sb.longitud_corte_m - (12 * db + D / 2 + db - _deduccion_90(D, db)) / 1000    # se descuenta el gancho
    desde_cara = tramo - (c / 2000 - REC / 1000) - c / 2000 + c_cara / 2000
    assert desde_cara >= minimo - 2e-3                                                 # malla de 401 puntos


def test_bastones_inferiores_cuando_la_demanda_supera_las_continuas():
    """DMI, luces de 7 m: la viga se rearma con #5 (11 arriba, 6 abajo, más área que la original). Las 2 continuas
    de abajo no alcanzan el momento del vano: aparecen bastones dentro del vano que cubren la envolvente."""
    sol = SolicitudPuntaAPunta(**{**BASE, "luces_m": [7.0, 7.0], "carga_muerta_kn_m": 45.0, "carga_viva_kn_m": 15.0,
                                  "columnas_mm": [450.0, 550.0], "alturas_viga_mm": [450.0, 550.0, 650.0]})
    p, ev, a = _crudo(None, sol)
    v0 = ev.pisos[0].viga
    area = lambda dia: math.pi / 4 * DB[dia] ** 2      # noqa: E731
    assert 11 * area("5") >= v0.n_sup * area(v0.dia) and 6 * area("5") >= v0.n_inf * area(v0.dia)
    pisos = list(ev.pisos)
    pisos[0] = dataclasses.replace(pisos[0], viga=dataclasses.replace(v0, dia="5", n_sup=11, n_inf=6))
    cp = bast.cortar_nivel(p, pisos, 0, a["modelo"], a["res"], a["vigas_p"][0], 28.0)
    inf = [r for r in cp.renglones if r.uso == "inferior_baston"]
    d = v0.h - REC - DB[v0.estribo_dia] - DB["5"] / 2
    as_min = max(math.sqrt(28.0) / (4 * 420.0), 1.4 / 420.0) * v0.b * d                 # C.10.5.1
    n_c = max(2, math.ceil(6 / 4), math.ceil(as_min / area("5")))                       # C.12.11.1 y As,mín
    assert cp.continuas_inferior == n_c and 1 <= len(inf) <= 2                          # a lo sumo un bastón por vano
    assert all(r.cantidad <= 6 - n_c and r.figura == "recta" and r.longitud_corte_m < 7.0 + 0.3 for r in inf)
    assert cp.margen_inferior_knm >= 0 and cp.margen_superior_knm >= 0
    assert cp.kg_con_bastones < cp.kg_corridas


def test_sin_bastones_quedan_corridas():
    v = punta_a_punta_contrato(SolicitudPuntaAPunta(**{**BASE, "bastones": False})).valor
    assert v.cortes_vigas == [] and not any(r.uso.endswith("baston") for r in v.cartilla)
    assert _renglon_v(v, "V1-S").cantidad == v.refuerzo_vigas[0].n_superior


def _renglon_v(v, marca):
    return next(x for x in v.cartilla if x.marca == marca)


# ---------------------------------------------------------------- #1300 C.12.2.2 demostrada con la geometría
def test_condiciones_ld_columna_a_mano():
    col = type("c", (), {"dia": "8", "estribo": "3", "n_cara": 4})
    # 500 mm, 4 barras #8 por cara: s = (500 − 2·(40 + 9,5 + 12,7))/3 = 125,2; libre = 125,2 − 2·25,4 = 74,4 ≥ 2db = 50,8
    c = cart.condiciones_ld_columna((col,), (500.0,), 40.0)
    assert c.buenas and c.fila == "espaciamiento ≥ 2db"
    assert c.separacion_libre_mm == pytest.approx((500 - 2 * (40 + 9.5 + 25.4 / 2)) / 3 - 2 * 25.4)
    # 400 mm, 6 barras #8 por cara: s = 55,1; libre = 4,3 < db → otros casos
    apretada = type("c", (), {"dia": "8", "estribo": "3", "n_cara": 6})
    c2 = cart.condiciones_ld_columna((apretada,), (400.0,), 40.0)
    assert not c2.buenas and c2.fila == "otros casos"
    assert cart._traslapo_mm(("8",), 28.0, 420.0, True) == pytest.approx(1.3 * 420 / (1.7 * math.sqrt(28)) * 25.4)


def test_la_cartilla_cita_la_fila_de_c_12_2_2(des):
    rc = des.valor.refuerzo_columnas[0]
    c1 = _renglon(des, "C1-L")
    assert ("C.12.2.2" in c1.norma) == (_den_ld(rc) in (2.1, 1.7))
