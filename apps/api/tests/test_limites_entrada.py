"""Topes de tamaño de las entradas: ninguna lista del contrato queda sin máximo y las solicitudes desmedidas se
rechazan antes de calcular."""
import io
import os
import sys
import time
import zipfile
from pathlib import Path

import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")

import apu_excel  # noqa: E402
import main as main_module  # noqa: E402


def _modelos_de_entrada(spec):
    esquemas, vistos = spec["components"]["schemas"], set()

    def recorrer(nodo):
        if isinstance(nodo, dict):
            if "$ref" in nodo:
                nombre = nodo["$ref"].split("/")[-1]
                if nombre not in vistos:
                    vistos.add(nombre)
                    recorrer(esquemas[nombre])
            for v in nodo.values():
                recorrer(v)
        elif isinstance(nodo, list):
            for v in nodo:
                recorrer(v)

    for ops in spec["paths"].values():
        for op in ops.values():
            recorrer(op.get("requestBody", {}))
    return {n: esquemas[n] for n in vistos}


def _listas(nodo):
    if nodo.get("type") == "array":
        yield nodo
    for k in ("anyOf", "oneOf", "allOf"):
        for v in nodo.get(k, []):
            yield from _listas(v)
    for k in ("items", "additionalProperties"):
        if isinstance(nodo.get(k), dict):
            yield from _listas(nodo[k])


def test_toda_lista_de_entrada_declara_su_maximo():
    sin_tope = {(modelo, campo) for modelo, s in _modelos_de_entrada(main_module.app.openapi()).items()
                for campo, p in s.get("properties", {}).items() for lista in _listas(p) if "maxItems" not in lista}
    assert not sin_tope, f"Listas de entrada sin max_length: {sorted(sin_tope)}"


def _plantilla_con(fila, columna, valor):
    wb = load_workbook(io.BytesIO(apu_excel.generar_plantilla(
        [{"id": "A1", "descripcion": "x", "unidad": "m3", "capitulo": "c", "precio_unitario": 1}])))
    wb["Calculo"].cell(fila, columna, valor)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


@pytest.mark.parametrize("fila,columna", [(1_000_000, 1), (1_000_000, 16_000)])
def test_celda_perdida_lejos_de_la_tabla_se_rechaza_rapido(fila, columna):
    t0 = time.perf_counter()
    with pytest.raises(ValueError, match="más allá de la fila"):
        apu_excel.leer_filas(_plantilla_con(fila, columna, "x"))
    assert time.perf_counter() - t0 < 5


def test_columnas_ajenas_a_la_plantilla_se_ignoran():
    base = apu_excel.leer_filas(_plantilla_con(2, 16, "nota"))
    assert apu_excel.leer_filas(_plantilla_con(4000, 16_000, "x"))[0]["modo"] == base[0]["modo"]


@pytest.mark.parametrize("valor", ["inf", "nan", "abc"])
def test_numero_invalido_en_la_plantilla_es_error_del_archivo(valor):
    columna = apu_excel.COLUMNAS_ENTRADA.index("cantidad") + 1
    with pytest.raises(ValueError):
        apu_excel.leer_filas(_plantilla_con(2, columna, valor))


def test_zip_que_no_es_un_libro_es_error_del_archivo():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("hola.txt", "x")
    with pytest.raises(ValueError, match="no se pudo leer"):
        apu_excel.leer_filas(b.getvalue())


def test_deform_acota_el_numero_de_cargas():
    carga = {"tipo": "puntual", "magnitud": 1, "posicion": 0.5}
    main_module.DeformRequest(clase="viga", cargas=[carga] * 100)
    with pytest.raises(ValidationError):
        main_module.DeformRequest(clase="viga", cargas=[carga] * 101)
