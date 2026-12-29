"""Límites del Excel de lote APU: tamaño descomprimido y textos que empiezan por '='."""
import io
import sys
import zipfile
from pathlib import Path

import pytest
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import apu_excel  # noqa: E402


def test_plantilla_real_se_sigue_leyendo():
    plantilla = apu_excel.generar_plantilla(
        [{"id": "A1", "descripcion": "x", "unidad": "m3", "capitulo": "c", "precio_unitario": 1}]
    )
    assert isinstance(apu_excel.leer_filas(plantilla), list)


def test_archivo_que_se_expande_demasiado_se_rechaza_antes_de_abrirlo():
    comprimido = io.BytesIO()
    with zipfile.ZipFile(comprimido, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/relleno.xml", b"0" * (apu_excel.MAX_BYTES_DESCOMPRIMIDOS + 1))
    assert len(comprimido.getvalue()) < 5 * 1024 * 1024  # pasa el límite de subida de 5 MB
    with pytest.raises(ValueError, match="descomprimido"):
        apu_excel.leer_filas(comprimido.getvalue())


def test_texto_con_igual_se_devuelve_como_texto_y_no_como_formula():
    resultado = apu_excel.generar_resultado(
        [{"modo": "catalogo", "actividad_id": "=1+1"}], [{"estado": "OK"}]
    )
    wb = load_workbook(io.BytesIO(resultado))
    celdas = [c for fila in wb[wb.sheetnames[0]].iter_rows() for c in fila if c.value == "=1+1"]
    assert celdas and all(c.data_type == "s" for c in celdas)


def _libro(encabezado, *filas):
    from openpyxl import Workbook
    wb = Workbook()
    wb.active.title = "Calculo"
    for f in (encabezado, *filas):
        wb.active.append(f)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def test_ganchos_suplementarios_en_el_excel_y_plantillas_viejas():
    """#528: la columna nueva va al final; un archivo sin ella se sigue leyendo con 0."""
    c = apu_excel.COLUMNAS_ENTRADA
    d = {"modo": "dinamico", "tipo": "viga", "base_m": 0.3, "altura_m": 0.5, "longitud_m": 3, "diametro_estribo_pulg": "3",
         "espaciamiento_estribos_m": 0.2, "longitud_ganchos_m": 2.0}
    assert c[-1] == "longitud_ganchos_m"
    assert apu_excel.leer_filas(_libro(c, [d.get(k) for k in c]))[0]["estribos"]["longitud_ganchos_m"] == 2.0
    vieja = apu_excel.leer_filas(_libro(c[:-1], [d.get(k) for k in c[:-1]]))[0]
    assert vieja["estribos"]["longitud_ganchos_m"] == 0.0 and vieja["cantidad"] == 1.0
    with pytest.raises(ValueError, match="encabezados"):
        apu_excel.leer_filas(_libro([*c[:-1], "otra"], [None] * len(c)))


@pytest.mark.parametrize("fila", [{"modo": "catalogo", "actividad_id": "x"}, {"modo": "dinamico", "tipo": "viga", "base_m": 0.3,
                                                                              "altura_m": 0.5, "longitud_m": 3}])
def test_una_cantidad_cero_no_se_cobra_como_una(fila):
    import main
    c = apu_excel.COLUMNAS_ENTRADA
    f = apu_excel.leer_filas(_libro(c, [{**fila, "cantidad": 0}.get(k) for k in c]))[0]
    assert f["cantidad"] == 0
    resultado, desglose = main._calcular_fila_apu(f)
    assert resultado["estado"] == "ERROR" and desglose is None and "0,01" in resultado["error_detalle"]
