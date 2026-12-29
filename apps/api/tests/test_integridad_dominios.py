"""
Contrato de integración entre el enrutador y el contenido (issue #169).

Bug que lo motivó (2026-11-10): el dominio vulnerabilidad_vivienda era
enrutable (palabras clave + enrutador contrastivo + prompt propio), pero su
rama del chat solo buscaba en motor_chunks, que tenía 0 filas. Mientras
tanto, 426 chunks propios del dominio (AIS 2004, AIS 410-23, Build Change,
NSR-10 Título E y A.10) vivían en nsr10_chunks. Toda pregunta del dominio
terminaba en "ese corpus todavía no tiene contenido cargado". Ningún test lo
detectaba porque cada pieza, por separado, funcionaba.

Este archivo verifica la unión entre las piezas, sin llamar al LLM:
  1. Todo dominio al que se puede enrutar declara sus fuentes en FUENTES_DOMINIO.
  2. Cada fuente declarada tiene filas reales en Supabase (conteo exacto,
     nunca list_tables: ver CLAUDE.md).
  3. La pregunta canónica de vivienda llega al modelo con contexto.
  4. Ningún dominio del enrutador contrastivo queda sin fuentes.

Ejecutar: pytest apps/api/tests/test_integridad_dominios.py -v
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(API_DIR.parents[1] / "packages" / "structai"))
load_dotenv(API_DIR / ".env")

import rag_multi_norma as r  # noqa: E402


def _norma_empieza(norma, prefijos):
    """«NTC 77» no debe calzar «NTC 774»: se exige fin de código tras el prefijo."""
    return any(norma == p or norma.startswith(p) and not norma[len(p)].isdigit() for p in prefijos)


PREGUNTA_CANONICA = {
    "vulnerabilidad_vivienda": "tengo una casa de ladrillo de dos pisos, ¿qué tan vulnerable es a un sismo?",
}


def test_todo_dominio_enrutable_declara_fuentes():
    sin_fuentes = sorted(set(r.MOTOR_LABEL) - set(r.FUENTES_DOMINIO))
    assert not sin_fuentes, f"dominios enrutables sin FUENTES_DOMINIO: {sin_fuentes}"
    vacios = sorted(d for d, f in r.FUENTES_DOMINIO.items() if not f)
    assert not vacios, f"dominios con lista de fuentes vacía: {vacios}"


def test_dominios_del_contrastivo_tienen_fuentes():
    import motor_router_contrastivo as mrc
    huerfanos = sorted(set(mrc.EJEMPLOS_POR_DOMINIO) - set(r.FUENTES_DOMINIO) - {"normativa_general"})
    assert not huerfanos, f"el contrastivo puede enrutar a dominios sin fuentes: {huerfanos}"


def _casos_fuente():
    for dominio, fuentes in r.FUENTES_DOMINIO.items():
        for tipo, valor in fuentes:
            if tipo in ("nsr10_prefijos", "ntc_normas"):
                for p in valor:
                    yield pytest.param(dominio, tipo, p, id=f"{dominio}-{p}")
            elif tipo == "motor_chunks_normas":
                otro, normas = valor
                for n in normas:
                    yield pytest.param(dominio, tipo, (otro, n), id=f"{dominio}-{otro}-{n[:30]}")
            else:
                yield pytest.param(dominio, tipo, valor, id=f"{dominio}-{tipo}")


@pytest.mark.servicio
@pytest.mark.parametrize("dominio,tipo,valor", list(_casos_fuente()))
def test_fuente_declarada_tiene_contenido(dominio, tipo, valor):
    if tipo == "motor_chunks":
        n = r.sb.table("motor_chunks").select("id", count="exact").eq("motor", valor).limit(1).execute().count
        assert n and n > 0, f"{dominio}: motor_chunks[motor={valor}] tiene {n} filas"
    elif tipo == "nsr10_prefijos":
        n = r.sb.table("nsr10_chunks").select("id", count="exact").like("id", f"{valor}%").limit(1).execute().count
        assert n and n > 0, f"{dominio}: nsr10_chunks con prefijo {valor} tiene {n} filas"
    elif tipo == "motor_chunks_normas":
        otro, norma = valor
        filas = r.sb.table("motor_chunks").select("norma_ref").eq("motor", otro).like("norma_ref", f"{norma}%").limit(50).execute().data
        assert any(_norma_empieza(f["norma_ref"], (norma,)) for f in filas), \
            f"{dominio}: motor_chunks[motor={otro}] no tiene filas de «{norma}»"
    elif tipo == "ntc_normas":
        filas = r.sb.table("ntc_chunks").select("norma").like("norma", f"{valor}%").limit(50).execute().data
        assert any(_norma_empieza(f["norma"], (valor,)) for f in filas), f"{dominio}: ntc_chunks no tiene filas de «{valor}»"
    elif tipo == "rama_propia":
        assert callable(getattr(r, valor, None)), f"{dominio}: la rama propia {valor} no existe en rag_multi_norma"
    else:
        pytest.fail(f"tipo de fuente desconocido: {tipo}")


@pytest.mark.servicio
def test_todo_motor_de_motor_chunks_tiene_dominio():
    """Si alguien carga motor_chunks con un motor nuevo y no lo declara en FUENTES_DOMINIO, ese corpus queda sin dueño (#170). Se
    comparan conteos: descargar la columna completa gastaría el egreso de la base en cada CI."""
    contar = lambda q: q.limit(1).execute().count  # noqa: E731
    declarados = {v if t == "motor_chunks" else v[0] for fs in r.FUENTES_DOMINIO.values() for t, v in fs if t.startswith("motor_chunks")}
    tabla = lambda: r.sb.table("motor_chunks").select("id", count="exact")  # noqa: E731
    por_motor = {m: contar(tabla().eq("motor", m)) for m in sorted(declarados)}
    assert contar(tabla()) == sum(por_motor.values()), f"hay filas de motor_chunks con un motor sin declarar; declarados: {por_motor}"


@pytest.mark.servicio
def test_vivienda_no_se_abstiene_por_corpus_vacio(monkeypatch):
    """Recorre la rama real del dominio hasta antes del LLM: si se abstuviera por falta de contenido no llamaría a _generar_respuesta."""
    llamado = {}
    monkeypatch.setattr(r, "_generar_respuesta", lambda contexto, question, system_prompt=None: llamado.update(contexto=contexto) or "ok")
    res = r._ask_delegado_interno(PREGUNTA_CANONICA["vulnerabilidad_vivienda"], ["vulnerabilidad_vivienda"], r.TOP_K_DEFAULT_RAG)
    assert "contexto" in llamado, f"se abstuvo: {res.get('respuesta')}"
    assert res["chunks_usados"] > 0
