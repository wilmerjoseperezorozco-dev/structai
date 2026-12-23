"""Pedestal, figuras de acero y transporte del refuerzo por la API (oleada 2 de #1202): entrada acotada, salida tipada.

- `pedestal`: pedestal cuadrado bajo columna (`pedestal.disenar_pedestal`): la menor área de acero que cumple C.10.9.1,
  C.10-2, C.10.14.1, C.10-6, C.7.6.3, C.12.3 y, con momentos y cortante en la base, P–M biaxial y cortante por fricción
  (C.11.6).
- `figuras_acero`: longitudes normativas de una barra (ld, traslapos, ldh, ganchos y doblado) y, si se declaran, la
  verificación del detalle del usuario con el valor recomendado.
- `transporte_acero`: ¿cabe el despiece en el vehículo? Corte en tienda, varilla completa o empalmes con traslapo clase
  B. Los datos del vehículo (largo, capacidad, rendimiento) los declara quien llama: no hay valores por defecto.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from . import figuras_acero as fa  # noqa: E402
from . import pedestal as pd  # noqa: E402
from . import factores_emision as _fe  # noqa: E402
from . import transporte_acero as ta  # noqa: E402
from .economia_concreto import FE  # noqa: E402
from .viga import admite_traslapo  # noqa: E402

Barra = Literal["3", "4", "5", "6", "7", "8", "9", "10", "11", "14", "18"]
TIEMPO_CORTE_S = 30.0
MAX_PIEZAS = 400


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def _f(x) -> Optional[float]:
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


# ── pedestal ───────────────────────────────────────────────────────────────────────────────────────────────────
class SolicitudPedestal(_Entrada):
    lado_mm: float = Field(gt=200, le=2000)
    altura_libre_mm: float = Field(ge=0, le=6000, description="Sobre la cara superior de la zapata")
    pu_kn: float = Field(gt=0, le=50000)
    fc_mpa: float = Field(ge=17, le=56)
    fy_mpa: float = Field(420.0, ge=240, le=550)
    h_zapata_mm: float = Field(gt=200, le=3000, description="Para la longitud de desarrollo de los pasadores")
    recubrimiento_mm: float = Field(50.0, ge=40, le=100)
    mux_knm: float = Field(0.0, ge=-20000, le=20000, description="En la base del pedestal")
    muy_knm: float = Field(0.0, ge=-20000, le=20000)
    vux_kn: float = Field(0.0, ge=-20000, le=20000)
    vuy_kn: float = Field(0.0, ge=-20000, le=20000)
    junta_rugosa: bool = Field(False, description="Junta intencionalmente rugosa a ~6 mm (μ = 1,0λ, C.11.6.4.3)")


class ValorPedestal(_Valor):
    cumple: bool
    motivo_fallo: str
    lado_mm: float
    altura_libre_mm: float
    barras: str
    as_mm2: float
    cuantia: float
    phi_pn_max_kn: float
    phi_aplastamiento_kn: float
    esbeltez: float
    ld_compresion_mm: float
    estribos: str
    acero_kg: Optional[float]
    volumen_m3: float
    encofrado_m2: float
    avf_mm2: float
    utilizacion_flexion: float
    mu_friccion: float


class ResultadoPedestal(ResultadoMotor):
    valor: ValorPedestal


def pedestal_contrato(s: SolicitudPedestal) -> ResultadoPedestal:
    r = pd.disenar_pedestal(s.lado_mm, s.altura_libre_mm, s.pu_kn, s.fc_mpa, s.fy_mpa, s.h_zapata_mm,
                            recubrimiento_mm=s.recubrimiento_mm, Mux_kNm=s.mux_knm, Muy_kNm=s.muy_knm, Vux_kN=s.vux_kn,
                            Vuy_kN=s.vuy_kn, junta_rugosa=s.junta_rugosa)
    v = ValorPedestal(cumple=r.cumple, motivo_fallo=r.motivo_fallo, lado_mm=r.c_mm, altura_libre_mm=r.h_mm, barras=r.barras,
                      as_mm2=r.As_mm2, cuantia=r.rho, phi_pn_max_kn=r.phi_Pn_max_kN, phi_aplastamiento_kn=r.phi_aplastamiento_kN,
                      esbeltez=r.esbeltez, ld_compresion_mm=r.ld_compresion_mm, estribos=r.estribos, acero_kg=_f(r.masa_acero_kg),
                      volumen_m3=r.volumen_m3, encofrado_m2=r.area_encofrado_m2, avf_mm2=r.Avf_mm2,
                      utilizacion_flexion=r.utilizacion_flexion, mu_friccion=r.mu_friccion)
    adv = [] if r.cumple else [f"NO CUMPLE: {r.motivo_fallo}"]
    adv.append("No verifica el gancho de los pasadores, el pedestal de concreto simple (C.22.8) ni el cortante del pedestal "
               "como columna (C.11.2) en su altura libre.")
    return ResultadoPedestal(
        valor=v, unidad_si="mm, kN, kN·m; acero en kg, concreto en m³, encofrado en m²",
        ecuacion="φPn,max = 0,65·0,75·[0,85f'c(Ag − Ast) + fy·Ast]; aplastamiento 0,65·0,85·f'c·A1; ℓu/(0,3c) ≤ 22; "
                 "ℓdc = máx(0,24fy·db/√f'c; 0,043fy·db; 200 mm); Avf = Vu/(φ·fy·μ)",
        referencia_normativa="NSR-10 C.10.9.1, C.10.3.6.2 (C.10-2), C.10.14.1, C.10.10.1.2 (C.10-6), C.7.6.3, C.12.3.1, "
                             "C.12.3.2, C.7.10.5, C.11.6 (cortante por fricción)",
        supuestos=["Sección cuadrada con estribos; barras #5 a #8 repartidas en las cuatro caras.",
                   "k = 1: el pedestal se trata como no arriostrado (prudencia).",
                   "Aplastamiento sin el factor √(A2/A1) (conservador).",
                   "Flexión biaxial por suma lineal Mux/φMnx + Muy/φMny ≤ 1 (conservadora; la NSR-10 no fija el método).",
                   "No se acredita la compresión permanente en el cortante por fricción (C.11.6.7 lo permitiría)."],
        en_borde_dominio=bool(r.cumple and (r.utilizacion_flexion > 0.95 or r.phi_Pn_max_kN < 1.05 * s.pu_kn)),
        advertencias=adv)


# ── figuras de acero ───────────────────────────────────────────────────────────────────────────────────────────
class TraslapoUsuario(_Entrada):
    longitud_mm: float = Field(gt=0, le=10000)
    compresion: bool = False
    clase: Literal["A", "B"] = "B"


class GanchoUsuario(_Entrada):
    angulo_deg: Literal[90, 135, 180]
    extension_mm: float = Field(gt=0, le=2000)
    estribo: bool = False


class DobladoUsuario(_Entrada):
    diametro_mm: float = Field(gt=0, le=2000)
    estribo: bool = False


class SolicitudFiguras(_Entrada):
    barra: Barra
    fc_mpa: float = Field(ge=17, le=56)
    fy_mpa: float = Field(420.0, ge=240, le=550)
    traslapo: Optional[TraslapoUsuario] = None
    gancho: Optional[GanchoUsuario] = None
    doblado: Optional[DobladoUsuario] = None


class LongitudesNormativas(_Valor):
    ld_traccion_mm: float = Field(description="C.12.2.2, caso 'otros' (sin buenas condiciones), ψ = λ = 1")
    ld_traccion_buenas_condiciones_mm: float
    traslapo_traccion_a_mm: Optional[float] = Field(description="null si C.12.14.2.1 no permite traslapo (#14, #18)")
    traslapo_traccion_b_mm: Optional[float]
    traslapo_compresion_mm: Optional[float]
    ldh_mm: float
    diametro_doblado_mm: float
    diametro_doblado_estribo_mm: Optional[float] = Field(description="null si la barra no sirve como estribo (C.7.1.3)")
    extension_90_mm: float
    extension_135_mm: Optional[float] = Field(description="Gancho de 135°: solo barras #8 y menores (C.7.1.3)")


class HallazgoOut(_Valor):
    verificacion: Literal["traslapo", "gancho", "doblado"]
    cumple: bool
    norma: str
    mensaje: str
    valor_recomendado_mm: Optional[float]


class ValorFiguras(_Valor):
    barra: str
    normativas: LongitudesNormativas
    hallazgos: List[HallazgoOut]
    cumple_todo: Optional[bool] = Field(description="None si no se envió ningún detalle que verificar (#815)")


class ResultadoFiguras(ResultadoMotor):
    valor: ValorFiguras


def _o(fn, *a, **k) -> Optional[float]:
    try:
        return fn(*a, **k)
    except ValueError:
        return None


def figuras_contrato(s: SolicitudFiguras) -> ResultadoFiguras:
    d, fc, fy = s.barra, s.fc_mpa, s.fy_mpa
    norm = LongitudesNormativas(
        ld_traccion_mm=fa.longitud_desarrollo_traccion_mm(d, fc, fy),
        ld_traccion_buenas_condiciones_mm=fa.longitud_desarrollo_traccion_mm(d, fc, fy, buenas_condiciones=True),
        traslapo_traccion_a_mm=_o(fa.traslapo_traccion_mm, d, fc, fy, "A"),
        traslapo_traccion_b_mm=_o(fa.traslapo_traccion_mm, d, fc, fy, "B"),
        traslapo_compresion_mm=_o(fa.traslapo_compresion_mm, d, fc, fy),
        ldh_mm=fa.longitud_gancho_ldh_mm(d, fc, fy), diametro_doblado_mm=fa.diametro_doblado_mm(d),
        diametro_doblado_estribo_mm=fa.diametro_doblado_mm(d, estribo=True) if d in fa.ESTRIBO_MAX else None,
        extension_90_mm=fa.extension_90_mm(d), extension_135_mm=_o(fa.extension_135_mm, d))
    hall = []
    if s.traslapo is not None:
        h = fa.verificar_traslapo(d, s.traslapo.longitud_mm, fc, fy, compresion=s.traslapo.compresion, clase=s.traslapo.clase)
        hall.append(HallazgoOut(verificacion="traslapo", cumple=h.cumple, norma=h.norma, mensaje=h.mensaje,
                                valor_recomendado_mm=_f(h.valor_recomendado)))
    if s.gancho is not None:
        h = fa.verificar_gancho(d, s.gancho.angulo_deg, s.gancho.extension_mm, estribo=s.gancho.estribo)
        hall.append(HallazgoOut(verificacion="gancho", cumple=h.cumple, norma=h.norma, mensaje=h.mensaje,
                                valor_recomendado_mm=_f(h.valor_recomendado)))
    if s.doblado is not None:
        h = fa.verificar_diametro_doblado(d, s.doblado.diametro_mm, estribo=s.doblado.estribo)
        hall.append(HallazgoOut(verificacion="doblado", cumple=h.cumple, norma=h.norma, mensaje=h.mensaje,
                                valor_recomendado_mm=_f(h.valor_recomendado)))
    adv = [f"NO CUMPLE {x.norma}: {x.mensaje}" for x in hall if not x.cumple]
    if not hall:
        adv.append("No se envió traslapo, gancho ni doblado: solo se entregan las longitudes normativas y no se verificó ningún detalle.")
    if not admite_traslapo(d):
        adv.append(f"#{d}: sin empalme por traslapo en tracción (C.12.14.2.1); use empalme mecánico o soldado.")
    return ResultadoFiguras(
        valor=ValorFiguras(barra=f"#{d}", normativas=norm, hallazgos=hall, cumple_todo=all(x.cumple for x in hall) if hall else None),
        unidad_si="mm",
        ecuacion="ld = fy·db/(k·√f'c) ≥ 300 mm; traslapo A = 1,0·ld y B = 1,3·ld ≥ 300 mm; compresión 0,071·fy·db ≥ 300 mm; "
                 "ldh = máx(0,24·fy·db/√f'c; 8db; 150 mm)",
        referencia_normativa="NSR-10 C.7.1, C.7.2 (Tabla C.7.2), C.12.2, C.12.5, C.12.14.2.1, C.12.15.1, C.12.16",
        supuestos=["ψt = ψe = λ = 1: barra inferior, sin epóxico, concreto de peso normal (C.12.2.4).",
                   "Sin reducción por exceso de refuerzo ni por confinamiento (C.12.2.3 simplificado de C.12.2.2)."],
        en_borde_dominio=False, advertencias=adv)


# ── transporte del acero ───────────────────────────────────────────────────────────────────────────────────────
class VehiculoIn(_Entrada):
    nombre: str = Field(min_length=1, max_length=60)
    largo_carga_m: float = Field(gt=0.5, le=20, description="Largo máximo de pieza, con lo permitido sobresalir")
    capacidad_kg: float = Field(gt=0, le=40000)
    rendimiento_km_gal: float = Field(gt=0, le=150)
    combustible: Literal["diesel_fecoc", "diesel_epa", "gasolina_epa"] = "diesel_fecoc"
    fuente: str = Field("aportado por quien llama", max_length=200)


class SolicitudTransporte(_Entrada):
    piezas_m: List[Annotated[float, Field(gt=0, le=30)]] = Field(min_length=1, max_length=MAX_PIEZAS)
    barra: Barra
    vehiculo: VehiculoIn
    km_ida_vuelta: float = Field(gt=0, le=2000)
    fc_mpa: float = Field(21.0, ge=17, le=56)
    fy_mpa: float = Field(420.0, ge=240, le=550)
    largo_varilla_m: float = Field(6.0, ge=6.0, le=12.0)
    aceptar_empalmes: bool = Field(False, description="Empalmes con traslapo clase B: los aprueba el diseñador")


class ValorTransporte(_Valor):
    vehiculo: str
    estrategia: Literal["corte en tienda", "empalmes para que quepa", "inviable"]
    varillas_compradas: int
    acero_kg: float
    acero_extra_kg: float
    empalmes: int
    viajes: int
    galones: float
    co2_transporte_kg: float
    co2_acero_extra_kg: float
    co2_total_kg: float
    corte_optimo: bool


class ResultadoTransporte(ResultadoMotor):
    valor: ValorTransporte


def transporte_contrato(s: SolicitudTransporte) -> ResultadoTransporte:
    v = ta.Vehiculo(s.vehiculo.nombre, s.vehiculo.largo_carga_m, s.vehiculo.capacidad_kg, s.vehiculo.rendimiento_km_gal,
                    ta.KG_CO2_GAL[s.vehiculo.combustible], s.vehiculo.fuente)
    p = ta.planificar(s.piezas_m, s.barra, v, s.km_ida_vuelta, s.fc_mpa, s.fy_mpa, s.largo_varilla_m, s.aceptar_empalmes,
                      tiempo_max_s=TIEMPO_CORTE_S)
    return ResultadoTransporte(
        valor=ValorTransporte(vehiculo=p.vehiculo, estrategia=p.estrategia, varillas_compradas=p.varillas_compradas,
                              acero_kg=p.acero_kg, acero_extra_kg=p.acero_extra_kg, empalmes=p.empalmes, viajes=p.viajes,
                              galones=p.galones, co2_transporte_kg=p.co2_transporte_kg, co2_acero_extra_kg=p.co2_acero_extra_kg,
                              co2_total_kg=p.co2_total_kg, corte_optimo=p.corte_optimo),
        unidad_si="kg, galones, kg CO₂",
        ecuacion="viajes = ⌈varillas·L·(kg/m)/capacidad⌉; galones = viajes·km/rendimiento; CO₂ = galones·factor + acero extra·FE",
        referencia_normativa="NSR-10 C.12.15.1 (traslapo clase B), C.12.14.2.1; factores de CO₂ FECOC 2016 / EPA",
        supuestos=[f"Vehículo declarado por quien llama ({s.vehiculo.fuente}): largo, capacidad y rendimiento sin valores por defecto.",
                   "Corte de las varillas por ILP (mínima longitud comprada).",
                   "Los empalmes, si se aceptan, los aprueba el diseñador (ubicación y escalonamiento).",
                   f"Acero extra: {FE['acero']:g} kg CO₂e/kg («{_fe.ACERO}», {_fe.registro().factor(_fe.ACERO).nivel}), registro de factores "
                   f"{_fe.registro().edicion}, huella {_fe.registro().huella[:16]}."],
        en_borde_dominio=bool(p.estrategia == "inviable" or not p.corte_optimo),
        advertencias=list(p.advertencias))
