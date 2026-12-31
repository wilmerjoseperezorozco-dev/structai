"""Contención de excavaciones por la API (#547, oleada 2 de #1202): entrada acotada y salida tipada campo por campo.

Tres endpoints sobre los módulos de #547 (F1–F4), que siguen iguales:
- `tablestaca`: pantalla en voladizo o con un apoyo, con estratos y freático (`tablestaca`), el sifonamiento cuando hay
  agua a los dos lados (`tablestaca_fondo.revisar_sifonamiento`), la falla de fondo de la Ec. H.5.1-2 si se declara Su, y la
  sección de acero o de concreto si se pide;
- `pantalla_multinivel`: envolvente aparente (Peck / GEC 4), cargas en los apoyos, etapas de excavación y anclaje;
- `excavacion_vecinos`: envolvente empírica de asentamiento del vecino (GEC 4, Fig. 59), tamizado de Rankin y distorsión
  angular por columnas (Wahls).

Lo que los módulos marcan como HIPÓTESIS (no viene de la NSR-10) sale en `supuestos` y en `valor.hipotesis`. Los factores
que la norma no fija (`fs_pasivo`, `factorizar`, `factor_longitud`, el `m` de la arcilla blanda, los τ del anclaje) son
OBLIGATORIOS, sin valor por defecto, como en los módulos.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Annotated, List, Literal, Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from . import movimientos_vecinos as mv  # noqa: E402
from . import pantalla_multinivel as pm  # noqa: E402
from . import tablestaca as ts  # noqa: E402
from . import tablestaca_fondo as tf  # noqa: E402
from .viga import Materiales  # noqa: E402

MAX_ESTRATOS, MAX_NIVELES, MAX_COLUMNAS = 6, 8, 30
_Prof = Annotated[float, Field(ge=0, le=40.0, allow_inf_nan=False)]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def _f(x) -> Optional[float]:
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


# ── entrada común ───────────────────────────────────────────────────────────────────────────────────────────────
class EstratoIn(_Entrada):
    espesor_m: float = Field(gt=0, le=40.0)
    gamma_kn_m3: float = Field(gt=0, le=25.0, description="Sobre el nivel freático")
    c_kpa: float = Field(ge=0, le=500.0, description="Cohesión efectiva, o Su si phi_deg = 0 (no drenado)")
    phi_deg: float = Field(ge=0, lt=60.0)
    gamma_sat_kn_m3: Optional[float] = Field(None, gt=ts.GAMMA_AGUA, le=25.0, description="Bajo el freático")


class CasoIn(_Entrada):
    estratos: List[EstratoIn] = Field(min_length=1, max_length=MAX_ESTRATOS, description="De arriba hacia abajo; el último se prolonga")
    altura_m: float = Field(gt=0, le=20.0, description="Profundidad de excavación desde la cabeza de la pantalla")
    sobrecarga_kpa: float = Field(0.0, ge=0, le=200.0)
    nf_activo_m: Optional[_Prof] = Field(None, description="Freático del lado retenido; null = sin agua")
    nf_pasivo_m: Optional[_Prof] = Field(None, description="Agua del lado excavado; menor que la altura = excavación inundada")

    def caso(self) -> ts.CasoPantalla:
        return ts.CasoPantalla(
            tuple(ts.Estrato(e.espesor_m, e.gamma_kn_m3, e.c_kpa, e.phi_deg, e.gamma_sat_kn_m3) for e in self.estratos),
            self.altura_m, self.sobrecarga_kpa, self.nf_activo_m, self.nf_pasivo_m)


class FactoresPantalla(_Entrada):
    fs_pasivo: float = Field(ge=1.0, le=3.0, description="Reducción del pasivo: la NSR-10 no la fija (dato del ingeniero)")
    factorizar: Literal["kp", "resistencia"] = Field(description="'kp' divide Kp; 'resistencia' divide c y tanφ")
    factor_longitud: float = Field(ge=1.0, le=2.0, description="Amplía el empotramiento calculado; 1,0 = sin ampliar")


# ── 1. tablestaca en voladizo o con un apoyo ───────────────────────────────────────────────────────────────────
class SeccionIn(_Entrada):
    material: Literal["acero", "concreto"]
    fy_mpa: float = Field(420.0, ge=235.0, le=550.0)
    espesor_mm: Optional[float] = Field(None, ge=200.0, le=1500.0, description="Solo concreto (muro colado)")
    fc_mpa: Optional[float] = Field(None, ge=21.0, le=56.0, description="Solo concreto")

    @model_validator(mode="after")
    def _concreto(self):
        if self.material == "concreto" and (self.espesor_mm is None or self.fc_mpa is None):
            raise ValueError("sección de concreto: indique espesor_mm y fc_mpa")
        return self


class FallaFondoIn(_Entrada):
    su_kpa: float = Field(gt=0, le=500.0, description="Resistencia no drenada bajo el fondo")
    ancho_m: float = Field(gt=0, le=100.0, description="B de la excavación")
    largo_m: Optional[float] = Field(None, gt=0, le=500.0, description="L; null = franja")
    nc: Optional[float] = Field(None, gt=0, le=15.0, description="Nc propio; null = Skempton (HIPÓTESIS)")
    estado: Literal["construccion", "diseno"] = "construccion"


class SolicitudTablestaca(CasoIn, FactoresPantalla):
    tipo: Literal["voladizo", "un_apoyo"]
    prof_apoyo_m: Optional[float] = Field(None, ge=0, le=20.0, description="Obligatoria con un apoyo")
    empotramiento_min_m: float = Field(0.0, ge=0, le=20.0, description="Solo voladizo")
    seccion: Optional[SeccionIn] = None
    falla_fondo: Optional[FallaFondoIn] = None
    prof_impermeable_bajo_fondo_m: Optional[float] = Field(None, gt=0, le=60.0)

    @model_validator(mode="after")
    def _apoyo(self):
        if self.tipo == "un_apoyo" and self.prof_apoyo_m is None:
            raise ValueError("con un apoyo indique prof_apoyo_m")
        return self


class EquilibrioPantalla(_Valor):
    sin_solucion: bool
    empotramiento_calculado_m: Optional[float]
    empotramiento_m: Optional[float]
    empotramiento_diagrama_m: Optional[float]
    longitud_total_m: Optional[float]
    momento_max_servicio_knm_m: Optional[float]
    reaccion_apoyo_kn_m: Optional[float]
    razon_momentos_sin_reducir: Optional[float] = Field(description="M_res/M_act con pasivo sin reducir; comparar con 3,00 (Tabla H.6.9-1)")
    residuo_fuerzas_kn_m: Optional[float]
    residuo_momentos_knm_m: Optional[float]
    empuje_agua_neto_kn_m: Optional[float]


def _equilibrio(r: ts.ResultadoTablestaca) -> EquilibrioPantalla:
    return EquilibrioPantalla(
        sin_solucion=r.sin_solucion, empotramiento_calculado_m=_f(r.empotramiento_calculado_m), empotramiento_m=_f(r.empotramiento_m),
        empotramiento_diagrama_m=_f(r.empotramiento_diagrama_m), longitud_total_m=_f(r.longitud_total_m),
        momento_max_servicio_knm_m=_f(r.momento_max_knm_por_m), reaccion_apoyo_kn_m=_f(r.reaccion_apoyo_kn_por_m),
        razon_momentos_sin_reducir=_f(r.razon_momentos_sin_reducir), residuo_fuerzas_kn_m=_f(r.residuo_fuerzas_kn_por_m),
        residuo_momentos_knm_m=_f(r.residuo_momentos_knm_por_m), empuje_agua_neto_kn_m=_f(r.empuje_agua_neto_kn_por_m))


class SeccionAceroOut(_Valor):
    mu_knm_m: float
    fy_mpa: float
    modulo_requerido_cm3_m: float = Field(description="W = Mu/(φ·fy): buscar un perfil con W ≥ este valor")


class SeccionConcretoOut(_Valor):
    mu_knm_m: float
    espesor_mm: float
    d_mm: float
    barra: str
    separacion_mm: Optional[float]
    as_requerido_mm2_m: Optional[float]
    as_provisto_mm2_m: Optional[float]
    as_minimo_mm2_m: Optional[float]
    eps_t: Optional[float]
    cumple: bool
    motivos: List[str]


class SifonamientoOut(_Valor):
    hincado_m: float
    dh_m: float
    sentido_flujo: str
    flujo_cortado: bool
    gradiente_salida: Optional[float]
    gradiente_critico: Optional[float]
    fs_gradiente: Optional[float]
    cabeza_media_prisma_m: Optional[float]
    fs_prisma: Optional[float]
    gradiente_medio_recorrido: Optional[float]
    advertencias: List[str]


class FallaFondoOut(_Valor):
    pv_kpa: float = Field(description="Presión vertical total en el fondo del lado retenido (γ·H con el agua)")
    sobrecarga_kpa: float
    su_kpa: float
    nc: float
    nc_origen: Literal["usuario", "skempton"]
    fs: Optional[float]
    fs_requerido: float
    cumple: bool
    estado: str


class ValorTablestaca(_Valor):
    tipo: Literal["voladizo", "un_apoyo"]
    equilibrio: EquilibrioPantalla
    seccion_acero: Optional[SeccionAceroOut]
    seccion_concreto: Optional[SeccionConcretoOut]
    sifonamiento: Optional[SifonamientoOut]
    falla_fondo: Optional[FallaFondoOut]


class ResultadoTablestaca(ResultadoMotor):
    valor: ValorTablestaca


def _pv_fondo(caso: ts.CasoPantalla) -> float:
    h = caso.altura_m
    sv = float(ts._sigma_v_efectivo(caso, np.array([h]), 0.0, caso.nf_activo_m)[0])
    u = ts.GAMMA_AGUA * max(h - caso.nf_activo_m, 0.0) if caso.nf_activo_m is not None else 0.0
    return sv + u


def _hipotesis_ts() -> List[str]:
    return [l.strip("- ").strip() for l in ts.__doc__.split("HIPÓTESIS de investigación (no vienen de la NSR-10):")[1]
            .split("\n- ") if l.strip()]


def _aviso_peso_saturado(caso) -> List[str]:
    """#1508: bajo el agua y sin γsat el cálculo usa el γ húmedo, y el peso efectivo que empuja sale menor que el real."""
    niveles = [n for n in (caso.nf_activo_m, caso.nf_pasivo_m) if n is not None]
    if not niveles:
        return []
    z, sin_dato = 0.0, []
    for i, e in enumerate(caso.estratos, 1):
        z += e.espesor_m
        if z > min(niveles) and e.gamma_sat is None:
            sin_dato.append(str(i))
    return [f"Estrato(s) {', '.join(sin_dato)} bajo el agua sin peso unitario saturado: se usó el peso húmedo, que es menor, y el "
            "empuje del suelo puede salir menor que el real. Declare gamma_sat_kn_m3."] if sin_dato else []


def tablestaca_contrato(s: SolicitudTablestaca) -> ResultadoTablestaca:
    caso = s.caso()
    if s.tipo == "voladizo":
        r = ts.dimensionar_voladizo(caso, s.fs_pasivo, factorizar=s.factorizar, factor_longitud=s.factor_longitud,
                                    empotramiento_min_m=s.empotramiento_min_m)
    else:
        r = ts.dimensionar_un_apoyo(caso, s.prof_apoyo_m, s.fs_pasivo, factorizar=s.factorizar,
                                    factor_longitud=s.factor_longitud)
    adv: List[str] = _aviso_peso_saturado(caso)
    sa = sc = None
    if s.seccion is not None and not r.sin_solucion:
        if s.seccion.material == "acero":
            x = ts.seccion_acero(r, s.seccion.fy_mpa)
            sa = SeccionAceroOut(mu_knm_m=x.mu_knm_por_m, fy_mpa=x.fy_mpa, modulo_requerido_cm3_m=x.modulo_requerido_cm3_por_m)
        else:
            fr = ts.seccion_concreto(r, s.seccion.espesor_mm, Materiales(fc=s.seccion.fc_mpa, fy=s.seccion.fy_mpa, fyt=s.seccion.fy_mpa))
            sc = SeccionConcretoOut(mu_knm_m=fr.mu_knm_m, espesor_mm=fr.h_mm, d_mm=fr.d_mm, barra=f"#{fr.dia}",
                                    separacion_mm=_f(fr.sep_mm), as_requerido_mm2_m=_f(fr.as_req_mm2_m),
                                    as_provisto_mm2_m=_f(fr.as_prov_mm2_m), as_minimo_mm2_m=_f(fr.as_min_mm2_m),
                                    eps_t=_f(fr.eps_t), cumple=fr.cumple, motivos=list(fr.motivos))
            adv.append("Sección de concreto: solo flexión por franja de 1 m; el cortante no se evalúa aquí.")
    sif = None
    x = tf.revisar_sifonamiento(caso, r, prof_impermeable_bajo_fondo_m=s.prof_impermeable_bajo_fondo_m) \
        if (caso.nf_activo_m is not None and caso.nf_pasivo_m is not None and not r.sin_solucion) else None
    if x is not None:
        sif = SifonamientoOut(hincado_m=x.hincado_m, dh_m=x.dh_m, sentido_flujo=x.sentido_flujo, flujo_cortado=x.flujo_cortado,
                              gradiente_salida=_f(x.gradiente_salida), gradiente_critico=_f(x.gradiente_critico),
                              fs_gradiente=_f(x.fs_gradiente), cabeza_media_prisma_m=_f(x.cabeza_media_prisma_m),
                              fs_prisma=_f(x.fs_prisma), gradiente_medio_recorrido=_f(x.gradiente_medio_recorrido),
                              advertencias=list(x.advertencias))
        adv.extend(x.advertencias)
        adv.append("Sifonamiento: la NSR-10 no fija el FS; compárelo con el que exija el estudio (H.5.2.4, H.8.2).")
    elif caso.nf_activo_m is not None and caso.nf_pasivo_m is None:
        adv.append("Hay freático del lado retenido pero no del excavado: sifonamiento no evaluado (declare nf_pasivo_m).")
    ff = None
    if s.falla_fondo is not None:
        q = s.falla_fondo
        nc = q.nc if q.nc is not None else tf.nc_skempton(caso.altura_m, q.ancho_m, q.largo_m)
        pv = _pv_fondo(caso)
        y = tf.falla_fondo(pv, q.su_kpa, nc, caso.sobrecarga_kpa, q.estado)
        ff = FallaFondoOut(pv_kpa=y.pv_kpa, sobrecarga_kpa=y.sobrecarga_kpa, su_kpa=y.su_kpa, nc=y.nc,
                           nc_origen="usuario" if q.nc is not None else "skempton", fs=_f(y.fs), fs_requerido=y.fs_requerido,
                           cumple=y.cumple, estado=y.estado)
        if not y.cumple:
            adv.append(f"Falla de fondo: FS = {y.fs:.2f} < {y.fs_requerido:.2f} (Ec. H.5.1-2).")
    if r.sin_solucion:
        adv.append("Sin solución de equilibrio en 20·H de empotramiento: cambie el sistema (más apoyos) o los factores.")
    elif r.razon_momentos_sin_reducir is not None and r.razon_momentos_sin_reducir < 3.0:
        adv.append(f"Razón de momentos con pasivo sin reducir = {r.razon_momentos_sin_reducir:.2f} < 3,00 (Tabla H.6.9-1, "
                   "volcamiento estático): la NSR-10 no fija el factor de hincado; revise el criterio adoptado.")
    adv.append("No verifica deformaciones de la pantalla ni de los vecinos (H.5.1.3.2): use /concreto/excavacion-vecinos.")
    return ResultadoTablestaca(
        valor=ValorTablestaca(tipo=s.tipo, equilibrio=_equilibrio(r), seccion_acero=sa, seccion_concreto=sc,
                              sifonamiento=sif, falla_fondo=ff),
        unidad_si="profundidades en m; fuerzas por metro de frente en kN/m; momentos en kN·m/m; presiones en kPa",
        ecuacion="Rankine por estrato con agua hidrostática; voladizo: ΣM = 0 en la punta; un apoyo: ΣM = 0 en el apoyo "
                 "(apoyo libre en el pie); Mu = 1,6·M; falla de fondo FS = Su·Nc/(Pv + q) (Ec. H.5.1-2)",
        referencia_normativa="NSR-10 H.5.1.2.2, Ec. H.5.1-2, H.5.2.4, H.8.2, Tabla H.2.4-1, Tabla H.6.9-1, B.2.4",
        supuestos=_hipotesis_ts() + ["Falla de fondo: FS requerido = FSBUM de la Tabla H.2.4-1 (interpretación propia).",
                                     "Sifonamiento por mapeo conforme en medio homogéneo, isótropo y profundo (HIPÓTESIS)."],
        en_borde_dominio=bool(r.sin_solucion or (r.razon_momentos_sin_reducir or math.inf) < 3.0
                              or (ff is not None and not ff.cumple)),
        advertencias=adv)


# ── 2. pantalla con varios niveles de apoyo ────────────────────────────────────────────────────────────────────
class EnvolventeIn(_Entrada):
    tipo: Literal["arena", "arcilla_blanda", "arcilla_blanda_gec4", "arcilla_firme"]
    m: Optional[float] = Field(None, gt=0, le=1.0, description="Arcilla blanda (Peck): obligatorio, sin valor por defecto")
    coef: Optional[float] = Field(None, ge=0.2, le=0.4, description="Arcilla firme: p_max = coef·γH")
    su_base_kpa: Optional[float] = Field(None, gt=0, le=500.0, description="GEC 4: Su bajo el fondo")
    d_falla_m: Optional[float] = Field(None, ge=0, le=40.0, description="GEC 4: profundidad de la superficie de falla bajo el fondo")


class AnclajeIn(_Entrada):
    nivel: int = Field(ge=1, le=MAX_NIVELES, description="Número del apoyo (1 = el más alto)")
    separacion_m: float = Field(gt=0, le=10.0)
    inclinacion_deg: float = Field(ge=0, lt=60.0)
    aps_mm2: float = Field(gt=0, le=10000.0)
    fpu_mpa: float = Field(gt=0, le=2100.0)
    fraccion_tensor: float = Field(gt=0, le=1.0)
    d_tendon_mm: float = Field(gt=0, le=200.0)
    tau_tendon_lechada_kpa: float = Field(gt=0, le=10000.0)
    d_perforacion_mm: float = Field(gt=0, le=500.0)
    tau_lechada_terreno_kpa: float = Field(gt=0, le=2000.0)
    fs_bulbo: float = Field(ge=1.0, le=5.0)
    bulbo_m: float = Field(gt=0, le=30.0)


class EtapasIn(FactoresPantalla):
    sobreexcavacion_m: float = Field(ge=0, le=3.0)


class SolicitudPantallaMultinivel(CasoIn):
    niveles_apoyo_m: List[Annotated[float, Field(ge=0, le=20.0)]] = Field(min_length=1, max_length=MAX_NIVELES)
    envolvente: EnvolventeIn
    etapas: Optional[EtapasIn] = None
    anclajes: List[AnclajeIn] = Field(default_factory=list, max_length=MAX_NIVELES)

    @model_validator(mode="after")
    def _niveles(self):
        if any(n >= self.altura_m for n in self.niveles_apoyo_m) or len(set(self.niveles_apoyo_m)) != len(self.niveles_apoyo_m):
            raise ValueError("niveles de apoyo distintos y sobre el fondo de la excavación")
        if list(self.niveles_apoyo_m) != sorted(self.niveles_apoyo_m):       # anclaje.nivel = 1 es el más alto (#547)
            raise ValueError("escriba los niveles de apoyo del más alto al más profundo (profundidades crecientes): anclaje.nivel los "
                             "numera en ese orden")
        if self.etapas is not None and self.niveles_apoyo_m[0] + self.etapas.sobreexcavacion_m <= 0:
            raise ValueError("con un apoyo en la superficie, la primera etapa no excava nada: dé una sobreexcavación mayor que cero")
        if any(a.nivel > len(self.niveles_apoyo_m) for a in self.anclajes):
            raise ValueError("anclaje.nivel debe existir entre los niveles de apoyo")
        return self


class EnvolventeOut(_Valor):
    tipo: str
    p_max_kpa: float
    fuerza_kn_m: float
    ka_gec4: Optional[float] = None
    ns_gec4: Optional[float] = None
    regimen_gec4: Optional[str] = None


class CargasApoyosOut(_Valor):
    niveles_m: List[float]
    reacciones_kn_m: List[float]
    reaccion_fondo_kn_m: float
    momento_max_servicio_knm_m: float
    residuo_kn_m: float


class EtapaOut(_Valor):
    numero: int
    profundidad_m: float
    apoyo_m: Optional[float]
    equilibrio: EquilibrioPantalla


class SecuenciaOut(_Valor):
    etapas: List[EtapaOut]
    etapa_momento: Optional[int]
    etapa_hincado: Optional[int]


class AnclajeOut(_Valor):
    nivel: int
    carga_kn: float
    capacidad_tensor_kn: float
    capacidad_tensor_lechada_kn: float
    capacidad_lechada_terreno_kn: float
    modo_gobierna: str
    cumple: bool
    bulbo_requerido_m: float
    presion_media_bulbo_kpa: float
    advertencias: List[str]


class ValorPantallaMultinivel(_Valor):
    envolvente: EnvolventeOut
    cargas_apoyos: CargasApoyosOut
    secuencia: Optional[SecuenciaOut]
    anclajes: List[AnclajeOut]


class ResultadoPantallaMultinivel(ResultadoMotor):
    valor: ValorPantallaMultinivel


def _envolvente(s: SolicitudPantallaMultinivel, caso: ts.CasoPantalla) -> tuple[pm.Envolvente, dict]:
    e, h = s.envolvente, caso.altura_m
    gamma = caso.estratos[0].gamma
    if e.tipo == "arena":
        return pm.envolvente_arena(caso), {}
    if len(caso.estratos) > 1:
        raise ValueError("envolventes de arcilla: un solo estrato (γ y Su constantes); para estratos use tipo 'arena' o "
                         "un análisis propio")
    su = caso.estratos[0].c_kpa
    if caso.estratos[0].phi_deg != 0 or su <= 0:
        raise ValueError("envolventes de arcilla: estrato no drenado (phi_deg = 0 y c_kpa = Su > 0)")
    if e.tipo == "arcilla_blanda":
        if e.m is None:
            raise ValueError("arcilla_blanda: indique m (Peck), sin valor por defecto")
        return pm.envolvente_arcilla_blanda(h, gamma, su, caso.sobrecarga_kpa, e.m, caso.nf_activo_m), {}
    if caso.sobrecarga_kpa > 0:                                              # #547: se ignoraba en silencio
        raise ValueError(f"la envolvente «{e.tipo}» no incluye la sobrecarga ({caso.sobrecarga_kpa:g} kPa) y el resultado quedaría del lado "
                         "inseguro: calcule con sobrecarga 0 y sume aparte el empuje de la sobrecarga con un método justificado")
    if e.tipo == "arcilla_firme":
        if e.coef is None:
            raise ValueError("arcilla_firme: indique coef entre 0,2 y 0,4")
        return pm.envolvente_arcilla_firme(h, gamma, e.coef, caso.nf_activo_m), {}
    if e.su_base_kpa is None or e.d_falla_m is None:
        raise ValueError("arcilla_blanda_gec4: indique su_base_kpa y d_falla_m")
    ka, ns, reg = pm.ka_gec4(h, gamma, su, e.su_base_kpa, e.d_falla_m)
    return (pm.envolvente_arcilla_blanda_gec4(h, gamma, su, e.su_base_kpa, e.d_falla_m, caso.nf_activo_m),
            {"ka_gec4": ka, "ns_gec4": ns, "regimen_gec4": reg})


def pantalla_multinivel_contrato(s: SolicitudPantallaMultinivel) -> ResultadoPantallaMultinivel:
    caso = s.caso()
    env, extra = _envolvente(s, caso)
    niv = tuple(s.niveles_apoyo_m)
    ca = pm.cargas_apoyos(env, niv)
    adv: List[str] = _aviso_peso_saturado(caso)
    sec = None
    if s.etapas is not None:
        q = s.etapas
        sq = pm.etapas(caso, niv, q.sobreexcavacion_m, q.fs_pasivo, factorizar=q.factorizar, factor_longitud=q.factor_longitud)
        sec = SecuenciaOut(etapas=[EtapaOut(numero=x.numero, profundidad_m=x.profundidad_m, apoyo_m=_f(x.apoyo_m),
                                            equilibrio=_equilibrio(x.resultado)) for x in sq.etapas],
                           etapa_momento=sq.etapa_momento, etapa_hincado=sq.etapa_hincado)
        adv.append("Etapas: cada etapa se resuelve con solo el último apoyo instalado; es una COTA para hallar la etapa "
                   "crítica y el hincado, no el momento de diseño (ese sale de la envolvente).")
        if any(x.resultado.sin_solucion for x in sq.etapas):
            adv.append("Alguna etapa no tiene solución de equilibrio con los factores dados.")
    anc = []
    for a in s.anclajes:
        x = pm.anclaje(ca.reacciones_kn_por_m[a.nivel - 1], a.separacion_m, a.inclinacion_deg, aps_mm2=a.aps_mm2,
                       fpu_mpa=a.fpu_mpa, fraccion_tensor=a.fraccion_tensor, d_tendon_mm=a.d_tendon_mm,
                       tau_tendon_lechada_kpa=a.tau_tendon_lechada_kpa, d_perforacion_mm=a.d_perforacion_mm,
                       tau_lechada_terreno_kpa=a.tau_lechada_terreno_kpa, fs_bulbo=a.fs_bulbo, bulbo_m=a.bulbo_m)
        anc.append(AnclajeOut(nivel=a.nivel, carga_kn=x.carga_kn, capacidad_tensor_kn=x.capacidad_tensor_kn,
                              capacidad_tensor_lechada_kn=x.capacidad_tensor_lechada_kn,
                              capacidad_lechada_terreno_kn=x.capacidad_lechada_terreno_kn, modo_gobierna=x.modo_gobierna,
                              cumple=x.cumple, bulbo_requerido_m=x.bulbo_requerido_m,
                              presion_media_bulbo_kpa=x.presion_media_bulbo_kpa, advertencias=list(x.advertencias)))
        if not x.cumple:
            adv.append(f"Anclaje del nivel {a.nivel}: no cumple (gobierna {x.modo_gobierna}).")
    if anc:
        adv.extend(anc[0].advertencias)
    if s.envolvente.tipo == "arcilla_blanda":
        adv.append("Arcilla blanda (Peck): p_max nunca baja de 0,3·γH; ese piso es de la literatura, no de la NSR-10 (HIPÓTESIS).")
    adv.append("H.8.3: la NSR-10 exige la secuencia completa de ejecución; esta respuesta no la reemplaza.")
    hip = pm.__doc__.split("HIPÓTESIS de investigación (no vienen de la NSR-10; números de la literatura, sin texto):")[1]
    return ResultadoPantallaMultinivel(
        valor=ValorPantallaMultinivel(
            envolvente=EnvolventeOut(tipo=env.tipo, p_max_kpa=env.p_max_kpa, fuerza_kn_m=env.fuerza_kn_por_m, **extra),
            cargas_apoyos=CargasApoyosOut(niveles_m=list(ca.niveles_m), reacciones_kn_m=list(ca.reacciones_kn_por_m),
                                          reaccion_fondo_kn_m=ca.reaccion_fondo_kn_por_m,
                                          momento_max_servicio_knm_m=ca.momento_max_knm_por_m, residuo_kn_m=ca.residuo_kn_por_m),
            secuencia=sec, anclajes=anc),
        unidad_si="profundidades en m; presiones en kPa; fuerzas por metro de frente en kN/m; carga de anclaje en kN",
        ecuacion="Envolvente aparente (Peck 1969 / GEC 4); reacciones por áreas tributarias con articulación en cada apoyo "
                 "interior; anclaje T = R·s/cosα contra tensor, tendón–lechada y lechada–terreno",
        referencia_normativa="NSR-10 H.5.1.2, H.5.1.2.3, H.8.3",
        supuestos=[l.strip("- ").strip() for l in hip.split("\n- ") if l.strip()],
        en_borde_dominio=bool(any(not a.cumple for a in anc)),
        advertencias=adv)


# ── 3. efecto sobre los vecinos ────────────────────────────────────────────────────────────────────────────────
class SolicitudVecinos(_Entrada):
    profundidad_m: float = Field(gt=0, le=30.0)
    clase_suelo: Literal["arena", "arcilla_firme", "arcilla_blanda"]
    d_cercano_m: float = Field(ge=0, le=200.0, description="Borde del vecino más cercano a la cara de la excavación")
    d_lejano_m: float = Field(gt=0, le=300.0)
    asentamiento_pared_m: Optional[float] = Field(None, ge=0, le=1.0, description="Medido o estimado; null = Fig. 59")
    fs_fondo: Optional[float] = Field(None, gt=0, le=20.0)
    fs_fondo_requerido: Optional[float] = Field(None, gt=0, le=5.0)
    columnas_m: Optional[List[Annotated[float, Field(ge=0, le=300.0)]]] = Field(None, min_length=2, max_length=MAX_COLUMNAS,
                                                                                 description="Distancias de las columnas del vecino")


class TamizadoOut(_Valor):
    categoria: int
    por_pendiente: int
    por_asentamiento: int
    etiqueta: str


class EfectoVecinoOut(_Valor):
    curva: str
    asentamiento_pared_m: float
    alcance_m: float
    en_zona: bool
    asentamiento_borde_cercano_m: float
    asentamiento_borde_lejano_m: float
    asentamiento_maximo_m: float
    asentamiento_diferencial_m: float
    pendiente_media: float = Field(description="Incluye giro rígido: NO es distorsión angular")
    pendiente_maxima: float
    tamizado_rankin: TamizadoOut
    referencia_lateral_m: Optional[List[float]]
    referencia_asentamiento_m: Optional[List[float]]


class DistorsionOut(_Valor):
    columnas_m: List[float]
    asentamientos_m: List[float]
    distorsion_por_vano: List[float]
    distorsion_maxima: float
    vano_critico_m: List[float]
    umbrales_wahls_alcanzados: List[str]
    giro_rigido: float
    beta_sin_giro_maxima: float = Field(description="Descriptiva (HIPÓTESIS, sin fuente leída)")


class ValorVecinos(_Valor):
    aviso: str
    efecto: EfectoVecinoOut
    distorsion: Optional[DistorsionOut]


class ResultadoVecinos(ResultadoMotor):
    valor: ValorVecinos


def vecinos_contrato(s: SolicitudVecinos) -> ResultadoVecinos:
    if s.d_lejano_m <= s.d_cercano_m:
        raise ValueError("d_lejano_m debe ser mayor que d_cercano_m")
    e = mv.efecto_vecino(s.profundidad_m, s.clase_suelo, s.d_cercano_m, s.d_lejano_m,
                         asentamiento_pared_m=s.asentamiento_pared_m, fs_fondo=s.fs_fondo,
                         fs_fondo_requerido=s.fs_fondo_requerido)
    dist = None
    if s.columnas_m is not None:
        d = mv.distorsion_columnas(s.profundidad_m, s.clase_suelo, s.columnas_m, s.asentamiento_pared_m)
        dist = DistorsionOut(columnas_m=list(d.columnas_m), asentamientos_m=list(d.asentamientos_m),
                             distorsion_por_vano=list(d.distorsion_por_vano), distorsion_maxima=d.distorsion_maxima,
                             vano_critico_m=list(d.vano_critico), umbrales_wahls_alcanzados=list(d.umbrales_wahls_alcanzados),
                             giro_rigido=d.giro_rigido, beta_sin_giro_maxima=d.beta_sin_giro_maxima)
    t = e.tamizado
    return ResultadoVecinos(
        valor=ValorVecinos(aviso=e.aviso, efecto=EfectoVecinoOut(
            curva=e.curva, asentamiento_pared_m=e.asentamiento_pared_m, alcance_m=e.alcance_m, en_zona=e.en_zona,
            asentamiento_borde_cercano_m=e.asentamiento_borde_cercano_m, asentamiento_borde_lejano_m=e.asentamiento_borde_lejano_m,
            asentamiento_maximo_m=e.asentamiento_maximo_m, asentamiento_diferencial_m=e.asentamiento_diferencial_m,
            pendiente_media=e.pendiente_media, pendiente_maxima=e.pendiente_maxima,
            tamizado_rankin=TamizadoOut(categoria=t.categoria, por_pendiente=t.por_pendiente,
                                        por_asentamiento=t.por_asentamiento, etiqueta=t.etiqueta),
            referencia_lateral_m=list(e.referencia_lateral_m) if e.referencia_lateral_m else None,
            referencia_asentamiento_m=list(e.referencia_asentamiento_m) if e.referencia_asentamiento_m else None),
            distorsion=dist),
        unidad_si="distancias y asentamientos en m; pendientes y distorsiones adimensionales",
        ecuacion="s(x) = s0·forma(x/H) de la Fig. 59 de GEC 4; tamizado de Rankin (Tabla 7-9); distorsión |Δs|/l por vano (Tabla 7-8)",
        referencia_normativa="NSR-10 H.5.1.3.2 (sin método: todo el cálculo es HIPÓTESIS empírica); FHWA-IF-99-015, FHWA-NHI-10-034",
        supuestos=["Envolvente empírica de FHWA GEC 4 (Fig. 59), no una predicción de esta obra.",
                   "No calcula el movimiento de la pared (interacción suelo-estructura, #547 F6).",
                   "Tamizado de Rankin: la categoría es la más severa entre pendiente y asentamiento (lectura propia)."],
        en_borde_dominio=bool(t.categoria >= 3),
        advertencias=[e.aviso, *e.advertencias])
