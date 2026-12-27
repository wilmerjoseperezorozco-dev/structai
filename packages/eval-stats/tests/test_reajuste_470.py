"""Reajuste con las 470 estaciones de área revisada (#1568). Todo sintético: no lee crecientes reales."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(RAIZ / "scripts" / "hidro"), str(RAIZ / "scripts" / "satelite"), str(RAIZ / "packages" / "eval-stats" / "src")]

import numpy as np  # noqa: E402

import ic90_regional as ic  # noqa: E402
import modelo_lluvia as ml  # noqa: E402
import reajuste_470 as rj  # noqa: E402


def _datos(n=150, sigma=0.6, semilla=3):
    g = np.random.default_rng(semilla)
    area, lluvia = np.exp(g.uniform(3, 9, n)), g.uniform(800, 6000, n)
    q = np.exp(-6.5 + 0.62 * np.log(area) + 1.08 * np.log(lluvia) + g.normal(0, sigma, n))
    return {"codigo": np.array([f"{i:03d}" for i in range(n)]), "region": np.array(["Andina", "Caribe"])[g.integers(0, 2, n)], "area": area, "lluvia": lluvia,
            "lat": g.uniform(1, 11, n), "lon": g.uniform(-78, -70, n), "rio": np.array([f"R{i // 2}" for i in range(n)]), "q": {T: q for T in ic.TS}}


def test_ajustes_en_lote_igual_que_uno_por_uno():
    d = _datos(40)
    X = np.column_stack([np.ones(40), np.log(d["area"]), np.log(d["lluvia"])])
    m = np.random.default_rng(0).random((5, 40)) < 0.7
    lote = rj.ajustes(X, np.log(d["q"][10]), m.astype(float))
    for c, t in zip(lote, m):
        assert np.allclose(c, ml.ajustar(d["area"][t], d["lluvia"][t], d["q"][10][t]), atol=1e-8)


def test_el_intervalo_de_una_estacion_no_ve_su_dato_ni_los_vecinos():
    d = _datos(60)
    _, entrena = ic.particion(d)
    q = d["q"][10].copy()
    err, lim = rj.validar_anidado(d["area"], d["lluvia"], q, entrena)
    q[~entrena[7]] *= 50.0          # la estación 7, su mismo río y lo que está a menos de 50 km
    err2, lim2 = rj.validar_anidado(d["area"], d["lluvia"], q, entrena)
    assert np.allclose(lim[7], lim2[7]) and np.isclose(err2[7] - err[7], np.log(50.0))


def test_con_el_modelo_correcto_cubre_cerca_de_90():
    d = _datos()
    _, entrena = ic.particion(d)
    err, lim = rj.validar_anidado(d["area"], d["lluvia"], d["q"][10], entrena)
    assert 0.85 <= ((err >= lim[:, 0]) & (err <= lim[:, 1])).mean() <= 0.97


def test_grupos_parten_todas_las_estaciones():
    d = _datos()
    g = rj.grupos(d)
    assert set(g) == {"Andina", "Caribe", *(f"{c}_{t}" for c in ("area", "lluvia") for t in ("baja", "media", "alta"))}
    for c in ("area", "lluvia"):
        assert (sum(g[f"{c}_{t}"].astype(int) for t in ("baja", "media", "alta")) == 1).all()


def test_veredictos():
    def cob(total, **g):
        return {"cobertura": total, "por_grupo": {k: {"n": n, "cobertura": c} for k, (n, c) in g.items()}}
    si, no = {"ic95": [-0.3, -0.1]}, {"ic95": [-0.3, 0.0]}
    assert rj.veredictos(si, cob(0.90, A=(40, 0.80), B=(29, 0.10))) == {"H1": "CONFIRMADA", "H2": "CONFIRMADA"}
    assert rj.veredictos(no, cob(0.90, A=(30, 0.79))) == {"H1": "NO_CONFIRMADA", "H2": "NO_CONFIRMADA"}
    assert rj.veredictos(si, cob(0.84))["H2"] == "NO_CONFIRMADA" and rj.veredictos(si, cob(0.98))["H2"] == "NO_CONFIRMADA"


def test_resultados_publicados_siguen_el_criterio():
    import json
    R = json.loads((RAIZ / "scripts/hidro/reajuste_470_resultados.json").read_text(encoding="utf-8"))
    p = R["principal"]["10"]
    assert R["n"] == p["n"] == 470 and R["control"] == 0.0
    assert R["veredictos"] == rj.veredictos(p, p["cobertura_M1"]) == {"H1": "CONFIRMADA", "H2": "CONFIRMADA"}
    s = json.loads((RAIZ / "scripts/hidro/reajuste_470_subgrupos_resultados.json").read_text(encoding="utf-8"))["470"]
    assert s["poca_agua"] == {"n": 20, "dentro": 6} and s["poca_agua"]["n"] + s["resto"]["n"] == 470
    assert round((s["poca_agua"]["dentro"] + s["resto"]["dentro"]) / 470, 6) == round(p["cobertura_M1"]["cobertura"], 6)
