"""#1016: la recarga UNGRD nunca deja la fuente activa vacía o parcial. Fallos inyectados en descarga, inserción,
verificación e intercambio, con una tabla falsa en memoria (no toca Supabase ni datos.gov.co).
  python -m pytest scripts/ingesta/ungrd_emergencias/test_cargar_ungrd_emergencias.py
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cargar_ungrd_emergencias as c  # noqa: E402

FUENTE = "UNGRD 2019-2022"
OTRA = "UNGRD 2023-2024"


class Fallo(Exception):
    pass


class _Resp:
    def __init__(self, count=None):
        self.count = count
        self.data = []


class _Consulta:
    def __init__(self, sb, op, payload=None):
        self.sb, self.op, self.payload, self.filtro = sb, op, payload, None

    def eq(self, col, val):
        self.filtro = (col, val)
        return self

    def _coincide(self, fila):
        return self.filtro is None or fila.get(self.filtro[0]) == self.filtro[1]

    def execute(self):
        sb = self.sb
        sb.llamadas[self.op] = sb.llamadas.get(self.op, 0) + 1
        if sb.fallar.get(self.op) == sb.llamadas[self.op]:
            raise Fallo(f"fallo inyectado en {self.op} #{sb.llamadas[self.op]}")
        if self.op == "insert":
            sb.filas += [dict(f) for f in self.payload]
        elif self.op == "count":
            n = sum(self._coincide(f) for f in sb.filas)
            return _Resp(count=n - sb.contar_de_menos)
        elif self.op == "update":
            for f in sb.filas:
                if self._coincide(f):
                    f.update(self.payload)
        elif self.op == "delete":
            sb.filas = [f for f in sb.filas if not self._coincide(f)]
        return _Resp()


class _Tabla:
    def __init__(self, sb):
        self.sb = sb

    def insert(self, filas):
        return _Consulta(self.sb, "insert", filas)

    def select(self, *cols, count=None, head=None):
        assert count == "exact" and head is True
        return _Consulta(self.sb, "count")

    def update(self, valores):
        return _Consulta(self.sb, "update", valores)

    def delete(self):
        return _Consulta(self.sb, "delete")


class SBFalso:
    def __init__(self, filas=(), fallar=None, contar_de_menos=0):
        self.filas = [dict(f) for f in filas]
        self.fallar = fallar or {}
        self.llamadas = {}
        self.contar_de_menos = contar_de_menos

    def table(self, nombre):
        assert nombre == c.TABLA
        return _Tabla(self)

    def de(self, fuente):
        return [f for f in self.filas if f["fuente"] == fuente]

    def etiquetas(self):
        return {f["fuente"] for f in self.filas}


def _filas(n, marca):
    return [{"evento": f"{marca}-{i}", "codigo_municipio": "08001"} for i in range(n)]


def _activa(n=2500, marca="viejo"):
    return [{**f, "fuente": FUENTE} for f in _filas(n, marca)] + [{"evento": "x", "fuente": OTRA}]


def _intacta(sb, n=2500):
    assert [f["evento"] for f in sb.de(FUENTE)] == [f"viejo-{i}" for i in range(n)]
    assert sb.etiquetas() == {FUENTE, OTRA}, "quedaron etiquetas temporales"


# ------------------------------------------------------------------ recarga correcta
def test_recarga_reemplaza_y_no_deja_temporales():
    sb = SBFalso(_activa())
    r = c.recargar_fuente(sb, FUENTE, _filas(2600, "nuevo"), "T1")
    assert r == {"fuente": FUENTE, "filas_anteriores": 2500, "filas_nuevas": 2600}
    assert [f["evento"] for f in sb.de(FUENTE)] == [f"nuevo-{i}" for i in range(2600)]
    assert sb.etiquetas() == {FUENTE, OTRA}
    assert len(sb.de(OTRA)) == 1, "no debe tocar la otra fuente"


def test_recarga_es_idempotente():
    sb = SBFalso(_activa())
    c.recargar_fuente(sb, FUENTE, _filas(2600, "nuevo"), "T1")
    c.recargar_fuente(sb, FUENTE, _filas(2600, "nuevo"), "T2")
    assert len(sb.de(FUENTE)) == 2600 and sb.etiquetas() == {FUENTE, OTRA}


def test_primera_carga_con_tabla_vacia():
    sb = SBFalso()
    c.recargar_fuente(sb, FUENTE, _filas(10, "nuevo"), "T1")
    assert len(sb.de(FUENTE)) == 10 and sb.etiquetas() == {FUENTE}


# ------------------------------------------------------------------ fallos: la activa queda intacta
@pytest.mark.parametrize("n", [1, 2, 3])
def test_fallo_en_un_lote_de_insercion(n):
    sb = SBFalso(_activa(), fallar={"insert": n})
    with pytest.raises(Fallo):
        c.recargar_fuente(sb, FUENTE, _filas(2600, "nuevo"), "T1")
    _intacta(sb)


def test_conteo_en_base_no_cuadra():
    sb = SBFalso(_activa(), contar_de_menos=1)
    with pytest.raises(c.RecargaAbortada, match="filas temporales"):
        c.recargar_fuente(sb, FUENTE, _filas(2600, "nuevo"), "T1")
    assert len(sb.de(FUENTE)) == 2500 and sb.etiquetas() == {FUENTE, OTRA}


def test_fallo_al_promover_restaura_la_activa():
    sb = SBFalso(_activa(), fallar={"update": 2})          # 1.º activa→anterior bien, 2.º temporal→activa falla
    with pytest.raises(Fallo):
        c.recargar_fuente(sb, FUENTE, _filas(2600, "nuevo"), "T1")
    _intacta(sb)


def test_fallo_al_mover_la_activa_no_la_toca():
    sb = SBFalso(_activa(), fallar={"update": 1})
    with pytest.raises(Fallo):
        c.recargar_fuente(sb, FUENTE, _filas(2600, "nuevo"), "T1")
    assert len(sb.de(FUENTE)) == 2500


def test_fallo_al_borrar_la_anterior_deja_la_nueva_activa():
    """El único fallo que deja restos: la fuente activa ya es la nueva y la anterior queda con su etiqueta."""
    sb = SBFalso(_activa(), fallar={"delete": 1})
    with pytest.raises(Fallo):
        c.recargar_fuente(sb, FUENTE, _filas(2600, "nuevo"), "T1")
    assert [f["evento"] for f in sb.de(FUENTE)] == [f"nuevo-{i}" for i in range(2600)]
    assert len(sb.de(f"{FUENTE} [anterior T1]")) == 2500


def test_carga_nueva_vacia_no_borra_nada():
    sb = SBFalso(_activa())
    with pytest.raises(c.RecargaAbortada):
        c.recargar_fuente(sb, FUENTE, [], "T1")
    _intacta(sb)


@pytest.mark.parametrize("n, aborta", [(2249, True), (2250, False), (2500, False)])
def test_caida_de_filas_mayor_al_10_por_ciento(n, aborta):
    sb = SBFalso(_activa())
    if aborta:
        with pytest.raises(c.RecargaAbortada, match="caída"):
            c.recargar_fuente(sb, FUENTE, _filas(n, "nuevo"), "T1")
        _intacta(sb)
        c.recargar_fuente(sb, FUENTE, _filas(n, "nuevo"), "T2", forzar=True)
        assert len(sb.de(FUENTE)) == n
    else:
        c.recargar_fuente(sb, FUENTE, _filas(n, "nuevo"), "T1")
        assert len(sb.de(FUENTE)) == n


# ------------------------------------------------------------------ descarga: nada toca la base
class _HTTPResp:
    def __init__(self, datos, error=False):
        self.datos, self.error = datos, error

    def raise_for_status(self):
        if self.error:
            raise Fallo("HTTP 503 inyectado")

    def json(self):
        return self.datos


class HTTPFalso:
    def __init__(self, total, fallar_offset=None, reportado=None):
        self.total, self.fallar_offset = total, fallar_offset
        self.reportado = total if reportado is None else reportado
        self.ordenes = []

    def get(self, url, params):
        if params["$select"].startswith("count"):
            return _HTTPResp([{"n": str(self.reportado)}])
        off = params["$offset"]
        self.ordenes.append(params.get("$order"))
        if off == self.fallar_offset:
            return _HTTPResp(None, error=True)
        n = max(0, min(params["$limit"], self.total - off))
        return _HTTPResp([{"fecha": "2020-01-01T00:00:00", "evento": f"e{off + i}", "divipola_codigo": "8001",
                           "fallecidos": "1"} for i in range(n)])


def _resolver(codigo):
    return {"codigo_municipio": str(codigo).zfill(5)}


def test_descarga_completa_y_manifiesto():
    filas, m = c.descargar_fuente(HTTPFalso(12345), "x", "divipola", _resolver)
    assert len(filas) == 12345 and m["paginas"] == 3 and m["filas_esperadas"] == 12345
    assert filas[0]["codigo_municipio"] == "08001" and filas[0]["fallecidos"] == 1 and filas[0]["fecha"] == "2020-01-01"
    assert "fuente" not in filas[0]
    assert len(m["sha256_filas_normalizadas"]) == 64


def test_descarga_pide_orden_estable():
    h = HTTPFalso(12000)
    c.descargar_fuente(h, "x", "divipola", _resolver)
    assert h.ordenes and all(o == ":id" for o in h.ordenes)


def test_fallo_en_pagina_intermedia_lanza_antes_de_tocar_la_base():
    with pytest.raises(Fallo):
        c.descargar_fuente(HTTPFalso(12345, fallar_offset=5000), "x", "divipola", _resolver)


def test_total_distinto_al_reportado_aborta():
    with pytest.raises(c.RecargaAbortada, match="reporta"):
        c.descargar_fuente(HTTPFalso(12345, reportado=12346), "x", "divipola", _resolver)


def test_misma_fuente_misma_huella():
    _, a = c.descargar_fuente(HTTPFalso(7000), "x", "divipola", _resolver)
    _, b = c.descargar_fuente(HTTPFalso(7000), "x", "divipola", _resolver)
    assert a["sha256_filas_normalizadas"] == b["sha256_filas_normalizadas"]
