"""Validación sin planos reales (#1517): se dibuja una planta de luces conocidas, se altera, y el lector debe recuperar las luces
exactas o señalar el problema. Lo prohibido es una luz equivocada sin aviso."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import ezdxf
import pytest

from lectura_ejes import leer_ejes

# Escritas aquí y no importadas: si el lector tuviera mal una equivalencia, una prueba que la copie no lo vería.
M_POR_UNIDAD = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}

CASOS = 25


def luces(r):
    return [[round(r.uniform(2.5, 9), 2) for _ in range(r.randint(1, 6))] for _ in range(2)]


def planta(lx, ly, *, ins=4, real=None, cotas=True, giro=0.0, origen=(0.0, 0.0), capa="EJES", mtext=False, partidos=False, bloque=False,
           poli=False, sin=(), cota=None, ruido=None):
    """`real` es la unidad con que se dibuja; `ins`, la que declara el archivo. Las cotas se escriben en metros."""
    k = 1 / M_POR_UNIDAD[real or (ins if ins else 4)]
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = ins
    donde = doc.blocks.new("PLANTA") if bloque else doc.modelspace()
    c, s = math.cos(giro), math.sin(giro)
    P = lambda x, y: ((origen[0] + c * x - s * y) * k, (origen[1] + s * x + c * y) * k)

    def linea(a, b):
        if poli:
            donde.add_lwpolyline([P(*a), P(*b)], dxfattribs={"layer": capa})
        elif partidos:
            m = ((a[0] * 0.6 + b[0] * 0.4), (a[1] * 0.6 + b[1] * 0.4))
            donde.add_line(P(*a), P(*m), dxfattribs={"layer": capa})
            donde.add_line(P(*m), P(*b), dxfattribs={"layer": capa})
        else:
            donde.add_line(P(*a), P(*b), dxfattribs={"layer": capa})

    def texto(t, p, alto=0.25):
        if mtext:
            donde.add_mtext(t, dxfattribs={"insert": P(*p), "char_height": alto * k, "attachment_point": 5, "layer": "0"})
        else:
            donde.add_text(t, height=alto * k, dxfattribs={"layer": "0"}).set_placement(P(*p), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    xs, ys = [sum(lx[:i]) for i in range(len(lx) + 1)], [sum(ly[:i]) for i in range(len(ly) + 1)]
    for i, x in enumerate(xs):
        linea((x, -1), (x, ys[-1] + 1))
        if chr(65 + i) not in sin:
            texto(chr(65 + i), (x, -1.3))
    for i, y in enumerate(ys):
        linea((-1, y), (xs[-1] + 1, y))
        if str(i + 1) not in sin:
            texto(str(i + 1), (-1.3, y))
    if cotas:
        for i, l in enumerate(lx):
            texto((cota or (lambda v: f"{v:.2f}"))(l), ((xs[i] + xs[i + 1]) / 2, -2.2), 0.15)
        for i, l in enumerate(ly):
            texto((cota or (lambda v: f"{v:.2f}"))(l), (-2.2, (ys[i] + ys[i + 1]) / 2), 0.15)
    for _ in range(ruido.randint(20, 60) if ruido else 0):     # muros, muebles y textos que no son ejes
        x, y = ruido.uniform(0, xs[-1]), ruido.uniform(0, ys[-1])
        donde.add_line(P(x, y), P(x + ruido.uniform(0.1, 1.5), y), dxfattribs={"layer": "MUROS"})
        texto(ruido.choice(("V-101", "COCINA", "NPT +0.00", "Z1")), (x, y), 0.1)
    if bloque:
        doc.modelspace().add_blockref("PLANTA", (0, 0))
    return doc


def medir(doc, lx, ly):
    """'exacta', 'avisada' o 'EN SILENCIO' (lo prohibido)."""
    L = leer_ejes(doc)
    buenas = sorted([lx, ly])
    if len(L.plantas) == 1 and all(f.luces_m for f in L.plantas[0].familias):
        g = {f.ejes[0].isdigit(): f.luces_m for f in L.plantas[0].familias}
        if all(len(g.get(k, [])) == len(v) and g[k] == pytest.approx(v, abs=0.001) for k, v in ((False, lx), (True, ly))):
            return "exacta", L
        if not L.problemas:
            return f"EN SILENCIO {g} {buenas}", L
    return ("avisada" if L.problemas else "EN SILENCIO"), L


@pytest.mark.parametrize("cambio", [
    {}, {"ins": 6}, {"ins": 5}, {"ins": 1}, {"ins": 2}, {"capa": "0"}, {"mtext": True}, {"partidos": True}, {"poli": True}, {"bloque": True},
    {"giro": 0.3}, {"giro": math.pi / 2}, {"origen": (4_880.0, 2_066.0)}, {"cotas": False}, {"cota": lambda v: f"{v * 1000:.0f}"},
    {"cota": lambda v: f"{v:.2f}".replace(".", ",")}, {"ins": 0, "real": 6}, {"ruido": random.Random(5)},
], ids=lambda c: "-".join(c) or "base")
def test_un_cambio_de_forma_no_cambia_las_luces(cambio):
    for k in range(CASOS):
        lx, ly = luces(random.Random(k))
        estado, L = medir(planta(lx, ly, **cambio), lx, ly)
        assert estado == "exacta" and not L.problemas, (k, estado, L.problemas)


@pytest.mark.parametrize("ins,real", [(a, b) for a in M_POR_UNIDAD for b in M_POR_UNIDAD if a != b])
def test_unidad_falsa_con_cotas_se_descubre(ins, real):
    for k in range(CASOS):
        lx, ly = luces(random.Random(k))
        estado, L = medir(planta(lx, ly, ins=ins, real=real), lx, ly)
        assert estado == "avisada" and L.plantas[0].respaldo == "CONTRADICCION", (k, estado)


@pytest.mark.parametrize("cambio", [{"sin": ("B",)}, {"sin": ("1",), "cotas": False}, {"sin": ("4",)}, {"sin": ("D",), "cotas": False}, {"ins": 0, "cotas": False}])
def test_lo_que_falta_se_senala(cambio):
    for k in range(CASOS):
        r = random.Random(k)
        lx, ly = [[round(r.uniform(2.5, 9), 2) for _ in range(3)] for _ in range(2)]
        assert medir(planta(lx, ly, **cambio), lx, ly)[0] == "avisada"


def test_varias_plantas_en_la_misma_hoja_no_se_mezclan():
    """Lo encontró el plano que genera la propia web (#1531): los ejes 1, 2, 3 de las plantas vecinas son colineales."""
    from ezdxf.addons import Importer
    doc = planta([4.2, 5.35], [6.1, 4.45])
    otra = planta([4.2, 5.35], [6.1, 4.45], origen=(20.0, 0.0))
    imp = Importer(otra, doc)
    imp.import_modelspace()
    imp.finalize()
    L = leer_ejes(doc)
    assert not L.problemas and len(L.plantas) == 2
    for p in L.plantas:
        assert {f.ejes[0]: f.luces_m for f in p.familias} == {"A": [4.2, 5.35], "1": [6.1, 4.45]}


def test_un_eje_que_no_se_cruza_no_se_pierde_en_silencio():
    """Lo encontró un plano ajeno (#1517): 6 de sus 11 ejes no alcanzaban a cruzar a los otros y desaparecían sin aviso."""
    doc = planta([5.0, 5.0], [4.0])
    m = doc.modelspace()
    m.add_line((15000, 20000), (15000, 26000))
    m.add_text("D", height=250).set_placement((15000, 26300), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    assert any("D" in p for p in leer_ejes(doc).problemas)


def test_un_archivo_vacio_no_da_luces():
    L = leer_ejes(ezdxf.new())
    assert not L.plantas and L.problemas


def test_la_medida_automatica_no_respalda_la_unidad():
    """Una DIMENSION sin texto propio solo repite la geometría: si la unidad es falsa, ella también."""
    doc = planta([5.0], [4.0], cotas=False)
    doc.modelspace().add_linear_dim(base=(0, -3000), p1=(0, 0), p2=(5000, 0)).render()
    assert leer_ejes(doc).plantas[0].respaldo == "SIN_COTAS"


def test_limite_declarado_pies_por_metros_sin_cotas_no_se_ve():
    """No es un logro: 5 m dibujados en un archivo que dice «pies» dan 1,52 m, una luz posible. Por eso la unidad se confirma siempre."""
    p = leer_ejes(planta([5.0], [4.0], ins=2, real=6, cotas=False)).plantas[0]
    assert p.respaldo == "SIN_COTAS" and p.familias[0].luces_m[0] < 2
