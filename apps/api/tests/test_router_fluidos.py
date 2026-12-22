"""Router /fluidos (#1242): salida tipada con verificación independiente y 422 ante datos fuera de dominio."""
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
from routers.fluidos import router  # noqa: E402

AGUA = {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "agua a 20 °C (supuesto)"}


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_presion(cliente):
    r = cliente.post("/fluidos/presion", json={"propiedades": AGUA, "profundidad_m": 2, "presion_superficie_pa_abs": 0})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["presion_manometrica_pa"] == pytest.approx(19613.3)


def test_compuerta(cliente):
    r = cliente.post("/fluidos/compuerta", json={"propiedades": AGUA, "ancho_m": 1, "alto_m": 2,
                                                 "profundidad_borde_superior_m": 0})
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["profundidad_centro_presion_m"] == pytest.approx(4 / 3)
    assert v["profundidad_centro_presion_integrada_m"] == pytest.approx(4 / 3)


def test_energia_y_momento(cliente):
    r = cliente.post("/fluidos/energia", json={"propiedades": AGUA,
                                               "continuidad": {"caudal_m3_s": 0.01, "area_1_m2": 0.01, "area_2_m2": 0.02},
                                               "presion_1_pa_abs": 200000, "elevacion_1_m": 3, "elevacion_2_m": 1,
                                               "perdida_carga_m": 0.5})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["velocidad_2_m_s"] == pytest.approx(0.5)
    m = cliente.post("/fluidos/momento", json={"densidad_kg_m3": 1000, "caudal_m3_s": 0.01, "velocidad_1_m_s": 2,
                                               "velocidad_2_m_s": -1, "fuerzas_no_pared_x_n": 0})
    assert m.status_code == 200 and m.json()["valor"]["fuerza_pared_sobre_fluido_n"] == pytest.approx(-30)


@pytest.mark.parametrize("ruta,datos", [
    ("/fluidos/presion", {"propiedades": {**AGUA, "densidad_kg_m3": 30000}, "profundidad_m": 1,
                          "presion_superficie_pa_abs": 0}),
    ("/fluidos/compuerta", {"propiedades": AGUA, "ancho_m": 1, "alto_m": 2, "profundidad_borde_superior_m": 0,
                            "campo_inventado": 1}),
    ("/fluidos/energia", {"propiedades": AGUA, "continuidad": {"caudal_m3_s": 0.01, "area_1_m2": 0.01, "area_2_m2": 0.02},
                          "presion_1_pa_abs": 1000, "elevacion_1_m": 0, "elevacion_2_m": 10, "perdida_carga_m": 0}),
])
def test_422(cliente, ruta, datos):
    assert cliente.post(ruta, json=datos).status_code == 422


def test_hidrostatica_completa_y_codo(cliente):
    agua = {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "agua 20 °C",
            "gravedad_m_s2": 9.81}
    r = cliente.post("/fluidos/flotacion", json={"propiedades": agua, "eslora_m": 10, "manga_m": 4, "puntal_m": 2,
                                                 "peso_n": 400000, "altura_centro_gravedad_m": 1.2})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["estable"] is True
    r = cliente.post("/fluidos/plano-inclinado", json={"propiedades": agua, "forma": "rectangulo", "ancho_m": 2,
                                                       "alto_m": 3, "angulo_con_horizontal_grados": 90,
                                                       "distancia_borde_superior_m": 1, "presion_superficie_pa": 0})
    assert r.status_code == 200 and abs(r.json()["valor"]["distancia_centro_presion_m"] - 2.8) < 1e-9
    r = cliente.post("/fluidos/codo", json={"propiedades": agua, "caudal_m3_s": 0.1, "diametro_entrada_m": 0.2,
                                            "diametro_salida_m": 0.2, "presion_entrada_pa": 200000,
                                            "angulo_desvio_grados": 90, "perdida_carga_m": 0})
    assert r.status_code == 200 and r.json()["valor"]["fuerza_anclaje_x_n"] < 0
    hunde = {"propiedades": agua, "eslora_m": 10, "manga_m": 4, "puntal_m": 2, "peso_n": 900000,
             "altura_centro_gravedad_m": 1}
    assert cliente.post("/fluidos/flotacion", json=hunde).status_code == 422


def test_tuberia_y_medidores_f2(cliente):
    agua = {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "agua 20 °C",
            "gravedad_m_s2": 9.81}
    coef = {"coeficiente_descarga": 0.62, "fuente_coeficiente": "caso"}
    tubo = {"propiedades": agua, "fluido_newtoniano": True, "incognita": "perdida", "longitud_m": 100,
            "rugosidad_m": 0.0001, "fuente_rugosidad": "caso", "caudal_m3_s": 0.05, "diametro_m": 0.2,
            "coeficiente_hazen_williams": 130}
    r = cliente.post("/fluidos/tuberia", json=tubo)
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["regimen"] == "turbulento"
    assert cliente.post("/fluidos/tuberia", json={**tubo, "fluido_newtoniano": False}).status_code == 422
    casos = {
        "medidor-presion": {"propiedades": agua, "tipo": "placa_orificio", "diametro_tuberia_m": 0.2,
                            "diametro_garganta_m": 0.1, "diferencia_presion_pa": 30000, "presion_entrada_pa_abs": 200000,
                            "presion_vapor_pa_abs": 2339, **coef},
        "orificio": {"forma": "circular", "alto_m": 0.1, "carga_centro_m": 2, "sumergido": False, "gravedad_m_s2": 9.81,
                     **coef},
        "vertedero": {"tipo": "triangular", "carga_m": 0.25, "angulo_vertice_grados": 90, "altura_cresta_m": 1,
                      "ancho_canal_m": 2, "descarga_libre": True, "gravedad_m_s2": 9.81, **coef},
        "compuerta-fondo": {"propiedades": agua, "ancho_m": 1, "apertura_m": 0.5, "profundidad_aguas_arriba_m": 2,
                            "profundidad_aguas_abajo_m": 0.5, "coeficiente_contraccion": 0.6,
                            "fuente_coeficiente": "caso"},
    }
    for ruta, cuerpo in casos.items():
        r = cliente.post(f"/fluidos/{ruta}", json=cuerpo)
        assert r.status_code == 200, (ruta, r.text)
        assert r.json()["valor"]["caudal_m3_s"] > 0


def test_agua_buckingham_y_similitud_f3(cliente):
    r = cliente.post("/fluidos/agua", json={"temperatura_c": 25})
    assert r.status_code == 200, r.text
    agua = r.json()["valor"]["propiedades"]
    assert agua["densidad_kg_m3"] == pytest.approx(997.047, abs=1e-3)
    assert cliente.post("/fluidos/agua", json={"temperatura_c": 120}).status_code == 422
    var = [{"nombre": n, "masa": m, "longitud": lo, "tiempo": t, "temperatura": 0}
           for n, m, lo, t in (("F", 1, 1, -2), ("rho", 1, -3, 0), ("V", 0, 1, -1), ("D", 0, 1, 0), ("mu", 1, -1, -1))]
    r = cliente.post("/fluidos/buckingham", json={"variables": var, "variable_dependiente": "F"})
    assert r.status_code == 200 and r.json()["valor"]["numero_grupos"] == 2
    sim = {"criterio": "froude", "superficie_libre": True, "escala_longitud": 25, "longitud_prototipo_m": 5,
           "velocidad_prototipo_m_s": 10, "propiedades_prototipo": agua, "propiedades_modelo": agua, "que_longitud": "tirante"}
    r = cliente.post("/fluidos/similitud", json=sim)
    assert r.status_code == 200 and r.json()["valor"]["escala_velocidad"] == pytest.approx(5)
    assert cliente.post("/fluidos/similitud", json={**sim, "criterio": "reynolds"}).status_code == 422


def test_verificacion_cruzada_con_aquai_y_redes(cliente):
    """La misma tubería en motor-fluidos, motor-aquai (Hazen-Williams y Manning) y motor-redes (red y ariete)."""
    import math
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "construdata"))   # ideam_client, de aquai
    import routers.aquai  # noqa: F401  registra motor_aquai
    import routers.redes  # noqa: F401  registra motor_redes
    from motor_aquai.hidraulica import _hazen_perdida_total
    from motor_aquai.manning import _hidraulica_seccion_llena
    gradiente = next(m for n, m in sys.modules.items() if n.endswith("gradiente") and hasattr(m, "resolver_red"))
    ariete = next(m for n, m in sys.modules.items() if n.endswith("ariete") and hasattr(m, "simular_ariete"))

    q, d, largo, g = 0.05, 0.2, 500.0, 9.80665
    r = cliente.post("/fluidos/tuberia", json={
        "propiedades": {"densidad_kg_m3": 998.2, "viscosidad_dinamica_pa_s": 0.001002, "fuente_propiedades": "caso",
                        "gravedad_m_s2": g},
        "fluido_newtoniano": True, "incognita": "perdida", "longitud_m": largo, "rugosidad_m": 0.0001,
        "fuente_rugosidad": "caso", "caudal_m3_s": q, "diametro_m": d, "coeficiente_hazen_williams": 130})
    v = r.json()["valor"]
    f, hf = v["factor_friccion"], v["perdida_friccion_m"]
    # Hazen-Williams: aquai usa el mismo exponente 4,87; redes usa 4,871 (cambia D^-0,001, 0,16 %)
    assert v["perdida_hazen_williams_m"] == pytest.approx(_hazen_perdida_total(q, 130, d, largo), rel=1e-12)
    red = gradiente.resolver_red(
        [{"id": "E", "cota_m": 0.0, "carga_fija_m": 100.0}, {"id": "N", "cota_m": 0.0, "demanda_m3s": q}],
        [{"id": "T", "desde": "E", "hasta": "N", "longitud_m": largo, "diametro_m": d, "c_hw": 130.0}])
    assert red["tramos"]["T"]["perdida_m"] == pytest.approx(v["perdida_hazen_williams_m"], rel=2e-3)
    # Manning a tubo lleno con el n equivalente de f = 8gn²/R^(1/3) da el mismo caudal
    radio = d / 4
    n = radio ** (1 / 6) * math.sqrt(f / (8 * g))
    assert _hidraulica_seccion_llena(d, hf / largo, n)[0] == pytest.approx(q, rel=1e-9)
    # Ariete: con el f de Darcy, la carga permanente en la válvula es H0 − hf
    tr = ariete.simular_ariete(longitud_m=largo, diametro_m=d, celeridad_ms=1000.0, f_darcy=f, caudal_m3s=q,
                               carga_embalse_m=100.0, t_cierre_s=10.0, t_fin_s=0.1)
    assert tr["carga_valvula_inicial_m"] == pytest.approx(100.0 - hf, rel=1e-12)


def test_chorro_1324(cliente):
    agua = {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "agua 20 °C"}
    c = {"propiedades": agua, "solido": "alabe", "diametro_chorro_m": 0.05, "velocidad_chorro_m_s": 20,
         "velocidad_solido_m_s": 10, "serie": True, "angulo_desvio_grados": 180, "relacion_velocidad_salida": 1}
    r = cliente.post("/fluidos/chorro", json=c)
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["rendimiento"] == pytest.approx(1)
    assert cliente.post("/fluidos/chorro", json={**c, "velocidad_solido_m_s": 25}).status_code == 422
