"""Lote 18 (#443: secciones vacías, estacas repetidas y encabezados del CSV)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_api import SolicitudCurva, curva_circular  # noqa: E402
from src.engine import calcular_volumenes  # noqa: E402
from src.parser import leer_csv  # noqa: E402


def test_sin_secciones():
    assert calcular_volumenes([]) == ([], [])


def test_curva_mas_corta_que_un_centimetro():
    with pytest.raises(ValueError, match="no se puede replantear"):
        SolicitudCurva(radio_m=1, deflexion_deg=0.1, pi_abscisa_m=10, intervalo_m=0.01)
    r = curva_circular(SolicitudCurva(radio_m=1, deflexion_deg=10, pi_abscisa_m=10, intervalo_m=0.01))
    k = [e["abscisa_m"] for e in r["replanteo"].valor]
    assert len(set(k)) == len(k)


def _csv(tmp_path, *filas):
    r = tmp_path / "a.csv"
    r.write_text("\n".join(filas), encoding="utf-8")
    return leer_csv(str(r))


@pytest.mark.parametrize("cab", ["ID,Norte,Este,Cota", "id,N,E,Z", "punto,Y,X,Z", "p,NORTE (m),ESTE (m),COTA", "Punto,Coordenada Norte,Coordenada Este,Cota",
                                 "id,Northing,Easting,Elev", "id,norte_m,este_m,cota_m"])
def test_encabezados_reales(tmp_path, cab):
    assert len(_csv(tmp_path, cab, "P1,100,200,3")) == 1


@pytest.mark.parametrize("mala", ["P1,NORTE_INVALIDO,200,3", "P1,abc,def,3", "P1,N/D,N/D,3"])
def test_un_primer_punto_danado_no_es_encabezado(tmp_path, mala):
    with pytest.raises(ValueError):
        _csv(tmp_path, mala, "P2,100,200,3")


def test_columnas_en_otro_orden_se_avisan(tmp_path):
    with pytest.raises(ValueError, match="cambie las columnas"):
        _csv(tmp_path, "ID,Este,Norte,Cota", "P1,200,100,3")
