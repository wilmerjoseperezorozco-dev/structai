"""Router /proyecto: DAG estructural con artefactos versionados; datos faltantes o sin solución → 422."""
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers.proyecto import router  # noqa: E402

SOL = dict(
    luces_m=[6.0], alturas_piso_m=[3.0], carga_muerta_kn_m=22.0, carga_viva_kn_m=8.0, calidad_concreto="3000",
    fy_mpa=420.0, recubrimiento_mm=40.0, municipio="Pereira", departamento="Risaralda", perfil_suelo="D",
    grupo_uso="I", capacidad="DES", columnas_mm=[400.0, 500.0], b_mm=[300.0, 350.0], h_mm=[500.0, 600.0],
    E_mpa=21000.0, q_adm_kpa=250.0, profundidad_desplante_m=1.5, peso_unitario_relleno_kn_m3=17.0,
    asentamiento_max_mm=25.0, ks_kn_m3=None, fc_mpa=21.0,
)


@pytest.fixture()
def cliente():
    limiter.reset()  # el límite de 5/min es por proceso: cada prueba parte de cero
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_salud(cliente):
    assert cliente.get("/proyecto/salud").status_code == 200


def test_proyecto_estructural_devuelve_artefactos_versionados(cliente):
    r = cliente.post("/proyecto/estructural", json=SOL)
    assert r.status_code == 200, r.text
    j = r.json()
    assert set(j["artefactos"]) == {"orquestador", "analisis", "zapata"}
    z = j["artefactos"]["zapata"]
    assert len(z["id"]) == 64 and len(z["hash_contenido"]) == 64 and z["estado"] == "vigente"
    assert z["entradas"] == [j["artefactos"]["orquestador"]["id"], j["artefactos"]["analisis"]["id"]] or set(z["entradas"]) == {
        j["artefactos"]["orquestador"]["id"], j["artefactos"]["analisis"]["id"]}
    assert z["resultado"]["aviso_responsabilidad_profesional"]


def test_misma_solicitud_da_los_mismos_ids(cliente):
    a = cliente.post("/proyecto/estructural", json=SOL).json()["artefactos"]
    b = cliente.post("/proyecto/estructural", json=SOL).json()["artefactos"]
    assert {k: v["id"] for k, v in a.items()} == {k: v["id"] for k, v in b.items()}


def test_dato_faltante_es_422(cliente):
    malo = {k: v for k, v in SOL.items() if k != "q_adm_kpa"}
    assert cliente.post("/proyecto/estructural", json=malo).status_code == 422


def test_sin_solucion_es_422_citando_la_norma(cliente):
    r = cliente.post("/proyecto/estructural", json={**SOL, "carga_muerta_kn_m": 5000.0, "columnas_mm": [300.0], "b_mm": [200.0], "h_mm": [300.0]})
    assert r.status_code == 422 and "NSR-10" in r.text


# ── persistencia en Supabase (cliente simulado) ───────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "dag-proyecto" / "tests"))
from test_almacen_supabase import FakeSB  # noqa: E402


def test_persiste_artefactos_del_usuario_y_reutiliza_en_la_segunda_corrida(cliente, monkeypatch):
    import routers.proyecto as rp
    sb = FakeSB()
    monkeypatch.setattr(rp, "_cliente_supabase", lambda: sb)
    j1 = cliente.post("/proyecto/estructural", json=SOL).json()
    assert j1["persistido"] is True
    assert {f["user_id"] for f in sb.filas} == {"u-prueba"} and len(sb.filas) == 3
    n = len(sb.filas)
    j2 = cliente.post("/proyecto/estructural", json=SOL).json()
    assert len(sb.filas) == n and {k: v["id"] for k, v in j1["artefactos"].items()} == {k: v["id"] for k, v in j2["artefactos"].items()}


def test_sin_cliente_supabase_responde_sin_persistir(cliente, monkeypatch):
    import routers.proyecto as rp
    monkeypatch.setattr(rp, "_cliente_supabase", lambda: None)
    j = cliente.post("/proyecto/estructural", json=SOL).json()
    assert j["persistido"] is False and set(j["artefactos"]) == {"orquestador", "analisis", "zapata"}


def test_si_supabase_falla_se_calcula_igual_y_se_declara(cliente, monkeypatch):
    import routers.proyecto as rp

    class Roto:
        def table(self, *_):
            raise RuntimeError("sin conexión")
    monkeypatch.setattr(rp, "_cliente_supabase", lambda: Roto())
    j = cliente.post("/proyecto/estructural", json=SOL).json()
    zap = j["artefactos"]["zapata"]["resultado"]["valor"]
    assert j["persistido"] is False and zap["cumple_verificaciones_ejecutadas"] is True
    assert zap["cumple"] is None and zap["estado_asentamiento"] == "no_evaluado"   # #677: sin ks ni geotecnia


def test_un_error_de_calculo_no_se_disfraza_de_fallo_de_persistencia(monkeypatch):
    """#150: antes cualquier excepción del motor se tomaba por una caída de Supabase y se repetía la cuenta en memoria."""
    import routers.proyecto as rp
    veces = []

    class Motor:
        def __init__(self, *_):
            pass

        def ejecutar(self, _):
            veces.append(1)
            raise RuntimeError("fallo del motor")
    monkeypatch.setattr(rp, "_cliente_supabase", lambda: FakeSB())
    monkeypatch.setattr(rp, "Orquestador", Motor)
    with pytest.raises(RuntimeError, match="fallo del motor"):
        rp._ejecutar({}, "u")
    assert len(veces) == 1


def test_un_artefacto_alterado_se_rechaza_y_no_se_recalcula():
    import routers.proyecto as rp

    class Alterado:
        def obtener(self, _):
            raise ValueError("hash distinto")
    with pytest.raises(ValueError, match="hash"):
        rp._AlmacenVigilado(Alterado()).obtener("x")


PISO = dict(avaluo=dict(losa=dict(tipo="maciza", espesor_mm=120), uso="residencial.cuartos_privados_y_corredores"),
            reparto="una_direccion", separaciones_m=[4.0])
SIN_CARGA = {k: v for k, v in SOL.items() if k not in ("carga_muerta_kn_m", "carga_viva_kn_m")}


def test_cargas_de_piso_entran_por_la_ruta_y_sus_avisos_llegan(cliente):
    """#1519: el avalúo es el primer artefacto; si faltan los muros, la respuesta lo dice."""
    r = cliente.post("/proyecto/estructural", json={**SIN_CARGA, "cargas_piso": PISO})
    assert r.status_code == 200, r.text
    c = r.json()["artefactos"]["cargas"]["resultado"]
    assert c["valor"]["carga_viva_kn_m"] == pytest.approx(1.8 * 2) and any("B.3.4.2" in a for a in c["advertencias"])


def test_carga_ausente_o_repetida_es_422(cliente):
    assert cliente.post("/proyecto/estructural", json=SIN_CARGA).status_code == 422
    assert cliente.post("/proyecto/estructural", json={**SOL, "cargas_piso": PISO}).status_code == 422


def test_luces_con_cargas_distintas_es_422_con_las_cargas(cliente):
    r = cliente.post("/proyecto/estructural", json={**SIN_CARGA, "luces_m": [4.0, 7.0],
                                                    "cargas_piso": {**PISO, "reparto": "dos_direcciones", "separaciones_m": [6.0]}})
    assert r.status_code == 422 and "luz 7 m" in r.text
