"""#443: importación de campo, signo y datum de la cubicación, y SN sin redondeo prematuro."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engine import calcular_volumenes, cbr_a_mr, disenar_pavimento_flexible  # noqa: E402
from src.models import Punto, SeccionTransversal  # noqa: E402
from src.parser import exportar_replanteo_csv, importar_puntos  # noqa: E402


def _archivo(tmp_path, texto, nombre="p.csv"):
    r = tmp_path / nombre
    r.write_text(texto, encoding="utf-8")
    return r


def _tramo(terreno, rasante):
    return [SeccionTransversal(abscisa=x, puntos=[(-1, 0), (0, 0), (1, 0)], cota_eje_terreno=terreno, cota_eje_rasante=rasante) for x in (0.0, 10.0)]


@pytest.mark.parametrize("datum", [100.0, 0.0, -2.0, -100.0])
def test_la_cubicacion_no_depende_del_datum(datum):
    """2 m de ancho, 2 m de altura y 10 m de largo: 40 m³, de relleno o de corte según cuál quede arriba."""
    v = calcular_volumenes(_tramo(datum, datum + 2))[0][0]
    assert (v.volumen_corte, v.volumen_relleno) == pytest.approx((0, 40))
    v = calcular_volumenes(_tramo(datum + 2, datum))[0][0]
    assert (v.volumen_corte, v.volumen_relleno) == pytest.approx((40, 0))


def test_signo_de_la_seccion_igual_al_de_los_volumenes():
    relleno, corte = _tramo(100, 102)[0], _tramo(102, 100)[0]
    assert relleno.es_corte is False and relleno.altura_corte_relleno == -2
    assert corte.es_corte is True and corte.altura_corte_relleno == 2
    sola = SeccionTransversal(abscisa=0, puntos=[], cota_eje_terreno=5)
    assert sola.es_corte is None and sola.altura_corte_relleno is None


def test_gsi_del_manual_leica(tmp_path):
    """Ejemplo del manual GSI ONLINE: E = 7,536 m, N = −3,080 m."""
    p, = importar_puntos(_archivo(tmp_path, "110003+0000A112 81..00+00007536 82..00-00003080 83..00+00001500\n", "a.gsi"))
    assert (p.id, p.este, p.norte, p.cota) == ("A112", pytest.approx(7.536), pytest.approx(-3.080), pytest.approx(1.5))


def test_gsi16_y_unidades(tmp_path):
    w = "*110001+00000000000000P1 81..{u}+0000000012345678 82..{u}+0000000087654321 83..{u}-0000000000001000\n"
    for u, k in (("00", 1e-3), ("06", 1e-4), ("08", 1e-5)):
        p, = importar_puntos(_archivo(tmp_path, w.format(u=u), "b.gsi"))
        assert (p.este, p.norte, p.cota) == pytest.approx((12345678 * k, 87654321 * k, -1000 * k))
    for texto, m in ((w.format(u="01"), "unidad GSI"), ("110001+0000000A 81..00+00007536 82..00+00003080\n", "falta la cota"),
                     ("110001+0000000A 81..00+00007536\n", "una sola coordenada")):
        with pytest.raises(ValueError, match=m):
            importar_puntos(_archivo(tmp_path, texto, "c.gsi"))
    assert importar_puntos(_archivo(tmp_path, "110001+0000000A 21.022+08123456 31..00+00012345\n", "d.gsi")) == []


def test_csv_ida_y_vuelta_con_comas_y_comillas(tmp_path):
    pts = [Punto("P1", 100.5, 200.75, 0.0, "poste, borde"), Punto("P2", 1.0, 2.0, -3.25, 'tubo de 6" roto')]
    for sep in (",", ";"):
        r = tmp_path / "s.csv"
        exportar_replanteo_csv(pts, r, sep)
        assert importar_puntos(r) == pts


def test_csv_con_coma_decimal(tmp_path):
    p, = importar_puntos(_archivo(tmp_path, "P1;100,50;200,75;10,25\n"))
    assert (p.norte, p.este, p.cota) == (100.5, 200.75, 10.25)


@pytest.mark.parametrize("fila,motivo", [("P2,1,2,", "falta la cota"), ("P2,1,2", "falta la cota"), ("P2,1,2,x", "no es un número"), ("P2,nan,2,3", "no es finito"),
                                         ("P2,1", "menos de 3")])
def test_csv_no_pierde_filas_ni_inventa_cotas(tmp_path, fila, motivo):
    with pytest.raises(ValueError, match=f"línea 3: .*{motivo}"):
        importar_puntos(_archivo(tmp_path, f"ID,Norte,Este,Cota\nP1,1,2,0\n{fila}\n"))


def test_sn_se_compara_sin_redondear():
    """Requerido 2,004 y provisto 2,001: los dos se ven como 2,00, pero la sección no alcanza y hay que engrosarla."""
    k = 2.001 / ((0.44 * 6.5 + 0.14 * 10 + 0.11 * 10) / 2.54)
    r = disenar_pavimento_flexible(cbr=15, w18=231316.60020949118, confiabilidad=0.85, a1=0.44 * k, a2=0.14 * k, a3=0.11 * k)
    assert r.sn_requerido == 2.0 and r.espesor_subbase_cm > 10 and r.cumple and r.sn_proporcionado > 2.004
    assert math.isfinite(cbr_a_mr(15))
