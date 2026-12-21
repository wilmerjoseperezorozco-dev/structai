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
    area = {"3": 71.0, "4": 129.0, "5": 199.0, "6": 284.0, "7": 387.0, "8": 510.0}   # Tabla C.3.5.3-2, redondeadas
    for x in v.cartilla:
        assert x.kg == pytest.approx(area[x.barra] * 1e-6 * 7850 * x.longitud_corte_m * x.cantidad, rel=5e-3)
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
