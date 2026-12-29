"""#1243: 0/0 no es saturación 0 ni ajuste perfecto."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from motor_suelos.contrato_api import envolvente_contrato
from motor_suelos.fases import EntradaFases, resolver_fases
from motor_suelos.trayectorias import SolicitudEnvolvente


def test_sin_vacios_la_saturacion_no_existe():
    with pytest.raises(ValueError, match="no está definida"):
        resolver_fases(EntradaFases(gravedad_especifica_solidos=2.7, indice_vacios=0.0, contenido_agua=0.0, peso_especifico_agua_kn_m3=9.81,
                                   fuente_datos="caso"))


def test_r2_no_definido_con_radio_constante():
    """t = 50 en los tres círculos: la recta por el origen no pasa por los puntos y antes salía R² = 1."""
    s = SolicitudEnvolvente(ensayos=[dict(sigma1_efectivo_kn_m2=a, sigma3_efectivo_kn_m2=b, identificador=str(a)) for a, b in ((150, 50), (250, 150), (350, 250))],
                            cohesion_nula_declarada=True, fuente_datos="caso")
    r = envolvente_contrato(s)
    assert r.valor.coeficiente_determinacion is None and any("R² no definido" in a for a in r.advertencias)
    assert max(abs(x) for x in r.valor.residuos_tangencia_kn_m2) > 1
