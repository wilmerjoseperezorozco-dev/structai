"""Entradas y salidas tipadas de motor-dinamica F2 (#1241): integración numérica y espectro de respuesta."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import Field, model_validator

from .schemas import FUERZA_MAX, PropiedadesSistema, PuntoCarga, ResultadoMotor, Sistema1GDL, Verificacion, _M

G_ESTANDAR = 9.80665      # m/s², gravedad estándar (convención para registros en fracción de g)
PASOS_MAX = 10000         # pasos de la integración que se devuelven
MUESTRAS_MAX = 20000      # muestras del acelerograma
ACEL_MAX = 100.0          # m/s² (≈ 10 g: por encima de cualquier registro instrumental)


class Acelerograma(_M):
    paso_s: float = Field(ge=0.001, le=0.1, description="Δt de muestreo del registro")
    valores: List[float] = Field(min_length=2, max_length=MUESTRAS_MAX, description="Aceleración del terreno, en la unidad declarada")
    unidad: Literal["m/s2", "g"] = Field(description="Sin unidad declarada no se procesa")
    fuente: str = Field(min_length=3, max_length=240, description="Estación, evento y componente, o archivo de origen")

    @model_validator(mode="after")
    def _rango(self):
        f = G_ESTANDAR if self.unidad == "g" else 1.0
        if any(abs(a) * f > ACEL_MAX for a in self.valores):
            raise ValueError(f"Hay muestras por encima de {ACEL_MAX:g} m/s²: revise la unidad del registro")
        return self

    def en_m_s2(self) -> List[float]:
        f = G_ESTANDAR if self.unidad == "g" else 1.0
        return [a * f for a in self.valores]


class PuntoIntegracion(_M):
    t_s: float
    u_m: float
    v_m_s: float
    a_m_s2: float = Field(description="Aceleración relativa ü")


class SolicitudIntegracion(_M):
    sistema: Sistema1GDL
    metodo: Literal["newmark_promedio", "newmark_lineal", "diferencia_central"]
    paso_s: float = Field(gt=0, description="Δt de la integración")
    duracion_s: float = Field(gt=0)
    excitacion: Literal["fuerza", "aceleracion_base"]
    carga_tabulada: Optional[List[PuntoCarga]] = Field(default=None, min_length=2, max_length=2000)
    acelerograma: Optional[Acelerograma] = None
    desplazamiento_inicial_m: float = Field(ge=-1e3, le=1e3)
    velocidad_inicial_m_s: float = Field(ge=-1e4, le=1e4)

    @model_validator(mode="after")
    def _datos(self):
        if self.excitacion == "fuerza" and (self.carga_tabulada is None or self.acelerograma is not None):
            raise ValueError("excitacion = fuerza exige carga_tabulada y no admite acelerograma")
        if self.excitacion == "aceleracion_base" and (self.acelerograma is None or self.carga_tabulada is not None):
            raise ValueError("excitacion = aceleracion_base exige acelerograma y no admite carga_tabulada")
        if self.carga_tabulada is not None:
            ts = [p.t_s for p in self.carga_tabulada]
            if any(b <= a for a, b in zip(ts, ts[1:])):
                raise ValueError("Los tiempos de la carga tabulada deben ser estrictamente crecientes")
        n = self.duracion_s / self.paso_s
        if n > PASOS_MAX:
            raise ValueError(f"duracion/paso = {n:.0f} pasos supera {PASOS_MAX}: aumente Δt o acorte la duración")
        if round(n) < 1 or abs(n - round(n)) > 1e-6 * max(n, 1):                # menos de un paso daba solo t = 0 (#1241)
            raise ValueError("La duración debe ser un múltiplo entero del paso de integración")
        return self


class Estabilidad(_M):
    condicional: bool
    limite_paso_sobre_tn: Optional[float] = Field(description="Δt/Tn máximo: 1/π (diferencia central), √3/π (aceleración lineal)")
    paso_sobre_tn: float
    alargamiento_periodo_estimado: Optional[float] = Field(description="ΔT/T = (πΔt/Tn)/atan(πΔt/Tn) − 1 ≈ (π²/3)(Δt/Tn)² para aceleración promedio")


class ValorIntegracion(_M):
    propiedades: PropiedadesSistema
    metodo: str
    estabilidad: Estabilidad
    historia: List[PuntoIntegracion]
    desplazamiento_max_abs_m: float
    tiempo_desplazamiento_max_s: float
    error_max_contra_referencia_m: float = Field(description="Contra RK4 con Δt ≤ Tn/400: error de discretización del método")
    error_relativo_contra_referencia: float
    verificacion: Verificacion
    pasos: List[str]


class ResultadoIntegracion(ResultadoMotor):
    valor: ValorIntegracion


class EspectroNSR10(_M):
    """Parámetros de A.2.6 que declara quien llama (sin valores por defecto)."""
    aa: float = Field(gt=0, le=0.5)
    av: float = Field(gt=0, le=0.5)
    fa: float = Field(gt=0, le=3.0)
    fv: float = Field(gt=0, le=4.0)
    coef_importancia: float = Field(ge=1.0, le=1.5)

    @model_validator(mode="after")
    def _periodos_en_orden(self):
        """A.2.6 define la rama 1/T entre TC y TL. Con TC > TL esa rama no existe y el espectro saltaba en TC (#1241)."""
        tc, tl = 0.48 * self.av * self.fv / (self.aa * self.fa), 2.4 * self.fv
        if tc > tl:
            raise ValueError(f"TC = {tc:.3g} s queda después de TL = {tl:.3g} s y el espectro de A.2.6 no está definido así. Pasa cuando Av "
                             "supera 5·Aa·Fa: revise Aa, Av y Fa del sitio")
        return self


class SolicitudEspectro(_M):
    acelerograma: Acelerograma
    razon_amortiguamiento: float = Field(ge=0, lt=1)
    periodos_s: List[float] = Field(min_length=1, max_length=200)
    nsr10: Optional[EspectroNSR10] = Field(default=None, description="Si se da, compara con el espectro de diseño A.2.6")

    @model_validator(mode="after")
    def _periodos(self):
        if any(not 0.02 <= t <= 20 for t in self.periodos_s):
            raise ValueError("Los periodos deben estar entre 0,02 y 20 s")
        if any(b <= a for a, b in zip(self.periodos_s, self.periodos_s[1:])):
            raise ValueError("Los periodos deben ser estrictamente crecientes")
        return self


class PuntoEspectral(_M):
    periodo_s: float
    sd_m: float
    psv_m_s: float = Field(description="Pseudovelocidad ωn·Sd")
    psa_m_s2: float = Field(description="Pseudoaceleración ωn²·Sd")
    psa_g: float
    sa_diseno_nsr10_g: Optional[float] = None
    relacion_registro_diseno: Optional[float] = None


class PeriodosNSR10(_M):
    t0_s: float = Field(description="T0 = 0,1·Av·Fv/(Aa·Fa), A.2.6-6")
    tc_s: float = Field(description="TC = 0,48·Av·Fv/(Aa·Fa), A.2.6-2")
    tl_s: float = Field(description="TL = 2,4·Fv, A.2.6-4")


class ValorEspectro(_M):
    puntos: List[PuntoEspectral]
    aceleracion_maxima_terreno_m_s2: float
    aceleracion_maxima_terreno_g: float
    periodo_psa_max_s: float
    psa_max_g: float
    periodos_nsr10: Optional[PeriodosNSR10]
    comparacion_nsr10: Optional[str]
    verificacion: Verificacion
    pasos: List[str]


class ResultadoEspectro(ResultadoMotor):
    valor: ValorEspectro


__all__ = ["Acelerograma", "EspectroNSR10", "FUERZA_MAX", "ResultadoEspectro", "ResultadoIntegracion",
           "SolicitudEspectro", "SolicitudIntegracion"]
