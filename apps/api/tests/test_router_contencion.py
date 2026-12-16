"""#547 en la API (oleada 2 de #1202): /concreto/tablestaca, /concreto/pantalla-multinivel y /concreto/excavacion-vecinos
contra cálculo a mano."""
import math
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from scipy.optimize import brentq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from routers.concreto import router  # noqa: E402

ARENA = {"espesor_m": 20, "gamma_kn_m3": 18, "c_kpa": 0, "phi_deg": 30}
KA, KP = 1 / 3, 3.0
FACT = {"fs_pasivo": 1.0, "factorizar": "kp", "factor_longitud": 1.0}


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _post(c, ruta, datos, codigo=200):
    r = c.post(ruta, json=datos)
    assert r.status_code == codigo, r.text
    return r.json()


def test_voladizo_en_arena_a_mano(cliente):
    """ΣM en la punta: Ka(H+D)³ = Kp·D³ → (H+D)/D = 9^(1/3); H = 3 → D = 3/(9^(1/3) − 1) = 2,7775 m.
    Cortante nulo bajo el fondo: Ka(H+y)² = Kp·y² → y = H/2 = 1,5; M = γ/6·[Ka(4,5)³ − Kp(1,5)³] = 60,75 kN·m/m."""
    r = _post(cliente, "/concreto/tablestaca", {"estratos": [ARENA], "altura_m": 3, "tipo": "voladizo", **FACT,
                                               "seccion": {"material": "acero", "fy_mpa": 250}})
    e = r["valor"]["equilibrio"]
    d = 3 / (9 ** (1 / 3) - 1)
    assert e["empotramiento_m"] == pytest.approx(d, rel=1e-4)
    assert e["momento_max_servicio_knm_m"] == pytest.approx(18 / 6 * (KA * 4.5 ** 3 - KP * 1.5 ** 3), rel=1e-3)
    s = r["valor"]["seccion_acero"]
    assert s["mu_knm_m"] == pytest.approx(1.6 * e["momento_max_servicio_knm_m"])
    assert s["modulo_requerido_cm3_m"] == pytest.approx(s["mu_knm_m"] * 1e6 / (0.9 * 250) / 1e3)
    assert r["valor"]["sifonamiento"] is None and r["valor"]["falla_fondo"] is None


def test_un_apoyo_en_la_cabeza_a_mano(cliente):
    """Apoyo libre en el pie con el apoyo en z = 0: Ka(H+D)²/2·(2/3)(H+D) = Kp·D²/2·(H + 2D/3)."""
    r = _post(cliente, "/concreto/tablestaca", {"estratos": [ARENA], "altura_m": 6, "tipo": "un_apoyo",
                                               "prof_apoyo_m": 0, **FACT})
    e = r["valor"]["equilibrio"]
    d = brentq(lambda d: KA * (6 + d) ** 3 / 3 - KP * d ** 2 / 2 * (6 + 2 * d / 3), 0.01, 20)
    assert e["empotramiento_m"] == pytest.approx(d, rel=1e-3)
    reaccion = 18 * (KA * (6 + d) ** 2 - KP * d ** 2) / 2
    assert e["reaccion_apoyo_kn_m"] == pytest.approx(reaccion, rel=1e-3)


def test_falla_de_fondo_y_sifonamiento_a_mano(cliente):
    """Arcilla γ = 17, Su = 30, H = 4, B = 10 m en franja: Nc = 5(1 + 0,2·0,4) = 5,4; Pv = 68; FS = 30·5,4/68 = 2,382 ≥ 1,40.
    Sifonamiento con agua: Δh = nf_pasivo − nf_activo; gradiente de salida = Δh/(π·D)."""
    arcilla = {"espesor_m": 20, "gamma_kn_m3": 17, "c_kpa": 30, "phi_deg": 0, "gamma_sat_kn_m3": 19}
    r = _post(cliente, "/concreto/tablestaca", {"estratos": [arcilla], "altura_m": 4, "tipo": "un_apoyo",
                                               "prof_apoyo_m": 0.5, "fs_pasivo": 1.5, "factorizar": "resistencia",
                                               "factor_longitud": 1.2, "falla_fondo": {"su_kpa": 30, "ancho_m": 10}})
    ff = r["valor"]["falla_fondo"]
    assert ff["nc"] == pytest.approx(5.4) and ff["nc_origen"] == "skempton" and ff["pv_kpa"] == pytest.approx(68.0)
    assert ff["fs"] == pytest.approx(30 * 5.4 / 68) and ff["fs_requerido"] == 1.40 and ff["cumple"]
    r2 = _post(cliente, "/concreto/tablestaca", {"estratos": [{**ARENA, "gamma_sat_kn_m3": 20}], "altura_m": 4,
                                                "tipo": "voladizo", **FACT, "nf_activo_m": 1.0, "nf_pasivo_m": 4.0})
    sif, d = r2["valor"]["sifonamiento"], r2["valor"]["equilibrio"]["empotramiento_m"]
    assert sif["dh_m"] == pytest.approx(3.0) and sif["hincado_m"] == pytest.approx(d)
    assert sif["gradiente_salida"] == pytest.approx(3.0 / (math.pi * d))
    assert sif["gradiente_critico"] == pytest.approx((20 - 9.81) / 9.81)


def test_pantalla_multinivel_en_arena_a_mano(cliente):
    """Peck en arena: p = 0,65·Ka·γ·H = 0,65·(1/3)·18·6 = 23,4 kPa uniforme. Apoyos a 1,5 y 4,0 m:
    R1 = 23,4·1,5 + 23,4·2,5/2 = 64,35; R2 = 23,4·2,5/2 + 23,4·2/2 = 52,65; fondo 23,4; M = máx(23,4·1,5²/2; 23,4·2,5²/8) = 26,325.
    Anclaje del nivel 1 a 2,0 m y 15°: T = 64,35·2/cos 15°."""
    anc = {"nivel": 1, "separacion_m": 2.0, "inclinacion_deg": 15, "aps_mm2": 560, "fpu_mpa": 1860, "fraccion_tensor": 0.6,
           "d_tendon_mm": 30, "tau_tendon_lechada_kpa": 2000, "d_perforacion_mm": 150, "tau_lechada_terreno_kpa": 150,
           "fs_bulbo": 2.0, "bulbo_m": 8}
    r = _post(cliente, "/concreto/pantalla-multinivel", {"estratos": [ARENA], "altura_m": 6, "niveles_apoyo_m": [1.5, 4.0],
                                                        "envolvente": {"tipo": "arena"}, "anclajes": [anc],
                                                        "etapas": {**FACT, "sobreexcavacion_m": 0.5}})
    v = r["valor"]
    p = 0.65 * KA * 18 * 6
    assert v["envolvente"]["p_max_kpa"] == pytest.approx(p, rel=1e-6)
    ca = v["cargas_apoyos"]
    assert ca["reacciones_kn_m"] == pytest.approx([p * 1.5 + p * 2.5 / 2, p * 2.5 / 2 + p], rel=1e-6)
    assert ca["reaccion_fondo_kn_m"] == pytest.approx(p, rel=1e-6)
    assert ca["momento_max_servicio_knm_m"] == pytest.approx(p * 1.5 ** 2 / 2, rel=1e-4)
    a = v["anclajes"][0]
    t = (p * 1.5 + p * 2.5 / 2) * 2 / math.cos(math.radians(15))
    assert a["carga_kn"] == pytest.approx(t, rel=1e-6)
    assert a["capacidad_tensor_kn"] == pytest.approx(0.6 * 1860 * 560 / 1e3)
    assert a["capacidad_lechada_terreno_kn"] == pytest.approx(150 * math.pi * 0.15 / 2 * 8)
    assert [e["profundidad_m"] for e in v["secuencia"]["etapas"]] == [2.0, 4.5, 6.0]


def test_arcilla_blanda_exige_m(cliente):
    base = {"estratos": [{"espesor_m": 20, "gamma_kn_m3": 17, "c_kpa": 20, "phi_deg": 0}], "altura_m": 8,
            "niveles_apoyo_m": [1, 4]}
    _post(cliente, "/concreto/pantalla-multinivel", {**base, "envolvente": {"tipo": "arcilla_blanda"}}, 422)
    r = _post(cliente, "/concreto/pantalla-multinivel", {**base, "envolvente": {"tipo": "arcilla_blanda", "m": 1.0}})
    # p_max = máx(γH − 4mSu; 0,3γH) = máx(136 − 80; 40,8) = 56
    assert r["valor"]["envolvente"]["p_max_kpa"] == pytest.approx(56.0)
    assert any("0,3·γH" in a for a in r["advertencias"])


def test_vecinos_a_mano(cliente):
    """Arena, H = 10: s0 = 0,003·10 = 0,03 m, cero en 2H = 20 m. s(5) = 0,03·(2 − 0,5)/2 = 0,0225; s(15) = 0,0075.
    Pendiente máxima 0,03/20 = 0,0015 < 1/500 → 1; asentamiento 0,0225 ≥ 0,010 → 2; categoría 2."""
    r = _post(cliente, "/concreto/excavacion-vecinos", {"profundidad_m": 10, "clase_suelo": "arena", "d_cercano_m": 5,
                                                       "d_lejano_m": 15, "columnas_m": [5, 10, 15]})
    e = r["valor"]["efecto"]
    assert e["asentamiento_borde_cercano_m"] == pytest.approx(0.0225) and e["asentamiento_borde_lejano_m"] == pytest.approx(0.0075)
    assert e["pendiente_maxima"] == pytest.approx(0.0015)
    t = e["tamizado_rankin"]
    assert (t["por_pendiente"], t["por_asentamiento"], t["categoria"]) == (1, 2, 2)
    d = r["valor"]["distorsion"]
    assert d["distorsion_por_vano"] == pytest.approx([0.0015, 0.0015]) and d["giro_rigido"] == pytest.approx(0.0015)
    assert r["advertencias"][0] == r["valor"]["aviso"]


@pytest.mark.parametrize("ruta, datos", [
    ("/concreto/tablestaca", {"estratos": [ARENA], "altura_m": 3, "tipo": "voladizo", "factorizar": "kp", "factor_longitud": 1}),
    ("/concreto/tablestaca", {"estratos": [ARENA], "altura_m": 3, "tipo": "un_apoyo", **FACT}),
    ("/concreto/tablestaca", {"estratos": [ARENA], "altura_m": 3, "tipo": "voladizo", **FACT, "seccion": {"material": "concreto"}}),
    ("/concreto/pantalla-multinivel", {"estratos": [ARENA], "altura_m": 6, "niveles_apoyo_m": [7], "envolvente": {"tipo": "arena"}}),
    ("/concreto/excavacion-vecinos", {"profundidad_m": 10, "clase_suelo": "arena", "d_cercano_m": 15, "d_lejano_m": 5}),
    ("/concreto/excavacion-vecinos", {"profundidad_m": 10, "clase_suelo": "roca", "d_cercano_m": 1, "d_lejano_m": 5}),
])
def test_422(cliente, ruta, datos):
    _post(cliente, ruta, datos, 422)
