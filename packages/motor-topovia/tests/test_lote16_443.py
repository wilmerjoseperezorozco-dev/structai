"""Lote 16 (#443): RAW con filas malas, estaca junto al PT, acarreo de minutos y paso de corte a relleno."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_api import SolicitudCurva, SolicitudVolumenes, curva_circular, volumenes_masas  # noqa: E402
from src.engine import azimut_a_rumbo, decimal_a_gms, gms_a_decimal  # noqa: E402
from src.parser import importar_puntos  # noqa: E402


def _raw(tmp_path, *filas):
    r = tmp_path / "a.raw"
    r.write_text("\n".join(filas), encoding="utf-8")
    return importar_puntos(r)


@pytest.mark.parametrize("mala", ["nan,201,4", "NO_VALIDO,201,4", "100,,4", "100,201,inf"])
def test_raw_detiene_la_importacion_y_dice_la_linea(tmp_path, mala):
    with pytest.raises(ValueError, match="línea 3"):
        _raw(tmp_path, "CO,comentario", "SS,P1,100,200,3", f"SS,P2,{mala}", "SS,P3,102,202,5")


def test_raw_salta_lo_que_no_es_coordenada(tmp_path):
    p = _raw(tmp_path, "CO,a,b,c,d,e", "ST,E1,NORTE,ESTE,COTA", "SS,P1,100,200,3", "SS,P2,1.5")
    assert [x.id for x in p] == ["P1"] and (p[0].norte, p[0].este, p[0].cota) == (100, 200, 3)


@pytest.mark.parametrize("intervalo", [17.4532, 17.4533, 17.45, 10.0, 0.5])
def test_ninguna_estaca_repite_abscisa_y_el_pt_queda(intervalo):
    r = curva_circular(SolicitudCurva(radio_m=100.0, deflexion_deg=10.0, pi_abscisa_m=100.0, intervalo_m=intervalo))
    e = r["replanteo"].valor
    absc = [x["abscisa_m"] for x in e]
    assert len(set(absc)) == len(absc) and e[-1]["deflexion_acumulada_deg"] == 5.0
    assert absc[-1] == r["elementos"].valor["pt_abscisa_m"]


@pytest.mark.parametrize("g,sale", [(12.9999999, (13, 0, 0.0)), (12.5, (12, 30, 0.0)), (-0.5, (0, -30, 0.0)), (-12.9999999, (-13, 0, 0.0)), (0, (0, 0, 0.0))])
def test_gms_con_acarreo_y_signo(g, sale):
    assert decimal_a_gms(g) == sale and gms_a_decimal(*decimal_a_gms(g)) == pytest.approx(g, abs=1e-6)


@pytest.mark.parametrize("az,rumbo", [(0, "N 0°00'00.00\" E"), (89.9999999, "N 90°00'00.00\" E"), (90.0000001, "N 90°00'00.00\" E"), (180, "S 0°00'00.00\" E"),
                                      (359.9999999, "N 0°00'00.00\" E"), (360, "N 0°00'00.00\" E"), (-45, "N 45°00'00.00\" W"), (225.5, "S 45°30'00.00\" W")])
def test_rumbos_en_las_fronteras(az, rumbo):
    assert azimut_a_rumbo(az) == rumbo


def _vol(*alturas):
    s = SolicitudVolumenes(secciones=[dict(abscisa_m=10.0 * i, puntos=[[-1.0, h], [1.0, h]]) for i, h in enumerate(alturas)], factor_conversion_corte=0.9)
    return volumenes_masas(s)["volumenes"]


def test_avisa_del_paso_de_corte_a_relleno():
    r = _vol(1.0, -1.0)
    assert (r.valor["corte_m3"], r.valor["relleno_m3"]) == (10, 10) and any("K0 y K10" in a and "punto de paso" in a for a in r.advertencias)
    # con la sección del punto de paso el volumen es el exacto y ya no hay aviso
    assert not any("punto de paso" in a for a in _vol(1.0, 0.0, -1.0).advertencias + _vol(1.0, 1.0).advertencias)
