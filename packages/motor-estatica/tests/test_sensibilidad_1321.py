"""#1321: aviso cuando una geometría estable está cerca de ser un mecanismo, sin depender de unidades ni de escala."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import SolicitudArmadura, SolicitudArmadura3D, SolicitudCuerpo3D, SolicitudCuerpos  # noqa: E402
from src import armadura3d, armadura3d_contrato, armadura_contrato, armaduras, cuerpo3d, cuerpo3d_contrato  # noqa: E402
from src import cuerpos, cuerpos_contrato  # noqa: E402

V = lambda x, y, z: dict(x=x, y=y, z=z)  # noqa: E731


def viga(theta, k=1.0, empotrada=False):
    """Viga de luz k con articulación y rodillo cuya reacción forma θ con la horizontal: con θ → 0 es un mecanismo."""
    ap = ([dict(id="A", cuerpo="v", tipo="empotramiento", punto=dict(x=0, y=0))] if empotrada else
          [dict(id="A", cuerpo="v", tipo="articulacion", punto=dict(x=0, y=0)),
           dict(id="B", cuerpo="v", tipo="rodillo", punto=dict(x=k, y=0), angulo_grados=math.degrees(theta))])
    return SolicitudCuerpos(cuerpos=[dict(id="v", puntos=[dict(x=0, y=0), dict(x=k, y=0)])], apoyos=ap,
                            cargas_puntuales=[dict(cuerpo="v", punto=dict(x=k / 2, y=0), fx_kn=0, fy_kn=-10)])


def armadura(h, k=1.0):
    """Triángulo de base 2k y altura h·k: las barras inclinadas tienden a colineales con h → 0."""
    return SolicitudArmadura(nudos=[dict(x=0, y=0), dict(x=2 * k, y=0), dict(x=k, y=h * k)],
                             barras=[dict(i=0, j=1), dict(i=0, j=2), dict(i=1, j=2)],
                             apoyos=[dict(nudo=0, tipo="articulacion"), dict(nudo=1, tipo="rodillo", angulo_grados=90)],
                             cargas=[dict(nudo=2, fx_kn=0, fy_kn=-10)])


def tripode(h, k=1.0):
    p = [V(k * math.cos(a), k * math.sin(a), 0) for a in (0, 2 * math.pi / 3, 4 * math.pi / 3)] + [V(0, 0, h * k)]
    return SolicitudArmadura3D(nudos=p, barras=[dict(i=i, j=3) for i in range(3)],
                               apoyos=[dict(nudo=i, tipo="rotula") for i in range(3)],
                               cargas=[dict(nudo=3, fx_kn=0, fy_kn=0, fz_kn=-10)])


def cuerpo_3d(e, k=1.0):
    """Placa con 6 bielas; la vertical C está a e·k de la recta A–B: con e → 0 puede girar alrededor de ella."""
    b = lambda i, x, y, d: dict(id=i, tipo="biela", punto=V(k * x, k * y, 0), direccion=V(*d))  # noqa: E731
    return SolicitudCuerpo3D(apoyos=[b("A", 0, 0, (0, 0, 1)), b("B", 1, 0, (0, 0, 1)), b("C", 0.5, e, (0, 0, 1)),
                                     b("D", 0, 0, (1, 0, 0)), b("E", 0, 0, (0, 1, 0)), b("F", 1, 0, (0, 1, 0))],
                             fuerzas=[dict(punto=V(0.5 * k, 0.5 * e * k, 0), fuerza_kn=V(0, 0, -10))])


CASOS = [(viga, cuerpos, cuerpos_contrato), (armadura, armaduras, armadura_contrato),
         (tripode, armadura3d, armadura3d_contrato), (cuerpo_3d, cuerpo3d, cuerpo3d_contrato)]


@pytest.mark.parametrize("arma,motor,contrato", CASOS)
def test_avisa_cerca_del_mecanismo_y_no_en_lo_normal(arma, motor, contrato):
    bien = contrato(arma(0.5))
    assert not bien.en_borde_dominio and not any("casi inestable" in a for a in bien.advertencias)
    previo = 0.0
    for d in (0.5, 0.1, 1e-2, 1e-4, 1e-6):
        v, kappa = motor.resolver(arma(d))
        assert v.abstencion is None and kappa > previo
        previo = kappa
    mal = contrato(arma(1e-4))
    assert mal.valor.abstencion is None and mal.en_borde_dominio
    assert any("casi inestable" in a for a in mal.advertencias)
    assert contrato(arma(1e-12)).valor.abstencion.regla == "mecanismo"


@pytest.mark.parametrize("arma,motor,contrato", CASOS)
def test_no_depende_de_la_escala(arma, motor, contrato):
    """La misma geometría en m y en mm (o con 1 cm de tamaño) da la misma sensibilidad."""
    k = [motor.resolver(arma(1e-3, f))[1] for f in (0.01, 1.0, 1000.0)]
    assert k[0] == pytest.approx(k[1], rel=1e-6) and k[2] == pytest.approx(k[1], rel=1e-6)


def test_contraejemplo_del_issue():
    """Rodillo a θ = 2e-8 rad: antes salía sin aviso. La reacción vertical unitaria exige 1/θ en el rodillo."""
    v, kappa = cuerpos.resolver(viga(2e-8))
    assert kappa == pytest.approx(1 / 2e-8, rel=0.01)
    assert cuerpos_contrato(viga(2e-8)).en_borde_dominio


def test_valores_conocidos():
    """Voladizo: un momento unitario M/L exige lo mismo en el apoyo, κ ~ 1. Armadura esbelta normal (L/h = 20) no avisa."""
    assert cuerpos.resolver(viga(0, 7.0, empotrada=True))[1] == pytest.approx(1, rel=0.6)
    n = 20
    s = SolicitudArmadura(
        nudos=[dict(x=i, y=0) for i in range(n + 1)] + [dict(x=i, y=1) for i in range(n + 1)],
        barras=[dict(i=i, j=i + 1) for i in range(n)] + [dict(i=n + 1 + i, j=n + 2 + i) for i in range(n)]
        + [dict(i=i, j=n + 1 + i) for i in range(n + 1)] + [dict(i=i, j=n + 2 + i) for i in range(n)],
        apoyos=[dict(nudo=0, tipo="articulacion"), dict(nudo=n, tipo="rodillo", angulo_grados=90)],
        cargas=[dict(nudo=n + 11, fx_kn=0, fy_kn=-1)])
    v, kappa = armaduras.resolver(s)
    assert v.abstencion is None and kappa < 50
