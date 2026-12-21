"""#1269: pórtico de punta a punta (diseño por pisos → análisis final → cartilla → despiece) en una solicitud.

La cartilla se coteja con cuentas a mano hechas aquí con los diámetros nominales de la Tabla C.3.5.3-2, sin llamar a las
funciones de figuras que usa el código."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import contrato_punta_a_punta as p2p  # noqa: E402
from src import cartilla_portico as cart  # noqa: E402
from src.contrato_punta_a_punta import SolicitudPuntaAPunta, punta_a_punta_contrato  # noqa: E402

# Barranquilla, perfil D: DMI. 2 pisos de 3 m, un vano de 5 m.
BASE = dict(luces_m=[5.0], alturas_piso_m=[3.0, 3.0], carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, calidad_concreto="4000",
            perfil_suelo="D", municipio="Barranquilla", departamento="Atlántico", columnas_mm=[400.0, 500.0],
            bases_mm=[300.0], alturas_viga_mm=[450.0, 550.0])
DB = {"3": 9.5, "5": 15.9, "6": 19.1}          # mm, Tabla C.3.5.3-2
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
    assert s.figura == "C" and s.cantidad == rv.n_superior
    assert s.longitud_corte_m == pytest.approx(esperado, abs=1e-6)
    assert _renglon(resultado, "V1-I").cantidad == rv.n_inferior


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


def test_columna_con_traslapo_clase_b_y_gancho_arriba(resultado):
    v = resultado.valor
    rc = v.refuerzo_columnas[0]
    db = DB[rc.barra]
    fc, fy = 28.0, 420.0
    den = 1.4 if rc.barra in ("3", "4", "5", "6") else 1.1    # C.12.2.2, "otros casos"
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
    den = 1.4 if rc.barra in ("3", "4", "5", "6") else 1.1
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
    lap = max(1.3 * max(420 / ((1.4 if rc.barra in ("3", "4", "5", "6") else 1.1) * math.sqrt(28)) * db, 300.0), 300.0)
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
