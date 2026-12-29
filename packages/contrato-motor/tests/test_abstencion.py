"""Reglas de abstención generadas desde el registro central de hipótesis (DVT + RVI)."""
import json
import os
import sys

import pytest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from contrato_motor.abstencion import (ARCHIVO_REGLAS, advertencias, cargar_reglas, debe_abstenerse,  # noqa: E402
                                       reglas_aplicables)

RAIZ = Path(__file__).resolve().parents[3]


def test_h8_cabecera_se_abstiene_y_lote_no():
    r = debe_abstenerse({"tema": "nivel_freatico_por_relieve", "ubicacion": "cabecera"})
    assert r is not None and r.hipotesis == "DVT-H8-273"
    assert "lote" in r.mensaje
    assert debe_abstenerse({"tema": "nivel_freatico_por_relieve", "ubicacion": "lote"}) is None


def test_enso_no_pronostica_crecientes_pero_si_describe():
    rs = reglas_aplicables({"uso": "pronosticar_crecientes", "predictor": "ONI"})
    assert [r.hipotesis for r in rs] == ["DVT-H4B-ENSO"]
    assert rs[0].accion == "NO_PREDECIR"
    assert reglas_aplicables({"uso": "describir_crecientes", "predictor": "ONI"}) == []


def test_ausencia_de_clave_no_activa_la_regla():
    # Sin decir dónde está el punto no se asume que es la cabecera.
    assert debe_abstenerse({"tema": "nivel_freatico_por_relieve"}) is None
    assert reglas_aplicables({}) == []


def test_normaliza_mayusculas_tildes_y_listas():
    assert debe_abstenerse({"tema": "Nivel_Freatico_por_Relieve", "terreno": ["llanura", "ANDINO"]}) is not None
    rs = reglas_aplicables({"tema": "susceptibilidad_municipal", "departamento": "QUINDIO"})
    assert any(r.hipotesis == "DVT-GEN-349-A1" for r in rs)


def test_orden_abstenerse_primero_y_advertencias_citan_la_regla():
    ctx = {"tema": "umbral_lluvia_movimientos", "region": "caribe", "predictor": "ONI", "metodo": "curva_E_D"}
    rs = reglas_aplicables(ctx)
    assert {r.hipotesis for r in rs} == {"DVT-T1-LLUVIA5D", "DVT-T3-CURVA-ED", "DVT-H2-ED-ONI"}
    assert all(r.accion == "ABSTENERSE" for r in rs)
    assert all("[AB-" in a for a in advertencias(ctx))


def test_aa_para_priorizar_riesgo_advierte_con_h5():
    rs = reglas_aplicables({"uso": "priorizar_riesgo_municipal", "indicador": "Aa"})
    assert rs[0].hipotesis == "DVT-H5-273" and rs[0].accion == "ADVERTIR"
    assert "73 %" in rs[0].mensaje and "0,4 %" in rs[0].mensaje


def test_toda_regla_es_valida_y_trae_evidencia():
    reglas = cargar_reglas()
    assert len(reglas) >= 20
    assert len({r.id for r in reglas}) == len(reglas)
    for r in reglas:
        assert r.evidencia and r.fuente and r.cuando
        assert "segur" not in r.mensaje.lower(), r.id  # nunca afirmar que algo es seguro


def test_reglas_en_sincronia_con_el_registro():
    registro = RAIZ / "docs" / "hipotesis" / "registro_hipotesis.json"
    if not registro.exists():  # el paquete instalado fuera del repositorio no trae docs/
        return
    con_regla = {h["id"] for h in json.loads(registro.read_text(encoding="utf-8"))["hipotesis"] if h.get("regla")}
    publicadas = {r["hipotesis"] for r in json.loads(ARCHIVO_REGLAS.read_text(encoding="utf-8"))["reglas"]}
    assert con_regla == publicadas


def test_reglas_de_rios_mojana():
    """EN11-EN22: sin curva vigente, profundidad o batimetría no hay caudal ni juicio sobre el lecho."""
    casos = [
        ({"tema": "caudal_desde_nivel", "curva": "anterior_a_rotura"}, "DVT-EN11-1488", "ABSTENERSE"),
        ({"tema": "transporte_sedimento", "fuente": "calculado_del_caudal"}, "DVT-EN12-1488", "ABSTENERSE"),
        ({"tema": "cambio_del_lecho", "fuente": "ancho_satelital"}, "DVT-EN22-1488", "ABSTENERSE"),
        ({"tema": "caudal_por_boquete", "profundidad": "desconocida"}, "DVT-EN21-1488", "ABSTENERSE"),
        ({"tema": "mancha_inundacion_radar", "cobertura": "vegetación"}, "DVT-EN20-1488", "ADVERTIR"),
    ]
    for contexto, hipotesis, accion in casos:
        rs = reglas_aplicables(contexto)
        assert [(r.hipotesis, r.accion) for r in rs] == [(hipotesis, accion)], contexto
    assert debe_abstenerse({"tema": "caudal_desde_nivel", "curva": "vigente"}) is None
    assert debe_abstenerse({"tema": "caudal_por_boquete", "profundidad": "medida"}) is None


@pytest.mark.parametrize("malo", [{"a": 1}, [["x"]], [{"a": 1}]])
def test_un_contexto_anidado_se_rechaza_con_mensaje(malo):
    from contrato_motor.abstencion import cargar_reglas, reglas_aplicables
    clave = next(iter(cargar_reglas()[0].cuando))
    with pytest.raises(ValueError, match="Contexto no válido"):
        reglas_aplicables({clave: malo})
