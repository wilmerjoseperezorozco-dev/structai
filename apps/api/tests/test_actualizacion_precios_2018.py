"""#528: un precio de 2018 se actualiza al mostrarlo, con su rango y sin tocar la base."""
import json
import math
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(RAIZ / "packages" / "structai"), str(RAIZ / "scripts" / "precios" / "actualizacion_2018")]

import actualizacion_precios as ap  # noqa: E402
import generar  # noqa: E402
import indices  # noqa: E402


def test_los_factores_guardados_salen_de_las_series_del_dane():
    assert json.loads(generar.SALIDA.read_text(encoding="utf-8")) == generar.contenido()


def test_encadenado_calculado_a_mano():
    """ICCV 2,84; 4,38; 6,87 y ICOCED 9,95; 7,30; 4,07; 3,61; 7,15 → 1,5637."""
    assert indices.factor_grupo("Total") == pytest.approx(1.0284 * 1.0438 * 1.0687 * 1.0995 * 1.0730 * 1.0407 * 1.0361 * 1.0715)
    assert indices.factor_grupo("Total") == pytest.approx(1.5637, abs=1e-4)
    with pytest.raises(ValueError):
        indices.factor_insumo("Oro")


@pytest.mark.parametrize("nombre, unidad, viejo, precio_2026", [
    ("CONCRETO CORRIENTE 3000 PSI", "m³", 274_571, 504_700), ("MALLA ELECTROSOLDADA XX-159 6 X 2.35M", "un", 129_180, 184_000),
    ('BARRA CORRUGADA G-60 3/8" (6M)', "un", 8_633, 15_400), ("REPISA 8 X 4CM X 2.9M - ORDINARIO", "un", 11_460, 21_420)])
def test_el_precio_de_2026_cae_en_el_rango_de_lo_comprobado(nombre, unidad, viejo, precio_2026):
    e = ap.estimar(nombre, unidad, viejo, "catalogo_structai")
    assert e.comprobado and e.minimo <= precio_2026 <= e.maximo
    assert e.maximo / e.valor == pytest.approx(e.valor / e.minimo)


@pytest.mark.parametrize("nombre", ['TUBO PVC SANITARIO 4"', "MANO DE OBRA AA",
                                    "ARENA DE REVOQUE", "MALLA SIN VENA 0.53X2.40"])
def test_lo_no_comprobado_no_lleva_rango_y_lo_dice(nombre):
    e = ap.estimar(nombre, "un", 10_000, "catalogo_structai")
    assert not e.comprobado and e.minimo is None and e.maximo is None
    assert "sin comprobar" in ap.texto(e)


@pytest.mark.parametrize("args", [("ARENA", "m³", 10_000, "invias_regional"), ("ARENA", "m³", 10_000, None), ("HERRAMIENTA MENOR", "%", 548.7, "catalogo_structai"),
                                  ("ARENA", "m³", 0, "catalogo_structai"), ("ARENA", "m³", None, "catalogo_structai"), ("X" * 61, "un", 10, "catalogo_structai"),
                                  ("CONCRETO CORRIENTE 3000 PSI", "m³", float("nan"), "catalogo_structai"),
                                  ("CONCRETO CORRIENTE 3000 PSI", "m³", float("inf"), "catalogo_structai")])
def test_no_estima_lo_que_no_es_un_precio_de_2018(args):
    assert ap.estimar(*args) is None


@pytest.mark.parametrize("nombre", ["CEMENTO GRIS", "CEMENTO BLANCO", "SOLDADURA 60.13 DE 1/8", "DESENCOFRANTE EMULSIONADO (16KG)"])
def test_donde_el_indice_fallo_no_se_estima(nombre):
    """El cemento gris subió 3,35 veces y el índice daba 1,47: mostrar esa cifra engañaría."""
    assert ap.estimar(nombre, "kg", 224, "catalogo_structai") is None


def test_una_actividad_completa_usa_el_indice_total():
    e = ap.estimar("CONCRETO CORRIENTE 3000 PSI", "m³", 100_000, "catalogo_structai", "actividad")
    assert not e.comprobado and e.valor == pytest.approx(156_370, abs=10)


def test_dos_cifras_significativas():
    e = ap.estimar("CONCRETO CORRIENTE 3000 PSI", "m³", 274_571, "catalogo_structai")
    assert "$520.000" in ap.texto(e) and math.isclose(e.valor, 274_571 * 1.4995 * 1.273, rel_tol=1e-9)


def test_el_chat_muestra_el_ano_y_el_estimado_sin_cambiar_el_precio():
    import rag_multi_norma as rag
    p = rag.PrecioResult(tipo="insumo", nombre="CONCRETO CORRIENTE 3000 PSI", unidad="m³", precio=274_571, precio_solo_mano_obra=None, region="Barranquilla",
                         tipo_fuente="catalogo_structai", fecha_captura="2026-08-08", item_codigo=None, categoria_fuente=None, score=1.0)
    assert "precio de 2018" in p.fecha_y_estimado and "$520.000" in p.fecha_y_estimado and p.precio == 274_571


@pytest.mark.parametrize("nombre", ["A.C.P.M. BARRANQUILLA", "ACPM", "GASOLINA CORRIENTE", "COMBUSTIBLE DIESEL"])
def test_un_combustible_no_se_estima(nombre):
    """El chat advierte «NO usarlo»: dar además una cifra estimada, la mitad de la real, lo contradice."""
    assert ap.estimar(nombre, "gl", 3732, "catalogo_structai") is None


def test_un_equipo_a_gasolina_si_se_estima():
    assert ap.estimar("VIBRADOR A GASOLINA", "d", 32_900, "catalogo_structai").comprobado
