"""Diseño de un edificio de pórticos 3D por la API (#1202, oleada 1): entrada acotada y salida tipada campo por campo.

`diseno_edificio_3d.disenar_edificio` hace el análisis 3D con diafragmas rígidos, el sismo (FHE con Ax y derivas A.6), el
viento B.6 si se declara, y diseña vigas (C.21, C.10, C.11, C.9.5) y columnas (biaxial, columna fuerte–viga débil y
nudos C.21.7) piso a piso, con el refuerzo de mínimo costo que cumple. Aquí:

- la solicitud trae lo mismo que `ProyectoEdificio3D`, con límites de tamaño para que una petición no pida un cómputo que
  no cabe en el tiempo de la función (Lambda, 120 s): hasta 10 pisos y 6 vanos por dirección;
- la salida declara cada campo con `extra="forbid"`: si el motor agrega o renombra una clave sin declararla aquí, la
  respuesta falla y la prueba del router lo detecta (regla de salida totalmente tipada);
- el costo por ítems de obra (`CostoObra3D`) NO se expone: sus parámetros vienen de una sola fuente de campo, no medidos
  (#541). El costo que sale es el de material.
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
from contrato_motor.memoria_calculo import MemoriaCalculo  # noqa: E402

from . import constructibilidad as _obra  # noqa: E402
from . import diseno_edificio_3d as de  # noqa: E402

MAX_PISOS, MAX_VANOS = 10, 6

_Luz = Annotated[float, Field(gt=0, le=15.0, allow_inf_nan=False)]
_Altura = Annotated[float, Field(gt=0, le=6.0, allow_inf_nan=False)]
_Seccion = Annotated[float, Field(ge=200.0, le=2000.0, allow_inf_nan=False)]
_Kpa = Annotated[float, Field(ge=0, le=50.0, allow_inf_nan=False)]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class VientoIn(_Entrada):
    v_m_s: float = Field(gt=0, le=80.0, description="Velocidad básica declarada (Fig. B.6.4-1), m/s")
    exposicion: Literal["B", "C", "D"] = "C"
    kzt: float = Field(1.0, gt=0, le=3.0, description="Factor topográfico (B.6.5.7)")
    cerramiento: str = Field("cerrado", description="B.6.5.9 → GCpi (Fig. B.6.5-2)")
    amortiguamiento: float = Field(0.02, gt=0, lt=0.2, description="β para Gf si n1 < 1 Hz: HIPÓTESIS (NSR-10 no lo fija)")
    casos_parciales: bool = Field(True, description="Casos 2–4 de la Fig. B.6.5-6 (B.6.5.12.3)")
    periodo_gf: Literal["modelo", "cu_ta"] = "modelo"


class SolicitudDisenoEdificio3D(_Entrada):
    luces_x_m: List[_Luz] = Field(min_length=1, max_length=MAX_VANOS)
    luces_y_m: List[_Luz] = Field(min_length=1, max_length=MAX_VANOS)
    alturas_piso_m: List[_Altura] = Field(min_length=1, max_length=MAX_PISOS, description="De abajo hacia arriba")
    columnas_mm: List[_Seccion] = Field(min_length=1, max_length=MAX_PISOS,
                                        description="Lado de la columna paralelo a x, por piso (cuadrada si no hay columnas_y_mm)")
    columnas_y_mm: Optional[List[_Seccion]] = Field(None, max_length=MAX_PISOS)
    vigas_mm: List[Annotated[List[_Seccion], Field(min_length=2, max_length=2)]] = Field(
        min_length=1, max_length=MAX_PISOS, description="(b, h) de las vigas del techo de cada piso")
    carga_muerta_kpa: _Kpa = Field(description="Losa + acabados + muros divisorios (sin vigas ni columnas)")
    carga_viva_kpa: _Kpa
    carga_muerta_cubierta_kpa: Optional[_Kpa] = None
    carga_viva_cubierta_kpa: Optional[_Kpa] = None
    aa: float = Field(gt=0, le=0.5)
    av: float = Field(gt=0, le=0.5)
    perfil_suelo: Literal["A", "B", "C", "D", "E"]
    grupo_uso: Literal["I", "II", "III", "IV"] = "I"
    capacidad: Literal["DES", "DMO", "DMI"] = "DES"
    fc_mpa: float = Field(28.0, ge=17.0, le=56.0)
    fy_mpa: float = Field(420.0, ge=240.0, le=550.0)
    recubrimiento_mm: float = Field(40.0, ge=20.0, le=100.0)
    nombre: str = Field("Edificio de pórticos", max_length=120)
    uso: str = Field("residencial", max_length=60)
    deposito_o_bodega: Optional[bool] = None
    divipola: Optional[str] = Field(None, pattern=r"^\d{5}$", description="Código DIVIPOLA del municipio; nunca coordenadas")
    divisiones_fragiles: bool = True
    perfil_diseno: Literal["confiabilidad_optima", "norma_estricta"] = "confiabilidad_optima"
    losa: Optional[Literal["dos_direcciones", "una_x", "una_y"]] = Field(None, description=(
        "Cómo lleva la losa la carga a las vigas. una_x: viguetas paralelas a x, que cargan las vigas en y; una_y: al revés. "
        "Sin declararla se supone maciza en dos direcciones y se advierte"))
    viento: Optional[VientoIn] = Field(None, description="Sin viento, queda en NO VERIFICA")

    def proyecto(self) -> de.ProyectoEdificio3D:
        d = self.model_dump(exclude={"viento"})
        for k in ("luces_x_m", "luces_y_m", "alturas_piso_m", "columnas_mm"):
            d[k] = tuple(d[k])
        d["vigas_mm"] = tuple(tuple(v) for v in d["vigas_mm"])
        if d["columnas_y_mm"] is not None:
            d["columnas_y_mm"] = tuple(d["columnas_y_mm"])
        viento = de.VientoB6(**self.viento.model_dump()) if self.viento is not None else None
        return de.ProyectoEdificio3D(**d, viento=viento)


# ── salida ──────────────────────────────────────────────────────────────────────────────────────────────────────
class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def _f(x) -> Optional[float]:
    x = float(x)
    return x if math.isfinite(x) else None


class VerificacionElemento(_Valor):
    nombre: str
    demanda: Optional[float] = Field(description="null si no es finita (p. ej. capacidad sin límite)")
    capacidad: Optional[float]
    unidad: str
    cumple: bool
    norma: str
    nota: str


def _verifs(vs) -> list[VerificacionElemento]:
    return [VerificacionElemento(nombre=v.nombre, demanda=_f(v.demanda), capacidad=_f(v.capacidad), unidad=v.unidad,
                                 cumple=bool(v.cumple), norma=v.norma, nota=v.nota) for v in vs]


class CantidadesElemento(_Valor):
    volumen_m3: float
    acero_kg: float
    encofrado_m2: float


class DemandaVigas(_Valor):
    luz_libre_m: float
    M_neg_apoyo: float = Field(description="kN·m, |momento negativo| máximo en la cara de los apoyos")
    M_pos_apoyo: float
    M_pos_vano: float
    V_max: float = Field(description="kN")
    V_gravedad: float
    w_grav: float = Field(description="kN/m, 1,2D + 1,0L")
    V_centro: float


class ArmadoVigas(_Valor):
    b: float
    h: float
    barra: str = Field(description="Número de la barra longitudinal (#)")
    n_superior: int
    n_inferior: int
    estribo: str
    s_confinamiento_mm: float
    s_centro_mm: float
    n_estribos: int
    ganchos_por_estribo: int
    n_ganchos: int
    nivel: str
    cumple: bool
    verificaciones: List[VerificacionElemento]


class NivelVigas(_Valor):
    nivel: int
    b: float
    h: float
    n: int = Field(description="Número de vigas del nivel")
    demanda: DemandaVigas
    diseno: Optional[ArmadoVigas] = Field(description="null si ningún refuerzo cumple (ver fallas)")
    cantidades: Optional[CantidadesElemento] = Field(None, description="Del nivel completo")


class DemandaColumnas(_Valor):
    P_max_kn: float
    V_kn: float
    delta_s: float
    k_lu_m: float
    mnb_int: float = Field(description="ΣMnb de las vigas en un nudo interior, kN·m")
    mnb_ext: float


class AnclajeNudo(_Valor):
    dia: str
    ldh_mm: float
    disponible_mm: float
    cumple: bool
    referencia: str


class RefuerzoNudos(_Valor):
    juegos: int
    s_mm: float
    juegos_por_nudo: int
    nudos_cuatro_caras: int
    s_cuatro_caras_mm: Optional[float]
    juegos_por_nudo_cuatro_caras: Optional[int]
    cumple: bool
    ash_req_mm2: float
    ash_prov_mm2: float
    nivel: str


class ArmadoColumnas(_Valor):
    h: float
    b: float
    n_barras: int
    n_por_cara: int
    barra: str
    estribo: str
    s_confinamiento_mm: float
    s_fuera_mm: float
    lo_mm: float
    n_estribos: int
    ganchos_por_estribo: int
    nivel: str
    cumple: bool
    verificaciones: List[VerificacionElemento]


class PisoColumnas(_Valor):
    piso: int
    c: float = Field(description="Lado paralelo a x, mm")
    c_y: Optional[float] = Field(None, description="Lado paralelo a y si la columna es rectangular")
    n: int = Field(description="Número de columnas del piso")
    Q: float = Field(description="Índice de estabilidad C.10.10.5.2")
    demanda: Optional[DemandaColumnas] = None
    nudo_utilizacion: Optional[float] = Field(None, description="Vu/φVn del nudo más exigido (C.21.7.4.1), solo DES")
    nudo_anclaje: Optional[AnclajeNudo] = None
    nudo_refuerzo: Optional[RefuerzoNudos] = None
    biaxial: Optional[float] = Field(None, description="Razón de interacción biaxial del refuerzo elegido (≤ 1)")
    biaxial_min: Optional[float] = Field(None, description="Si no hubo diseño: la mejor razón biaxial probada")
    diseno: Optional[ArmadoColumnas]
    cantidades: Optional[CantidadesElemento] = Field(None, description="De UNA columna")


class SismoDireccion(_Valor):
    T_modelo_s: float
    T_s: float = Field(description="Periodo usado: mín(T del modelo, Cu·Ta)")
    gobierna_CuTa: bool
    Sa: float
    Vs_kn: float
    Fs_kn: List[float]
    Fs_deriva_kn: List[float]
    E_kn: List[float] = Field(description="Fuerzas de diseño Fs/R por piso")
    k: float


class Sismo3D(_Valor):
    fa: float
    fv: float
    I: float
    Ta_s: float
    CuTa_s: float
    R: float
    W_kn: float = Field(description="Masa total de la edificación (A.4.3): niveles más la mitad inferior de las columnas del primer piso")
    W_niveles_kn: float = Field(description="Suma de los pesos de los niveles")
    periodos_modales_s: List[float]
    x: SismoDireccion
    y: SismoDireccion


class DerivaPiso(_Valor):
    piso: str
    uso: float
    Qi: float
    deriva_relativa: float


class Deriva3D(_Valor):
    uso_max: float
    Qi_max: float
    irregularidad_torsional: Literal["ninguna", "1aP", "1bP"]
    razon_torsional: float
    Ax: dict[str, List[float]]
    cumple: Optional[bool]
    por_piso: List[DerivaPiso]


class DesplazamientoNivel(_Valor):
    ux: float = Field(description="mm, centro de masa del nivel")
    uy: float = Field(description="mm")
    rz: float = Field(description="mrad, giro del diafragma")
    dux: float = Field(description="mrad, pendiente media dux/dz de los nudos del nivel")
    duy: float = Field(description="mrad, pendiente media duy/dz de los nudos del nivel")


class CasosDesplazamiento(_Valor):
    x: List[DesplazamientoNivel] = Field(description="Sismo en x con excentricidad accidental positiva")
    y: List[DesplazamientoNivel] = Field(description="Sismo en y con excentricidad accidental positiva")


class DesplazamientosSismo(_Valor):
    """Forma desplazada para dibujar, base incluida, con las fuerzas de deriva (sin dividir por R, A.6.2.1) y secciones
    fisuradas, sin el 0,7 que A.6.4.1.1 permite al comparar con el límite. La verificación
    de deriva es la de `deriva`, que envuelve todos los casos."""
    centros: List[List[float]] = Field(description="Centro de masa (x, y) de cada nivel, m")
    casos: CasosDesplazamiento


class XYFloat(_Valor):
    x: float
    y: float


class Viento3D(_Valor):
    evaluado: bool
    metodo: Optional[str] = None
    motivo: Optional[str] = None
    V_m_s: Optional[float] = None
    exposicion: Optional[str] = None
    Kz: Optional[float] = None
    Kzt: Optional[float] = None
    Kd: Optional[float] = None
    I: Optional[float] = None
    qh_kpa: Optional[float] = None
    a_m: Optional[float] = None
    GCpi: Optional[float] = None
    h_m: Optional[float] = None
    torsion_bajos: Optional[bool] = None
    amortiguamiento: Optional[float] = None
    periodo_gf: Optional[str] = None
    G: Optional[XYFloat] = None
    rafaga: Optional[dict[str, str]] = None
    Cp_muros: Optional[dict[str, List[float]]] = None
    fuerzas_kn: Optional[dict[str, List[float]]] = None
    cortante_basal_kn: Optional[XYFloat] = None
    succion_max_vigas_kn_m: Optional[float] = None
    casos_fig_b656: Optional[List[int]] = None
    excentricidad_rel: Optional[float] = None


class CantidadesEdificio(_Valor):
    concreto_m3: float
    acero_kg: float
    encofrado_m2: float
    costo_cop: float = Field(description="Costo de solo material (sin mano de obra)")
    co2_kg: float
    area_construida_m2: float


class ValorDisenoEdificio3D(_Valor):
    cumple: bool = Field(description="True si no hay ninguna falla")
    fallas: List[str]
    perfil_diseno: str
    u_max_gravedad: float = Field(description="φRn ≥ U/u_max en gravedad: 0,90 en vigas de zona baja (criterio StructAI #292-A)")
    sismo: Sismo3D
    deriva: Deriva3D
    viento: Optional[Viento3D] = Field(description="null: viento no evaluado (NO VERIFICA)")
    vigas: List[NivelVigas]
    columnas: List[PisoColumnas]
    cantidades: CantidadesEdificio
    memoria: MemoriaCalculo
    desplazamientos: DesplazamientosSismo


class ResultadoDisenoEdificio3D(ResultadoMotor):
    valor: ValorDisenoEdificio3D


def _cant(q) -> Optional[CantidadesElemento]:
    return None if q is None else CantidadesElemento(volumen_m3=q.volumen_m3, acero_kg=q.acero_kg, encofrado_m2=q.encofrado_m2)


def _viga(f: dict) -> NivelVigas:
    d = f["diseno"]
    arm = None if d is None else ArmadoVigas(
        b=d.b, h=d.h, barra=d.dia, n_superior=d.n_sup, n_inferior=d.n_inf, estribo=d.estribo_dia, s_confinamiento_mm=d.s_conf,
        s_centro_mm=d.s_centro, n_estribos=d.n_estribos, ganchos_por_estribo=d.ganchos_por_estribo, n_ganchos=d.n_ganchos,
        nivel=d.nivel, cumple=d.cumple, verificaciones=_verifs(d.verificaciones))
    return NivelVigas(nivel=f["nivel"], b=f["b"], h=f["h"], n=f["n"], demanda=DemandaVigas(**f["demanda"]), diseno=arm,
                      cantidades=_cant(f.get("cantidades")))


def _columna(f: dict) -> PisoColumnas:
    d = f["diseno"]
    arm = None if d is None else ArmadoColumnas(
        h=d.h, b=d.b, n_barras=d.n_barras, n_por_cara=d.n_cara, barra=d.dia, estribo=d.estribo, s_confinamiento_mm=d.s_conf,
        s_fuera_mm=d.s_fuera, lo_mm=d.lo_mm, n_estribos=d.n_estribos, ganchos_por_estribo=d.ganchos_por_estribo,
        nivel=d.nivel, cumple=all(v.cumple for v in d.verificaciones), verificaciones=_verifs(d.verificaciones))
    rn = f.get("nudo_refuerzo")
    return PisoColumnas(
        piso=f["piso"], c=f["c"], c_y=f.get("c_y"), n=f["n"], Q=f["Q"],
        demanda=DemandaColumnas(**f["demanda"]) if f.get("demanda") else None,
        nudo_utilizacion=f.get("nudo_utilizacion"),
        nudo_anclaje=AnclajeNudo(**f["nudo_anclaje"]) if f.get("nudo_anclaje") else None,
        nudo_refuerzo=RefuerzoNudos(**{k: v for k, v in rn.items() if k != "verificaciones"}) if rn else None,
        biaxial=_f(f["biaxial"]) if "biaxial" in f else None,
        biaxial_min=_f(f["biaxial_min"]) if "biaxial_min" in f else None,
        diseno=arm, cantidades=_cant(f.get("cantidades")))


def _desplazamientos(p: de.ProyectoEdificio3D, sis: dict, Ax: dict) -> DesplazamientosSismo:
    m = de.construir_modelo(p)
    por_nivel = len(m.xs) * len(m.ys)
    out = {}
    for nombre, _direccion, caso in de._s3._casos(m.pisos, sis["x"]["Fs_deriva_kn"], sis["y"]["Fs_deriva_kn"], Ax):
        if nombre not in ("Ex+e", "Ey+e"):
            continue
        r = m.portico.resolver(caso)
        niveles = [DesplazamientoNivel(ux=0.0, uy=0.0, rz=0.0, dux=0.0, duy=0.0)]
        for nv in range(1, len(p.alturas_piso_m) + 1):
            ux, uy, rz = r.maestros[f"P{nv}"]
            giros = r.u[nv * por_nivel:(nv + 1) * por_nivel]
            niveles.append(DesplazamientoNivel(ux=ux * 1e3, uy=uy * 1e3, rz=rz * 1e3, dux=giros[:, 4].mean() * 1e3,
                                               duy=-giros[:, 3].mean() * 1e3))
        out[nombre[1]] = niveles
    return DesplazamientosSismo(centros=[[float(x), float(y)] for x, y in m.cm], casos=CasosDesplazamiento(**out))


def disenar_edificio_3d_contrato(s: SolicitudDisenoEdificio3D) -> ResultadoDisenoEdificio3D:
    n = len(s.alturas_piso_m)
    if len(s.columnas_mm) != n or len(s.vigas_mm) != n or (s.columnas_y_mm is not None and len(s.columnas_y_mm) != n):
        raise ValueError("Debe haber una columna y una viga por piso (alturas, columnas_mm, vigas_mm y columnas_y_mm de igual longitud)")
    p = s.proyecto()
    inf = de.disenar_edificio(p)
    der = dict(inf.deriva)
    der["Ax"] = {k: [float(a) for a in v] for k, v in der["Ax"].items()}
    vw = None
    if inf.viento is not None:
        vw = dict(inf.viento)
        for k in ("Cp_muros",):
            if k in vw:
                vw[k] = {d: list(c) for d, c in vw[k].items()}
        if "casos_fig_b656" in vw:
            vw["casos_fig_b656"] = list(vw["casos_fig_b656"])
    adv = list(inf.advertencias)
    lados = [max(x, y) for x, y in zip(p.columnas_mm, p.columnas_y_mm or p.columnas_mm)]
    adv += _obra.avisos(lados, [v[1] for v in p.vigas_mm], [*p.luces_x_m, *p.luces_y_m],
                        [(j + 1, f["diseno"].separacion_libre(p.recubrimiento_mm), f["diseno"].n_barras)
                         for j, f in enumerate(inf.columnas) if f.get("diseno") is not None])
    if p.viento is None:
        adv.append("Viento no evaluado: queda en NO VERIFICA. Declárelo (velocidad básica de la Fig. B.6.4-1) para incluirlo.")
    adv += [f"NO CUMPLE: {f}" for f in inf.fallas]
    inf.memoria.advertencias = list(adv)            # el documento impreso lleva los mismos avisos que la respuesta (#1202)
    valor = ValorDisenoEdificio3D(
        cumple=inf.cumple, fallas=list(inf.fallas), perfil_diseno=p.perfil_diseno, u_max_gravedad=p.u_max_gravedad,
        sismo=Sismo3D(**inf.sismo), deriva=Deriva3D(**der), viento=Viento3D(**vw) if vw is not None else None,
        vigas=[_viga(f) for f in inf.vigas], columnas=[_columna(f) for f in inf.columnas],
        cantidades=CantidadesEdificio(**inf.cantidades), memoria=inf.memoria,
        desplazamientos=_desplazamientos(p, inf.sismo, inf.deriva["Ax"]))
    return ResultadoDisenoEdificio3D(
        valor=valor,
        unidad_si="fuerzas en kN, momentos en kN·m, secciones y separaciones en mm, cantidades en m³, kg y m², costo en COP",
        ecuacion="K·u = F en 3D con diafragmas rígidos; combinaciones B.2.4 con ±0,3 ortogonal; φRn ≥ U/u_max por elemento; "
                 "refuerzo de mínimo costo de material entre los candidatos que cumplen",
        referencia_normativa="NSR-10 A.3.6 (torsión, Ax), A.4 (FHE), A.6 (derivas, P-Δ), B.2.4, B.6 (viento, si se declara), "
                             "C.9.5, C.10, C.11, C.21 (vigas, columnas y nudos)",
        supuestos=["Pórticos de concreto reforzado ortogonales, con la misma planta en todos los pisos y diafragmas rígidos.",
                   "Sismo por fuerza horizontal equivalente con T = mín(T del modelo, Cu·Ta) (A.4.2.1).",
                   "Las secciones son dato: el motor diseña el refuerzo; si una sección no alcanza lo dice en fallas.",
                   "Costo de solo material (sin mano de obra); el costo por ítems de obra no se expone (#541).",
                   "Perfil 'confiabilidad_optima': margen u_max = 0,90 en vigas de zona baja (criterio StructAI #292-A, "
                   "no de la NSR-10); 'norma_estricta' lo quita."],
        en_borde_dominio=bool(inf.deriva["uso_max"] > 0.95 or inf.deriva["Qi_max"] > 0.10),
        advertencias=adv)
