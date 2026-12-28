"""POST /apu/parejas-criticas (#528): la respuesta sale tipada y las entradas vacías o desconocidas se rechazan."""
import json
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from auth import get_current_user  # noqa: E402
from routers.apu_parejas import router  # noqa: E402

CASOS = json.loads((Path(__file__).parent / "datos" / "solicitudes_validas.json").read_text(encoding="utf8"))["/apu/parejas-criticas"]
app = FastAPI()
app.include_router(router)
app.dependency_overrides[get_current_user] = lambda: None
cliente = TestClient(app)


def test_suma_las_seis_parejas():
    r = cliente.post("/apu/parejas-criticas", json=CASOS[0])
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert len(v["parejas"]) == 6 and v["faltante_cop"] > 0
    assert abs(v["costo_cop"] - sum(p["costo_cop"] for p in v["parejas"])) < 1


def test_rechaza_solicitud_vacia_o_con_campo_desconocido():
    assert cliente.post("/apu/parejas-criticas", json={}).status_code == 422
    assert cliente.post("/apu/parejas-criticas", json={"icopor": 1}).status_code == 422
