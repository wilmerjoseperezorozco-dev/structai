"""#686: el giro se revisa vano por vano contra el límite más estricto entre la Tabla H.4.9-1 y ℓ/250 (H.4.9.4)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.contrato_api import Apoyo, SolicitudDiferencial, diferencial_contrato


def dif(xs, asent, tipo="estructura_metalica"):
    return diferencial_contrato(SolicitudDiferencial(apoyos=[Apoyo(x_m=x, asentamiento_mm=s) for x, s in zip(xs, asent)],
                                                     tipo_construccion=tipo))


def test_apoyo_interior_hundido_la_pendiente_global_parece_cumplir():
    """Metálica, x = 0, 1, 2 m y S = 0, 5, 0 mm. Global: 0. Cada vano: 5/1000 = 1/200, dentro de 1/160 y fuera de 1/250."""
    v = dif((0, 1, 2), (0, 5, 0)).valor
    assert v["inclinacion_global"] == pytest.approx(0.0, abs=1e-15)
    assert v["cumple_diferencial"] is True                          # la tabla sola no lo detecta
    assert v["cumple_giro"] is False and v["cumple"] is False
    assert v["utilizacion_envolvente"] == pytest.approx(1.25) and v["norma_limite_adoptado"] == "H.4.9.4"
    assert v["vano_critico"]["indice"] == 0                          # empate: se nombra el primero


def test_apoyo_interior_hundido_con_luces_desiguales_nombra_el_vano():
    """x = 0, 8, 14, 18, 26 m; se hunde 20 mm el apoyo en 18 m. Pendientes 0, 0, 20/4000 = 1/200 y −20/8000 = −1/400.
    x medio 13,2: Σ(x−x̄)² = 388,8 m² y Σ(x−x̄)S = 4,8·20 = 96 → ω = 96/388,8 mm/m."""
    r = dif((0, 8, 14, 18, 26), (10, 10, 10, 30, 10))
    v, w = r.valor, 96 / 388.8 / 1000
    assert v["inclinacion_global"] == pytest.approx(w) and w * 250 < 1        # el criterio anterior lo daba por bueno
    assert [t["cumple"] for t in v["tramos"]] == [True, True, False, True]
    assert v["vano_critico"] == {"indice": 2, "x_inicio_m": 14, "x_fin_m": 18, "criterio": "pendiente_local",
                                 "demanda": pytest.approx(0.005), "utilizacion": pytest.approx(1.25)}
    assert v["tramos"][2]["distorsion_angular"] == pytest.approx(0.005 - w)
    assert v["tramos"][3]["criterio"] == "distorsion_angular"
    assert "14–18 m" in r.advertencias[0]


def test_la_distorsion_angular_puede_gobernar_sola():
    """Pórtico, luces de 6 m, S = 0, 18, 36, 18 mm: |pendientes| = 0,003 < 1/300, ω = 216/180 = 1,2 mm/m; último vano: 0,0042."""
    v = dif((0, 6, 12, 18), (0, 18, 36, 18), "porticos_concreto").valor
    assert v["cumple_diferencial"] and v["cumple_giro"] and v["cumple"] is False
    assert v["vano_critico"]["indice"] == 2 and v["vano_critico"]["criterio"] == "distorsion_angular"
    assert v["vano_critico"]["demanda"] == pytest.approx(0.0042) and v["utilizacion_envolvente"] == pytest.approx(1.26)


def test_edificio_inclinado_entero_no_cumple_aunque_la_distorsion_sea_nula():
    v = dif((0, 6, 12, 18), (0, 60, 120, 180)).valor                 # 1/100, sin distorsión
    assert max(t["distorsion_angular"] for t in v["tramos"]) == pytest.approx(0.0, abs=1e-15)
    assert v["cumple"] is False and v["utilizacion_envolvente"] == pytest.approx(2.5)


@pytest.mark.parametrize("tipo, divisor, norma", [
    ("muros_acabados_susceptibles", 1000, "Tabla H.4.9-1"), ("muros_de_carga", 500, "Tabla H.4.9-1"),
    ("porticos_concreto", 300, "Tabla H.4.9-1"), ("estructura_metalica", 250, "H.4.9.4")])
def test_se_adopta_el_limite_mas_estricto(tipo, divisor, norma):
    lim = 6000 / divisor
    v = dif((0, 6, 12), (0, lim, 0), tipo).valor                      # justo en el límite
    assert v["cumple"] is True and v["limite_adoptado"] == pytest.approx(1 / divisor) and v["norma_limite_adoptado"] == norma
    assert dif((0, 6, 12), (0, 1.01 * lim, 0), tipo).valor["cumple"] is False


def test_el_orden_de_los_apoyos_no_cambia_el_resultado():
    assert dif((18, 0, 26, 14, 8), (30, 10, 10, 10, 10)).valor == dif((0, 8, 14, 18, 26), (10, 10, 10, 30, 10)).valor


def test_dos_apoyos_gobierna_la_pendiente():
    v = dif((0, 5), (0, 25)).valor                                    # 1/200
    assert v["tramos"][0]["distorsion_angular"] == pytest.approx(0.0, abs=1e-15)
    assert v["cumple"] is False and v["vano_critico"]["criterio"] == "pendiente_local"
