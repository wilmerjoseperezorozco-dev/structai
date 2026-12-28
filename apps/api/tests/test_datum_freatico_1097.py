"""#1097: el nivel freático medido en la exploración pasa sin transformar a los demás motores porque todos usan el mismo cero."""
import pytest
from fastapi import FastAPI

from routers import concreto, exploracion, geotecnia, licuacion, pilotes, suelos
import motor_exploracion.contrato_api as exp
import motor_geotecnia.contrato_api as geo
import motor_licuacion.contrato_api as liq
import motor_pilotes.axial as axial
import motor_pilotes.contrato_api as pil

NF, GAMMA, GSAT = 2.5, 18.0, 20.0


def _medido() -> float:
    t = exp.TerrenoLote(ubicacion="lote", nivel_freatico_medido_m=NF)
    from motor_exploracion.alertas import nivel_freatico
    r = nivel_freatico(t.ubicacion, None, None, None, t.nivel_freatico_medido_m)
    assert "bajo la superficie del terreno" in r["mensaje"]
    return r["nivel_m"]


@pytest.mark.parametrize("z", [1.0, 2.5, 6.0])
def test_mismo_nivel_mismo_esfuerzo_efectivo_a_la_misma_profundidad(z):
    nf = _medido()
    a_mano = GAMMA * min(z, NF) + (GSAT - 9.81) * max(0.0, z - NF)
    e = liq.EstratoSPT(z_top_m=0.0, z_base_m=10.0, gamma_kn_m3=GAMMA, gamma_sat_kn_m3=GSAT, n1_60=15.0, finos_pct=5.0,
                       no_plastico=True)
    assert liq._esfuerzos([e], z, nf)[1] == pytest.approx(a_mano, rel=2e-3)
    from motor_geotecnia.esfuerzos import esfuerzo_efectivo_vertical
    assert esfuerzo_efectivo_vertical([(10.0, GAMMA, GSAT)], z, nf) == pytest.approx(a_mano, rel=2e-3)
    from motor_geotecnia.portante import _pesos_con_agua
    assert _pesos_con_agua(GAMMA, GSAT, nf, z, 2.0)[0] == pytest.approx(a_mano, rel=2e-3)      # q a nivel de desplante Df = z
    arena = axial.Estrato(espesor_m=10.0, gamma_kn_m3=GAMMA, gamma_sat_kn_m3=GSAT, comportamiento="drenado", c_kpa=0.0,
                          phi_deg=30.0, k_lateral=0.8)
    ultimo = axial._tramos([arena], nf, z)[-1]
    efectivos = [v for k, v in (ultimo.items() if isinstance(ultimo, dict) else enumerate(ultimo)) if isinstance(v, float)]
    assert any(v == pytest.approx(a_mano, rel=2e-3) for v in efectivos)


@pytest.mark.parametrize("modelo,campo", [
    (exp.TerrenoLote, "nivel_freatico_medido_m"), (geo.SolicitudPortante, "nivel_freatico_m"),
    (geo.SolicitudPortanteExcentrica, "nivel_freatico_m"), (pil.SolicitudPilotes, "nivel_freatico_m")])
def test_el_esquema_dice_desde_donde_se_mide(modelo, campo):
    d = modelo.model_json_schema()["properties"][campo]["description"]
    assert "hacia abajo desde la superficie del terreno" in d


def test_ninguna_ruta_geotecnica_pide_el_agua_sin_decir_el_cero():
    """Barrido del OpenAPI de los routers que reciben el nivel freático.

    Falta motor-licuacion: su contrato está en una evidencia ya revisada y solo cambia con una versión nueva (#1097 sigue abierto).
    Su cero sí se comprueba arriba, con números."""
    app = FastAPI()
    for r in (concreto, exploracion, geotecnia, pilotes, suelos):
        app.include_router(r.router)
    doc = app.openapi()
    vistos = [c for s in doc["components"]["schemas"].values() for c in s.get("properties", {}) if "freatico" in c]
    assert len(vistos) >= 6                              # si cambian los nombres, el barrido no puede quedar vacío
    sin = [f"{n}.{c}" for n, s in doc["components"]["schemas"].items() for c, p in s.get("properties", {}).items()
           if c in ("nivel_freatico_m", "nivel_freatico_medido_m", "prof_freatico_m", "profundidad_freatico_m")
           and "hacia abajo desde" not in p.get("description", "")]
    assert sin == []


def test_la_respuesta_declara_el_cero():
    r = geo.portante_contrato(geo.SolicitudPortante(c_kpa=10.0, phi_deg=30.0, gamma_kn_m3=GAMMA, B_m=2.0, L_m=2.0, Df_m=1.0,
                                                    nivel_freatico_m=_medido(), gamma_sat_kn_m3=GSAT, factor_seguridad=3.0,
                                                    q_aplicada_kpa=100.0))
    assert any("2.5 m bajo la superficie del terreno" in x and "Df" in x for x in r.supuestos)
