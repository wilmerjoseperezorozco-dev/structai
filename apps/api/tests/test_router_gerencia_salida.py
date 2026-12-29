"""Router /gerencia: el esquema de salida declarado (#356) no pierde ni cambia ningún campo.

Un `response_model` de FastAPI descarta en silencio los campos que no declara. Por eso cada endpoint se llama con
series sanas, en alerta y degeneradas (sin AC, sin PV, obra sin snapshots), y su respuesta se compara con la salida
cruda de la función del motor (la que el endpoint devolvía antes de tener esquema), pasada por JSON. Deben ser
idénticas.
"""
import json
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers.gerencia import motor_gerencia as mg, router  # noqa: E402


def _snap(period, pv, ev, ac, calidad=98.0, rp=10.0, rr=10.0, metodo="cpi"):
    return dict(period=period, pv=pv, ev=ev, ac=ac, quality_pct=calidad, resources_planned=rp, resources_actual=rr,
                incidents=1, eac_method=metodo)


SANA = [_snap("Ene", 100, 100, 95), _snap("Feb", 200, 205, 190), _snap("Mar", 300, 310, 290), _snap("Abr", 400, 410, 385)]
EN_ALERTA = [_snap("Ene", 100, 95, 105, 96), _snap("Feb", 200, 170, 210, 90, rr=12), _snap("Mar", 300, 240, 330, 85, rr=13),
             _snap("Abr", 400, 300, 450, 80, rr=14)]
DEGENERADA = [_snap("Ene", 0, 0, 0, 100, rr=0), _snap("Feb", 100, 0, 0, 100), _snap("Mar", 200, 50, 0, 100)]


def _obra(id_, snaps, bac=1000.0, meses=10):
    return dict(id=id_, name=f"Obra {id_}", project_type="vía", bac=bac, duration_months=meses, snapshots=snaps)


SERIES = [_obra("A", SANA), _obra("B", EN_ALERTA), _obra("C", DEGENERADA)]


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.state.limiter = limiter
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="prueba", email="prueba@example.com")
    limiter.enabled = False
    yield TestClient(app)
    limiter.enabled = True


def _crudo(x):
    return json.loads(json.dumps(jsonable_encoder(x)))


def _igual(cliente, ruta, cuerpo, esperado):
    r = cliente.post(f"/gerencia/{ruta}", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == _crudo(esperado)


def test_salud_y_glosario(cliente):
    assert cliente.get("/gerencia/salud").json()["motor"] == "Gerencia"
    r = cliente.get("/gerencia/glosario")
    assert r.status_code == 200
    assert r.json() == _crudo(mg.KPI_META)


@pytest.mark.parametrize("snap", SANA[-1:] + EN_ALERTA[-1:] + DEGENERADA
                         + [_snap("May", 500, 450, 480, metodo="bac"), _snap("Jun", 600, 500, 560, metodo="composite")])
def test_snapshot(cliente, snap):
    cuerpo = dict(bac=1000.0, snapshot=snap)
    _igual(cliente, "evm/snapshot", cuerpo, mg.calcular_snapshot(mg.SnapshotKPIRequest(**cuerpo)))


@pytest.mark.parametrize("obras", [SERIES, SERIES[:1], [_obra("V", [])], [_obra("V", []), _obra("A", SANA)]])
def test_portafolio(cliente, obras):
    cuerpo = dict(projects=obras)
    _igual(cliente, "evm/portafolio", cuerpo, mg.analizar_portafolio(mg.PortfolioRequest(**cuerpo)))


@pytest.mark.parametrize("ruta,funcion", [("ml/riesgo", mg.calcular_riesgo), ("ml/forecast", mg.calcular_forecast_kpis),
                                          ("ml/fecha-termino", mg.calcular_fecha_termino),
                                          ("ml/anomalias", mg.detectar_anomalias),
                                          ("ml/correlacion", mg.calcular_correlacion)])
@pytest.mark.parametrize("obra", SERIES, ids=["sana", "alerta", "degenerada"])
def test_ml(cliente, ruta, funcion, obra):
    # la obra degenerada empieza con PV = 0: su SPI no está definido y las anomalías se rechazan (#773); se mira su QPI
    kpi = "qpi" if obra["id"] == "C" and ruta == "ml/anomalias" else "spi"
    cuerpo = dict(project=obra, n_ahead=4, kpi=kpi, anomaly_threshold=1.0)
    _igual(cliente, ruta, cuerpo, funcion(mg.ProjectSeriesRequest(**cuerpo)))


def test_riesgo_con_pocos_datos_y_errores_siguen_igual(cliente):
    corta = dict(project=_obra("A", SANA[:2]))
    _igual(cliente, "ml/riesgo", corta, mg.calcular_riesgo(mg.ProjectSeriesRequest(**corta)))
    assert cliente.post("/gerencia/ml/forecast", json=corta).status_code == 422
    assert cliente.post("/gerencia/ml/correlacion", json=corta).status_code == 422
    assert cliente.post("/gerencia/ml/fecha-termino", json=dict(project=_obra("V", []))).status_code == 422
    assert cliente.post("/gerencia/ml/anomalias", json=dict(project=_obra("A", SANA), kpi="xyz")).status_code == 422


def test_anomalias_detecta_algo_en_algun_caso(cliente):
    """Que la comparación no pase solo con listas vacías."""
    resp = [cliente.post("/gerencia/ml/anomalias", json=dict(project=o, kpi=k, anomaly_threshold=1.0))
            for o in SERIES for k in ("cpi", "spi", "qpi", "ppi")]
    hallados = [r.json()["indices_anomalos"] for r in resp if r.status_code == 200]
    assert any(hallados)
    # #705 y #773: una serie con un índice no definido se rechaza con el motivo, no se analiza con huecos rellenados
    for r in resp:
        assert r.status_code == 200 or (r.status_code == 422 and "no definido en" in r.json()["detail"])
