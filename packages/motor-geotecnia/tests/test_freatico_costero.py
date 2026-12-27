"""#432: el efecto del ascenso del agua frente a cuentas hechas a mano."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validacion"))
import freatico_costero as fc  # noqa: E402


def sondeo(n=10.0, nf=2.0, hasta=12, finos=5.0):
    return fc.Sondeo("a", False, nf, tuple(fc.Muestra(float(z), n, 60.0, 12.0, finos, False) for z in range(1, hasta)))


def test_perdida_portante_a_mano():
    s, c = sondeo(), fc.Caso()
    n = np.median([fc.n1_60(m, 2.0, c) for m in s.muestras if m.z <= 3])
    phi = math.radians(min((15.4 * n) ** 0.5 + 20, 40))
    t = math.tan(phi)
    nq = math.exp(math.pi * t) * math.tan(math.pi / 4 + phi / 2) ** 2
    dq = 1 + 2 * t * (1 - math.sin(phi)) ** 2 * (1 / 1.5)

    def q(nf):
        sub = 19 - 9.81
        return 18 * nq * (1 + t) * dq + 0.5 * (sub + (nf - 1) / 1.5 * (18 - sub)) * 1.5 * 2 * (nq + 1) * t * 0.6
    assert abs(fc.evaluar(s)[0.5]["perdida"] - (1 - q(1.5) / q(2.0))) < 1e-9


def test_subir_el_agua_nunca_mejora_y_la_densidad_no_cambia():
    for n in (3.0, 10.0, 20.0):
        r = fc.evaluar(sondeo(n=n))
        assert 0 < r[0.25]["perdida"] < r[0.5]["perdida"] < r[1.0]["perdida"] < 0.5
        assert 0 <= r[0.25]["delta_lpi"] <= r[0.5]["delta_lpi"] <= r[1.0]["delta_lpi"]
    assert fc.evaluar(sondeo(n=3.0))[1.0]["delta_lpi"] > 0


def test_arena_densa_no_licua():
    r = fc.evaluar(sondeo(n=45.0))
    assert r["clase0"] == "ninguno" and not r[1.0]["empeora"]


def test_los_huecos_no_se_evaluan():
    s = fc.Sondeo("a", False, 1.0, (fc.Muestra(2.0, 5, 60, 12, 5.0, False), fc.Muestra(8.0, 5, 60, 12, 5.0, False), fc.Muestra(9.0, 5, 60, 12, None, False)))
    p = fc.perfil(s, fc.Caso())
    assert [(e.z_top_m, e.z_base_m) for e in p if e.no_plastico] == [(1.0, 3.0), (7.0, 8.5)]
    assert p[0].z_top_m == 0 and all(a.z_base_m == b.z_top_m for a, b in zip(p, p[1:]))


def test_veredicto_y_remuestreo_por_sitio():
    assert fc.veredicto(40, (0.6, 0.8), 0.5) == "CONFIRMADA" and fc.veredicto(40, (0.2, 0.5), 0.5) == "NO_CONFIRMADA"
    assert fc.veredicto(40, (0.4, 0.8), 0.5) == "NO_CONCLUYENTE" and fc.veredicto(29, (0.6, 0.8), 0.5) == "NO_EVALUABLE"
    sitio, x = np.repeat(np.arange(40), 5), np.repeat(np.arange(40) % 2, 5).astype(float)
    lo, hi = fc.ic_sitios(sitio, x)
    assert lo < 0.36 and hi > 0.64      # con sondeos sueltos el intervalo saldría más angosto


def test_la_perdida_salta_cuando_el_agua_pasa_la_base():
    """Zapata a 1,0 m: el mismo ascenso de 0,5 m cuesta poco bajo la base y mucho sobre ella."""
    perdida = {nf: fc.evaluar(sondeo(nf=nf))[0.5]["perdida"] for nf in (1.0, 1.5, 2.5, 3.0)}
    assert perdida[1.0] > 0.20 and 0.03 < perdida[1.5] < 0.05 and 0.03 < perdida[2.5] < 0.05 and abs(perdida[3.0]) < 1e-12
