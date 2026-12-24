"""Movimiento de tierras: paso entre volumen en banco, suelto y compactado por conservación de la masa seca (#1460, L3).

    V_banco·γd_banco = V_suelto·γd_suelto = V_compactado·γd_compactado          γd = γ/(1 + w)

Con densidades medidas la conversión es una identidad. No hay factores típicos por clase de suelo: si falta una densidad, la
respuesta dice cuál. Las densidades van en g/cm³ (= t/m³), como en el resto del laboratorio.
"""
from __future__ import annotations

import math
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import schemas_salida as sal

RHO_AGUA = 1.0              # g/cm³
Z_80 = 1.2815515655446004   # cuantil 0,90 de la normal: intervalo central del 80 %
_ORDEN = ("banco", "suelto", "compactado")


class _Entrada(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class DensidadEstado(_Entrada):
    """Densidad de un estado: la seca, o la húmeda con su humedad."""
    seca_gcm3: Optional[float] = Field(None, gt=0, le=4, allow_inf_nan=False, description="Densidad seca (g/cm³)")
    humeda_gcm3: Optional[float] = Field(None, gt=0, le=5, allow_inf_nan=False,
                                         description="Densidad húmeda (g/cm³); exige la humedad")
    humedad_pct: Optional[float] = Field(None, ge=0, le=500, allow_inf_nan=False,
                                         description="Humedad gravimétrica (%); con ella se calcula la masa húmeda")
    desviacion_seca_gcm3: Optional[float] = Field(None, ge=0, le=1, allow_inf_nan=False,
                                                  description="Desviación estándar de la densidad seca (g/cm³)")

    @model_validator(mode="after")
    def _una_densidad(self):
        if (self.seca_gcm3 is None) == (self.humeda_gcm3 is None):
            raise ValueError("Indique la densidad seca o la húmeda, solo una de las dos.")
        if self.humeda_gcm3 is not None and self.humedad_pct is None:
            raise ValueError("Con la densidad húmeda hace falta la humedad para obtener la densidad seca.")
        return self

    @property
    def seca(self) -> float:
        return self.seca_gcm3 if self.seca_gcm3 is not None else self.humeda_gcm3 / (1 + self.humedad_pct / 100)


class CompactadoPorProctor(_Entrada):
    """Relleno especificado como porcentaje de la densidad seca máxima de un Proctor."""
    densidad_seca_maxima_gcm3: float = Field(..., gt=0, le=4, allow_inf_nan=False)
    ensayo: Literal["NORMAL", "MODIFICADO"] = Field(..., description="NORMAL: INV E-141; MODIFICADO: INV E-142")
    grado_compactacion_pct: float = Field(..., ge=50, le=115, allow_inf_nan=False,
                                          description="Grado de compactación que exige la especificación del proyecto")
    sobretamanos: Literal["SIN_SOBRETAMANOS", "CORREGIDO_INV_E_143", "NO_DECLARADO"] = "NO_DECLARADO"
    humedad_pct: Optional[float] = Field(None, ge=0, le=500, allow_inf_nan=False, description="Humedad de colocación (%)")
    desviacion_maxima_gcm3: Optional[float] = Field(None, ge=0, le=1, allow_inf_nan=False)
    desviacion_grado_pct: Optional[float] = Field(None, ge=0, le=20, allow_inf_nan=False)


class SolicitudEstadosVolumetricos(_Entrada):
    volumen_m3: float = Field(..., gt=0, le=1e9, allow_inf_nan=False)
    estado: Literal["banco", "suelto", "compactado"] = Field(..., description="Estado en que se midió el volumen")
    banco: Optional[DensidadEstado] = Field(None, description="Suelo natural antes de excavar (INV E-161 o E-162)")
    suelto: Optional[DensidadEstado] = Field(None, description="Material excavado, en volqueta o acopio")
    compactado: Optional[DensidadEstado] = Field(None, description="Relleno medido en campo")
    compactado_proctor: Optional[CompactadoPorProctor] = Field(None, description="Relleno según la especificación")
    gs: Optional[float] = Field(None, ge=2, le=5, allow_inf_nan=False,
                                description="Gravedad específica de los sólidos: da el grado de saturación y descarta densidades imposibles")

    @model_validator(mode="after")
    def _datos_suficientes(self):
        if self.compactado is not None and self.compactado_proctor is not None:
            raise ValueError("Indique el compactado medido o el del Proctor, no los dos.")
        dados = {e for e in _ORDEN if getattr(self, e) is not None}
        if self.compactado_proctor is not None:
            dados.add("compactado")
        if self.estado not in dados:
            raise ValueError(f"Falta la densidad del estado «{self.estado}», en el que se midió el volumen.")
        if len(dados) < 2:
            raise ValueError("Para convertir hace falta la densidad de otro estado, además del estado en que se midió el volumen.")
        return self


def densidad_seca_saturacion(gs: float, humedad_pct: float) -> float:
    """Densidad seca con todos los vacíos llenos de agua: ninguna muestra puede superarla a esa humedad."""
    return gs * RHO_AGUA / (1 + humedad_pct / 100 * gs)


def _saturacion_pct(gs: Optional[float], seca: float, humedad_pct: Optional[float]) -> Optional[float]:
    """S = w·Gs/e, con e = Gs·ρw/γd − 1."""
    if gs is None or humedad_pct is None:
        return None
    e = gs * RHO_AGUA / seca - 1
    return humedad_pct * gs / e if e > 0 else None


def _cv(partes: list[tuple[Optional[float], float]]) -> Optional[float]:
    """Coeficiente de variación de un producto de factores independientes (primer orden); None si falta una desviación."""
    if any(d is None for d, _ in partes):
        return None
    return math.sqrt(sum((d / v) ** 2 for d, v in partes))


def _densidades(s: SolicitudEstadosVolumetricos) -> dict[str, tuple[float, Optional[float], Optional[float]]]:
    """estado -> (densidad seca, humedad %, coeficiente de variación)."""
    d = {}
    for e in _ORDEN:
        x = getattr(s, e)
        if x is not None:
            d[e] = (x.seca, x.humedad_pct, _cv([(x.desviacion_seca_gcm3, x.seca)]))
    p = s.compactado_proctor
    if p is not None:
        d["compactado"] = (p.densidad_seca_maxima_gcm3 * p.grado_compactacion_pct / 100, p.humedad_pct,
                           _cv([(p.desviacion_maxima_gcm3, p.densidad_seca_maxima_gcm3),
                                (p.desviacion_grado_pct, p.grado_compactacion_pct)]))
    return d


def _exigir_posibles(d: dict, gs: float) -> None:
    for e, (seca, w, _) in d.items():
        tope = densidad_seca_saturacion(gs, w if w is not None else 0)
        if seca > tope:
            con = f"con {w:g} % de humedad" if w is not None else "aun sin agua"
            raise ValueError(f"La densidad seca del estado «{e}» ({seca:.3f} g/cm³) supera la de saturación completa "
                             f"({tope:.3f} g/cm³ {con} y Gs = {gs:g}): revise la densidad, la humedad o Gs.")


def _factor(d: dict, origen: str, destino: str) -> Optional[float]:
    """m³ en `destino` por cada m³ en `origen`."""
    return d[origen][0] / d[destino][0] if origen in d and destino in d else None


def estados_volumetricos(s: SolicitudEstadosVolumetricos) -> sal.ResultadoEstadosVolumetricos:
    d = _densidades(s)
    if s.gs is not None:
        _exigir_posibles(d, s.gs)
    seca0, _, cv0 = d[s.estado]
    masa = s.volumen_m3 * seca0
    estados, sin_rango = [], []
    for e in _ORDEN:
        if e not in d:
            continue
        seca, w, cv = d[e]
        v = s.volumen_m3 if e == s.estado else masa / seca
        rango = None
        if e != s.estado:
            if cv is None or cv0 is None:
                sin_rango.append(e)
            else:
                k = math.exp(Z_80 * math.hypot(cv, cv0))
                rango = sal.RangoVolumen(minimo_m3=v / k, maximo_m3=v * k)
        estados.append(sal.EstadoVolumetrico(estado=e, volumen_m3=v, densidad_seca_gcm3=seca, humedad_pct=w,
                                             masa_humeda_t=None if w is None else masa * (1 + w / 100),
                                             saturacion_pct=_saturacion_pct(s.gs, seca, w), rango_80=rango))

    adv, exp = [], _factor(d, "banco", "suelto")
    faltan = [e for e in _ORDEN if e not in d]
    if faltan:
        adv.append(f"Sin la densidad del estado {' ni '.join(f'«{e}»' for e in faltan)} no se calcula ese volumen: "
                   "no se usa un factor típico.")
    if sin_rango:
        adv.append("Sin la desviación estándar de las densidades no se da un rango: el volumen es un valor puntual.")
    if any(x.humedad_pct is None for x in estados):
        adv.append("La masa húmeda, que es la que carga la volqueta, solo se calcula en los estados con humedad.")
    if s.gs is None:
        adv.append("Sin Gs no se comprobó que las densidades queden por debajo de la saturación completa.")
    denso = exp is not None and exp <= 1
    if denso:
        adv.append("El suelto no es menos denso que el banco: es posible en arenas muy sueltas, pero revise las dos mediciones.")
    p = s.compactado_proctor
    if p is not None and p.sobretamanos == "NO_DECLARADO":
        adv.append("No se declaró si el material tiene sobretamaños: si los tiene, el Proctor necesita la corrección INV E-143.")
    if p is not None and p.grado_compactacion_pct > 100:
        adv.append("El grado de compactación pasa de 100 % del Proctor indicado: confirme si la especificación usa el normal o el "
                   "modificado.")
    banco_comp = _factor(d, "compactado", "banco")
    if banco_comp is not None and banco_comp < 1:
        adv.append("El suelo natural es más denso que el relleno: cada m³ de corte rinde más de 1 m³ compactado.")
    adv.append("No incluye pérdidas, descapote, material no apto ni asentamiento del relleno.")

    sup = ["la masa seca no cambia entre estados: sin pérdidas ni mezcla con otro material",
           "las densidades representan todo el volumen indicado"]
    if p is not None:
        ensayo = "normal (INV E-141)" if p.ensayo == "NORMAL" else "modificado (INV E-142)"
        sup.append(f"relleno al {p.grado_compactacion_pct:g} % del Proctor {ensayo}")
    if any(x.rango_80 for x in estados):
        sup.append("rango del 80 %: densidades independientes y lognormales, volumen de entrada sin error")
    return sal.ResultadoEstadosVolumetricos(
        valor=sal.ValorEstadosVolumetricos(
            estado_medido=s.estado, masa_seca_t=masa, estados=estados, estados_sin_densidad=faltan,
            expansion_banco_a_suelto_pct=None if exp is None else 100 * (exp - 1),
            banco_por_m3_compactado=banco_comp, suelto_por_m3_compactado=_factor(d, "compactado", "suelto")),
        unidad_si="m³", ecuacion="V_destino = V_origen·γd_origen/γd_destino; γd = γ/(1 + w); γd_compactado = GC·γd_máx; S = w·Gs/(Gs·ρw/γd − 1)",
        referencia_normativa="Conservación de la masa seca; ensayos INV E-141, E-142, E-143, E-161 y E-162 (2012)",
        supuestos=sup, en_borde_dominio=denso or bool(p and p.grado_compactacion_pct > 100), advertencias=adv)
