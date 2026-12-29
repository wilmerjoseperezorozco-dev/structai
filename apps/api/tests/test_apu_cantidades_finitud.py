"""La API rechaza NaN e infinitos antes de ejecutar el APU dinámico."""
import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402


@pytest.mark.parametrize("valor", ["NaN", "Infinity", "-Infinity"])
@pytest.mark.parametrize(
    ("ruta", "campo", "envolver"),
    [
        ("/apu/calculate-dinamico", "base_m", False),
        ("/apu/calculate-dinamico", "espaciamiento_m", True),
        ("/apu/calculate-dinamico", "gancho_desarrollo_m", True),
    ],
)
def test_endpoint_dinamico_rechaza_valores_no_finitos(valor, ruta, campo, envolver):
    valor_numerico = {"NaN": float("nan"), "Infinity": float("inf"), "-Infinity": -float("inf")}[valor]
    payload = {
        "tipo": "columna",
        "base_m": 0.30,
        "altura_m": 0.30,
        "longitud_m": 3.0,
        "recubrimiento_m": 0.04,
    }
    if envolver:
        payload["estribos"] = {
            "diametro_pulg": "3",
            "espaciamiento_m": 0.15,
            "gancho_desarrollo_m": 0.10,
        }
        payload["estribos"][campo] = valor_numerico
    else:
        payload[campo] = valor_numerico

    respuesta = TestClient(main.app).post(
        ruta,
        content=json.dumps(payload, allow_nan=True),
        headers={"content-type": "application/json"},
    )
    assert respuesta.status_code == 422


def test_el_origen_del_material_cambia_el_desperdicio_y_no_acepta_otro_valor():
    base = {"tipo": "columna", "base_m": 0.30, "altura_m": 0.30, "longitud_m": 3.0,
            "refuerzo_longitudinal": {"numero_barras": 4, "diametro_pulg": "5"}}
    c = main.APUCantidadesRequest(**base)
    assert (c.concreto_origen, c.acero_origen) == ("premezclado", "figurado_en_planta")
    r = TestClient(main.app).post("/apu/calculate-dinamico", json={**base, "acero_origen": "reciclado"})
    assert r.status_code == 422 and "acero_origen" in r.text


def test_el_caseton_se_cobra_segun_como_se_consigue_y_descuenta_el_mismo_concreto():
    from auth import AuthenticatedUser
    def pedir(**aligerante):
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(main, "get_current_user", lambda request: AuthenticatedUser(id="u-prueba", email=None))
            mp.setattr(main, "verificar_limite_proyectos", lambda *a: None)
            mp.setattr(main, "verificar_limite_apu_mes", lambda *a: None)
            mp.setattr(main, "registrar_apu_calculo", lambda *a: None)
            return TestClient(main.app).post("/apu/losa-aligerada", json={"espesor_total_m": 0.6, "volumen_caseton_m3_m2": 0.4, "aligerante": aligerante})
    casos = {"compra_un_uso": (dict(material="icopor"), 46_746), "alquiler": (dict(material="plastico", alquiler_cop_m2=9_000), 9_000),
             "compra_amortizada": (dict(material="guadua"), 14_125)}
    for modalidad, (cuerpo, esperado) in casos.items():
        r = pedir(**cuerpo)
        assert r.status_code == 200, r.text
        a = r.json()["aligerante"]
        assert (a["modalidad"], a["volumen_concreto_m3_m2"]) == (modalidad, 0.2) and a["costo_aligerante_cop_m2"] == pytest.approx(esperado)
        assert any("costa Caribe" in x for x in a["advertencias"]) == (modalidad == "compra_amortizada")
    assert any("revise la tarifa" in x for x in pedir(material="plastico", alquiler_cop_m2=95_000).json()["aligerante"]["advertencias"])
    assert pedir(material="plastico").status_code == 422                  # sin tarifa no se inventa una
    assert pedir(material="icopor", usos=4).status_code == 422


def test_los_ganchos_suplementarios_se_declaran_y_suman_su_acero(monkeypatch):
    """#528: el motor los admitía y la API no dejaba declararlos. 2 m de barra n.º 3 pesan 1,12 kg."""
    monkeypatch.setattr(main, "get_current_user", lambda request: type("U", (), {"id": "u-prueba", "email": None})())
    monkeypatch.setattr(main, "_uso_sb", None)          # sin escrituras en la base
    base = {"tipo": "viga", "base_m": 0.30, "altura_m": 0.50, "longitud_m": 3.0}

    def pedir(**kw):
        return TestClient(main.app).post("/apu/calculate-dinamico", json={**base, "estribos": {"diametro_pulg": "3", "espaciamiento_m": 0.20, **kw}})
    sin, con = pedir(), pedir(longitud_ganchos_m=2.0)
    assert sin.status_code == con.status_code == 200, con.text
    assert con.json()["costo_materiales"] > sin.json()["costo_materiales"] + 1.12 * 4_000      # el kilo figurado vale más que eso
    assert pedir(longitud_ganchos_m=-1).status_code == 422
