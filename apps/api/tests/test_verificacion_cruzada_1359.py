"""Verificaciones cruzadas entre motores que pedían #1241 y #1242 y no existían (#1359).

Cada caso resuelve el mismo problema con dos motores que no comparten el código de solución, dentro del proceso de la API."""
import sys

import pytest

import routers.analisis  # noqa: F401  registra motor_analisis
import routers.dinamica  # noqa: F401
import routers.fluidos  # noqa: F401
import routers.redes  # noqa: F401


def _mod(nombre):
    __import__(nombre)
    return sys.modules[nombre]


# ───────── #1241: el modal 3D contra el edificio de cortante de motor-dinamica ─────────
@pytest.mark.parametrize("masas_t, inercias", [
    ((120.0, 100.0, 60.0), (0.0040, 0.0025, 0.0012)),            # masa y rigidez decrecientes
    ((80.0, 80.0, 80.0, 80.0), (0.0015, 0.0040, 0.0040, 0.0040)),  # piso flexible abajo
])
def test_modal_3d_contra_edificio_de_cortante(masas_t, inercias):
    p3, m3, s3 = _mod("motor_analisis.portico3d"), _mod("motor_analisis.modal3d"), _mod("motor_analisis.sismo3d")
    e, h, n = 2.5e7, 3.0, len(masas_t)                           # kN/m², m
    empotrado, cortante = (True,) * 6, (False, False, True, True, True, False)
    nodos, elementos, apoyos, diafragmas, previa = [], [], {}, [], None
    for nivel in range(n + 1):
        fila = []
        for x in (0.0, 6.0):
            for y in (0.0, 4.0):
                fila.append(len(nodos))
                nodos.append(p3.Nodo3D(x, y, nivel * h))
        apoyos.update({q: cortante if nivel else empotrado for q in fila})
        if nivel:
            i = inercias[nivel - 1]
            elementos += [p3.Elemento3D(a, b, e, e / 2.4, 0.16, i, i, 0.003) for a, b in zip(previa, fila)]
            diafragmas.append(p3.Diafragma(f"P{nivel}", tuple(fila), 3.0, 2.0))
        previa = fila
    # Los pesos se arman con la g de motor-analisis (9,80) para que las masas sean exactamente las declaradas.
    pisos = [s3.Piso(f"P{i + 1}", h, 6.0, 4.0, m * m3.G, m * m3.G) for i, m in enumerate(masas_t)]
    modos = m3.modos(p3.Portico3D(nodos, elementos, apoyos, diafragmas), m3.masas_piso(pisos))
    # La planta es doblemente simétrica: cada periodo de traslación sale repetido (X e Y) y su masa en X se reparte entre los dos.
    en_x = {}
    for t, mx in zip(modos.periodos, modos.masa_efectiva[:, 0]):
        en_x[round(float(t), 9)] = en_x.get(round(float(t), 9), 0.0) + float(mx)
    en_x = sorted(((t, mx) for t, mx in en_x.items() if mx > 1e-7 * modos.masa_total), reverse=True)

    din = sys.modules["motor_dinamica"]
    v = din.edificio_contrato(din.SolicitudEdificioCortante(
        masas_kg=[m * 1000 for m in masas_t], rigideces_n_m=[4 * 12 * e * 1000 * i / h**3 for i in inercias],
        razon_amortiguamiento=0.05, nsr10=dict(aa=0.1, av=0.1, fa=1.6, fv=2.4, coef_importancia=1.0))).valor

    assert len(en_x) == len(v.modos) == n
    assert [t for t, _ in en_x] == pytest.approx([m.periodo_s for m in v.modos], rel=1e-7)
    assert [mx * 1000 for _, mx in en_x] == pytest.approx([m.masa_efectiva_kg for m in v.modos], rel=1e-6)


# ───────── #1242: Darcy-Weisbach de motor-fluidos contra motor-redes ─────────
def _tuberia(q, d, largo):
    t = _mod("motor_fluidos.tuberias")
    return t.resolver_tuberia(t.SolicitudTuberia(
        propiedades=dict(densidad_kg_m3=998.2, viscosidad_dinamica_pa_s=1.002e-3, fuente_propiedades="agua a 20 °C"),
        fluido_newtoniano=True, incognita="perdida", longitud_m=largo, rugosidad_m=1.5e-4, fuente_rugosidad="dato de prueba",
        caudal_m3_s=q, diametro_m=d, coeficiente_hazen_williams=130))


@pytest.mark.parametrize("q, d", [(0.02, 0.15), (0.12, 0.35)])
def test_perdida_de_darcy_contra_ariete_y_red(q, d):
    largo = 800.0
    r = _tuberia(q, d, largo)

    # Régimen permanente inicial del transitorio: misma f, otra implementación de la pérdida.
    a = _mod("motor_redes.ariete").simular_ariete(
        longitud_m=largo, diametro_m=d, celeridad_ms=1000.0, f_darcy=r.factor_friccion, caudal_m3s=q,
        carga_embalse_m=100.0, t_cierre_s=20.0, t_fin_s=0.1)
    assert 100.0 - a["carga_valvula_inicial_m"] == pytest.approx(r.perdida_friccion_m, rel=1e-3)

    # Con el C equivalente que informa motor-fluidos, la red de motor-redes debe perder la misma carga.
    red = _mod("motor_redes.gradiente").resolver_red(
        [dict(id="E", cota_m=0, demanda_m3s=0, carga_fija_m=100.0), dict(id="N", cota_m=0, demanda_m3s=q, carga_fija_m=None)],
        [dict(id="T", desde="E", hasta="N", longitud_m=largo, diametro_m=d, c_hw=r.c_hazen_williams_equivalente)])
    assert red["tramos"]["T"]["perdida_m"] == pytest.approx(r.perdida_friccion_m, rel=1e-6)
