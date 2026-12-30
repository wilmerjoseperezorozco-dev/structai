"""Lote 9 de la auditoría (#773, #886, #559, #446, #1244): índices sin definir, dominio de entrada y casos límite, a mano."""
import os
import sys
from datetime import date

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import src as g  # noqa: E402
from src import economia as ec  # noqa: E402
from src import obra as ob  # noqa: E402


def _snap(period, pv, ev, ac, calidad=95.0):
    return dict(period=period, pv=pv, ev=ev, ac=ac, quality_pct=calidad, resources_planned=10, resources_actual=10)


def _obra(snaps, bac=1000.0, **kw):
    return g.ProjectSeriesRequest(project=dict(id="A", name="Obra", bac=bac, snapshots=snaps, **kw))


def test_obra_sin_iniciar_no_es_critica():
    r = g.calcular_snapshot(g.SnapshotKPIRequest(bac=100, snapshot=_snap("Ene", 0, 0, 0)))
    assert r["cpi"] is None and r["spi"] is None and r["score_compuesto"] is None
    assert r["clasificacion"]["cpi"] == r["clasificacion"]["spi"] == "⚪"
    p = g.analizar_portafolio(g.PortfolioRequest(projects=[dict(id="A", name="Obra", bac=100, snapshots=[_snap("Ene", 0, 0, 0)])]))
    assert p["rows"][0]["status"].startswith("⚪") and p["portfolio"]["best_cpi"] is None
    assert not [a for a in p["alerts"] if "CPI" in a["message"] or "SPI" in a["message"]]


def test_sin_costo_no_se_declara_en_control():
    p = g.analizar_portafolio(g.PortfolioRequest(projects=[dict(id="A", name="Obra", bac=100, snapshots=[_snap("Ene", 10, 12, 0)])]))
    assert p["rows"][0]["status"] == "⚪ Falta medir el costo"


def test_riesgo_sin_base_o_con_un_solo_indice():
    assert g.calcular_riesgo(_obra([_snap(m, 0, 0, 0) for m in "ABC"]))["score"] is None        # antes 66,7 «alto riesgo»
    assert g.calcular_riesgo(_obra([_snap("A", 10, 10, 10)]))["score"] is None                    # antes 50
    # primer período sin costo: el CPI se evalúa con los otros dos (1,0 y 1,0) y no aporta riesgo; solo el PPI queda fuera
    r = g.calcular_riesgo(_obra([_snap("A", 10, 10, 0), _snap("B", 20, 20, 20), _snap("C", 30, 30, 30)]))
    assert r["score"] == 0.0 and any("PPI" in f for f in r["factors"])
    # CPI = 0,8 constante: 0,2·25 = 5 de 100
    r = g.calcular_riesgo(_obra([_snap(m, 80 * k, 80 * k, 100 * k) for k, m in enumerate("ABC", 1)]))
    assert r["score"] == pytest.approx(5.0 + 2.8, abs=0.05)           # PPI = 0,8: (0,9 − 0,8)/0,9·25 = 2,78


def test_proyeccion_sin_tope_oculto():
    # CPI 2,0; 2,5; 3,0 → 3,5; 4,0; 4,5 (antes 1,5; 1,5; 1,5 con R² = 1)
    r = g.calcular_forecast_kpis(_obra([_snap("A", 100, 100, 50), _snap("B", 250, 250, 100), _snap("C", 450, 450, 150)]))
    assert r["cpi"] == [3.5, 4.0, 4.5] and r["cpi_r2"] == 1.0
    assert r["spi"] == [1.0, 1.0, 1.0] and r["spi_r2"] is None          # constante: R² no existe
    assert max(r["qpi"]) <= 1.0


@pytest.mark.parametrize("cambio,texto", [({"duration_months": -12}, "duration_months"), ({"duration_months": 0}, "duration_months")])
def test_duracion_no_positiva(cambio, texto):
    with pytest.raises(ValidationError, match=texto):
        _obra([_snap("A", 10, 10, 10)], **cambio)


def test_valor_planeado_mayor_que_el_presupuesto():
    with pytest.raises(ValidationError, match="PV = 200"):
        _obra([_snap("A", 200, 50, 50)], bac=100)


def test_orden_y_unicidad_de_los_periodos():
    _obra([_snap("2026-01", 10, 10, 10), _snap("2026-02", 20, 20, 20)])
    _obra([_snap("Dic", 10, 10, 10), _snap("Ene", 20, 20, 20)])          # sin fecha no se puede saber: se respeta el orden dado
    with pytest.raises(ValidationError, match="orden de fecha"):
        _obra([_snap("2026-02", 20, 20, 20), _snap("2026-01", 10, 10, 10)])
    with pytest.raises(ValidationError, match="repetidos"):
        _obra([_snap("Ene", 10, 10, 10), _snap("Ene", 20, 20, 20)])


def test_anomalias_dice_que_indice_falta():
    r = g.detectar_anomalias(_obra([_snap("A", 0, 0, 0), _snap("B", 10, 10, 10), _snap("C", 20, 20, 20)]))
    assert "AC = 0" in r["error"]


def _prog(inicio, dias, **cal):
    return g.SolicitudProgramacion(actividades=[dict(id="X", nombre="X", duracion_dias=dias)],
                                   calendario=dict(fecha_inicio=inicio, dias_laborables=list(range(7)), festivos_colombia=False, **cal))


def test_calendario_en_el_ultimo_dia_representable():
    assert g.programar(_prog("9999-12-31", 1)).valor.fecha_fin_proyecto == date(9999, 12, 31)
    with pytest.raises(ValueError, match="9999"):
        g.programar(_prog("9999-12-31", 2))


@pytest.mark.parametrize("n", [1, 100, 300, 400, 600])
def test_tirm_sin_subdesbordar(n):
    # un solo cobro igual a la inversión y sin cobros intermedios: TIRM = 0 con cualquier reinversión
    assert ec._tirm([-100.0] + [0.0] * (n - 1) + [100.0], 10.0, 0.0) == pytest.approx(0.0, abs=1e-12)


def test_tirm_a_mano():
    # −100, 60, 60 con reinversión 10 % y financiación 8 %: VF = 126; √1,26 − 1 = 12,2497 %
    assert ec._tirm([-100.0, 60.0, 60.0], 0.10, 0.08) == pytest.approx(0.1224972, abs=1e-6)


def test_beneficio_costo_cero():
    a = dict(nombre="A", inversion_inicial=100, ingresos=[0], costos=[10], valor_residual=0)
    r = ec.resolver_alternativas(ec.SolicitudAlternativas(periodo="anio", base_precios="corrientes", tasa_descuento=0, alternativas=[a], permite_no_hacer=True))
    assert r.evaluaciones[0].vpn == pytest.approx(-110) and r.evaluaciones[0].relacion_beneficio_costo == 0.0


def _flujo(devolucion, retencion=0.0):
    return ob.resolver_flujo_obra(ob.SolicitudFlujoObra(
        programacion=dict(actividades=[dict(id="X", nombre="X", duracion_dias=1)]),
        valores=[dict(id="X", costo_directo=120, valor_contrato=100)], dias_laborables_por_periodo=1, fechas="tempranas",
        forma_pago=dict(anticipo=0, retencion_garantia=retencion, deducciones=0, desfase_actas_periodos=0,
                        devolucion_retencion_periodos=devolucion),
        costo_indirecto_por_periodo=0, desfase_pago_costos_periodos=0, tasa_financiacion=0.10))


def test_devolver_una_retencion_de_cero_no_cuesta_intereses():
    assert [_flujo(d).costo_financiacion for d in (0, 12, 60)] == [0.0, 0.0, 0.0]       # antes 0; 42,77 y 6 069,63
    assert any("cierra debiendo 20" in p for p in _flujo(60).pasos)
    # con retención real sí: 100·0,9 − 120 = −30 durante 2 periodos al 10 % → 3 + 3,3
    assert _flujo(2, 0.10).costo_financiacion == pytest.approx(6.3)
