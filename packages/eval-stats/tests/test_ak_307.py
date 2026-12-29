"""Resumen y comparación de métodos de #307 con casos de respuesta conocida."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts", "memorias_sinteticas"))
import ak_307 as m  # noqa: E402


def _fila(i, ref, kri, *, muestreado=True, conv=True, form=5.0):
    return {"id": i, "estado": "ok", "beta_ref": ref, "beta_ak": kri, "ak_convergio": conv, "beta_form": form, "muestreado": muestreado,
            "llamadas_ref": 1000, "llamadas_ak": 10, "cpu_ref": 1.0, "cpu_ak": 2.0, "cpu_diseno": 4.0}


def test_beta_del_edificio_es_el_menor():
    e, = m.por_edificio([_fila("1", 5.0, 5.01), _fila("1", 4.0, 4.02)])
    assert (e["beta_ref"], e["beta_ak"]) == (4.0, 4.02)


def test_un_elemento_sin_converger_deja_sin_beta_y_cuenta_como_desacierto():
    e = m.por_edificio([_fila("1", 5.0, 5.0), _fila("1", 7.0, None, conv=False)])
    assert e[0]["beta_ak"] is None
    r = m._acierto(e + m.por_edificio([_fila("2", 5.0, 5.0)]), "beta_ak")
    assert (r["aciertos"], r["sin_converger"], r["veredicto"]) == (1, 1, "NO_CONFIRMADA")


def test_los_elementos_sobre_el_techo_no_diluyen_el_costo():
    e, = m.por_edificio([_fila("1", 5.0, 5.0), _fila("1", 8.0, 8.0, muestreado=False)])
    assert (e["llamadas_ref"], e["llamadas_ak"], e["cpu_ref_total"]) == (1000, 10, 2.0)


@pytest.mark.parametrize("n,k,v", [(100, 100, "CONFIRMADA"), (100, 94, "NO_CONFIRMADA"), (20, 19, "NO_CONCLUYENTE")])
def test_regla_de_acierto(n, k, v):
    ed = [{"beta_ref": 5.0, "beta_ak": 5.0 if i < k else 5.2} for i in range(n)]
    assert m._acierto(ed, "beta_ak")["veredicto"] == v


@pytest.mark.parametrize("med,ic,v", [(30, [20, 40], "CONFIRMADA"), (0.1, [0.05, 0.2], "NO_CONFIRMADA"), (12, [9, 15], "NO_CONCLUYENTE")])
def test_regla_de_costo(med, ic, v):
    assert m._umbral({"mediana": med, "ic95": ic})["veredicto"] == v


def test_wilson_publicado():
    """Newcombe (1998), caso 81 de 263: 0,2553 a 0,3662."""
    assert m.wilson(81, 263) == pytest.approx([0.2553, 0.3662], abs=5e-5)


def test_elemento_lineal_exacto():
    """g lineal en u (a través de θS lognormal): los tres métodos dan el β exacto."""
    s = np.sqrt(np.log(1 + 0.1 ** 2))
    f = m.elemento(lambda x: 4.0 - (np.log(x["thS"]) + s * s / 2) / s, [1, 2, 3])
    assert f["beta_form"] == pytest.approx(4.0, abs=1e-4)
    assert f["beta_ref"] == pytest.approx(4.0, abs=0.01) and f["beta_ak"] == pytest.approx(4.0, abs=0.03)
    assert f["ak_convergio"] and f["llamadas_ak"] < f["llamadas_ref"] / 100


def test_comparacion_pareada():
    import comparar_f3b_masa as c
    b = lambda i, est, x, mot="": {"id": i, "estado": est, "zona": "baja", "motivo": mot, **{f"beta_{v}": x for v in c.f3b.VARIANTES}}  # noqa: E731
    r = c.comparar([b("1", "ok", 4.0), b("2", "ok", 3.0)], [b("1", "ok", 4.2), b("2", "no_reproduce", "", "Deriva: usa el 102 %")])
    assert (r["cumplen_en_ambas"], r["ya_no_cumplen"], r["primer_motivo"]) == (1, 1, {"deriva": 1})
    assert r["variantes"]["central"]["mediana_cambio"] == pytest.approx(0.2)
    assert r["variantes"]["central"]["mediana_antes_de_los_que_ya_no_cumplen"] == 3.0
