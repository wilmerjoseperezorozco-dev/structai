"""Fragmentos de artículos de la norma y su carga (#1547, #1548). Textos inventados: el de la norma no va en el repositorio."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "ingesta" / "nsr10"))
import lote_articulos as la  # noqa: E402
import texto_pdf as tp  # noqa: E402


def _p(*ts):
    return [{"t": t} for t in ts]


def _t(*ts):
    return [{"t": t, "tabla": True} for t in ts]


def test_el_nombre_sale_del_encabezado_y_una_frase_no_se_toma_por_nombre():
    assert la.titulo_de("F.2.99", "F.2.99 — Vigas inventadas — Este numeral aplica.") == ("Vigas inventadas", "Este numeral aplica.")
    assert la.titulo_de("C-D.99", "C-D.99 — Resistencia inventada") == ("Resistencia inventada", "")
    assert la.titulo_de("C-D.99", "C-D.99 — El valor de X no debe exceder:")[0] == ""


def test_no_se_pierde_ninguna_palabra_y_cada_fragmento_lleva_su_numeral():
    largo = " ".join(f"palabra{i} corta;" for i in range(200))
    fs = la.trocear("F.2.99", _p("F.2.99 — Nombre — " + largo, "otra frase", "X = 2·Y (F.2.99-1)", "donde:", "Y = cosa, mm"))
    assert len(fs) > 5 and all(f["texto"].startswith("F.2.99 — Nombre") and len(f["texto"]) <= la.MAXIMO for f in fs)
    junto = " ".join(f["texto"] for f in fs)
    assert all(re.search(rf"\bpalabra{i}\b", junto) for i in range(200)) and "Y = cosa, mm" in junto
    assert la.revisar(fs) == []


def test_la_ecuacion_viaja_con_su_caso():
    ps = _p("F.2.99 — Nombre — " + "a" * 400 + ".", "(b) Para almas en T:", "Cuando z > 1", "Q = 0.5·Z (F.2.99-2)")
    f = la.trocear("F.2.99", ps)[-1]["texto"]
    assert "(b) Para almas en T:" in f and "Cuando z > 1" in f and "Q = 0.5·Z" in f


def test_cada_valor_de_tabla_lleva_su_encabezado():
    assert la.filas_con_encabezado(["Perno | Estándar | Larga", "16 | 18 | 40"]) == ["Perno: 16; Estándar: 18; Larga: 40"]
    assert la.filas_con_encabezado(["Perno | Agujeros", "Perno | Estándar | Larga", "16 | 18 | 40"]) == ["Perno: 16; Estándar: 18; Larga: 40"]
    assert la.filas_con_encabezado(["Perno | Estándar | Larga", "16 | 18"]) == ["16 | 18"]                       # no cuadra: no se inventa el rótulo
    assert la.filas_con_encabezado(["A | B | C", "SECCIÓN 1", "x | y | z"]) == ["[SECCIÓN 1] A: x; B: y; C: z"]
    assert la.filas_con_encabezado(["Ángulo: | 30", "Ancho: | 5"]) == ["Ángulo: 30", "Ancho: 5"]
    fs = la.trocear("F.2.99", _p("F.2.99 — Nombre", "Tabla F.2.99-1 Agujeros") + _t("Perno | Estándar | Larga", "16 | 18 | 40"))
    assert fs[-1]["texto"] == "F.2.99 — Nombre — Tabla F.2.99-1 Agujeros: Perno: 16; Estándar: 18; Larga: 40"


def test_filas_sin_raya_entre_ellas_se_separan_solo_si_todo_cuadra():
    assert tp._filas([["16", "20", "24"], ["91", "142", "205"]]) == [["16", "91"], ["20", "142"], ["24", "205"]]
    assert tp._filas([["Acero de alta", "resistencia"], ["620"]]) == [["Acero de alta resistencia", "620"]]


class _Tabla:
    def __init__(self, base): self.b, self.q = base, None
    def select(self, campo): self.q = ("sel", campo); return self
    def eq(self, _, capitulo): self.cap = capitulo; return self
    def is_(self, *_): return self
    def limit(self, _): return self
    @property
    def not_(self): return self
    def in_(self, _, ids): self.ids = ids; return self
    def insert(self, filas): self.q = ("ins", filas); return self
    def delete(self): self.q = ("del",); return self

    def execute(self):
        if self.q[0] == "ins":
            self.b.lotes += 1
            if self.b.lotes == self.b.falla:
                raise RuntimeError("red")
            assert {f["norma_id"] for f in self.q[1]} == {"norma-f"}
            self.b.filas |= {f["id"] for f in self.q[1]}
            datos = [{"id": f["id"]} for f in self.q[1]]
        elif self.q == ("sel", "norma_id"):
            datos = [{"norma_id": n} for n in self.b.normas]
        else:
            datos = [{"id": i} for i in self.ids if i in self.b.filas]
            if self.q[0] == "del":
                self.b.filas -= set(self.ids)
        return type("R", (), {"data": datos})


class _Base:
    def __init__(self, filas=(), falla=0, normas=("norma-f", "norma-f")): self.filas, self.lotes, self.falla, self.normas = set(filas), 0, falla, normas
    def table(self, _): return _Tabla(self)


def _lote(n):
    return [f for i in range(n) for f in la.trocear(f"F.2.{100 + i}", _p(f"F.2.{100 + i} — Nombre — Texto."))]


def test_la_carga_simula_por_defecto_y_nunca_toca_lo_que_ya_estaba():
    v = lambda ts: [[0.0]] * len(ts)  # noqa: E731
    b = _Base({"vieja"})
    assert la.cargar(b, _lote(120), False, v) is False and b.filas == {"vieja"}
    assert la.cargar(b, _lote(120), True, v) and len(b.filas) == 121
    with pytest.raises(la.cs.CargaRechazada, match="ya existen"):
        la.cargar(b, _lote(120), True, v)
    c = _Base({"vieja"}, falla=2)
    with pytest.raises(RuntimeError):
        la.cargar(c, _lote(120), True, v)
    assert c.filas == {"vieja"}


@pytest.mark.parametrize("normas", [(), ("norma-f", "otra")])
def test_sin_una_sola_norma_registrada_no_se_carga(normas):
    b = _Base(normas=normas)
    with pytest.raises(la.cs.CargaRechazada, match="se esperaba una"):
        la.cargar(b, _lote(1), True, lambda ts: [[0.0]] * len(ts))
    assert not b.filas


def test_un_lote_con_simbolos_sin_leer_no_se_carga():
    f = _lote(1)
    f[0]["texto"] += " █"
    with pytest.raises(la.cs.CargaRechazada, match="símbolo"):
        la.cargar(_Base(), f, True)
