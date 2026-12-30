"""Lote 16 (#221): efectos con la misma llave a la vez, ganador con otras entradas y fila vencida ya reemplazada."""
import datetime as dt
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dag_proyecto import Artefacto, hash_canonico  # noqa: E402
from dag_proyecto.flujo import ConflictoIdempotencia, Flujo, Paso, RegistroEfectos  # noqa: E402
from dag_proyecto.supabase_almacen import RegistroEfectosSupabase  # noqa: E402
from test_registro_idempotencia_supabase import FakeSB  # noqa: E402


def _dos_hilos(valores):
    veces, salidas, reg, barrera = [], [], RegistroEfectos(), threading.Barrier(2)

    def efecto(p, _):
        veces.append(p["x"])
        time.sleep(0.05)
        return p["x"]
    f = Flujo("f", "1", [Paso("e", "1", (), ("x",), efecto, efecto=True)], "n", registro_efectos=reg)

    def correr(x):
        barrera.wait()
        try:
            salidas.append(f.ejecutar({"x": x}, idempotency_key="k").artefactos["e"].resultado)
        except ConflictoIdempotencia:
            salidas.append("conflicto")
    hilos = [threading.Thread(target=correr, args=(x,)) for x in valores]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert reg._en_curso == {}
    return veces, salidas


def test_misma_llave_a_la_vez_hace_el_efecto_una_vez():
    assert _dos_hilos([1, 1]) == ([1], [1, 1])


def test_misma_llave_y_otras_entradas_a_la_vez_es_conflicto():
    veces, salidas = _dos_hilos([1, 2])
    assert len(veces) == 1 and "conflicto" in salidas and veces[0] in salidas


def test_si_gana_otra_instancia_con_otras_entradas_es_conflicto():
    otro = Artefacto("i", "e", "1", "n", "otra-entrada", hash_canonico(9), (), 9)

    class Reg(RegistroEfectos):
        def registrar(self, llave, a, flujo=""):
            return otro
    f = Flujo("f", "1", [Paso("e", "1", (), (), lambda p, a: 1, efecto=True)], "n", registro_efectos=Reg())
    with pytest.raises(ConflictoIdempotencia):
        f.ejecutar({}, idempotency_key="k")
    assert f.ultima_completa == {}


def test_un_efecto_que_falla_suelta_la_llave():
    intentos = []

    def efecto(p, _):
        intentos.append(1)
        if len(intentos) == 1:
            raise RuntimeError("caída")
        return 1
    f = Flujo("f", "1", [Paso("e", "1", (), (), efecto, efecto=True)], "n")
    with pytest.raises(RuntimeError):
        f.ejecutar({}, idempotency_key="k")
    assert f.ejecutar({}, idempotency_key="k").ejecutados == ["e"]


def test_no_borra_la_fila_vigente_que_puso_otra_instancia():
    db, t0 = FakeSB(), dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
    art = lambda v: Artefacto(f"id-{v}", "e", "1", "n", "h", hash_canonico(v), (), v)  # noqa: E731
    RegistroEfectosSupabase(db, ahora=lambda: t0).registrar("L", art(1))
    tarde = lambda: t0 + dt.timedelta(days=8)  # noqa: E731
    a, b = RegistroEfectosSupabase(db, ahora=tarde), RegistroEfectosSupabase(db, ahora=tarde)
    leer = a._leer

    def leer_y_ceder(llave):
        fila = leer(llave)
        a._leer = leer
        b.registrar("L", art(2))                              # la otra instancia reemplaza la vencida justo aquí
        return fila
    a._leer = leer_y_ceder
    assert a.registrar("L", art(3)).resultado == 2 and db.filas["L"]["artefacto"]["id"] == "id-2"
