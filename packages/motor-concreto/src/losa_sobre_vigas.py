"""Losa en dos direcciones sobre vigas rígidas o muros, maciza o reticular (waffle): NSR-10 C.13.9 (refs #122, #445).

Tablas C.13.9-1 a C.13.9-4 (método de coeficientes; no está en el ACI 318-08). La prueba las comprueba de dos formas ajenas a la
norma: el reparto de carga sale de igualar flechas de dos franjas cruzadas y el caso 1, de la placa elástica de Navier.
"""
from __future__ import annotations

import math
from types import SimpleNamespace
from typing import Annotated, List, Literal, Optional, Tuple, Union

from pydantic import Field

from . import losas_comunes as lc
from . import schemas_salida as sal
from .losa_maciza import _diseno_seccion, _piso10, cuantia_retraccion, separacion_fisuracion_mm
from .viga import DIAMETRO_MM

M_TABLA = (1.00, 0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60, 0.55, 0.50)
# (bordes continuos de la franja corta, de la franja larga) → caso
CASOS = {(0, 0): 1, (2, 2): 2, (0, 2): 3, (1, 1): 4, (2, 0): 5, (1, 0): 6, (0, 1): 7, (1, 2): 8, (2, 1): 9}


def _t(*filas):
    return {m: f for m, f in zip(M_TABLA, filas)}


CA_NEG = _t((0, .045, 0, .050, .075, .071, 0, .033, .061), (0, .050, 0, .055, .079, .075, 0, .038, .065),
            (0, .055, 0, .060, .080, .079, 0, .043, .068), (0, .060, 0, .066, .082, .083, 0, .049, .072),
            (0, .065, 0, .071, .083, .086, 0, .055, .075), (0, .069, 0, .076, .085, .088, 0, .061, .078),
            (0, .074, 0, .081, .086, .091, 0, .068, .081), (0, .077, 0, .085, .087, .093, 0, .074, .083),
            (0, .081, 0, .089, .088, .095, 0, .080, .085), (0, .084, 0, .092, .089, .096, 0, .085, .086),
            (0, .086, 0, .094, .090, .097, 0, .089, .088))
CB_NEG = _t((0, .045, .076, .050, 0, 0, .071, .061, .033), (0, .041, .072, .045, 0, 0, .067, .056, .029),
            (0, .037, .070, .040, 0, 0, .062, .052, .025), (0, .031, .065, .034, 0, 0, .057, .046, .021),
            (0, .027, .061, .029, 0, 0, .051, .041, .017), (0, .022, .056, .024, 0, 0, .044, .036, .014),
            (0, .017, .050, .019, 0, 0, .038, .029, .011), (0, .014, .043, .015, 0, 0, .031, .024, .008),
            (0, .010, .035, .011, 0, 0, .024, .018, .006), (0, .007, .028, .008, 0, 0, .019, .014, .005),
            (0, .006, .022, .006, 0, 0, .014, .010, .003))
CA_D = _t((.036, .018, .018, .027, .027, .033, .027, .020, .023), (.040, .020, .021, .030, .028, .036, .031, .022, .024),
          (.045, .022, .025, .033, .029, .039, .035, .025, .026), (.050, .024, .029, .036, .031, .042, .040, .029, .028),
          (.056, .026, .034, .039, .032, .045, .045, .032, .029), (.061, .028, .040, .043, .033, .048, .051, .036, .031),
          (.068, .030, .046, .046, .035, .051, .058, .040, .033), (.074, .032, .054, .050, .036, .054, .065, .044, .034),
          (.081, .034, .062, .053, .037, .056, .073, .048, .036), (.088, .035, .071, .056, .038, .058, .081, .052, .037),
          (.095, .037, .080, .059, .039, .061, .089, .056, .038))
CB_D = _t((.036, .018, .027, .027, .018, .027, .033, .023, .020), (.033, .016, .025, .024, .015, .024, .031, .021, .017),
          (.029, .014, .024, .022, .013, .021, .028, .019, .015), (.026, .012, .022, .019, .011, .017, .025, .017, .013),
          (.023, .011, .020, .016, .009, .015, .022, .015, .010), (.019, .009, .018, .013, .007, .012, .020, .013, .007),
          (.016, .007, .016, .011, .005, .009, .017, .011, .006), (.013, .006, .014, .009, .004, .007, .014, .009, .005),
          (.010, .004, .011, .007, .003, .006, .012, .007, .004), (.008, .003, .009, .005, .002, .004, .009, .005, .003),
          (.006, .002, .007, .004, .001, .003, .007, .004, .002))
CA_L = _t((.036, .027, .027, .032, .032, .035, .032, .028, .030), (.040, .030, .031, .035, .034, .038, .036, .031, .032),
          (.045, .034, .035, .039, .037, .042, .040, .035, .036), (.050, .037, .040, .043, .041, .046, .045, .040, .039),
          (.056, .041, .045, .048, .044, .051, .051, .044, .042), (.061, .045, .051, .052, .047, .055, .056, .049, .046),
          (.068, .049, .057, .057, .051, .060, .063, .054, .050), (.074, .053, .064, .062, .055, .064, .070, .059, .054),
          (.081, .058, .071, .067, .059, .068, .077, .065, .059), (.088, .062, .080, .072, .063, .073, .085, .070, .063),
          (.095, .066, .088, .077, .067, .078, .092, .076, .067))
CB_L = _t((.036, .027, .032, .032, .027, .032, .035, .030, .028), (.033, .025, .029, .029, .024, .029, .032, .027, .025),
          (.029, .022, .027, .026, .021, .025, .029, .024, .022), (.026, .019, .024, .023, .019, .022, .026, .022, .020),
          (.023, .017, .022, .020, .016, .019, .023, .019, .017), (.019, .014, .019, .016, .013, .016, .020, .016, .013),
          (.016, .012, .016, .014, .011, .013, .017, .014, .011), (.013, .010, .014, .011, .009, .010, .014, .011, .009),
          (.010, .007, .011, .009, .007, .008, .011, .009, .007), (.008, .006, .009, .007, .005, .006, .009, .007, .006),
          (.006, .004, .007, .005, .004, .005, .007, .005, .004))
QA = _t((.50, .50, .17, .50, .83, .71, .29, .33, .67), (.55, .55, .20, .55, .86, .75, .33, .38, .71),
        (.60, .60, .23, .60, .88, .79, .38, .43, .75), (.66, .66, .28, .66, .90, .83, .43, .49, .79),
        (.71, .71, .33, .71, .92, .86, .49, .55, .83), (.76, .76, .39, .76, .94, .88, .56, .61, .86),
        (.81, .81, .45, .81, .95, .91, .62, .68, .89), (.85, .85, .53, .85, .96, .93, .69, .74, .92),
        (.89, .89, .61, .89, .97, .95, .76, .80, .94), (.92, .92, .69, .92, .98, .96, .81, .85, .95),
        (.94, .94, .76, .94, .99, .97, .86, .89, .97))


def coeficiente(tabla, m: float, caso: int) -> float:
    """Interpolación lineal en m entre filas."""
    filas = sorted(tabla)
    if not filas[0] - 1e-9 <= m <= 1 + 1e-9:
        raise ValueError("m fuera de las tablas C.13.9 (0,5 a 1,0)")
    for lo, hi in zip(filas, filas[1:]):
        if m <= hi + 1e-12:
            f = (min(max(m, lo), hi) - lo) / (hi - lo)
            return tabla[lo][caso - 1] * (1 - f) + tabla[hi][caso - 1] * f
    return tabla[1.00][caso - 1]


class SeccionMaciza(lc.Entrada):
    tipo: Literal["maciza"]
    espesor_mm: float = Field(..., ge=80, le=500)


class SeccionReticular(lc.Entrada):
    tipo: Literal["reticular"]
    altura_total_mm: float = Field(..., ge=120, le=1000)
    loseta_superior_mm: float = Field(..., ge=30, le=200)
    loseta_inferior_mm: float = Field(0.0, ge=0, le=100, description="Solo peso")
    ancho_nervio_mm: float = Field(..., ge=60, le=500)
    separacion_nervios_mm: float = Field(..., ge=200, le=2000, description="Entre ejes, igual en las dos direcciones")
    aligeramiento: Literal["removible_o_liviano", "arcilla_o_concreto"]
    aligerante_kn_m2: float = Field(..., ge=0, le=5)


class SolicitudLosaSobreVigas(lc.Entrada):
    luz_corta_m: float = Field(..., ge=1, le=15, description="ℓna, luz libre corta del panel, entre caras de vigas")
    luz_larga_m: float = Field(..., ge=1, le=20, description="ℓnb, luz libre larga")
    bordes_continuos_luz_corta: Literal[0, 1, 2] = Field(..., description="De los dos extremos de la franja CORTA, cuántos tienen "
                                                                          "losa al otro lado o viga muy rígida a torsión")
    bordes_continuos_luz_larga: Literal[0, 1, 2] = Field(..., description="Lo mismo para la franja LARGA")
    seccion: Annotated[Union[SeccionMaciza, SeccionReticular], Field(discriminator="tipo")]
    viga_ancho_mm: float = Field(..., ge=150, le=2000, description="La viga menos rígida del panel")
    viga_altura_mm: float = Field(..., ge=150, le=3000)
    carga_muerta_adicional_kn_m2: float = Field(..., ge=0, le=50)
    carga_viva_kn_m2: float = Field(..., gt=0, le=50)
    fc_mpa: float = Field(..., ge=21, le=56)
    fy_mpa: float = Field(..., ge=240, le=550)
    recubrimiento_mm: float = Field(20, ge=20, le=75, description="Libre hasta la barra")


class FranjaMaciza(sal._Valor):
    ubicacion: str
    mu_kn_m_por_m: float
    barra: str
    d_mm: float
    separacion_mm: Optional[float] = None
    as_provista_mm2_m: Optional[float] = None
    phi_mn_kn_m_por_m: Optional[float] = None


class CargaViga(sal._Valor):
    viga: str
    carga_mayorada_kn_m: float = Field(description="Uniforme equivalente que este panel pone sobre la viga (C.13.9.10)")


class ValorLosaSobreVigas(sal._Valor):
    factible: bool
    motivos_no_factible: List[str]
    m: float = Field(description="ℓna/ℓnb")
    caso_tabla: int
    alfa_f_minimo: float = Field(description="Rigidez viga/losa menor del panel, con la viga rectangular (conservador)")
    espesor_minimo_mm: float
    espesor_equivalente_mm: float = Field(description="En reticular, el macizo con la misma inercia bruta por metro")
    peso_propio_kn_m2: float
    wu_kn_m2: float
    fraccion_luz_corta: float
    geometria: List[lc.Comprobacion]
    momentos_kn_m_por_m: List[sal.VerificacionSalida] = Field(description="Demanda y capacidad por metro de ancho en la franja central")
    refuerzo_macizo: List[FranjaMaciza]
    refuerzo_nervios: List[lc.RefuerzoNervio]
    cortante_nervios: List[lc.CortanteNervio]
    loseta: Optional[lc.RefuerzoLoseta] = None
    cargas_vigas: List[CargaViga]
    longitud_refuerzo_esquina_m: float = Field(description="C.13.3.6.3: un quinto de la luz larga, en esquinas exteriores")


class ResultadoLosaSobreVigas(sal.ResultadoMotor):
    valor: ValorLosaSobreVigas


def _momentos(s, caso, m, qd, ql) -> List[Tuple[str, str, float]]:
    la2, lb2, qu = s.luz_corta_m ** 2, s.luz_larga_m ** 2, qd + ql
    c = lambda t: coeficiente(t, m, caso)  # noqa: E731
    pa, pb = (c(CA_D) * qd + c(CA_L) * ql) * la2, (c(CB_D) * qd + c(CB_L) * ql) * lb2
    out = [("corta", "positivo", pa), ("larga", "positivo", pb)]
    for dir_, nb, neg, pos in (("corta", s.bordes_continuos_luz_corta, c(CA_NEG) * qu * la2, pa),
                               ("larga", s.bordes_continuos_luz_larga, c(CB_NEG) * qu * lb2, pb)):
        if nb > 0:
            out.append((dir_, "negativo en borde continuo", neg))
        if nb < 2:
            out.append((dir_, "negativo en borde discontinuo", pos / 3))              # C.13.9.4.2
    return out


def losa_sobre_vigas(s: SolicitudLosaSobreVigas) -> ResultadoLosaSobreVigas:
    if s.luz_corta_m > s.luz_larga_m:
        raise ValueError("La luz corta no puede ser mayor que la larga: intercambie las luces y sus bordes.")
    m = s.luz_corta_m / s.luz_larga_m
    if m < 0.5 - 1e-9:
        raise ValueError(f"ℓna/ℓnb = {m:.2f} < 0,5: trabaja en una dirección (C.13.9.3). Use la losa en una dirección.")
    x, ret = s.seccion, s.seccion.tipo == "reticular"
    motivos, avisos, geo = [], [], []
    if ret:
        h, sep, bw = x.altura_total_mm, x.separacion_nervios_mm, x.ancho_nervio_mm
        if x.loseta_superior_mm >= h or bw >= sep:
            raise ValueError("Geometría imposible: la loseta debe ser menor que la altura y el nervio más angosto que la separación.")
        pp = lc.GAMMA * (x.loseta_superior_mm + x.loseta_inferior_mm
                         + (h - x.loseta_superior_mm) * bw * (2 * sep - bw) / sep ** 2) / 1000 + x.aligerante_kn_m2
        inercia = lc.inercia_t(sep, x.loseta_superior_mm, bw, h)[0] / sep              # mm⁴/mm
        geo = lc.comprobaciones_nervadas(2, h, x.loseta_superior_mm, bw, sep, x.aligeramiento == "arcilla_o_concreto")
        nerv_min = math.floor(s.luz_corta_m * 1000 / sep + 1e-9)
        geo.append(lc.minimo("Nervios en la dirección más corta del panel", nerv_min, 5, "nervios", "C.13.9.1.2"))
    else:
        h = x.espesor_mm
        pp, inercia = lc.GAMMA * h / 1000, h ** 3 / 12
    h_eq = (12 * inercia) ** (1 / 3)
    # αf con ancho de losa igual a la luz perpendicular más la viga; la mayor luz da la menor rigidez relativa
    ib = s.viga_ancho_mm * s.viga_altura_mm ** 3 / 12
    alfa = ib / (inercia * (s.luz_larga_m * 1000 + s.viga_ancho_mm))
    rigida = alfa >= 2 or (not ret and s.viga_altura_mm >= 3 * h)
    if not rigida:
        motivos.append(f"Las vigas no son rígidas para este método: αf = {alfa:.2f} < 2"
                       + ("" if ret else f" y altura {s.viga_altura_mm:.0f} mm < 3 veces la losa") + " (C.13.9.1.1).")
    beta, f = 1 / m, 0.8 + s.fy_mpa / 1400
    if alfa > 2:
        hmin = max(s.luz_larga_m * 1000 * f / (36 + 9 * beta), 90.0)                   # C.9-13
    else:
        hmin = max(s.luz_larga_m * 1000 * f / (36 + 5 * beta * (max(alfa, 0.2) - 0.2)), 125.0)      # C.9-12
    discont = s.bordes_continuos_luz_corta < 2 or s.bordes_continuos_luz_larga < 2
    if discont and alfa < 0.8:
        hmin *= 1.10                                                                   # C.9.5.3.3 (d)
    geo.append(lc.minimo("Espesor por deflexiones" + (" (macizo equivalente)" if ret else ""), h_eq, hmin, "mm", "C.9.5.3.3"))
    motivos += [f"{g.nombre}: {g.valor:.0f} {g.unidad} frente a {'mínimo' if g.sentido == 'min' else 'máximo'} {g.limite:.0f} "
                f"({g.norma})." for g in geo if not g.cumple]
    d_m = pp + s.carga_muerta_adicional_kn_m2
    qd, ql = 1.2 * d_m, 1.6 * s.carga_viva_kn_m2
    if 1.4 * d_m > qd + ql:
        qd, ql = 1.4 * d_m, 0.0
    qu = qd + ql
    caso = CASOS[(s.bordes_continuos_luz_corta, s.bordes_continuos_luz_larga)]
    wa = coeficiente(QA, m, caso)
    v_a, v_b = wa * qu * s.luz_corta_m / 2, (1 - wa) * qu * s.luz_larga_m / 2           # kN/m en cada apoyo
    moms = _momentos(s, caso, m, qd, ql)
    macizo: List[FranjaMaciza] = []
    nervios: List[lc.RefuerzoNervio] = []
    cort_n: List[lc.CortanteNervio] = []
    verif: List[sal.VerificacionSalida] = []
    loseta = None

    def anota(nombre, dem, cap, norma):
        verif.append(sal.VerificacionSalida(nombre=nombre, demanda=dem, capacidad=cap, unidad="kN·m/m" if "omento" in nombre else "kN/m",
                                            cumple=dem <= cap + 1e-9, norma=norma, nota=""))

    d_min = {"corta": math.inf, "larga": math.inf}
    if ret:
        ner = lc.Nervio(bf=min(sep, s.luz_corta_m * 250, bw + 16 * x.loseta_superior_mm), hf=x.loseta_superior_mm, bw=bw, h=h,
                        fc=s.fc_mpa, fy=s.fy_mpa, recubrimiento=s.recubrimiento_mm)
        capa = {"positivo": 0.0, "negativo": 0.0}
        for dir_, sitio, mu in moms:
            r = lc.disenar_nervio(f"luz {dir_}, {sitio}", mu * sep / 1000, ner, negativo="negativo" in sitio,
                                  capa_mm=capa[sitio[:8]] if dir_ == "larga" else 0.0)
            nervios.append(r)
            if r.motivo_no_factible:
                motivos.append(f"{r.ubicacion}: {r.motivo_no_factible}")
                continue
            if dir_ == "corta":
                capa[sitio[:8]] = max(capa[sitio[:8]], DIAMETRO_MM[r.barra])
            d_min[dir_] = min(d_min[dir_], r.d_mm)
            anota(f"Momento, luz {dir_}, {sitio}", mu, r.phi_mn_kn_m * 1000 / sep, "C.13.9.6")
        en_norma = all(g.cumple for g in geo[:3])
        for dir_, v in (("corta", v_a), ("larga", v_b)):
            q_dir = (wa if dir_ == "corta" else 1 - wa) * qu
            d = d_min[dir_]
            if math.isfinite(d):
                c = lc.cortante_nervio(f"luz {dir_}, a d del apoyo", (v - q_dir * d / 1000) * sep / 1000, d, ner,
                                       lc.FACTOR_VC_NERVIO if en_norma else 1.0)
                cort_n.append(c)
                if not c.cumple:
                    motivos.append(f"{c.ubicacion}: el nervio no resiste el cortante; ensánchelo o macice junto a la viga.")
        wl = lc.GAMMA * x.loseta_superior_mm / 1000 + s.carga_muerta_adicional_kn_m2
        loseta = lc.refuerzo_loseta(x.loseta_superior_mm, sep - bw, max(1.4 * wl, 1.2 * wl + 1.6 * s.carga_viva_kn_m2),
                                    s.fc_mpa, min(s.fy_mpa, 420.0))
        if loseta.malla_diametro_mm is None:
            motivos.append(f"Loseta: {loseta.gobierna}.")
    else:
        aux = SimpleNamespace(barra=None, recubrimiento_mm=s.recubrimiento_mm, fc_mpa=s.fc_mpa, fy_mpa=s.fy_mpa)
        as_min = cuantia_retraccion(s.fy_mpa) * 1000 * h
        s_max = _piso10(min(2 * h, 450, separacion_fisuracion_mm(s.fy_mpa, s.recubrimiento_mm)))        # C.13.3.2, C.10.6.4
        ext = {"positivo": 0.0, "negativo": 0.0}
        for dir_, sitio, mu in moms:                        # la luz corta va por fuera (mayor d)
            inter = dir_ == "larga"
            b, d, _, sp, asp, phi, mot = _diseno_seccion(mu, h, aux, as_min, s_max, capa_interior=inter,
                                                         db_exterior=(ext[sitio[:8]] or None) if inter else None)
            macizo.append(FranjaMaciza(ubicacion=f"luz {dir_}, {sitio}", mu_kn_m_por_m=mu, barra=b, d_mm=d, separacion_mm=sp,
                                       as_provista_mm2_m=asp, phi_mn_kn_m_por_m=phi))
            if mot:
                motivos.append(f"luz {dir_}, {sitio}: {mot}")
                continue
            if not inter:
                ext[sitio[:8]] = max(ext[sitio[:8]], DIAMETRO_MM[b])
            d_min[dir_] = min(d_min[dir_], d)
            anota(f"Momento, luz {dir_}, {sitio}", mu, phi, "C.13.9.6")
        for dir_, v in (("corta", v_a), ("larga", v_b)):
            if math.isfinite(d_min[dir_]):
                cap = lc.PHI_CORTANTE * 0.17 * math.sqrt(s.fc_mpa) * d_min[dir_]
                anota(f"Cortante, luz {dir_}, cara del apoyo", v, cap, "C.13.9.9, C.11-3")
                if v > cap:
                    motivos.append(f"Cortante en la luz {dir_}: supera φVc; aumente el espesor.")
    # Vigas: la que salva la luz corta recibe la franja larga, con mínimo qu·ℓna/3 (C.13.9.10.1)
    vigas = [CargaViga(viga="paralela a la luz larga", carga_mayorada_kn_m=v_a),
             CargaViga(viga="paralela a la luz corta", carga_mayorada_kn_m=max(v_b, qu * s.luz_corta_m / 3))]
    if ret:
        avisos.append("Reticular SOBRE VIGAS. El reticular celulado apoyado directamente en columnas es un sistema losa-columna: no se "
                      "permite en amenaza alta y tiene altura limitada en intermedia y baja (Tabla A.3-3); este cálculo no lo cubre.")
    if any("negativo en borde continuo" == t for _, t, _ in moms):
        avisos.append("Si el panel vecino da un momento negativo menor que el 80 % del de aquí, reparta la diferencia (C.13.9.8).")
    valor = ValorLosaSobreVigas(
        factible=not motivos, motivos_no_factible=motivos, m=m, caso_tabla=caso, alfa_f_minimo=alfa, espesor_minimo_mm=hmin,
        espesor_equivalente_mm=h_eq, peso_propio_kn_m2=pp, wu_kn_m2=qu, fraccion_luz_corta=wa, geometria=geo,
        momentos_kn_m_por_m=verif, refuerzo_macizo=macizo, refuerzo_nervios=nervios, cortante_nervios=cort_n, loseta=loseta,
        cargas_vigas=vigas, longitud_refuerzo_esquina_m=s.luz_larga_m / 5)
    return ResultadoLosaSobreVigas(
        valor=valor, unidad_si="mm, mm²/m, kN·m/m, kN/m, kN/m²",
        ecuacion="Ma = Ca·q·ℓna²; Mb = Cb·q·ℓnb² (C.13-8, C.13-9), con las tablas C.13.9-1 a C.13.9-4",
        referencia_normativa="NSR-10 C.8.13, C.9.5.3.3, C.13.3.2, C.13.3.6 y C.13.9",
        supuestos=["Carga uniforme; refuerzo de la franja central. En la franja de columna el momento baja hasta 1/3 en el borde "
                   "(C.13.9.7) y se puede reducir el acero.",
                   "Esquinas exteriores: refuerzo arriba y abajo para el mayor momento positivo, en 1/5 de la luz larga (C.13.3.6).",
                   "αf con la viga rectangular, sin el ala de la losa (conservador).",
                   "Reticular: el espesor mínimo se compara con el macizo de igual inercia bruta (HIPÓTESIS conservadora; C.9.5.3.3 no "
                   "dice cómo tratar los nervios).",
                   "No cubre losa sobre columnas sin vigas, voladizos ni cargas concentradas. Con aberturas, use /concreto/losa-placa.", lc.FIRMA],
        en_borde_dominio=bool(motivos), advertencias=avisos + motivos)
