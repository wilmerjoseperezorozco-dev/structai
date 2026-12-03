"""Router /acero-frio: salida totalmente tipada (#356) sin perder ni cambiar ningún campo.

Cada endpoint declara una subclase de `ResultadoMotor` con `valor` tipado campo por campo y sin campos extra. Los casos
recorren cada rama que cambia las claves del motor: C con y sin pestaña, aleta comprimida arriostrada o no,
flexocompresión con F.4.3.5-6 (P̄/φcPn ≤ 0,15) y con F.4.3.5-4/-5, y arrugamiento con y sin Mu. Se compara la respuesta
con la salida cruda del motor pasada por JSON: una clave ausente en el motor debe seguir ausente (no aparecer como null).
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
from routers import acero_frio as af  # noqa: E402

CON = dict(H_mm=229.0, B_mm=63.5, D_mm=19.0, t_mm=1.5, Fy_MPa=345.0, Fu_MPa=450.0)
SIN = {**CON, "D_mm": 0.0}
LTB = dict(KyLy_mm=3000.0, KtLt_mm=3000.0, Cb=1.0, aleta_comprimida_arriostrada=False)
COMP = dict(KxLx_mm=3000.0, KyLy_mm=1500.0, KtLt_mm=1500.0)

CASOS = [
    ("propiedades", None, CON),
    ("propiedades", None, SIN),
    ("flexion", af.SolicitudFlexion, dict(perfil=CON, Lm_mm=3000.0, **LTB)),
    ("flexion", af.SolicitudFlexion, dict(perfil=CON, Lm_mm=1000.0, aleta_comprimida_arriostrada=True)),
    ("flexion", af.SolicitudFlexion, dict(perfil=SIN, **LTB)),
    ("flexion", af.SolicitudFlexion, dict(perfil=SIN, aleta_comprimida_arriostrada=True)),
    ("viga", af.SolicitudViga, dict(perfil=CON, Mu_kNm=4.0, Vu_kN=8.0, Lm_mm=3000.0, **LTB)),
    ("viga", af.SolicitudViga, dict(perfil=CON, Mu_kNm=40.0, Vu_kN=80.0, Lm_mm=3000.0, **LTB)),
    ("compresion", af.SolicitudCompresion, dict(perfil=CON, Lm_mm=1500.0, **COMP)),
    ("compresion", af.SolicitudCompresion, dict(perfil=SIN, **COMP)),
    ("tension", af.SolicitudTension, dict(perfil=CON, An_mm2=400.0)),
    ("flexocompresion", af.SolicitudFlexocompresion,
     dict(perfil=CON, Pu_kN=20.0, Mux_kNm=3.0, Cmx=0.85, aleta_comprimida_arriostrada=False, Cb=1.0, Lm_mm=1500.0,
          **COMP)),
    ("flexocompresion", af.SolicitudFlexocompresion,
     dict(perfil=CON, Pu_kN=1.0, Mux_kNm=3.0, Cmx=0.85, aleta_comprimida_arriostrada=False, Cb=1.0, Lm_mm=1500.0,
          **COMP)),
    ("flexotension", af.SolicitudFlexotension,
     dict(perfil=CON, Tu_kN=20.0, Mux_kNm=3.0, An_mm2=400.0, aleta_comprimida_arriostrada=True, Lm_mm=1000.0)),
    ("flexotension", af.SolicitudFlexotension,
     dict(perfil=CON, Tu_kN=200.0, Mux_kNm=0.5, An_mm2=400.0, aleta_comprimida_arriostrada=True, Lm_mm=1000.0)),
    ("arrugamiento", af.SolicitudArrugamiento,
     dict(perfil=CON, Pu_kN=5.0, N_mm=75.0, R_mm=3.0, apoyo="sujeta", carga="una_aleta", posicion="extremo",
          Mu_kNm=3.0)),
    ("arrugamiento", af.SolicitudArrugamiento,
     dict(perfil=CON, Pu_kN=50.0, N_mm=75.0, R_mm=3.0, apoyo="sujeta", carga="una_aleta", posicion="extremo")),
]


def _crudo(solicitud, cuerpo):
    r = af.propiedades_perfil_c(af.PerfilC(**cuerpo)) if solicitud is None else solicitud(**cuerpo).ejecutar()
    return json.loads(json.dumps(jsonable_encoder(r)))


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(af.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("ruta,solicitud,cuerpo", CASOS)
def test_salida_tipada_igual_a_la_del_motor(cliente, ruta, solicitud, cuerpo):
    crudo = _crudo(solicitud, cuerpo)
    r = cliente.post(f"/acero-frio/perfil-c/{ruta}", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == crudo


def test_casos_recorren_las_ramas():
    """Que la comparación no pase solo por la rama más común."""
    v = {i: _crudo(s, c)["valor"] for i, (_, s, c) in enumerate(CASOS)}
    assert "d_t_pestana" in v[0]["relaciones"] and "d_t_pestana" not in v[1]["relaciones"]
    assert "lateral_torsional" not in v[3]["estados_limite"] and "distorsional" not in v[4]["estados_limite"]
    assert set(v[4]["estados_limite"]["seccion"]["anchos_efectivos"]["aleta_comprimida"]) == {"b"}
    assert "distorsional" not in v[9]["estados_limite"]
    assert set(v[11]["ecuaciones"]) == {"F.4.3.5-4", "F.4.3.5-5"} and set(v[12]["ecuaciones"]) == {"F.4.3.5-6"}
    assert set(v[16]["razones"]) == {"arrugamiento"}
    assert {x["cumple"] for x in (v[6], v[7])} == {True, False}
    assert {x["cumple"] for x in (v[15], v[16])} == {True, False}


def test_un_campo_no_declarado_no_se_pierde_en_silencio():
    datos = af.SolicitudTension(perfil=CON, An_mm2=400.0).ejecutar().model_dump()
    datos["valor"]["campo_nuevo"] = 1.0
    with pytest.raises(Exception):
        af.sal.ResultadoTension.model_validate(datos)


def test_openapi_describe_el_valor():
    app = FastAPI()
    app.include_router(af.router)
    esquemas = app.openapi()["components"]["schemas"]
    for nombre in ("ValorPropiedades", "ValorFlexion", "ValorViga", "ValorCompresion", "ValorTension",
                   "ValorFlexocompresion", "ValorFlexotension", "ValorArrugamiento"):
        assert esquemas[nombre]["properties"] and esquemas[nombre].get("additionalProperties") is False
    assert "F.4.3.5-6" in esquemas["EcuacionesFlexocompresion"]["properties"]
    assert esquemas["ResultadoFlexion"]["properties"]["valor"]["$ref"].endswith("/ValorFlexion")


def test_salud(cliente):
    j = cliente.get("/acero-frio/salud").json()
    assert set(j) == {"estado", "motor", "estados_limite"} and len(j["estados_limite"]) == 8
