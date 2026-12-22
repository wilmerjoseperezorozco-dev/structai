"""Router /analisis: contrato uniforme y 422 ante modelos inestables."""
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
from routers.analisis import router  # noqa: E402


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


E, A, I = 2.2e7, 0.12, 1.6e-3
VIGA = dict(nodos=[[0, 0], [3, 0], [6, 0]],
            elementos=[dict(i=0, j=1, E=E, A=A, I=I), dict(i=1, j=2, E=E, A=A, I=I)],
            apoyos={"0": [True, True, False], "2": [False, True, False]},
            casos=[dict(nombre="D", uniformes={"0": 20.0, "1": 20.0})])


def test_portico_responde_con_el_contrato(cliente):
    r = cliente.post("/analisis/portico", json=VIGA)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["valor"]["casos"]["D"]["momento_max_knm"] == pytest.approx(20.0 * 36 / 8, rel=1e-6)
    for campo in ("unidad_si", "ecuacion", "referencia_normativa", "supuestos", "en_borde_dominio", "aviso_responsabilidad_profesional"):
        assert campo in j and j[campo] not in (None, "")


def test_modelo_inestable_es_422(cliente):
    assert cliente.post("/analisis/portico", json={**VIGA, "apoyos": {"0": [True, True, False]}}).status_code == 422


def test_nodo_inexistente_es_422(cliente):
    malo = {**VIGA, "elementos": [dict(i=0, j=9, E=E, A=A, I=I)]}
    assert cliente.post("/analisis/portico", json=malo).status_code == 422


# ---------------------------------------------------------------- /analisis/r-piso (#1202, teoría E #642)
# Planta 18 × 6 m con dos muros en X sobre los bordes y = 0 y y = 6: para la carga en X, la losa es una viga
# simplemente apoyada de luz S = 6 m y peralte B = 18 m. No hay muros en Y: esa dirección NO_APLICA.
PLANTA = dict(largo_x_m=18.0, largo_y_m=6.0, espesor_losa_m=0.10, fc_mpa=28.0, factor_rigidez_losa=0.5,
              n_pisos=3, altura_entrepiso_m=3.0, irregularidades_planta=[],
              muros=[dict(direccion="x", posicion_m=0.0, longitud_m=6.0, espesor_m=0.20),
                     dict(direccion="x", posicion_m=6.0, longitud_m=6.0, espesor_m=0.20)])


def _r_piso_a_mano() -> float:
    """Fórmulas cerradas, sin la malla del motor."""
    ec = 4700 * 28.0 ** 0.5 * 1000                                    # kN/m², C.8.5.1
    S, B, t, E = 6.0, 18.0, 0.10, 0.5 * ec
    G = E / (2 * 1.2)
    EI, GA = E * t * B**3 / 12, 5 / 6 * G * t * B
    flecha = 5 * S**4 / (384 * EI) + S**2 / (8 * GA)                  # Timoshenko, w = 1 kN/m
    c = flecha / S                                                    # por unidad de carga total (w·S = S)
    F = [1000 * i / 6 for i in (1, 2, 3)]                             # F_i ∝ i, suma 1000 kN
    salto = c * 1000 / 6                                              # |F_i − F_(i−1)| es igual en los tres pisos
    EIw = 2 * ec * 0.70 * 0.20 * 6.0**3 / 12                          # C.10.10.4.1 (a)
    h = [3.0, 6.0, 9.0]

    def u(z):                                                         # voladizo con cargas puntuales, superposición
        return sum(Fi * (z**2 * (3 * hi - z) if z <= hi else hi**2 * (3 * z - hi)) / (6 * EIw) for Fi, hi in zip(F, h))
    deriva = max(u(h[k]) - u(h[k - 1] if k else 0.0) for k in range(3))
    return salto / deriva


def test_r_piso_contra_calculo_a_mano(cliente):
    r = cliente.post("/analisis/r-piso", json=PLANTA)
    assert r.status_code == 200, r.text
    j = r.json()
    dx, dy = (next(d for d in j["direcciones"] if d["direccion_carga"] == k) for k in ("x", "y"))
    assert dx["r_piso"] == pytest.approx(_r_piso_a_mano(), rel=2e-3)
    assert dx["recomendacion"] == ("MODELAR_SEMIRRIGIDO" if dx["r_piso"] > dx["r_estrella"] else "SIN_INDICIO_DE_ERROR")
    assert dy["recomendacion"] == "NO_APLICA" and dy["r_piso"] is None
    assert j["estado"] == "CANDIDATA" and j["uso"] == "tamizaje"
    for campo in ("ecuacion", "referencia_normativa", "supuestos", "aviso_responsabilidad_profesional"):
        assert j[campo]


def test_r_piso_se_abstiene_en_planta_irregular(cliente):
    r = cliente.post("/analisis/r-piso", json={**PLANTA, "irregularidades_planta": ["1aP"]})
    assert r.status_code == 200, r.text
    assert all(d["recomendacion"] == "NO_APLICA" and d["r_piso"] is None for d in r.json()["direcciones"])


def test_r_piso_muro_fuera_de_la_planta_es_422(cliente):
    malo = {**PLANTA, "muros": [*PLANTA["muros"][:1], dict(direccion="x", posicion_m=9.0, longitud_m=6.0, espesor_m=0.2)]}
    r = cliente.post("/analisis/r-piso", json=malo)
    assert r.status_code == 422 and "fuera de la planta" in r.text


# ---------------------------------------------------------------- /analisis/edificio-3d/fhe (#1202)
E3, G3, I3, J3 = 2.5e7, 1.0e7, 0.002, 0.003


def _edificio_un_piso(fs=100.0):
    """Cuatro columnas empotradas en (0|6, 0|4), h = 3 m, con la cabeza sin giro (uz, rx y ry restringidos):
    edificio de cortante exacto, k = 12EI/h³ por columna (igual que tests/test_portico3d.py del motor)."""
    nodos, els, apoyos, cab = [], [], {}, []
    for x in (0.0, 6.0):
        for y in (0.0, 4.0):
            k0 = len(nodos)
            nodos += [[x, y, 0.0], [x, y, 3.0]]
            els.append(dict(i=k0, j=k0 + 1, E=E3, G=G3, A=0.16, Iy=I3, Iz=I3, J=J3))
            apoyos[str(k0)] = [True] * 6
            apoyos[str(k0 + 1)] = [False, False, True, True, True, False]
            cab.append(k0 + 1)
    piso = dict(nombre="P1", nodos=cab, x_cm=3.0, y_cm=2.0, altura_entrepiso_m=3.0, dim_x_m=6.0, dim_y_m=4.0,
                carga_vertical_kn=1000.0, peso_sismico_kn=1000.0, fs_x_kn=fs, fs_y_kn=fs)
    return dict(nodos=nodos, elementos=els, apoyos=apoyos, pisos=[piso], sistema_deriva="general",
                secciones_fisuradas=False)


def test_edificio_3d_fhe_contra_rigidez_12EI_h3(cliente):
    r = cliente.post("/analisis/edificio-3d/fhe", json=_edificio_un_piso())
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    k = 12 * E3 * I3 / 3.0**3
    u = 100.0 / (4 * k)                                               # 4 columnas en paralelo
    assert max(f["deriva_cm_m"] for f in v["derivas"]) == pytest.approx(u, rel=1e-6)
    assert {f["caso"] for f in v["derivas"]} == {"Ex+e", "Ex-e", "Ey+e", "Ey-e"}
    assert v["irregularidad_torsional"] == "ninguna" and v["limite_deriva"] == 0.010
    assert v["un_piso"] and not v["sin_limite_un_piso"]
    assert v["cumple_deriva"] == (v["uso_max_limite"] <= 1.0)
    assert v["uso_max_limite"] == pytest.approx(max(f["deriva_m"] for f in v["derivas"]) / 3.0 / 0.010, rel=1e-9)


def test_edificio_3d_fhe_fuerza_negativa_es_422(cliente):
    sol = _edificio_un_piso()
    sol["pisos"][0]["fs_x_kn"] = -5.0
    assert cliente.post("/analisis/edificio-3d/fhe", json=sol).status_code == 422


def test_edificio_3d_espectral_un_piso_contra_mano(cliente):
    """Perfil B (Fa = Fv = 1,0, Tabla A.2.4-3), Aa = 0,15, Av = 0,20, grupo I (I = 1,0): meseta Sa = 2,5·Aa = 0,375
    entre T0 = 0,1·Av/Aa = 0,133 s y TC = 0,48·Av/Aa = 0,64 s (A.2.6). Un piso: un modo por dirección con toda la masa,
    T = 2π√(m/k). Ta = 0,047·3^0,9 (A.4.2-3, pórticos de concreto); Cu = 1,75 − 1,2·Av = 1,51."""
    import math
    sol = {"edificio": _edificio_un_piso(), "peso_base_kn": 0.0, "otras_irregularidades": False, "torsion_accidental": False,
           "deriva_con_I_unitario": False,
           "sitio": {"aa": 0.15, "av": 0.20, "perfil": "B", "grupo_uso": "I", "sistema_periodo": "porticos_concreto"}}
    r = cliente.post("/analisis/edificio-3d/espectral", json=sol)
    assert r.status_code == 200, r.text
    j = r.json()
    k = 4 * 12 * E3 * I3 / 3.0**3
    T = 2 * math.pi * math.sqrt(1000.0 / 9.81 / k)
    ta, cu = 0.047 * 3.0**0.9, 1.75 - 1.2 * 0.20
    px = j["modal"]["valor"]["periodo_por_direccion"][0]
    assert px["T_modelo_s"] == pytest.approx(T, rel=1e-3)
    assert px["Ta_s"] == pytest.approx(ta, rel=1e-3) and px["T_usado_s"] == pytest.approx(min(T, cu * ta), rel=1e-3)
    assert j["modal"]["valor"]["masa_participante"]["x"] == pytest.approx(1.0, abs=1e-6)
    dx = j["espectral"]["valor"]["direcciones"]["x"]
    assert dx["Vs_kn"] == pytest.approx(0.375 * 1000.0, rel=1e-3)           # T usado en la meseta
    assert dx["Vt_sin_ajuste_kn"] == pytest.approx(0.375 * 1000.0, rel=1e-3)  # T del modelo también en la meseta
    assert dx["factor_ajuste"] == pytest.approx(1.0)
    assert dx["pisos"][0]["deriva_cm_m"] == pytest.approx(375.0 / k, rel=1e-3)
    assert j["espectral"]["valor"]["regularidad"] == "regular"
    assert max(f["deriva_cm_m"] for f in j["fhe_referencia"]["valor"]["derivas"]) == pytest.approx(375.0 / k, rel=1e-3)


# ---------------------------------------------------------------- #1245: equilibrio global en cada caso
def test_portico_trae_equilibrio_que_cierra(cliente):
    j = cliente.post("/analisis/portico", json=VIGA).json()
    eq = j["valor"]["casos"]["D"]["equilibrio"]
    assert eq["cierra"] and eq["residuo_relativo"] <= eq["tolerancia_relativa"]
    assert eq["suma_fx_kn"] == pytest.approx(0, abs=1e-6) and eq["suma_fy_kn"] == pytest.approx(0, abs=1e-6)
    assert eq["suma_m_knm"] == pytest.approx(0, abs=1e-6)


def test_portico_que_no_equilibra_se_abstiene(cliente, monkeypatch):
    """Sabotaje: el solver devuelve reacciones con el doble de valor. ΣFy ≠ 0 y el endpoint se abstiene (422)."""
    import motor_analisis.portico as p
    original = p.Portico.resolver

    def resolver_saboteado(self, caso):
        r = original(self, caso)
        mal = {k: tuple(2 * x for x in v) for k, v in r.reacciones.items()}
        return p.ResultadoCaso(r.nombre, r.u, mal, r.f_extremos, r.q_local)

    monkeypatch.setattr(p.Portico, "resolver", resolver_saboteado)
    r = cliente.post("/analisis/portico", json=VIGA)
    assert r.status_code == 422 and "equilibrio global" in r.json()["detail"]


def test_trabajo_virtual_y_metodo_fuerzas(cliente):
    el = {"i": 0, "j": 1, "E": 2e8, "A": 1e-2, "I": 1e-4}
    r = cliente.post("/analisis/trabajo-virtual", json={
        "nodos": [[0, 0], [4, 0]], "elementos": [el], "apoyos": {"0": [True, True, True]},
        "caso": {"nombre": "P", "nodales": {"1": [0, -10, 0]}}, "objetivo": {"nudo": 1, "gdl": "uy"}})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["desplazamiento"] == pytest.approx(-10 * 64 / (3 * 2e4))
    r = cliente.post("/analisis/metodo-fuerzas", json={
        "nodos": [[0, 0], [6, 0]], "elementos": [el], "apoyos": {"0": [True, True, True], "1": [False, True, False]},
        "caso": {"nombre": "w", "uniformes": {"0": 10}}, "redundantes": [{"nudo": 1, "gdl": "uy"}]})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["redundantes"][0]["metodo_fuerzas"] == pytest.approx(22.5)
    r = cliente.post("/analisis/metodo-fuerzas", json={
        "nodos": [[0, 0], [6, 0]], "elementos": [el], "apoyos": {"0": [True, True, True], "1": [False, True, False]},
        "caso": {"nombre": "w", "uniformes": {"0": 10}}, "redundantes": [{"nudo": 1, "gdl": "ux"}]})
    assert r.status_code == 422


def test_cross_y_lineas_de_influencia(cliente):
    el = lambda i, j: {"i": i, "j": j, "E": 2e8, "A": 1e-2, "I": 1e-4}  # noqa: E731
    base = {"nodos": [[0, 0], [6, 0], [12, 0]], "elementos": [el(0, 1), el(1, 2)],
            "apoyos": {"0": [True, True, False], "1": [False, True, False], "2": [False, True, False]}}
    r = cliente.post("/analisis/cross", json={**base, "caso": {"nombre": "w", "uniformes": {"0": 10, "1": 10}}})
    assert r.status_code == 200, r.text
    assert abs(r.json()["valor"]["momentos"][0]["cross_knm"][1]) == pytest.approx(45)
    r = cliente.post("/analisis/lineas-influencia", json={**base, "respuestas": [{"tipo": "reaccion", "nudo": 1, "gdl": "uy"}]})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["lineas"][0]["maximo"] == pytest.approx(1.0)
    ladeo = {"nodos": [[0, 0], [0, 4], [6, 4], [6, 0]], "elementos": [el(0, 1), el(1, 2), el(3, 2)],
             "apoyos": {"0": [True, True, True], "3": [True, True, True]}, "caso": {"nombre": "w", "uniformes": {"1": 10}}}
    assert cliente.post("/analisis/cross", json=ladeo).status_code == 422


def test_cargas_tributarias_declaradas_y_desde_avaluo(cliente):
    el = lambda i, j: {"i": i, "j": j, "E": 2e8, "A": 1e-2, "I": 1e-4}  # noqa: E731
    base = {"nodos": [[0, 0], [0, 3], [6, 3], [6, 0]], "elementos": [el(0, 1), el(1, 2), el(3, 2)],
            "apoyos": {"0": [True, True, True], "3": [True, True, True]},
            "tributarias": [{"elemento": 1, "reparto": "una_direccion", "ancho_aferente_m": 4}]}
    r = cliente.post("/analisis/cargas-tributarias",
                     json={**base, "cargas": {"muerta_kn_m2": 5, "viva_kn_m2": 2, "origen": "prueba"}})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["aportes"][0]["muerta_kn_m"] == pytest.approx(20)
    avaluo = {"losa": {"tipo": "maciza", "espesor_mm": 120},
              "no_estructurales": {"modo": "minimos_alternativos", "ocupacion": "residencial.fachada_particiones_mamposteria",
                                   "altura_entre_pisos_m": 2.6},
              "uso": "residencial.cuartos_privados_y_corredores"}
    r = cliente.post("/analisis/cargas-tributarias", json={**base, "avaluo": avaluo})
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["origen_cargas"].startswith("/cargas/avaluo")
    assert v["aportes"][0]["viva_kn_m"] == pytest.approx(1.8 * 4)        # L₀ = 1,8 kN/m² residencial
    r = cliente.post("/analisis/cargas-tributarias", json=base)
    assert r.status_code == 422
