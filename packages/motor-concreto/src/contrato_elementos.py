"""Viga y columna sueltas con contrato uniforme (#445): el ingeniero trae sus solicitaciones y revisa un elemento.

No hay física nueva: se llaman `diseno_viga.disenar` y `columna.disenar_columna`, las mismas funciones que usa el
orquestador en el edificio 3D. Aquí solo se arma la demanda desde una solicitud explícita y se tipa la salida.

- Materiales, recubrimiento y nivel de disipación son obligatorios: no hay valores por defecto físicos.
- Columna uniaxial en el plano de flexión (lo que implementa columna.py); el biaxial queda pendiente (#445).
- En DES la columna exige el nudo (ΣMnb y tipo): sin él, el chequeo columna fuerte–viga débil (C.21.6.2.2) no se
  evaluaría y la columna pasaría sin verificarse.
"""
from __future__ import annotations

from typing import Annotated, List, Literal, Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import schemas_salida as sal
from contrato_motor.entradas import EnteroEstricto, MagnitudFinita  # noqa: E402  (#714: rechaza true/false, NaN y ±inf)
from .columna import (AXIAL_BAJO, DELTA_S_MAX, RAZON_SEGUNDO_ORDEN_MAX, DemandaColumna, SeccionColumna, axial_bajo, curva,
                      disenar_columna, momentos_diseno, segundo_orden)
from .diseno_viga import DemandaViga, disenar
from .viga import AREA_MM2, FYT_MAX_CORTANTE_MPA, Materiales, verificar_fc_capacidad

_UTILIZACION_BORDE = 0.95
_PUNTOS_DIAGRAMA = 40


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class MaterialesConcreto(_Base):
    fc_mpa: MagnitudFinita = Field(..., ge=17, le=56, description="f'c (C.1.1.1: mínimo 17 MPa; DMO y DES ≥ 21 MPa, C.21.1.4.2)")
    fy_mpa: MagnitudFinita = Field(..., ge=240, le=550, description="fy del refuerzo longitudinal")
    fyt_mpa: MagnitudFinita = Field(..., ge=240, le=550, description="fyt de estribos")


class DemandaVigaEntrada(_Base):
    luz_libre_m: MagnitudFinita = Field(..., gt=0, le=30, description="ln entre caras de columna")
    m_neg_apoyo_kn_m: MagnitudFinita = Field(..., ge=0, le=20_000, description="|M⁻| máximo en la cara de cualquier apoyo")
    m_pos_apoyo_kn_m: MagnitudFinita = Field(..., ge=0, le=20_000, description="M⁺ máximo en la cara (inversión por sismo)")
    m_pos_vano_kn_m: MagnitudFinita = Field(..., ge=0, le=20_000, description="M⁺ máximo en la luz")
    v_max_kn: MagnitudFinita = Field(..., ge=0, le=20_000, description="|V| máximo de las combinaciones en la cara")
    v_gravedad_kn: MagnitudFinita = Field(..., ge=0, le=20_000, description="|V| de 1,2D + 1,0L en la cara")
    w_gravedad_kn_m: MagnitudFinita = Field(..., ge=0, le=2_000, description="1,2D + 1,0L sobre la viga (para Ve por capacidad)")
    v_centro_kn: MagnitudFinita = Field(..., ge=0, le=20_000, description="|V| máximo a 2h de la cara (zona central)")


class SolicitudVigaConcreto(_Base):
    b_mm: MagnitudFinita = Field(..., ge=150, le=1500)
    h_mm: MagnitudFinita = Field(..., ge=200, le=2500)
    nivel: Literal["DMI", "DMO", "DES"]
    materiales: MaterialesConcreto
    recubrimiento_mm: MagnitudFinita = Field(..., ge=20, le=100, description="Recubrimiento libre al estribo (C.7.7)")
    demanda: DemandaVigaEntrada
    columna_c1_mm: Optional[MagnitudFinita] = Field(None, gt=0, le=3000, description="Columna paralela a la viga (DES, C.21.5.1.4)")
    columna_c2_mm: Optional[MagnitudFinita] = Field(None, gt=0, le=3000, description="Columna perpendicular a la viga")

    @model_validator(mode="after")
    def _fc_capacidad(self):
        verificar_fc_capacidad(self.materiales.fc_mpa, self.nivel)   # C.21.1.4.2 (#474)
        if self.nivel == "DES" and (self.columna_c1_mm is None or self.columna_c2_mm is None):
            raise ValueError("en DES se requieren columna_c1_mm y columna_c2_mm (C.21.5.1.4 y C.21.7.2.3; #559 D-04)")
        return self


class CombinacionColumna(_Base):
    pu_kn: MagnitudFinita = Field(..., ge=-50_000, le=100_000, description="Pu, compresión positiva")
    m_gravedad_sup_kn_m: MagnitudFinita = Field(..., ge=-20_000, le=20_000, description="Momento de cargas no sísmicas, extremo superior")
    m_gravedad_inf_kn_m: MagnitudFinita = Field(..., ge=-20_000, le=20_000)
    m_sismo_sup_kn_m: MagnitudFinita = Field(0.0, ge=-20_000, le=20_000, description="Momento de sismo (0 si la combinación no tiene E)")
    m_sismo_inf_kn_m: MagnitudFinita = Field(0.0, ge=-20_000, le=20_000)
    con_sismo: bool = Field(..., description="True si la combinación incluye E (se usa para Ve y el nudo)")


class NudoColumna(_Base):
    interior: bool = Field(..., description="Nudo interior (vigas a ambos lados) o exterior")
    suma_mnb_kn_m: MagnitudFinita = Field(..., gt=0, le=50_000, description="ΣMnb de las vigas que llegan al nudo (C.21.6.2.2)")
    pu_columna_superior_kn: Optional[List[Annotated[MagnitudFinita, Field(ge=-50_000, le=100_000)]]] = Field(
        None, max_length=500, description="Pu de la columna de arriba en las mismas combinaciones con sismo; ausente en el último piso")


class SolicitudColumnaConcreto(_Base):
    h_mm: MagnitudFinita = Field(..., ge=200, le=2500, description="Canto en el plano de flexión")
    b_mm: MagnitudFinita = Field(..., ge=200, le=2500)
    nivel: Literal["DMI", "DMO", "DES"]
    materiales: MaterialesConcreto
    recubrimiento_mm: MagnitudFinita = Field(..., ge=20, le=100)
    combinaciones: List[CombinacionColumna] = Field(..., min_length=1, max_length=200)
    v_max_kn: MagnitudFinita = Field(..., ge=0, le=50_000, description="Cortante máximo de las combinaciones (con δs)")
    v_sismo_kn: MagnitudFinita = Field(..., ge=0, le=50_000, description="Cortante producido solo por E (con δs)")
    delta_s: MagnitudFinita = Field(..., ge=1.0, le=2.5, description="1/(1−Q) del entrepiso; 1,0 si Q ≤ 0,05; ≤ 1,5 (C.10.10.7.3)")
    k: MagnitudFinita = Field(..., ge=0.5, le=3.0, description="Factor de longitud efectiva (lo aporta el ingeniero); ≥ 1 si δs > 1 (C.10.10.7.2)")
    luz_libre_m: MagnitudFinita = Field(..., gt=0, le=20, description="ℓu")
    beta_dns: MagnitudFinita = Field(..., ge=0, le=1, description="1,2D / (1,2D + 1,6L) para EI (C.10-15)")
    nudo: Optional[NudoColumna] = Field(None, description="Obligatorio en DES (C.21.6.2.2); en DMO, sin él no se verifica C.21.3.6.2")

    @model_validator(mode="after")
    def _coherencia(self):
        verificar_fc_capacidad(self.materiales.fc_mpa, self.nivel)   # C.21.1.4.2 (#474)
        if self.nivel == "DES" and self.nudo is None:
            raise ValueError("En DES el nudo es obligatorio: sin ΣMnb no se puede verificar columna fuerte–viga débil "
                             "(NSR-10 C.21.6.2.2) y la columna pasaría sin evaluarse.")
        n_sis = sum(c.con_sismo for c in self.combinaciones)
        if self.nudo is not None and self.nudo.pu_columna_superior_kn is not None:
            esperado = n_sis or len(self.combinaciones)
            if len(self.nudo.pu_columna_superior_kn) != esperado:
                raise ValueError(f"pu_columna_superior_kn debe traer {esperado} valores (uno por combinación con sismo).")
        if self.delta_s > DELTA_S_MAX + 1e-9:
            raise ValueError(f"δs = {self.delta_s:.3f} > {DELTA_S_MAX}: con 1/(1−Q) por encima de 1,5 δs debe calcularse con un "
                             "análisis elástico de segundo orden o con ΣPu/(0,75·ΣPc) (NSR-10 C.10.10.7.3, C.10.10.7.4); "
                             "este motor no hace ninguno de los dos. Rigidice el entrepiso o use ese análisis.")
        if self.delta_s > 1.0 and self.k < 1.0:
            raise ValueError(f"k = {self.k:.2f} < 1,0 con δs > 1,0 (entrepiso con desplazamiento lateral): en ese caso k no "
                             "debe ser menor de 1,0 (NSR-10 C.10.10.7.2). Con Q ≤ 0,05 use δs = 1,0.")
        return self


def _verifs(vs) -> list[sal.VerificacionSalida]:
    return [sal.VerificacionSalida(nombre=v.nombre, demanda=float(v.demanda), capacidad=float(v.capacidad),
                                   unidad=v.unidad, cumple=bool(v.cumple), norma=v.norma, nota=v.nota) for v in vs]


def _utilizacion(vs) -> float:
    return max((v.demanda / v.capacidad for v in vs if v.capacidad > 0), default=0.0)


def _nota_fyt(m: MaterialesConcreto) -> list[str]:
    """Nota visible cuando el fyt dado supera el tope de cortante (#475)."""
    if m.fyt_mpa <= FYT_MAX_CORTANTE_MPA:
        return []
    return [f"fyt = {m.fyt_mpa:g} MPa: en el cortante (Vs y Av,mín) se usa {FYT_MAX_CORTANTE_MPA:g} MPa (C.11.4.2, "
            f"C.21.1.5.5); el confinamiento usa el fyt dado."]


def _materiales(m: MaterialesConcreto) -> Materiales:
    return Materiales(fc=m.fc_mpa, fy=m.fy_mpa, fyt=m.fyt_mpa)


# ── Viga ────────────────────────────────────────────────────────────────────

def demanda_viga(d: DemandaVigaEntrada) -> DemandaViga:
    return DemandaViga(luz_libre_m=d.luz_libre_m, M_neg_apoyo=d.m_neg_apoyo_kn_m, M_pos_apoyo=d.m_pos_apoyo_kn_m,
                       M_pos_vano=d.m_pos_vano_kn_m, V_max=d.v_max_kn, V_gravedad=d.v_gravedad_kn,
                       w_grav=d.w_gravedad_kn_m, V_centro=d.v_centro_kn)


def viga_contrato(s: SolicitudVigaConcreto) -> sal.ResultadoVigaConcreto:
    disenos = disenar(s.b_mm, s.h_mm, demanda_viga(s.demanda), s.nivel, _materiales(s.materiales),
                      recubrimiento=s.recubrimiento_mm, columna_c1=s.columna_c1_mm, columna_c2=s.columna_c2_mm)
    disenos = sorted(disenos, key=lambda x: ((x.n_sup + x.n_inf) * AREA_MM2[x.dia], x.n_estribos))
    armados = [sal.ArmadoViga(barra=x.dia, n_superior=x.n_sup, n_inferior=x.n_inf,
                              as_superior_mm2=x.n_sup * AREA_MM2[x.dia], as_inferior_mm2=x.n_inf * AREA_MM2[x.dia],
                              estribo=x.estribo_dia, s_confinamiento_mm=x.s_conf, s_centro_mm=x.s_centro,
                              n_estribos=x.n_estribos, ganchos_por_estribo=x.ganchos_por_estribo, n_ganchos=x.n_ganchos,
                              verificaciones=_verifs(x.verificaciones)) for x in disenos]
    gran_altura = s.demanda.luz_libre_m * 1000 <= 4 * s.h_mm
    avisos = []
    if gran_altura:
        # #1051: los armados (si los hay) solo pasan las verificaciones de viga ordinaria; no se emite diseño aplicable
        avisos.append("Con luz libre ℓn ≤ 4h es una viga de gran altura (NSR-10 C.10.7.1): se diseña con análisis no "
                      "lineal o el Apéndice C-A (puntal-tensor) y su cortante con C.11.7, que este motor no cubre. "
                      + ("Los armados listados solo pasan las verificaciones de viga ordinaria: NO validan el diseño. "
                         if disenos else "") + "Reduzca h o use otro método.")
    if not disenos:
        avisos.append("Ningún armado de una capa (barras #4 a #8, estribos #3 o #4) cumple las verificaciones de viga "
                      "ordinaria con esta sección y nivel" + (": revise las demandas." if gran_altura
                                                              else ": aumente b o h, o revise las demandas."))
    return sal.ResultadoVigaConcreto(
        valor=sal.ValorVigaConcreto(b_mm=s.b_mm, h_mm=s.h_mm, nivel=s.nivel, factible=bool(disenos), armados=armados,
                                    alcance="fuera_de_alcance_viga_gran_altura" if gran_altura else "metodo_ordinario",
                                    diseno_aplicable=None if gran_altura else bool(disenos)),
        unidad_si="mm, mm², kN, kN·m",
        ecuacion="φMn = φ·As·fy·(d − a/2) ≥ Mu; φ(Vc + Vs) ≥ Ve, Ve por capacidad en DMO/DES",
        referencia_normativa="NSR-10 C.9.3, C.10.2–C.10.5, C.11.4, C.21.3.4, C.21.5",
        supuestos=["Una capa de barras por cara, mismo diámetro arriba y abajo, barras continuas en toda la luz.",
                   "Estribos de 2 ramas (en DMO y DES, más ganchos suplementarios en la zona de confinamiento para el "
                   "soporte lateral de C.21.3.4.7 / C.21.5.3.3 con C.7.10.5.3, sin sumarlos a Av); "
                   "sin axial, sin torsión, sin empalmes ni anclajes, sin deflexiones (#292).",
                   "Las demandas las trae el ingeniero desde su análisis; el motor no las verifica.",
                   "En DES no verifica el nudo viga-columna (refuerzo transversal y cortante del nudo, C.21.7.3 y C.21.7.4; #418).",
                   "En DMO/DES el acero debe cumplir NTC 2289 (A706) con los límites de C.21.1.5.2; el motor no lo verifica.",
                   "Se supone la viga centrada en el apoyo: excentricidad entre ejes de viga y columna ≤ 25 % del ancho "
                   "del apoyo (C.21.3.4.2 en DMO); el motor no la verifica.",
                   "Viga de gran altura solo por ℓn ≤ 4h (C.10.7.1 a): el caso de cargas concentradas a menos de 2h de "
                   "la cara del apoyo (C.10.7.1 b) no se clasifica porque la solicitud no trae su ubicación; con esas "
                   "cargas, verifique C.10.7 aparte (#1051)."]
                  + _nota_fyt(s.materiales),
        en_borde_dominio=gran_altura or (bool(disenos) and _utilizacion(disenos[0].verificaciones) >= _UTILIZACION_BORDE),
        advertencias=avisos)


# ── Columna ─────────────────────────────────────────────────────────────────

def demanda_columna(s: SolicitudColumnaConcreto) -> DemandaColumna:
    c = s.combinaciones
    P = np.array([x.pu_kn for x in c], dtype=float)
    Mns = np.array([[x.m_gravedad_sup_kn_m, x.m_gravedad_inf_kn_m] for x in c], dtype=float)
    Ms = np.array([[x.m_sismo_sup_kn_m, x.m_sismo_inf_kn_m] for x in c], dtype=float)
    con_e = np.array([x.con_sismo for x in c])
    P_sis = P[con_e] if con_e.any() else None
    nudos = ()
    if s.nudo is not None:
        p_inf = P_sis if P_sis is not None else P
        p_sup = None if s.nudo.pu_columna_superior_kn is None else np.array(s.nudo.pu_columna_superior_kn, dtype=float)
        nudos = ((s.nudo.interior, p_inf, p_sup),)
    return DemandaColumna(P=P, M_ns=Mns, M_s=Ms, V=s.v_max_kn, V_sismo=s.v_sismo_kn, delta_s=s.delta_s,
                          k_lu_max_m=s.k * s.luz_libre_m, lu_min_m=s.luz_libre_m, lu_max_m=s.luz_libre_m,
                          beta_dns=s.beta_dns, nudos=nudos, P_sismo=P_sis)


def columna_contrato(s: SolicitudColumnaConcreto) -> sal.ResultadoColumnaConcreto:
    m = _materiales(s.materiales)
    dem = demanda_columna(s)
    so = segundo_orden(s.h_mm, s.b_mm, dem, m)
    if so is not None and so[2] > RAZON_SEGUNDO_ORDEN_MAX + 1e-9:
        raise ValueError(f"El momento con efectos de segundo orden llega a {so[2]:.2f} veces el de primer orden; no debe pasar "
                         f"de {RAZON_SEGUNDO_ORDEN_MAX} (NSR-10 C.10.10.2.1). Aumente la sección, rigidice el entrepiso o "
                         "reduzca la luz libre.")
    md = momentos_diseno(s.h_mm, s.b_mm, dem, m)
    esb = s.k * s.luz_libre_m * 1000 / (0.3 * s.h_mm)
    mnb = s.nudo.suma_mnb_kn_m if s.nudo is not None else 0.0
    disenos = [] if md is None else disenar_columna(s.h_mm, s.b_mm, dem, s.nivel, m, recubrimiento=s.recubrimiento_mm,
                                                     mnb_int=mnb, mnb_ext=mnb)
    disenos = sorted(disenos, key=lambda x: (x.n_barras * AREA_MM2[x.dia], x.n_estribos))
    armados = []
    for x in disenos:
        sec = SeccionColumna(x.h, x.b, x.n_cara, x.dia, x.estribo, s.recubrimiento_mm)
        armados.append(sal.ArmadoColumna(barra=x.dia, n_por_cara=x.n_cara, n_barras=x.n_barras, ast_mm2=sec.ast,
                                         cuantia=sec.rho, estribo=x.estribo, s_confinamiento_mm=x.s_conf,
                                         s_fuera_mm=x.s_fuera, lo_mm=x.lo_mm, n_estribos=x.n_estribos,
                                         ganchos_por_estribo=x.ganchos_por_estribo, n_ganchos=x.n_ganchos,
                                         verificaciones=_verifs(x.verificaciones)))
    valor = dict(h_mm=s.h_mm, b_mm=s.b_mm, nivel=s.nivel, esbeltez_klu_r=esb, factible=bool(disenos), armados=armados)
    if disenos:
        x = disenos[0]
        cv = curva(x.h, x.b, x.n_cara, x.dia, x.estribo, s.recubrimiento_mm, m.fc, m.fy)
        idx = np.unique(np.linspace(0, cv.Pf.size - 1, _PUNTOS_DIAGRAMA).round().astype(int))
        valor["diagrama_primer_armado"] = [sal.PuntoInteraccion(phi_pn_kn=float(cv.Pf[i]), phi_mn_kn_m=float(cv.Mf[i]))
                                           for i in idx]
    avisos = []
    if s.nivel == "DMO" and s.nudo is None:
        avisos.append("Sin nudo (ΣMnb de las vigas) no se verificó columna fuerte–viga débil, que en DMO también se exige "
                      "(NSR-10 C.21.3.6.2). Envíe el nudo para verificarla.")
    if s.nivel in ("DMO", "DES") and axial_bajo(s.h_mm, s.b_mm, dem, m):
        avisos.append(f"Pu,máx ≤ Ag·f'c/{1 / AXIAL_BAJO:.0f}: el elemento se detalla también con las reglas de viga "
                      "(NSR-10 C.21.3.2 / C.21.6.1): ρ de cada cara ≤ 0,025 y ≥ ρmín, zona confinada ≥ 2h con s ≤ d/4, "
                      "s ≤ d/2 fuera de ella. Se conservan las reglas de columna.")
        if s.nivel == "DES" and disenos and s.luz_libre_m * 1000 < 4 * (s.h_mm - SeccionColumna(
                s.h_mm, s.b_mm, disenos[0].n_cara, disenos[0].dia, disenos[0].estribo, s.recubrimiento_mm).d_borde):
            avisos.append("La luz libre es menor que 4 veces la altura útil: el elemento queda fuera del alcance de C.21.5 "
                          "(NSR-10 C.21.5.1.2) como elemento a flexión. El armado cumple las reglas de columna y el "
                          "detallado de viga; el ingeniero debe juzgar su comportamiento.")
    if md is None:
        avisos.append("Columna demasiado esbelta o inestable (kℓu/r > 100 o Pu cercano a 0,75·Pc, C.10.10): no se diseña.")
    elif not disenos:
        avisos.append("Ningún armado perimetral (barras #5 a #8, 2 a 6 por cara, ρ entre 1 % y 4 %) cumple: aumente "
                      "la sección o revise las demandas.")
    return sal.ResultadoColumnaConcreto(
        valor=sal.ValorColumnaConcreto(**valor), unidad_si="mm, mm², kN, kN·m",
        ecuacion="φMn(Pu) ≥ Mu (compatibilidad de deformaciones); Mu magnificado si kℓu/r > 22 (C.10-6, C.10.10)",
        referencia_normativa="NSR-10 C.9.3.2, C.10.2, C.10.3, C.10.9, C.10.10, C.21.3.5, C.21.6",
        supuestos=["Flexo-compresión uniaxial en el plano de h; el biaxial no está implementado.",
                   "Refuerzo simétrico perimetral; Vc sin beneficio de la compresión axial (conservador).",
                   "k lo aporta el ingeniero y gobierna la esbeltez y δs; δns usa k ≤ 1 (C.10.10.6.3). Cm = 1,0 (conservador).",
                   "Ganchos suplementarios en todas las barras intermedias del perímetro (el cortante y hx los suponen): "
                   "se reportan en ganchos_por_estribo y n_ganchos, en cada estribo dentro y fuera de ℓo (#488).",
                   "Sin empalmes: los traslapos van en la mitad central y como empalmes de tracción "
                   "(C.21.6.3.2, C.21.3.5.3); el motor no los diseña.",
                   "No cubre columnas que soportan elementos rígidos discontinuos, como muros (C.21.6.4.6, C.21.3.5.13).",
                   "No verifica el nudo viga-columna (C.21.3.5.12 → C.11.10; C.21.7).",
                   "Las vigas que llegan al nudo deben diseñarse con los "
                   "momentos magnificados de la columna (C.10.10.7.1); el motor no los transmite."] + _nota_fyt(s.materiales),
        en_borde_dominio=bool(disenos) and _utilizacion(disenos[0].verificaciones) >= _UTILIZACION_BORDE,
        advertencias=avisos)
