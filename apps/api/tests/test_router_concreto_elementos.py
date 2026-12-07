"""Router /concreto/viga y /concreto/columna (#445): salida totalmente tipada, igual a la del motor.

Los casos recorren lo que cambia la forma del `valor`: factible y no factible, DMI y DES con nudo, y la columna con y
sin diagrama. También: 422 si falta el nudo en DES, rechazo de claves no declaradas y OpenAPI con el valor descrito.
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
from routers import concreto as rc  # noqa: E402

MAT = dict(fc_mpa=21.0, fy_mpa=420.0, fyt_mpa=420.0)
VIGA = dict(b_mm=300, h_mm=500, nivel="DMI", materiales=MAT, recubrimiento_mm=40,
            demanda=dict(luz_libre_m=5.6, m_neg_apoyo_kn_m=120, m_pos_apoyo_kn_m=0, m_pos_vano_kn_m=90, v_max_kn=110,
                         v_gravedad_kn=110, w_gravedad_kn_m=36, v_centro_kn=80))
VIGA_DES = {**VIGA, "nivel": "DES", "demanda": {**VIGA["demanda"], "m_pos_apoyo_kn_m": 70},
            "columna_c1_mm": 500, "columna_c2_mm": 500}          # #559 D-04: obligatorias en DES
VIGA_NO = {**VIGA, "demanda": {**VIGA["demanda"], "m_neg_apoyo_kn_m": 5000}}
COMB = [dict(pu_kn=900, m_gravedad_sup_kn_m=40, m_gravedad_inf_kn_m=-30, con_sismo=False),
        dict(pu_kn=700, m_gravedad_sup_kn_m=25, m_gravedad_inf_kn_m=-20, m_sismo_sup_kn_m=110, m_sismo_inf_kn_m=-120,
             con_sismo=True)]
COL = dict(h_mm=450, b_mm=450, nivel="DMI", materiales=MAT, recubrimiento_mm=40, combinaciones=COMB, v_max_kn=80,
           v_sismo_kn=60, delta_s=1.0, k=1.0, luz_libre_m=2.6, beta_dns=0.7)
COL_DES = {**COL, "nivel": "DES", "nudo": dict(interior=True, suma_mnb_kn_m=200, pu_columna_superior_kn=[400.0])}
COL_NO = {**COL, "h_mm": 200, "b_mm": 200, "k": 3.0, "luz_libre_m": 20}
CASOS = [("viga", rc.viga_contrato, rc.SolicitudVigaConcreto, c) for c in (VIGA, VIGA_DES, VIGA_NO)] + \
        [("columna", rc.columna_contrato, rc.SolicitudColumnaConcreto, c) for c in (COL, COL_DES, COL_NO)]


def _crudo(funcion, solicitud, cuerpo):
    return json.loads(json.dumps(jsonable_encoder(funcion(solicitud(**cuerpo)), exclude_unset=True)))


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(rc.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("ruta,funcion,solicitud,cuerpo", CASOS)
def test_salida_tipada_igual_a_la_del_motor(cliente, ruta, funcion, solicitud, cuerpo):
    r = cliente.post(f"/concreto/{ruta}", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == _crudo(funcion, solicitud, cuerpo)


def test_casos_recorren_cada_forma():
    v = [_crudo(f, s, c)["valor"] for _, f, s, c in CASOS]
    assert [x["factible"] for x in v] == [True, True, False, True, True, False]
    assert "diagrama_primer_armado" in v[3] and "diagrama_primer_armado" not in v[5]
    assert v[4]["armados"][0]["lo_mm"] > 0 and v[3]["armados"][0]["lo_mm"] == 0


def test_viga_des_sin_columnas_responde_422(cliente):
    """#559 lote 2b, D-04: sin c1/c2 se omitían C.21.5.1.4 y C.21.7.2.3."""
    cuerpo = {k: v for k, v in VIGA_DES.items() if not k.startswith("columna_")}
    r = cliente.post("/concreto/viga", json=cuerpo)
    assert r.status_code == 422 and "C.21.5.1.4" in r.text


def test_des_sin_nudo_responde_422(cliente):
    r = cliente.post("/concreto/columna", json={**COL, "nivel": "DES"})
    assert r.status_code == 422 and "C.21.6.2.2" in r.text


@pytest.mark.parametrize("nivel", ["DMO", "DES"])
def test_fc_bajo_21_en_dmo_y_des_responde_422_c_21_1_4_2(cliente, nivel):
    mat = {**MAT, "fc_mpa": 17.5}
    r = cliente.post("/concreto/viga", json={**VIGA_DES, "nivel": nivel, "materiales": mat})
    assert r.status_code == 422 and "C.21.1.4.2" in r.text
    r = cliente.post("/concreto/columna", json={**COL, "nivel": "DMO", "materiales": mat})
    assert r.status_code == 422 and "C.21.1.4.2" in r.text


def test_openapi_describe_el_valor():
    app = FastAPI()
    app.include_router(rc.router)
    esquemas = app.openapi()["components"]["schemas"]
    for nombre in ("ValorVigaConcreto", "ArmadoViga", "ValorColumnaConcreto", "ArmadoColumna", "VerificacionSalida", "PuntoInteraccion"):
        assert esquemas[nombre]["properties"] and esquemas[nombre].get("additionalProperties") is False
    assert esquemas["ResultadoVigaConcreto"]["properties"]["valor"]["$ref"].endswith("/ValorVigaConcreto")
    assert esquemas["ResultadoColumnaConcreto"]["properties"]["valor"]["$ref"].endswith("/ValorColumnaConcreto")


# ── Losa maciza en una dirección (#445 F3a) ─────────────────────────────────

LOSA = dict(luces_libres_m=[4.0, 4.0, 4.0], apoyo_extremo="viga_borde", carga_muerta_adicional_kn_m2=1.5,
            carga_viva_kn_m2=1.8, fc_mpa=21, fy_mpa=420)


@pytest.mark.parametrize("cuerpo", [LOSA, {**LOSA, "luces_libres_m": [3.0], "apoyo_extremo": "simple"},
                                    {**LOSA, "luces_libres_m": [3.0, 4.5]}])
def test_losa_igual_a_la_del_motor(cliente, cuerpo):
    r = cliente.post("/concreto/losa-una-direccion", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == rc.losa_una_direccion(rc.SolicitudLosaUnaDireccion(**cuerpo)).model_dump(mode="json")


def test_losa_entrada_imposible_da_422(cliente):
    assert cliente.post("/concreto/losa-una-direccion", json={**LOSA, "fc_mpa": 5}).status_code == 422


# ── Losa maciza en dos direcciones, placa plana (#445 F3b) ──────────────────

PLACA = dict(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], columna_c1_mm=400, columna_c2_mm=400,
             carga_muerta_adicional_kn_m2=1.5, carga_viva_kn_m2=1.8, fc_mpa=21, fy_mpa=420)


@pytest.mark.parametrize("cuerpo", [PLACA, {**PLACA, "luces_x_m": [5, 5, 5], "luces_y_m": [6.5] * 4},
                                    {**PLACA, "luces_x_m": [6, 6]}])
def test_placa_igual_a_la_del_motor(cliente, cuerpo):
    r = cliente.post("/concreto/losa-dos-direcciones", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == rc.losa_dos_direcciones(rc.SolicitudLosaDosDirecciones(**cuerpo)).model_dump(mode="json")


def test_placa_entrada_imposible_da_422(cliente):
    assert cliente.post("/concreto/losa-dos-direcciones", json={**PLACA, "fy_mpa": 600}).status_code == 422
    assert cliente.post("/concreto/losa-dos-direcciones", json={**PLACA, "campo_nuevo": 1}).status_code == 422


@pytest.mark.parametrize("extra", [{"refuerzo_punzonamiento": "estribos"}, {"verificar_integridad": True}])
def test_placa_f1_f4_en_validacion_no_se_activan_574(cliente, extra):
    """#574: sin ejemplo publicado independiente reproducido dentro del 2 %, la API no activa F1 ni F4."""
    r = cliente.post("/concreto/losa-dos-direcciones", json={**PLACA, **extra})
    assert r.status_code == 422 and "#574" in r.json()["detail"]


# ── Columna biaxial (#445 F2b) ──────────────────────────────────────────────

BIAX = dict(b_mm=400, h_mm=600, barras_cara_b=3, barras_cara_h=4, barra="7", fc_mpa=28, fy_mpa=420,
            combinaciones=[dict(pu_kn=1500, mux_kn_m=180, muy_kn_m=90), dict(pu_kn=50_000, mux_kn_m=0, muy_kn_m=0)])


@pytest.mark.parametrize("cuerpo", [BIAX, {**BIAX, "comparar_bresler": True}])
def test_biaxial_igual_a_la_del_motor(cliente, cuerpo):
    r = cliente.post("/concreto/columna-biaxial", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == rc.columna_biaxial(rc.SolicitudColumnaBiaxial(**cuerpo)).model_dump(mode="json")


def test_biaxial_entrada_imposible_da_422(cliente):
    assert cliente.post("/concreto/columna-biaxial", json={**BIAX, "barras_cara_b": 1}).status_code == 422
    assert cliente.post("/concreto/columna-biaxial", json={**BIAX, "combinaciones": []}).status_code == 422


def test_biaxial_barra_11_con_estribo_3_da_422(cliente):
    """C.7.10.5.1 (#460): barras de #11 en adelante piden estribo #4."""
    r = cliente.post("/concreto/columna-biaxial", json={**BIAX, "barra": "11", "estribo": "3"})
    assert r.status_code == 422 and "C.7.10.5.1" in r.text
    r = cliente.post("/concreto/columna-biaxial", json={**BIAX, "barra": "11", "estribo": "4"})
    assert r.status_code == 200, r.text
