"""Router /orquestador/edificio-3d/diseno (#1202, oleada 1): salida tipada y valores contra el cálculo a mano."""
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
from routers.orquestador_api import router  # noqa: E402

BASE = {"luces_x_m": [6, 6, 6], "luces_y_m": [5, 5], "alturas_piso_m": [3] * 5, "columnas_mm": [750] * 5,
        "vigas_mm": [[400, 650]] * 5, "carga_muerta_kpa": 6, "carga_viva_kpa": 1.8, "aa": 0.25, "av": 0.25,
        "perfil_suelo": "D", "divipola": "08001"}
RUTA = "/orquestador/edificio-3d/diseno"


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.fixture(scope="module")
def base(cliente):
    r = cliente.post(RUTA, json=BASE)
    assert r.status_code == 200, r.text
    return r.json()


def test_sismo_contra_el_calculo_a_mano(base):
    s = base["valor"]["sismo"]
    # Perfil D (Tablas A.2.4-3 y A.2.4-4, interpolación lineal): Aa = 0,25 → Fa = 1,3; Av = 0,25 → Fv = 1,9.
    assert s["fa"] == pytest.approx(1.3) and s["fv"] == pytest.approx(1.9)
    ta = 0.047 * 15.0 ** 0.9                                        # A.4.2-3, pórticos de concreto: Ct 0,047, α 0,9
    assert s["Ta_s"] == pytest.approx(ta, rel=1e-6)
    cu = max(1.75 - 1.2 * 0.25 * 1.9, 1.2)                          # A.4.2-2
    assert s["CuTa_s"] == pytest.approx(cu * ta, rel=1e-6)
    tc = 0.48 * 0.25 * 1.9 / (0.25 * 1.3)                           # A.2.6-2: 0,70 s
    for d in ("x", "y"):
        assert s[d]["T_s"] == pytest.approx(min(s[d]["T_modelo_s"], cu * ta))
        assert s[d]["T_s"] < tc
        assert s[d]["Sa"] == pytest.approx(2.5 * 0.25 * 1.3 * 1.0)  # meseta A.2.6-3 con I = 1,0
        assert s[d]["Vs_kn"] == pytest.approx(s[d]["Sa"] * s["W_kn"], rel=1e-9)    # A.4.3-1
        assert sum(s[d]["Fs_kn"]) == pytest.approx(s[d]["Vs_kn"], rel=1e-9)       # A.4.3-2 reparte todo Vs
        assert s[d]["E_kn"][0] == pytest.approx(s[d]["Fs_kn"][0] / s["R"], rel=1e-9)
    assert s["R"] == pytest.approx(7.0)                             # DES: R0 = 7 (Tabla A.3-3) sin irregularidades


def test_peso_sismico_entre_las_cotas_a_mano(base):
    """W = losa + vigas + columnas completas, con longitudes entre ejes (#1049). Cota inferior: luces y alturas libres."""
    g = 23.52                                                        # kN/m³, concreto reforzado (B.3, #464)
    losa = 6.0 * 18.0 * 10.0                                         # 1 080 kN por piso
    viga = 0.40 * 0.65 * g
    vx, vy = 3 * 3, 2 * 4                                            # vanos en x por 3 ejes; vanos en y por 4 ejes
    col = 12 * 0.75 ** 2 * g
    sup = 5 * (losa + viga * (vx * 6.0 + vy * 5.0) + col * 3.0)
    inf = 5 * (losa + viga * (vx * 5.25 + vy * 4.25) + col * (3.0 - 0.65))
    assert inf < sup and base["valor"]["sismo"]["W_kn"] == pytest.approx(sup, rel=1e-6)


def test_cumple_con_refuerzo_y_verificaciones(base):
    v = base["valor"]
    assert v["cumple"] is True and v["fallas"] == []
    assert len(v["vigas"]) == 5 and len(v["columnas"]) == 5
    for n in v["vigas"]:
        assert n["diseno"]["cumple"] and all(x["cumple"] for x in n["diseno"]["verificaciones"])
        assert n["demanda"]["w_grav"] > 0
    for c in v["columnas"]:
        assert c["diseno"]["cumple"] and c["biaxial"] <= 1.0
        assert c["diseno"]["n_barras"] == 4 * c["diseno"]["n_por_cara"] - 4
    assert v["deriva"]["cumple"] is True and v["deriva"]["uso_max"] <= 1.0
    assert v["u_max_gravedad"] == pytest.approx(1.0)                 # Aa = 0,25: sin margen de zona baja (#292-A)
    assert v["viento"] is None and any("Viento no evaluado" in a for a in base["advertencias"])
    assert v["memoria"]["motor"]


def test_cantidades_coherentes(base):
    q = base["valor"]["cantidades"]
    assert q["area_construida_m2"] == pytest.approx(18.0 * 10.0 * 5)
    # Columnas: 12 por piso × 0,75² × 3 m × 5 pisos = 101,25 m³ (sin descontar nudos); el total incluye vigas
    assert q["concreto_m3"] > 101.25 * 0.85
    assert q["acero_kg"] > 0 and q["co2_kg"] > 0


def test_seccion_insuficiente_responde_200_con_fallas(cliente):
    r = cliente.post(RUTA, json={**BASE, "columnas_mm": [300] * 5})
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["cumple"] is False and any("Deriva" in f for f in v["fallas"])
    assert any(a.startswith("NO CUMPLE") for a in r.json()["advertencias"])


def test_viento_metodo_general(cliente):
    r = cliente.post(RUTA, json={**BASE, "viento": {"v_m_s": 33}})
    assert r.status_code == 200, r.text
    w = r.json()["valor"]["viento"]
    assert w["evaluado"] and w["metodo"] == "general" and w["casos_fig_b656"] == [1, 2, 3, 4]
    assert sum(w["fuerzas_kn"]["x"]) == pytest.approx(w["cortante_basal_kn"]["x"], rel=1e-9)


def test_viento_edificio_bajo(cliente):
    r = cliente.post(RUTA, json={**BASE, "alturas_piso_m": [3] * 2, "columnas_mm": [500] * 2, "vigas_mm": [[300, 500]] * 2,
                                 "aa": 0.10, "av": 0.10, "viento": {"v_m_s": 33}})
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["viento"]["evaluado"] and v["viento"]["metodo"] is None and v["viento"]["a_m"] > 0
    assert v["u_max_gravedad"] == pytest.approx(0.90)                # zona baja: margen de vigas (#292-A)


@pytest.mark.parametrize("cambio", [{"columnas_mm": [750] * 4}, {"alturas_piso_m": [3] * 11}, {"luces_x_m": [6] * 7},
                                    {"perfil_suelo": "Z"}, {"divipola": "Barranquilla"}, {"campo_extra": 1},
                                    {"aa": 0.0}, {"vigas_mm": [[400, 650, 10]] * 5}])
def test_entradas_invalidas_son_422(cliente, cambio):
    r = cliente.post(RUTA, json={**BASE, **cambio})
    assert r.status_code == 422, r.text


def test_salud_lo_anuncia(cliente):
    assert "edificio_3d" in cliente.get("/orquestador/salud").json()
