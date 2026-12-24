"""FZ1–FZ3: la compuerta contra el contrato real de cada endpoint, y trinquete de esquemas que aceptan campos desconocidos.

Preregistro: docs/investigacion/PREREGISTRO_FUZZING_CONTRATOS_2026-12.md.
"""
from __future__ import annotations

import copy

import solicitudes_validas as sv
from test_robustez_entradas import CASOS  # antes que contrato_motor: main.py agrega los paquetes a la ruta

from contrato_motor.compuerta import revisar_invocacion  # noqa: E402

BASES = sv.cargar()
# Eran 108; se cerraron todos en #1506. Un esquema de entrada nuevo declara extra="forbid" (R23).
MAX_ESQUEMAS_ABIERTOS = 0


def _abiertos() -> set[str]:
    vistos: set[str] = set()
    abiertos: set[str] = set()

    def recorrer(o, comp):
        if isinstance(o, dict):
            if "$ref" in o:
                n = o["$ref"].split("/")[-1]
                if n not in vistos:
                    vistos.add(n)
                    if comp[n].get("properties") and comp[n].get("additionalProperties") is not False:
                        abiertos.add(n)
                    recorrer(comp[n], comp)
            for v in o.values():
                recorrer(v, comp)
        elif isinstance(o, list):
            for v in o:
                recorrer(v, comp)

    for _, esquema, comp in CASOS:
        recorrer(esquema, comp)
    return abiertos


def test_la_compuerta_deja_pasar_toda_solicitud_valida():
    frenadas = [(p, r) for p, e, comp in CASOS for b in BASES[p] if (r := revisar_invocacion(e, b, comp)).estado != "LISTA"]
    assert not frenadas, frenadas[:5]


def test_la_compuerta_detiene_lo_que_falta_y_lo_que_sobra():
    escapes, probadas = [], 0
    for p, e, comp in CASOS:
        for b in BASES[p]:
            for k in next((o.get("required", []) for o in sv.opciones(e, comp) if sv._encaja(o, b, comp)), []):
                malo = copy.deepcopy(b)
                del malo[k]
                probadas += 1
                if revisar_invocacion(e, malo, comp).estado == "LISTA":
                    escapes.append((p, "falta", k))
            probadas += 1
            if revisar_invocacion(e, {**b, "campo_que_no_existe": 1}, comp).estado != "RECHAZADA":
                escapes.append((p, "sobra", ""))
    assert probadas > 900 and not escapes, (probadas, escapes[:5])


def test_trinquete_esquemas_de_entrada_abiertos():
    abiertos = _abiertos()
    assert len(abiertos) <= MAX_ESQUEMAS_ABIERTOS, (
        f"{len(abiertos)} esquemas de entrada aceptan en silencio campos desconocidos (máximo {MAX_ESQUEMAS_ABIERTOS}). "
        f'Declare model_config = ConfigDict(extra="forbid"): {sorted(abiertos)}')
