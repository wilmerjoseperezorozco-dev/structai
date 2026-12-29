"""#970: NTC 4024 es método de muestreo y ensayo; `cumple` no es conformidad del producto."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import src as mv  # noqa: E402

PF = dict(nombre="PF-01", tipo="bloque", dimensiones=dict(longitud_mm=390.0, altura_mm=190.0, espesor_mm=140.0),
          resultados=dict(resistencia_compresion_mpa=0.5, absorcion_porcentaje=40.0, densidad_g_cm3=0.9,
                          contenido_humedad_porcentaje=30.0), tamano_lote=5000, numero_especimenes=6)


def test_valores_absurdos_no_se_declaran_producto_conforme():
    r = mv.verificar_ntc4024(mv.NTC4024Request(**PF))
    assert r["cumple"] is True                       # muestreo y registro completos
    assert r["conformidad_producto"] is None and r["alcance"] == "muestreo_y_registro_de_ensayos"
    assert "no se evalúa" in r["mensaje"] and "norma de producto" in r["nota_conformidad"]
    assert "cumple con los requisitos de la NTC 4024" not in r["mensaje"]
    ens = next(q for q in r["requisitos"] if q["parametro"] == "Ensayos con resultado registrado")
    assert "criterios de aceptación" in ens["mensaje"]


def test_respuesta_tipada_acepta_los_campos_nuevos():
    r = mv.verificar_ntc4024(mv.NTC4024Request(**PF))
    m = mv.NTC4024Response(**r)
    assert m.conformidad_producto is None
