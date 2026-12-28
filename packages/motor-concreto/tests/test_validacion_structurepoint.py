"""Validación contra ejemplos públicos resueltos de StructurePoint (#458).

Solo se usan datos de entrada y resultados numéricos, con la cita; los PDF no están en el repo. Transcripción
preregistrada en el issue #458 antes de correr el motor (comentario 7389822447). Tolerancia: 2 % en resistencias y
momentos. Unidades del ejemplo convertidas: 1 in = 25,4 mm; 1 kip = 4,44822 kN; 1 ft·kip = 1,35582 kN·m.

A. "Biaxial Bending Interaction Diagrams for Rectangular Reinforced Concrete Column Design (ACI 318-19)",
   StructurePoint, 2022, Tablas 1 y 2 (basado en Pincheira et al., ej. 10.20.1).
B. "Manual Design Procedure for Columns and Walls with Biaxial Bending (ACI 318-11/14/19)", StructurePoint, 2022,
   págs. 8–9 y 21 (basado en PCA Notes, ej. 7.8).
C. "Two-Way Flat Plate Concrete Floor System Analysis and Design (ACI 318-14)", StructurePoint, 2025, Tablas 1–4 y
   sección 5.2 (basado en PCA Notes, ej. 20.1).
D. "One-Way Slab Analysis and Design (ACI 318-14)", StructurePoint, 2025-10-07, págs. 4–12, Tablas 1–3 (basado en
   Wight, Reinforced Concrete Mechanics and Design, 7.ª ed., ej. 5-7). Preregistro en #458, comentario 7394241360.
E. "Simply Supported Reinforced Concrete Beam Analysis and Design (ACI 318-14)", StructurePoint (spBeam), págs. 3–10
   y Tablas 2–3. Preregistro en #458, comentario 7394311311.
F. "Reinforced Concrete Square Spread Footing Analysis and Design (ACI 318-14)", StructurePoint (spMats), págs. 3–9 y
   Tabla 1 (basado en Wight, 7.ª ed., ej. 15-2). Preregistro en #458, comentario 7394354171.
"""
import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from scipy.optimize import brentq

from src import columna_biaxial as cb
from src import viga
from src import zapata
from src.losa_dos_direcciones import SolicitudLosaDosDirecciones, losa_dos_direcciones
from src.losa_maciza import SolicitudLosaUnaDireccion, losa_una_direccion, separacion_fisuracion_mm
from src.losa_maciza import GAMMA_CONCRETO_KN_M3

IN, FT, KIP, FTK, PSI, PSF = 25.4, 0.3048, 4.44822, 1.35582, 0.006895, 0.04788
FY_60 = 60_000 * PSI


def _rel(a, b):
    return a / b - 1


# ---------------------------------------------------------------- A. columna rectangular 16 × 20 in, 10 #8
def _seccion_a():
    s = cb.SolicitudColumnaBiaxial(
        b_mm=16 * IN, h_mm=20 * IN, barras_cara_b=3, barras_cara_h=4, barra="8", estribo="3",
        recubrimiento_mm=2.5 * IN - viga.DIAMETRO_MM["3"] - viga.DIAMETRO_MM["8"] / 2,   # centros a 2,5 in
        fc_mpa=6000 * PSI, fy_mpa=FY_60, combinaciones=[{"pu_kn": 1.0, "mux_kn_m": 0.0, "muy_kn_m": 0.0}])
    return cb.Seccion(s)


def test_a_columna_rectangular_biaxial():
    """φPn = 283,72 kip con Mnx/Mny = 1,60: ejemplo φMnx = 214,29 y φMny = 133,83 ft·kip (φ = 0,667)."""
    _, _, mx, my, _, phi, _ = cb.capacidad_en_direccion(_seccion_a(), 283.72 * KIP, math.atan2(1.6, 1.0))
    assert abs(_rel(mx / FTK, 214.29)) <= 0.02 and abs(_rel(my / FTK, 133.83)) <= 0.02
    # Medido: +0,37 % y +0,44 %. Antes de #457 eran +1,20 % y +1,28 %: el motor usaba εt = 0,002 como límite de
    # compresión controlada y el ejemplo εty = fy/Es (0,00207), φ = 0,676 frente a 0,667. Con εy de C.10.3.3 el motor
    # da φ = 0,6696; sin φ, Mn queda a −0,03 % y +0,05 % del ejemplo (321,28 y 200,64 ft·kip).
    assert abs(_rel(mx / FTK, 214.29)) <= 0.006 and abs(_rel(my / FTK, 133.83)) <= 0.006
    assert abs(_rel(mx / phi / FTK, 321.28)) <= 0.003 and abs(_rel(my / phi / FTK, 200.64)) <= 0.003
    assert phi == pytest.approx(0.667, abs=3e-3)


# ---------------------------------------------------------------- B. columna cuadrada 24 × 24 in, 4 #11
@pytest.fixture
def seccion_b():
    """Por la API normal desde #460 (#11 en la Tabla C.3.5.3-2). Estribo #4 por C.7.10.5.1; el ejemplo da los centros
    de las barras a 2 in del borde, así que la geometría es la misma con cualquier estribo."""
    s = cb.SolicitudColumnaBiaxial(
        b_mm=24 * IN, h_mm=24 * IN, barras_cara_b=2, barras_cara_h=2, barra="11", estribo="4",
        recubrimiento_mm=2.0 * IN - viga.DIAMETRO_MM["4"] - viga.DIAMETRO_MM["11"] / 2, fc_mpa=5000 * PSI, fy_mpa=FY_60,
        combinaciones=[{"pu_kn": 1.0, "mux_kn_m": 0.0, "muy_kn_m": 0.0}], comparar_bresler=True)
    return cb.Seccion(s)


def test_b_punto_exacto(seccion_b):
    """Ejemplo: Po = 2796 kip; a Pn = 1846 kip (φ = 0,65) Mnx = 608 y Mny = 245,4 ft·kip."""
    assert abs(_rel(seccion_b.po / KIP, 2796)) <= 0.002
    _, _, mx, my, _, phi, _ = cb.capacidad_en_direccion(seccion_b, 1200 * KIP, math.atan2(608, 245.4))
    assert phi == pytest.approx(0.65)
    assert abs(_rel(mx / FTK, 0.65 * 608)) <= 0.002 and abs(_rel(my / FTK, 0.65 * 245.4)) <= 0.002   # medido −0,04 %


def test_b_bresler_depende_de_como_se_lee_pox(seccion_b):
    """Ejemplo: Pox = 2241 y Poy = 2579,5 kip leídos a MOMENTO fijo (461,5 y 192,3 ft·kip) → Pn = 2100 kip.

    El motor sigue a Bresler (1960): Pox y Poy a EXCENTRICIDAD fija (ey = Mux/Pu, ex = Muy/Pu), que da φPn menor
    (−6,8 %, del lado seguro). Con la lectura del ejemplo, la física del motor da los mismos números (≤ 0,02 %).
    """
    pu, mux, muy = 1200 * KIP, 300 * FTK, 125 * FTK
    pb, _ = cb.bresler(seccion_b, pu, mux, muy, 0.80 * 0.65 * seccion_b.po)
    assert pb / KIP == pytest.approx(1271.7, rel=2e-3)          # 0,65·1956: el valor del motor, conservador
    assert _rel(pb / KIP, 0.65 * 2100) == pytest.approx(-0.068, abs=2e-3)

    def pn_a_momento(theta, m_nominal_ftk):
        indice = 1 if theta else 2
        f = lambda p: abs(seccion_b.punto_contorno(theta, p)[indice]) - 0.65 * m_nominal_ftk * FTK
        return brentq(f, 0.65 * 1500 * KIP, 0.999 * 0.65 * seccion_b.po) / 0.65 / KIP

    pox, poy = pn_a_momento(math.pi / 2, 461.5), pn_a_momento(0.0, 192.3)
    pn = 1 / (1 / pox + 1 / poy - 1 / (seccion_b.po / KIP))
    assert abs(_rel(pox, 2241)) <= 0.002 and abs(_rel(poy, 2579.5)) <= 0.002 and abs(_rel(pn, 2100)) <= 0.002


# ---------------------------------------------------------------- C. placa plana 18 × 14 ft, h = 7 in
def _placa(gamma_f_unitario_en_bordes=True):
    # El ejemplo usa 150 pcf (87,5 psf); el motor 23,52 kN/m³: la carga adicional absorbe la diferencia para que la
    # carga muerta total sea la misma (107,5 psf) y qu = 193 psf.
    pp_ejemplo, pp_motor = 87.5 * PSF, GAMMA_CONCRETO_KN_M3 * 7 * IN / 1000
    s = SolicitudLosaDosDirecciones(
        luces_x_m=[14 * FT] * 4, luces_y_m=[18 * FT] * 3, columna_c1_mm=16 * IN, columna_c2_mm=16 * IN,
        espesor_mm=7 * IN, carga_muerta_adicional_kn_m2=20 * PSF + pp_ejemplo - pp_motor, carga_viva_kn_m2=40 * PSF,
        fc_mpa=4000 * PSI, fy_mpa=FY_60, recubrimiento_mm=0.75 * IN, barra="4",
        gamma_f_unitario_en_bordes=gamma_f_unitario_en_bordes)
    return losa_dos_direcciones(s).valor


def test_c_momentos_del_metodo_directo():
    v = _placa()
    assert v.wu_kn_m2 / PSF == pytest.approx(193.0, rel=1e-3)
    p = next(p for p in v.porticos if p.direccion == "Y" and p.eje == 3)
    assert abs(_rel(p.vanos[0].mo_kn_m / FTK, 93.82)) <= 0.02
    ejemplo = {("apoyo 1", "columna"): 24.39, ("vano 1", "columna"): 29.27, ("vano 1", "central"): 19.52,
               ("apoyo 2", "columna"): 49.25, ("apoyo 2", "central"): 16.42, ("vano 2", "columna"): 19.70,
               ("vano 2", "central"): 13.14}
    vistos = set()
    for sc in p.secciones:
        clave = (sc.ubicacion.split(",")[0].split(" (")[0], sc.franja)
        m = sc.mu_total_kn_m * sc.fraccion_franja / FTK
        if clave == ("apoyo 1", "central"):
            assert m == 0.0
        if clave in ejemplo:
            assert abs(_rel(m, ejemplo[clave])) <= 0.02, (clave, m)    # medido ≤ 0,04 %
            vistos.add(clave)
    assert vistos == set(ejemplo)


def test_c_punzonamiento_geometria_y_gamma_v():
    """bo, b1 × b2 y Jc idénticos; γv = 0,383 (borde), 0,40 (interior y esquina) con γf de C.13-1, como el ejemplo."""
    v = _placa(gamma_f_unitario_en_bordes=False)
    por_tipo = {pz.tipo: pz for pz in v.punzonamiento if (pz.eje_x, pz.eje_y) in [(3, 1), (3, 2), (1, 1)]}
    borde, interior, esquina = por_tipo["borde"], por_tipo["interior"], por_tipo["esquina"]
    for pz, bo, jc in [(borde, 59.5, 14_109), (interior, 87.0, 40_131), (esquina, 37.75, 8_354)]:
        assert pz.d_mm / IN == pytest.approx(5.75, abs=1e-3)
        assert abs(_rel(pz.bo_mm / IN, bo)) <= 0.002
        assert abs(_rel(min(pz.jc_x_mm4, pz.jc_y_mm4) / IN ** 4, jc)) <= 0.002
    assert borde.gamma_v_y == pytest.approx(0.383, abs=1e-3)
    assert interior.gamma_v_x == pytest.approx(0.40, abs=1e-3) and esquina.gamma_v_x == pytest.approx(0.40, abs=1e-3)
    # φvc: NSR 0,33√f'c frente a ACI 4√f'c psi (0,332√f'c): el motor queda 0,65 % abajo, como se predijo
    assert _rel(interior.phi_vc_mpa / PSI, 189.74) == pytest.approx(-0.0065, abs=1e-3)


def test_c_momento_de_columna_interior_discrepa_del_ejemplo():
    """NO coincide, a propósito: motor 8,71 ft·kip frente a 17,75 del ejemplo (C.13-7 / ACI 8.10.7.2).

    Por qué difiere: el ejemplo de StructurePoint toma ℓ'2 = 18 ft y ℓ'n = 12,67 ft, es decir, las luces de la
    dirección perpendicular al pórtico que analiza. El motor aplica C.13-7 con las dos luces contiguas a la columna
    EN LA MISMA DIRECCIÓN del momento (ℓn y ℓ'n a cada lado, ℓ2 y ℓ'2 transversales), como lo describen el comentario
    ACI R8.10.7.2 y la NSR-10 C.13.6.9.2. Aquí esas dos luces son iguales, la diferencia de carga solo viene de la
    carga viva sin factor de un lado: 0,07·0,5·qLu·ℓ2·ℓn².

    Decisión (Wilmer, 2026-12-03, #458): se mantiene la lógica del motor por ser la interpretación fiel de la norma;
    la lectura del ejemplo no se adopta. Se deja fijado el valor del motor y la discrepancia queda documentada.
    """
    v = _placa()
    interior = next(pz for pz in v.punzonamiento if (pz.eje_x, pz.eje_y) == (3, 2))
    m = max(interior.mu_x_kn_m, interior.mu_y_kn_m) / FTK
    assert m == pytest.approx(0.07 * 0.5 * 64 * 14 * (18 - 16 / 12) ** 2 / 1000, rel=2e-3)
    assert _rel(m, 17.75) < -0.5


# ---------------------------------------------------------------- D. losa en una dirección, 8 vanos de 15 ft, h = 7 in
def _losa_1d(fy_mpa=FY_60):
    s = SolicitudLosaUnaDireccion(
        luces_libres_m=[13.08 * FT] + [13.83 * FT] * 6 + [13.08 * FT], apoyo_extremo="viga_borde", ancho_apoyos_mm=14 * IN,
        espesor_mm=7 * IN, carga_muerta_adicional_kn_m2=20 * PSF + 87.5 * PSF - GAMMA_CONCRETO_KN_M3 * 7 * IN / 1000,
        carga_viva_kn_m2=80 * PSF, fc_mpa=4000 * PSI, fy_mpa=fy_mpa, recubrimiento_mm=0.75 * IN, barra="4")
    return losa_una_direccion(s).valor


M_PIE, A_PIE, V_PIE = FTK / FT, 645.16 / FT, KIP / FT      # kN·m/m, mm²/m y kN/m por unidad «por pie de ancho»


def test_d_losa_una_direccion_momentos_y_acero():
    v = _losa_1d()
    assert v.wu_kn_m2 / PSF == pytest.approx(257.0, rel=1e-3)
    por = {sc.ubicacion: sc for sc in v.secciones}
    ejemplo = {"apoyo 1 (exterior), negativo": (1.83, 0.068), "vano 1, positivo": (3.14, 0.118),
               "apoyo 2 (interior), negativo": (4.65, 0.176), "vano 2, positivo": (3.07, 0.115),
               "apoyo 3 (interior), negativo": (4.47, 0.169)}
    for ubic, (mu, as_req) in ejemplo.items():
        sc = por[ubic]
        assert abs(_rel(sc.mu_kn_m_por_m / M_PIE, mu)) <= 0.02, (ubic, sc.mu_kn_m_por_m / M_PIE)          # medido ≤ 0,1 %
        assert abs(_rel(sc.as_requerida_mm2_m / A_PIE, as_req)) <= 0.02, (ubic, sc.as_requerida_mm2_m / A_PIE)  # ≤ 0,6 %


def test_d_losa_una_direccion_cortante_y_fisuracion():
    v = _losa_1d()
    vu = max(v.cortantes, key=lambda c: c.vu_kn_por_m)
    assert abs(_rel(vu.vu_kn_por_m / V_PIE, 1.93)) <= 0.02                     # 1,15·wu·ℓn/2, medido +0,15 %
    # φVc: NSR 0,17√f'c (C.11-3) frente a ACI 2√f'c psi = 0,166√f'c: +2,4 %, predicho en el preregistro
    assert _rel(vu.phi_vc_kn_por_m / V_PIE, 6.83) == pytest.approx(0.024, abs=2e-3)
    assert abs(_rel(separacion_fisuracion_mm(FY_60, 0.75 * IN) / IN, 12.0)) <= 0.02   # C.10.6.4, medido −0,07 %


def test_d_losa_una_direccion_acero_minimo_difiere_por_grado():
    """C.7.12.2.1 da 0,0020 para fy < 420 (60 ksi = 413,7 MPa) frente a 0,0018 de la ACI: +11 %, predicho. Con 420, igual."""
    assert _rel(_losa_1d().secciones[0].as_minima_mm2_m / A_PIE, 0.151) == pytest.approx(0.0020 / 0.0018 - 1, abs=0.01)
    assert abs(_rel(_losa_1d(420.0).secciones[0].as_minima_mm2_m / A_PIE, 0.151)) <= 0.002


# ---------------------------------------------------------------- E. viga simplemente apoyada 12 × 20 in, 3 #9
KLF = KIP / FT


def _viga_e():
    b, h = 12 * IN, 20 * IN
    s = viga.Seccion(b=b, h=h, barras_n=3, barras_dia="9", estribo_dia="3", estribo_s=8.3 * IN, recubrimiento=1.5 * IN)
    m = viga.Materiales(fc=4350 * PSI, fy=FY_60, fyt=FY_60)
    # El ejemplo desprecia el peso propio: D total = 0,82 kip/ft (se descuenta el que suma el motor).
    c = viga.Cargas(muerta=0.82 * KLF - viga.peso_propio_kn_m(b, h), viva=1.0 * KLF, luz_m=25 * FT)
    r = viga.verificar(s, m, c)
    return s, m, r, {x.nombre.split(" ")[0] + x.nombre.split(" ")[1]: x for x in r.verificaciones}


def test_e_viga_demandas_y_flexion():
    """wu 2,584 kip/ft, Mu 201,88 ft·kip, Vu a d 28,52 kip, d 17,56 in, As requerida 2,872 in² (medido ≤ 0,01 %)."""
    s, m, r, _ = _viga_e()
    assert r.cumple
    assert abs(_rel(s.d / IN, 17.56)) <= 0.005
    assert abs(_rel(r.wu / KLF, 2.584)) <= 0.005
    assert abs(_rel(r.Mu / FTK, 201.88)) <= 0.005
    assert abs(_rel(r.Vu / KIP, 28.52)) <= 0.005
    # As requerida: se invierte momento_nominal del motor (φMn(As) = Mu), sin fórmula propia.
    as_req = brentq(lambda a: viga.momento_nominal(SimpleNamespace(As=a, b=s.b, d=s.d), m)[0] - r.Mu, 100, 5000)
    assert abs(_rel(as_req / IN**2, 2.872)) <= 0.005


def test_e_viga_limites_por_norma():
    """Diferencias preregistradas por constantes NSR-10 frente a ACI 318-14 (medido):
    φVn +1,13 % (Vc 0,17 frente a 0,166·√f'c), As mín +1,59 % (1,4/fy frente a 200 psi/fy),
    (Av/s) mín +1,53 % (0,35 frente a 50 psi), Vs máx −0,64 % (0,66 frente a 8√f'c psi). s máx y h mín coinciden."""
    s, m, _, v = _viga_e()
    phi_vn = v["Cortanteφ(Vc+Vs)"].capacidad / KIP
    assert abs(_rel(phi_vn, 41.79)) <= 0.02 and _rel(phi_vn, 41.79) == pytest.approx(0.0113, abs=0.002)
    as_min = v["As≥"].demanda / IN**2
    assert abs(_rel(as_min, 0.702)) <= 0.02 and _rel(as_min, 0.702) == pytest.approx(0.0159, abs=0.002)
    av_s = v["Av≥"].demanda / IN**2 / (s.estribo_s / IN)
    assert abs(_rel(av_s, 0.0100)) <= 0.02 and _rel(av_s, 0.0100) == pytest.approx(0.0153, abs=0.002)
    vs_max = v["Vs≤"].capacidad / KIP
    assert abs(_rel(vs_max, 111.19)) <= 0.02 and _rel(vs_max, 111.19) == pytest.approx(-0.0064, abs=0.002)
    assert abs(_rel(v["Separaciónde"].capacidad / IN, 8.78)) <= 0.002
    # h mín: ACI tabula para 60 ksi = 413,7 MPa; la NSR-10 tabula para 420 MPa y multiplica por (0,4 + fy/700) cuando
    # fy ≠ 420 (#559 lote 2b, V-02). Con 413,7 MPa el factor es 0,991: la diferencia (−0,9 %) es de la base de la tabla.
    f = viga.factor_fy_altura_minima(m.fy)
    assert f == pytest.approx(0.991, abs=0.001)
    assert abs(_rel(v["Alturamínima"].demanda / IN / f, 18.75)) <= 0.002


# ---------------------------------------------------------------- F. zapata cuadrada 11,17 ft, h = 32 in
def _zapata_f(fy_mpa=FY_60):
    lado = 11.17 * FT
    z = zapata.verificar(
        lado, lado, 32 * IN, 18 * IN, 18 * IN, zapata.CargasZapata(P_serv=670 * KIP, P_u=912 * KIP),
        zapata.Suelo(q_adm_kpa=1e4, profundidad_desplante_m=32 * IN / 1000), viga.Materiales(fc=3000 * PSI, fy=fy_mpa),
        recubrimiento_mm=82.05)   # d promedio = 28 in como el ejemplo (el motor: d_x = 28,38 in, d_y = 27,62 in)
    return z, {v.nombre: v for v in z.verificaciones}


def test_f_zapata_punzonamiento_y_cortante():
    """vu 156 psi y φvc 164 psi (medido +0,1 % y −0,5 %: 0,33 frente a 4√f'c psi); dirección y: Vu 204 kips (+1,4 %,
    sección a d_y = 27,62 in) y φVc 308 kips (+1,1 %: +2,4 % de 0,17 frente a 0,166 y −1,3 % de d_y)."""
    z, v = _zapata_f()
    assert z.cumple
    bo_d = 4 * (18 + 28) * 28 * IN**2
    p = v["Punzonamiento"]
    assert abs(_rel(p.demanda * 1e3 / bo_d / PSI, 156)) <= 0.02
    assert abs(_rel(p.capacidad * 1e3 / bo_d / PSI, 164)) <= 0.02 and _rel(p.capacidad * 1e3 / bo_d / PSI, 164) < 0
    c = v["Cortante como viga dir. y"]
    assert abs(_rel(c.demanda / KIP, 204)) <= 0.02 and _rel(c.demanda / KIP, 204) == pytest.approx(0.0138, abs=0.002)
    assert abs(_rel(c.capacidad / KIP, 308)) <= 0.02 and _rel(c.capacidad / KIP, 308) == pytest.approx(0.0111, abs=0.002)


def test_f_zapata_flexion_y_minimos():
    """Con fy = 60 ksi (413,7 MPa < 420) gobierna la cuantía mínima 0,0020 de C.7.12.2.1: As mín 8,58 in² frente a
    7,72 in² del ejemplo (+11,1 %, ACI 0,0018), igual que la losa D. Hasta #467 la zapata daba 0,0018·420/fy (+1,5 %)
    y la As requerida por flexión, que entonces gobernaba, quedaba a +1,47 % del ejemplo (d_y = 27,62 in frente a 28).
    Con fy = 420 la As mínima coincide con el ejemplo. Separación máxima 18 in frente a 450 mm (−1,6 %)."""
    _, v = _zapata_f()
    as_gob = v["Flexión dir. y: As provisto ≥ requerido"].capacidad / IN**2
    as_min = v["As mín dir. x"].capacidad / IN**2
    assert as_gob == pytest.approx(as_min) and _rel(as_min, 7.72) == pytest.approx(0.0020 / 0.0018 - 1, abs=0.002)
    _, v420 = _zapata_f(420.0)
    assert abs(_rel(v420["As mín dir. x"].capacidad / IN**2, 7.72)) <= 0.002
    assert abs(_rel(min(3 * 32 * IN, zapata.SEP_MAX_ABS_MM) / IN, 18)) <= 0.02
