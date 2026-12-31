"""packages/structai/sitio_territorial.py (#273): ficha territorial y pre-diseño de exploración.

Unitarias con dobles de Supabase y del SGC (sin red): privacidad (redondeo antes de salir), cruces por DIVIPOLA,
agregaciones, estación más cercana, método por zona, recomendaciones y degradación cuando una fuente falla.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "structai"))

import sitio_territorial as st  # noqa: E402


class _Consulta:
    def __init__(self, filas):
        self.filas, self.filtros, self.rango, self.tope = filas, [], None, None

    def select(self, _cols):
        return self

    def eq(self, campo, valor):
        self.filtros.append(lambda f: str(f.get(campo)) == str(valor))
        return self

    def gte(self, campo, valor):
        self.filtros.append(lambda f: f.get(campo) is not None and f[campo] >= valor)
        return self

    def lte(self, campo, valor):
        self.filtros.append(lambda f: f.get(campo) is not None and f[campo] <= valor)
        return self

    def range(self, a, b):
        self.rango = (a, b)
        return self

    def limit(self, n):
        self.tope = n
        return self

    def execute(self):
        filas = [f for f in self.filas if all(c(f) for c in self.filtros)]
        if self.rango:
            filas = filas[self.rango[0]: self.rango[1] + 1]
        if self.tope:
            filas = filas[: self.tope]
        return type("R", (), {"data": filas})()


class _SB:
    def __init__(self, tablas):
        self.tablas = tablas

    def table(self, nombre):
        if nombre not in self.tablas:
            raise RuntimeError(f"tabla {nombre} caída")
        return _Consulta(self.tablas[nombre])


def _tablas(n_igac=3):
    igac = [{"cod_dane_municipio": "11001", "textura": "Arcillosa", "drenaje": "Pobre", "inund": "Largas", "area_ha": 60},
            {"cod_dane_municipio": "11001", "textura": "Franca", "drenaje": "Bien", "inund": "No hay", "area_ha": 40}]
    igac += [{"cod_dane_municipio": "11001", "textura": "Franca", "drenaje": "Bien", "inund": "No hay", "area_ha": 0.0}
             for _ in range(n_igac)]
    return {
        "nsr10_apendice_a4_municipios": [{"codigo": "11001", "municipio": "Bogotá", "departamento": "Bogotá", "aa": 0.15,
                                          "av": 0.20, "ae": 0.13, "ad": 0.06, "zona": "Intermedia"}],
        "igac_suelos_ufh": igac,
        "ungrd_emergencias": [
            {"codigo_municipio": "11001", "fecha": "2021-05-01", "evento": "CRECIENTE SUBITA", "puentes_vehiculares": 2},
            {"codigo_municipio": "11001", "fecha": "2019-02-01", "evento": "MOVIMIENTO EN MASA", "puentes_vehiculares": 1,
             "viviendas_averiadas": 5},
            {"codigo_municipio": "05001", "fecha": "2020-01-01", "evento": "INUNDACION", "puentes_vehiculares": 9}],
        "sisben_vulnerabilidad_vivienda_municipio": [{"codigo_municipio": "11001", "pct_material_vulnerable": 4.2}],
        "microzonificacion_sismica_local": [
            {"ciudad": "Bogotá, D.C.", "zona": "Lacustre-200", "descripcion_zona": "Arcillas limosas blandas 100-200m"},
            {"ciudad": "Bogotá, D.C.", "zona": "Aluvial-100", "descripcion_zona": "Suelo aluvial, susceptible a licuación"}],
        "ideam_estaciones_caudal": [
            {"codigo": "A", "nombre": "Cerca", "latitud": 4.62, "longitud": -74.07, "estado": "Activa"},
            {"codigo": "B", "nombre": "Lejos", "latitud": 4.95, "longitud": -74.40, "estado": "Activa"}],
    }


class _Resp:
    def __init__(self, datos):
        self.datos = datos

    def raise_for_status(self):
        pass

    def json(self):
        return self.datos


def _sgc_bogota(llamadas):
    def get(url, params, timeout):
        llamadas.append(params)
        return _Resp({"features": [{"attributes": {"CÓDIGO_MUNICIPIO": "11001", "NOMBRE_MUNICIPIO": "BOGOTÁ, D.C.",
                                                   "NOMBRE_DEPARTAMENTO": "BOGOTÁ", "AA": 0.15, "AV": 0.2,
                                                   "ZONA_AMENAZA_SÍSMICA": "Intermedia"}}]})
    return get


def test_redondeo_y_fuera_de_colombia():
    assert st.redondear(4.609876, -74.081234) == (4.61, -74.08)
    with pytest.raises(ValueError, match="fuera de Colombia"):
        st.redondear(40.4, -3.7)
    with pytest.raises(ValueError):
        st.redondear(float("nan"), -74.0)


def test_ficha_por_coordenada_redondea_antes_de_salir():
    llamadas, simma = [], []
    f = st.ficha_sitio(_SB(_tablas()), lat=4.609876, lon=-74.081234, http_get=_sgc_bogota(llamadas),
                       simma=lambda la, lo: simma.append((la, lo)) or {"total": 3, "radio_km": 15})
    assert llamadas[0]["geometry"] == "-74.085,4.605,-74.075,4.615"          # sale la celda de 0,01°, nunca la coordenada exacta
    assert simma == [(4.61, -74.08)]
    assert f["punto"]["lat"] == 4.61 and "4.609876" not in str(f)
    assert f["municipio"]["codigo_municipio"] == "11001"
    assert f["sismo_nsr10"]["aa"] == 0.15
    assert f["suelos_igac"]["fraccion_drenaje_deficiente"] == pytest.approx(0.6)
    assert f["emergencias_ungrd"]["eventos"] == 2                       # no mezcla otro municipio
    assert f["emergencias_ungrd"]["puentes_vehiculares_por_eventos_hidricos"] == 2
    assert f["estacion_ideam_cercana"]["codigo"] == "A"
    assert f["fuentes_no_disponibles"] == []
    temas = [r["tema"] for r in f["recomendaciones"]]
    assert temas == ["sismo", "agua", "socavacion", "ladera", "cimentacion_profunda"]
    zonas = f["microzonificacion"]["zonas"]
    assert {z["zona"] for z in zonas} == {"Lacustre-200", "Aluvial-100"}
    assert not any("cimentacion" in k for z in zonas for k in z)        # #1132: sin ubicar el predio no se sugiere cimentación


def test_paginacion_igac_mas_de_1000_filas():
    f = st.suelos_igac(_SB(_tablas(n_igac=2500)), "11001")
    assert f["unidades"] == 2502


def test_fuente_caida_no_tumba_la_ficha_y_municipio_sin_microzonificacion():
    tablas = _tablas()
    del tablas["ungrd_emergencias"]
    tablas["nsr10_apendice_a4_municipios"].append({"codigo": "05001", "aa": 0.15, "zona": "Intermedia"})
    f = st.ficha_sitio(_SB(tablas), codigo_municipio="5001")
    assert f["municipio"]["codigo_municipio"] == "05001"
    assert "emergencias_ungrd" in f["fuentes_no_disponibles"]
    assert "microzonificacion" not in f["fuentes_no_disponibles"]     # Medellín no tiene estudio cargado: no es falla
    assert "estacion_ideam_cercana" not in f                          # sin coordenada no se busca proximidad


def test_sgc_caido_o_sin_municipio():
    def caido(url, params, timeout):
        raise TimeoutError
    f = st.ficha_sitio(_SB(_tablas()), lat=4.6, lon=-74.08, http_get=caido)
    assert f["municipio"] is None and f["fuentes_no_disponibles"] == ["sgc_municipio"]
    assert st.municipios_en_celda(12.0, -70.0, http_get=lambda *a, **k: _Resp({"features": []})) == []
    assert st.municipios_en_celda(12.0, -70.0, http_get=lambda *a, **k: _Resp({"error": {}})) is None


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        st.ficha_sitio(_SB(_tablas()), lat=4.6)
    with pytest.raises(ValueError):
        st.ficha_sitio(_SB(_tablas()))
    with pytest.raises(ValueError, match="DIVIPOLA"):
        st.ficha_sitio(_SB(_tablas()), codigo_municipio="bogota")


def _sgc(*municipios):
    return lambda *a, **k: _Resp({"features": [{"attributes": {"CÓDIGO_MUNICIPIO": c, "NOMBRE_MUNICIPIO": n, "AA": 0.1, "AV": 0.1}}
                                               for c, n in municipios]})


def test_cerca_de_un_limite_no_escoge_municipio():
    """#1102: el redondeo puede pasar el predio al vecino. Si la celda toca dos, se devuelven los dos y ningún dato municipal."""
    f = st.ficha_sitio(_SB(_tablas()), lat=10.92, lon=-74.79, http_get=_sgc(("08758", "SOLEDAD"), ("08001", "BARRANQUILLA"), ("08758", "SOLEDAD")))
    assert f["municipio"] is None and f["estado_fuentes"] == {"sgc_municipio": "ambiguo"} and "sismo_nsr10" not in f
    assert [c["codigo_municipio"] for c in f["municipios_candidatos"]] == ["08001", "08758"]


def test_municipio_escogido_debe_estar_entre_los_de_la_ubicacion():
    dos = _sgc(("08001", "BARRANQUILLA"), ("11001", "BOGOTÁ"))
    f = st.ficha_sitio(_SB(_tablas()), lat=4.6, lon=-74.08, codigo_municipio="11001", http_get=dos, simma=lambda *_: {"total": 0})
    assert f["municipio"]["codigo_municipio"] == "11001"
    with pytest.raises(ValueError, match="no contiene"):
        st.ficha_sitio(_SB(_tablas()), lat=4.6, lon=-74.08, codigo_municipio="05001", http_get=dos)


def test_estado_de_cada_fuente():
    """#1156: «no hay registros», «fuera de cobertura», «se cortó» y «falló» son respuestas distintas."""
    tablas = _tablas()
    tablas["ungrd_emergencias"] = []
    tablas["ideam_estaciones_caudal"] = [{"codigo": str(i), "nombre": "x", "latitud": 4.62, "longitud": -74.07} for i in range(1000)]
    del tablas["sisben_vulnerabilidad_vivienda_municipio"]
    f = st.ficha_sitio(_SB(tablas), lat=4.6, lon=-74.08, http_get=_sgc_bogota([]), simma=lambda *_: None)
    e = f["estado_fuentes"]
    assert e["emergencias_ungrd"] == "sin_registros"
    assert e["vulnerabilidad_sisben"] == e["movimientos_masa"] == "error"
    assert e["estacion_ideam_cercana"] == "parcial" and e["suelos_igac"] == "con_datos"
    assert sorted(f["fuentes_no_disponibles"]) == ["movimientos_masa", "vulnerabilidad_sisben"]
    g = st.ficha_sitio(_SB(tablas), codigo_municipio="05001")
    assert g["estado_fuentes"]["microzonificacion"] == "fuera_de_cobertura"


@pytest.mark.parametrize("http_get,estado", [(None, 503), (_sgc(), 404), (_sgc(("08758", "SOLEDAD"), ("08001", "BARRANQUILLA")), 200)])
def test_la_ruta_distingue_falla_fuera_y_ambiguo(monkeypatch, http_get, estado):
    from fastapi.testclient import TestClient
    import main

    def caido(*_a, **_k):
        raise TimeoutError
    monkeypatch.setattr(main, "_uso_sb", _SB(_tablas()))
    original = st.municipios_en_celda
    monkeypatch.setattr(main.sitio_territorial, "municipios_en_celda", lambda la, lo, **_: original(la, lo, http_get=http_get or caido))
    r = TestClient(main.app).post("/sitio", json={"lat": 10.92, "lon": -74.79})
    assert r.status_code == estado, r.text


def test_indicador_hidrico_alto_dispara_recomendacion(monkeypatch):
    monkeypatch.setattr(st, "_INDICE_HIDRICO", {
        "version": "v", "metodo": "m", "validacion": "AUC 0,75", "cobertura": "1000 municipios",
        "municipios": {"11001": {"indice": 0.9, "percentil": 0.95, "puentes_hidricos_2019_2024": 4}}})
    f = st.ficha_sitio(_SB(_tablas()), codigo_municipio="11001")
    assert f["indicador_hidrico"]["nivel"] == "alto"
    assert "sísmico" in f["indicador_hidrico"]["contexto"]
    assert "hidrico" in [r["tema"] for r in f["recomendaciones"]]


def test_indicador_hidrico_fuera_de_cobertura_no_es_falla(monkeypatch):
    monkeypatch.setattr(st, "_INDICE_HIDRICO", {"version": "v", "metodo": "m", "validacion": "v",
                                                "cobertura": "1000 municipios", "municipios": {}})
    f = st.ficha_sitio(_SB(_tablas()), codigo_municipio="11001")
    assert f["indicador_hidrico"]["nivel"] == "sin_dato"
    assert "indicador_hidrico" not in f["fuentes_no_disponibles"]


def test_indice_hidrico_real_bien_formado():
    d = st._indice_hidrico()
    assert len(d["municipios"]) >= 900
    m = next(iter(d["municipios"].values()))
    assert 0 <= m["percentil"] <= 1 and "indice" in m


def test_la_estacion_mas_cercana_puede_estar_fuera_de_la_caja():
    """#1101: a 77 km en la esquina de la caja (±0,5°) y a 57 km fuera de ella: gana la segunda."""
    t = _tablas()
    t["ideam_estaciones_caudal"] = [{"codigo": "ESQ", "nombre": "e", "latitud": 5.09, "longitud": -73.59, "estado": "Activa"},
                                    {"codigo": "FUERA", "nombre": "f", "latitud": 4.6, "longitud": -73.57, "estado": "Activa"}]
    assert st.estacion_ideam_cercana(_SB(t), 4.6, -74.08)["codigo"] == "FUERA"
    assert st.estacion_ideam_cercana(_SB({"ideam_estaciones_caudal": []}), 4.6, -74.08) is None
