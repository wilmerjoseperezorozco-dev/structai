"""Tests motor-estructural (InfraCortex) — IFC → topología → chequeo determinista NSR-10 Títulos A/B/C.

Mismo patrón que el resto de motores: cada aserción verifica contra el
valor real observado al correr el motor, no un número supuesto. Los
valores esperados se verificaron antes corriendo el pipeline completo
end-to-end vía TestClient contra /estructural/analizar-nudo e
/estructural/inspeccion-estribos.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import ifcopenshell
import ifcopenshell.api
import numpy as np
import pytest

from src.infracortex_core import InfracortexEngine
from src.load_engine import calcular_demanda_cortante_nudo, ZONA_SISMICA_ATLANTICO, CARGAS_GRAVEDAD_DEFAULT, _espectro, _sa, _eta_amortiguamiento, _factor_B_amortiguamiento
from src.vision_engine import InfracortexVisionSensor, DeteccionEstribo, ResultadoEspaciado



@pytest.fixture
def nudo_ifc_path(tmp_path):
    """Columna en el origen P(0,0,0), viga a 3 m de altura en Z."""
    model = ifcopenshell.api.run("project.create_file")
    ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="Infracortex_Test")
    ifcopenshell.api.run("unit.assign_unit", model)

    columna = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcColumn", name="Col")
    viga = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBeam", name="Viga")

    ifcopenshell.api.run("geometry.edit_object_placement", model, product=columna, matrix=np.eye(4))
    matriz_viga = np.eye(4)
    matriz_viga[2, 3] = 3.0
    ifcopenshell.api.run("geometry.edit_object_placement", model, product=viga, matrix=matriz_viga)

    ruta = tmp_path / "nudo_test.ifc"
    model.write(str(ruta))
    return str(ruta), columna.GlobalId, viga.GlobalId


# ── InfracortexEngine — topología del nudo ──────────────────────────────────

def test_extraer_topologia_nudo_retorna_tupla_de_tres(nudo_ifc_path):
    """BUG CORREGIDO: la versión original descartaba la rotación de la
    columna (get_local_placement calculado sin asignar) y retornaba solo
    2 valores — una función que por nombre extrae la topología del NUDO
    (viga + columna) en realidad ignoraba la columna por completo."""
    ruta, guid_col, guid_viga = nudo_ifc_path
    motor = InfracortexEngine(ruta)

    resultado = motor.extraer_topologia_nudo(guid_viga, guid_col)

    assert len(resultado) == 3
    rotacion_viga, rotacion_columna, posicion_nudo = resultado
    assert rotacion_viga.shape == (3, 3)
    assert rotacion_columna.shape == (3, 3)
    assert np.allclose(rotacion_viga, np.eye(3))
    assert np.allclose(rotacion_columna, np.eye(3))
    assert np.allclose(posicion_nudo, [0.0, 0.0, 3000.0])


def test_ensamblar_rigidez_local_produce_matriz_12x12_por_miembro(nudo_ifc_path):
    ruta, guid_col, guid_viga = nudo_ifc_path
    motor = InfracortexEngine(ruta)
    rot_viga, rot_columna, _ = motor.extraer_topologia_nudo(guid_viga, guid_col)

    T12_viga = motor.ensamblar_rigidez_local(rot_viga)
    T12_columna = motor.ensamblar_rigidez_local(rot_columna)

    assert T12_viga.shape == (12, 12)
    assert T12_columna.shape == (12, 12)


# ── load_engine — demanda sísmica/gravedad + chequeo NSR-10 ─────────────────

def test_calcular_demanda_cortante_nudo_valores_reales():
    """Valores verificados end-to-end (TestClient /estructural/analizar-nudo)."""
    resultado = calcular_demanda_cortante_nudo(
        CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0
    )

    assert resultado["T_seg"] == pytest.approx(0.3396, abs=1e-3)
    assert resultado["Sa"] == pytest.approx(0.45, abs=1e-3)
    assert resultado["Vs_basal_N"] / 1000 == pytest.approx(8.96, abs=0.01)
    assert resultado["Vu_gravedad_N"] / 1000 == pytest.approx(43.04, abs=0.01)
    assert resultado["Vu_sismo_N"] / 1000 == pytest.approx(47.20, abs=0.01)
    assert resultado["combinacion_governa"] == "1.2D+1.0E+1.0L"
    # El caso sísmico gobierna sobre el de solo gravedad — Vu_diseno debe ser el máximo
    assert resultado["Vu_diseno_N"] == max(resultado["Vu_gravedad_N"], resultado["Vu_sismo_N"])


def test_chequeo_viejo_del_nudo_ya_no_existe_418():
    """#418 F3c: chequeo_nsr10_nudo (φ 0,75 con Vc + Vs de C.11) se retiró; el nudo se verifica con C.21.7 en nudo_c217."""
    import src.load_engine as le
    assert not hasattr(le, "chequeo_nsr10_nudo")


def test_espectro_nsr10_A_2_6_valores_oficiales():
    """Regresión (2026-09-30): la version anterior de _espectro()/_sa()
    usaba la convencion ASCE7/IBC (Ts=SD1/SDS con SD1=Av*Fv*I) en vez de
    las ecuaciones oficiales NSR-10 A.2.6 -- daba TC=0.40*Av*Fv/(Aa*Fa)
    en vez del 0.48 real (A.2.6-2) y omitia el factor 1.2 de la ecuacion
    A.2.6-1, subestimando Sa hasta ~17% para T>TC. El caso de 3 pisos ya
    cubierto en test_calcular_demanda_cortante_nudo_valores_reales cae
    en la meseta (T=0.3396 < TC=0.96) y NUNCA ejercito el bug -- por eso
    quedo invisible. Este test cubre las 3 ramas reales con la zona
    sismica del Atlantico ya usada en el resto del archivo."""
    esp = _espectro(ZONA_SISMICA_ATLANTICO)

    assert esp["SDS"] == pytest.approx(0.45, abs=1e-4)
    assert esp["SD1"] == pytest.approx(0.432, abs=1e-4)   # 1.2*Av*Fv*I -- antes 0.36 (sin el 1.2)
    assert esp["Ts"] == pytest.approx(0.96, abs=1e-4)     # TC real -- antes 0.80
    assert esp["TL"] == pytest.approx(4.32, abs=1e-4)     # ausente antes

    # Meseta (T <= TC)
    assert _sa(0.3396, esp) == pytest.approx(0.45, abs=1e-4)
    assert _sa(0.96, esp) == pytest.approx(0.45, abs=1e-4)
    # Rama descendente 1.2*Av*Fv*I/T (TC < T <= TL) -- la que tenia el bug del 20%
    assert _sa(2.0, esp) == pytest.approx(0.216, abs=1e-4)
    # Rama de periodo largo 1.2*Av*Fv*I*TL/T^2 (T > TL) -- antes inexistente
    assert _sa(5.0, esp) == pytest.approx(0.07465, abs=1e-4)


def test_eta_amortiguamiento_default_5pct_es_exactamente_1() -> None:
    """Issue #75 -- con xi_pct=5.0 (NSR-10 estándar, sin aislamiento) el
    factor de Eurocódigo 8 debe dar EXACTAMENTE 1.0, no solo aproximado
    -- si diera 0.9999999 por ruido de punto flotante, cada cálculo
    default (99% de los usuarios, que nunca tocan este parámetro)
    quedaría contaminado por un factor que no debería existir."""
    assert _eta_amortiguamiento(5.0) == 1.0


def test_eta_amortiguamiento_valores_publicados() -> None:
    """eta = max(sqrt(10/(5+xi)), 0.55), EN 1998-1 §3.2.2.2. xi=20% es el
    valor de referencia citado en la literatura de aislamiento sísmico
    (amortiguamiento efectivo típico de un sistema de aislamiento de
    base) -- eta=0.632 calculado a mano: sqrt(10/25)=sqrt(0.4)=0.6325.
    xi=30% ejercita el piso de 0.55 (sqrt(10/35)=0.5345 < 0.55, se
    clampa) -- caso real de disipadores de alto amortiguamiento."""
    assert _eta_amortiguamiento(20.0) == pytest.approx(0.6325, abs=1e-4)
    assert _eta_amortiguamiento(30.0) == pytest.approx(0.55, abs=1e-4)  # clamp del piso


def test_sa_con_xi_pct_distinto_de_5_escala_las_3_ramas() -> None:
    """Issue #75 -- extensión NO normativa: con xi_pct=20 cada rama del
    espectro debe escalarse por el mismo eta=0.6325 verificado arriba,
    sobre los valores oficiales ya cubiertos en
    test_espectro_nsr10_A_2_6_valores_oficiales."""
    esp = _espectro(ZONA_SISMICA_ATLANTICO)
    eta = _eta_amortiguamiento(20.0)

    assert _sa(0.3396, esp, xi_pct=20.0) == pytest.approx(eta * 0.45, abs=1e-4)
    assert _sa(2.0, esp, xi_pct=20.0) == pytest.approx(eta * 0.216, abs=1e-4)
    assert _sa(5.0, esp, xi_pct=20.0) == pytest.approx(eta * 0.07465, abs=1e-4)
    # Default sin pasar xi_pct sigue siendo el comportamiento NSR-10 puro
    assert _sa(0.3396, esp) == pytest.approx(0.45, abs=1e-4)


def test_calcular_demanda_cortante_nudo_xi_pct_default_no_cambia_resultado() -> None:
    """Regresión de cero-cambio: llamar sin xi_pct debe dar exactamente
    los mismos valores que antes de que existiera el parámetro (mismos
    números que test_calcular_demanda_cortante_nudo_valores_reales)."""
    resultado = calcular_demanda_cortante_nudo(
        CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0
    )
    assert resultado["xi_pct"] == 5.0
    assert resultado["eta_amortiguamiento"] == 1.0
    assert resultado["Sa"] == pytest.approx(0.45, abs=1e-3)


def test_factor_B_amortiguamiento_valores_exactos_tabla_N5() -> None:
    """Issue #77 -- Tabla N°5 de la NTE E.031 de Perú (DS-030-2019-VIVIENDA),
    misma familia normativa que ASCE 7-05/FEMA 450 (los documentos que
    NSR-10 A.3.8.1 exige textualmente). Los 6 puntos exactos de la
    tabla, sin interpolar."""
    assert _factor_B_amortiguamiento(2.0) == pytest.approx(0.8, abs=1e-9)
    assert _factor_B_amortiguamiento(5.0) == pytest.approx(1.0, abs=1e-9)
    assert _factor_B_amortiguamiento(10.0) == pytest.approx(1.2, abs=1e-9)
    assert _factor_B_amortiguamiento(20.0) == pytest.approx(1.5, abs=1e-9)
    assert _factor_B_amortiguamiento(30.0) == pytest.approx(1.7, abs=1e-9)
    assert _factor_B_amortiguamiento(40.0) == pytest.approx(1.9, abs=1e-9)


def test_factor_B_amortiguamiento_interpolacion_lineal() -> None:
    """La propia Tabla N°5 exige interpolación lineal entre puntos --
    xi=15 está a medio camino entre (10, 1.2) y (20, 1.5) -> B=1.35
    calculado a mano; xi=25 a medio camino entre (20,1.5) y (30,1.7) ->
    B=1.6."""
    assert _factor_B_amortiguamiento(15.0) == pytest.approx(1.35, abs=1e-9)
    assert _factor_B_amortiguamiento(25.0) == pytest.approx(1.6, abs=1e-9)


def test_factor_B_amortiguamiento_clampea_fuera_de_tabla() -> None:
    """La norma no define valores fuera de [2%, 40%] -- se clampea al
    extremo más cercano en vez de extrapolar (xi=1 -> igual que xi=2;
    xi=60 -> igual que xi=40)."""
    assert _factor_B_amortiguamiento(1.0) == pytest.approx(0.8, abs=1e-9)
    assert _factor_B_amortiguamiento(60.0) == pytest.approx(1.9, abs=1e-9)


def test_sa_metodo_asce_fema_divide_en_vez_de_multiplicar() -> None:
    """Issue #77 -- a diferencia de eta (multiplica), el factor B de
    ASCE 7-05/FEMA 450 DIVIDE a Sa (convención real de la tabla: B es la
    razón Sa_5%/Sa_efectivo). Con xi_pct=20 el divisor es 1.5 -- Sa debe
    quedar en 1/1.5 de su valor NSR-10 puro, sobre los mismos valores ya
    verificados en test_espectro_nsr10_A_2_6_valores_oficiales."""
    esp = _espectro(ZONA_SISMICA_ATLANTICO)
    assert _sa(0.3396, esp, xi_pct=20.0, metodo_amortiguamiento="asce_fema") == pytest.approx(0.45 / 1.5, abs=1e-4)
    assert _sa(2.0, esp, xi_pct=20.0, metodo_amortiguamiento="asce_fema") == pytest.approx(0.216 / 1.5, abs=1e-4)
    # Default (sin especificar metodo) sigue siendo Eurocodigo, comportamiento de #75 intacto
    eta20 = _eta_amortiguamiento(20.0)
    assert _sa(0.3396, esp, xi_pct=20.0) == pytest.approx(eta20 * 0.45, abs=1e-4)


def test_sa_metodo_asce_fema_default_5pct_no_cambia_resultado() -> None:
    """Con xi_pct=5.0 (default), 'asce_fema' y 'eurocodigo' deben dar
    EXACTAMENTE el mismo resultado que el NSR-10 puro -- B(5.0)=1.0
    igual que eta(5.0)=1.0, cero regresión en ambos métodos."""
    esp = _espectro(ZONA_SISMICA_ATLANTICO)
    sa_puro = _sa(0.3396, esp)
    assert _sa(0.3396, esp, xi_pct=5.0, metodo_amortiguamiento="asce_fema") == pytest.approx(sa_puro, abs=1e-9)
    assert _sa(0.3396, esp, xi_pct=5.0, metodo_amortiguamiento="eurocodigo") == pytest.approx(sa_puro, abs=1e-9)


def test_calcular_demanda_cortante_nudo_expone_ambos_metodos() -> None:
    """El resultado siempre trae eta y factor_B informativos (issue #75
    y #77), más metodo_amortiguamiento indicando cuál se aplicó
    realmente a Sa."""
    resultado = calcular_demanda_cortante_nudo(
        CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0,
        xi_pct=20.0, metodo_amortiguamiento="asce_fema",
    )
    assert resultado["metodo_amortiguamiento"] == "asce_fema"
    assert resultado["factor_B_amortiguamiento"] == pytest.approx(1.5, abs=1e-9)
    assert resultado["eta_amortiguamiento"] == pytest.approx(_eta_amortiguamiento(20.0), abs=1e-9)


# ── vision_engine — inspección de estribos ───────────────────────────────────

def test_inspeccion_estribos_detecta_seis_y_marca_dos_fallas():
    """Mismo layout verificado end-to-end: separaciones 70/70/80/110/70mm,
    s_max=75mm → 2 fallas (80 y 110), 3 OK."""
    imagen = np.full((500, 600, 3), 45, dtype=np.uint8)
    posiciones_px = [60, 130, 200, 280, 390, 460]

    sensor = InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0)
    detecciones, separaciones = sensor.analizar(imagen, posiciones_px)

    assert len(detecciones) == 6
    assert len(separaciones) == 5
    obtenidas = [s.separacion_mm for s in separaciones]
    assert obtenidas == pytest.approx([70.0, 70.0, 80.0, 110.0, 70.0])

    fallos = [s for s in separaciones if not s.cumple_nsr10]
    assert len(fallos) == 2
    assert {round(f.separacion_mm) for f in fallos} == {80, 110}


def test_calcular_separaciones_ordena_por_y_no_por_orden_de_llegada():
    sensor = InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0)
    detecciones_desordenadas = [
        DeteccionEstribo(id=0, y_centro_px=200.0, x1_px=0, x2_px=100, confianza=0.9),
        DeteccionEstribo(id=1, y_centro_px=60.0, x1_px=0, x2_px=100, confianza=0.9),
        DeteccionEstribo(id=2, y_centro_px=130.0, x1_px=0, x2_px=100, confianza=0.9),
    ]

    resultados = sensor.calcular_separaciones(detecciones_desordenadas)

    assert [r.separacion_mm for r in resultados] == pytest.approx([70.0, 70.0])


def test_l2c07_t0_a_mano_ecuacion_a266():
    # L2c-07 (#559): T0 = 0,1·Av·Fv/(Aa·Fa) (A.2.6-6, pág. 70). Atlántico: Aa·Fa = 0,45/2,5 = 0,18; Av·Fv = 0,432/1,2 = 0,36.
    # T0 = 0,1·0,36/0,18 = 0,20 s (el código invertido daba 0,05 s).
    assert _espectro(ZONA_SISMICA_ATLANTICO)["T0"] == pytest.approx(0.20, abs=1e-9)


def test_l2c05_un_piso_sin_viva_gobierna_14d_a_mano():
    # L2c-05 (#559), B.2.4-1 (pág. 225). CM = (4,80 + 1,50)·4,00·1000 = 25 200 N → 1,4D = 35 280 N,
    # mayor que 1,2D + 1,0E = 30 240 + Ve (Ve ≈ 2 268 N) = 32 508 N.
    cargas = {**CARGAS_GRAVEDAD_DEFAULT, "numero_pisos": 1, "carga_viva_piso": 0.0}
    r = calcular_demanda_cortante_nudo(cargas, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0)
    assert r["CM_N"] == pytest.approx(25200.0)
    assert r["Vu_14D_N"] == pytest.approx(35280.0)
    assert r["Vu_sismo_N"] == pytest.approx(32508.0, abs=1.0)
    assert r["combinacion_governa"] == "1.4D" and r["Vu_diseno_N"] == pytest.approx(35280.0)


@pytest.mark.parametrize("campo, valor", [("tributaria_viga", -1.0), ("tributaria_viga", 0.0), ("tributaria_viga", float("nan")),
                                          ("tributaria_viga", float("inf")), ("carga_viva_piso", -2.0),
                                          ("peso_propio_losa", float("nan")), ("numero_pisos", 0)])
def test_l2c06_cargas_invalidas_fallan_nombrando_el_campo(campo, valor):
    with pytest.raises(ValueError, match=campo):
        calcular_demanda_cortante_nudo({**CARGAS_GRAVEDAD_DEFAULT, campo: valor}, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0)


# ── #746: exponente k de A.4.3.2 ──────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("T,k", [(0.3, 1.0), (0.5, 1.0), (0.51, 1.005), (1.0, 1.25), (2.5, 2.0), (2.51, 2.0), (4.0, 2.0)])
def test_exponente_k_por_tramos_a432(T, k):
    from src.load_engine import exponente_k_a432
    assert exponente_k_a432(T) == pytest.approx(k)


def test_exponente_k_rechaza_periodo_invalido():
    from src.load_engine import exponente_k_a432
    for T in (0.0, -1.0, float("nan")):
        with pytest.raises(ValueError):
            exponente_k_a432(T)


def test_reparto_con_k_suma_el_basal_y_coincide_con_a433():
    from src.load_engine import exponente_k_a432
    # Ec. A.4.3-3 a mano: 4 pisos iguales de 3 m, T = 1,5 s → k = 1,5
    k = exponente_k_a432(1.5)
    h = [3.0, 6.0, 9.0, 12.0]
    cvx = [x ** k / sum(y ** k for y in h) for x in h]
    assert sum(cvx) == pytest.approx(1.0) and all(c >= 0 for c in cvx)
    assert cvx[-1] > 4 / 10                     # con k = 1 el último piso tomaría 12/30 = 0,40


@pytest.mark.parametrize("extra", [dict(xi_pct=-5.0), dict(xi_pct=0.0), dict(xi_pct=float("nan")), dict(xi_pct=150.0),
                                   dict(metodo_amortiguamiento="asce-fema")])
def test_amortiguamiento_invalido_se_rechaza_794(extra):
    with pytest.raises(ValueError, match="amortiguamiento"):
        calcular_demanda_cortante_nudo(CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, **extra)
