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
