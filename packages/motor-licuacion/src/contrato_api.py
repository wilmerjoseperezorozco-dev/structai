"""Salida con contrato uniforme de motor-licuacion (#137): evaluación simplificada por SPT con LPI de Iwasaki.

Dos métodos:
  "v2_bi2014" (por defecto desde 2026-12-07, #330 aprobado por Wilmer): ΔN por finos, MSF(N) y Kσ de Boulanger e
              Idriss (2014) sobre la curva CRR de NCEER. Sensibilidad medida 0,965 en 85 sondeos NGL; especificidad 0,14.
  "v1_nceer":  Youd et al. (2001), sin Kσ y con MSF de Idriss sin cota (sesgos no conservadores declarados).
Datos mínimos (se abstiene si faltan): nivel freático declarado y perfil que llegue por debajo de él.
La salida incluye la memoria de cálculo (contrato_motor.memoria_calculo) en valor["memoria_calculo"].
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor import memoria_calculo as mc  # noqa: E402
from contrato_motor.abstencion import advertencias as _advertencias_registro  # noqa: E402

from .spt import (corregir_finos, corregir_finos_v2, crr_spt, csr_seed_idriss, indice_potencial_licuacion,  # noqa: E402
                  k_sigma_bi2014, msf_bi2014, msf_idriss, FINOS_ADVERTENCIA_PCT, N_NO_LICUABLE, PROF_LPI_M, Z_MAX_M)

MetodoLicuacion = Literal["v2_bi2014", "v1_nceer"]
METODO_POR_DEFECTO: MetodoLicuacion = "v2_bi2014"
MEDIDO_330 = (
    "Desempeño medido de la v2 (#330, 85 sondeos con evidencia de licuación en superficie de NGL, Chi-Chi y Kocaeli): "
    "sensibilidad 0,965 (82/85), IC95 [0,93; 1,00]; especificidad 0,14 (3/22). Confirma que detecta, no que discrimine: "
    "un FS < 1 no prueba que el sitio licúe y un FS ≥ 1 no lo descarta."
)
MEDIDO_CHILE = (
    "Medido también en un sismo de subducción (39 sitios de Chile, 38 del Maule 2010 Mw 8,8; reglas publicadas antes de medir): "
    "detectó 15 de 16 sitios que licuaron y reconoció solo 1 de 23 sin manifestación en superficie. Marcó FS < 1 en 37 de 39, "
    "así que tampoco allí discrimina. El LPI tampoco separó unos de otros (AUC 0,40)."
)
AVISO_FS_MENOR_1 = (
    "FS < 1 obliga a un estudio geotécnico detallado; no afirma que el sitio licuará. El método da FS < 1 en casi todos los "
    "sitios, licúen o no: solo reconoció 3 de 22 sondeos sin licuación (#330) y 1 de 23 sitios en Chile. No use un LPI bajo "
    "para descartar esta alerta: en Chile el LPI no distinguió los sitios que licuaron."
)
AVISO_FINOS_330 = (
    "Con finos ≥ 35 % la v2 detectó la licuación en 64 de 65 sondeos con evidencia en superficie (#330), pero marcó FS < 1 "
    "en los 14 sondeos sin evidencia: con tantos finos el resultado es conservador y no confirma ni descarta el fenómeno. "
    "Evalúe la susceptibilidad (plasticidad y contenido de agua) en el estudio de suelos."
)


# Banda alrededor del corte (N1)60cs = 30 (no licuable): #617 G2, aprobada por Wilmer 2026-12-07. Solo aviso informativo:
# el valor calculado no cambia. A 29,99 el FS es finito (0,88 en el caso de G2) y a 30,00 el estrato se declara no licuable.
N_CS_BANDA = (28.0, 32.0)
AVISO_BANDA_NCS = (
    "Hay estratos con (N1)60cs entre 28 y 32, junto al corte de 30 que separa 'evaluado' de 'no licuable': el error típico del "
    "conteo N del SPT basta para cruzarlo, y el veredicto cambia de golpe (un FS finito a un lado, no licuable al otro). "
    "Trate esos estratos como dudosos y revise el resultado a ambos lados del corte."
)


def _en_banda_ncs(n_cs: float) -> bool:
    return N_CS_BANDA[0] <= n_cs <= N_CS_BANDA[1]


class AbstencionLicuacion(ValueError):
    """Faltan los datos mínimos para evaluar licuación: el motor no da un resultado."""

GAMMA_AGUA_KN_M3 = 9.81
_FS_BORDE = (0.9, 1.2)          # FS cercano a 1: el resultado cambia de veredicto con incertidumbres pequeñas
_FINOS_BORDE_PCT = 35.0
_Z_KSIGMA_M = 15.0              # NCEER: por debajo de ~15 m el factor Kσ deja de ser despreciable
_REF = "NSR-10 Título H"
_GAMMA_MAX = 30.0
_SIGMA_REF_KPA = 100.0         # presión de referencia del CRR: por encima, Kσ < 1 y su omisión es no conservadora
_LPI_RUIDO = 1e-6
# #328 fase 1: medición contra 206 casos SPT reales de Cetin et al. (2018), no independiente (casos de calibración)
LIMITES_MEDIDOS_328 = (
    "Desempeño medido (#328, 206 casos SPT de Cetin et al. 2018; coherencia, no validación independiente): "
    "detecta 85 % de las licuaciones observadas (IC95 73–92 %) con especificidad 83 %; con finos ≥ 35 % detecta "
    "solo 56 % (9 de 16) y con Mw < 7 detecta 77 %. Kσ no se pudo medir (solo 3 casos con σ'v > 150 kPa). "
    "Un FS ≥ 1 no descarta licuación en esos dominios."
)


class EstratoSPT(BaseModel):
    model_config = ConfigDict(strict=True)

    z_top_m: float = Field(..., ge=0, le=1000, allow_inf_nan=False)
    z_base_m: float = Field(..., gt=0, le=1000, allow_inf_nan=False)
    gamma_kn_m3: float = Field(..., gt=0, le=_GAMMA_MAX, allow_inf_nan=False, description="Peso unitario sobre el nivel freático")
    gamma_sat_kn_m3: float = Field(..., gt=0, le=_GAMMA_MAX, allow_inf_nan=False)
    n1_60: float = Field(..., ge=0, le=100, allow_inf_nan=False, description="(N1)60 ya corregido por energía, barra, diámetro y sobrecarga")
    finos_pct: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    no_plastico: bool = Field(..., description="False si los finos son arcilla plástica (el método no aplica)")


class SolicitudLicuacionSPT(BaseModel):
    model_config = ConfigDict(strict=True)

    amax_g: float = Field(..., gt=0, le=2.0, allow_inf_nan=False, description="Aceleración máxima en superficie, en g")
    mw: float = Field(..., allow_inf_nan=False)
    nivel_freatico_m: Optional[float] = Field(..., ge=0, le=200, allow_inf_nan=False, description="null = sin nivel freático (queda declarado)")
    estratos: list[EstratoSPT] = Field(..., min_length=1, max_length=40)
    paso_m: float = Field(default=1.0, gt=0, le=2.0, allow_inf_nan=False, description="Espesor máximo de subcapa para integrar FS(z) y el LPI")
    metodo: MetodoLicuacion = Field(default=METODO_POR_DEFECTO, description="v2_bi2014 (por defecto, #330) o v1_nceer (Youd et al. 2001)")


def _validar_perfil(estratos: list[EstratoSPT]) -> None:
    previo = 0.0
    for e in estratos:
        if abs(e.z_top_m - previo) > 1e-9 or e.z_base_m <= e.z_top_m:
            raise ValueError(f"Los estratos deben ser contiguos desde 0 m y de espesor positivo ({_REF}).")
        if not (e.gamma_sat_kn_m3 > GAMMA_AGUA_KN_M3 and e.gamma_sat_kn_m3 >= e.gamma_kn_m3):
            raise ValueError(f"El peso unitario saturado debe ser mayor que el del agua ({GAMMA_AGUA_KN_M3} kN/m³) y no menor que γ ({_REF}).")
        previo = e.z_base_m


def _exigir_datos_minimos(s: SolicitudLicuacionSPT) -> None:
    """Abstención: sin nivel freático o sin perfil bajo él no hay con qué evaluar; un LPI de 0 se leería como 'no licúa'."""
    if s.nivel_freatico_m is None:
        raise AbstencionLicuacion(
            "ABSTENCIÓN: falta el nivel freático. Sin él no se puede decir qué estratos están saturados y el motor no "
            f"evalúa licuación. Declare el nivel freático de diseño (el más alto esperado) del estudio de suelos ({_REF}).")
    fondo = s.estratos[-1].z_base_m
    if fondo <= s.nivel_freatico_m:
        raise AbstencionLicuacion(
            f"ABSTENCIÓN: el perfil termina a {fondo:g} m y el nivel freático está a {s.nivel_freatico_m:g} m: no hay "
            f"datos de suelo saturado para evaluar licuación. Se requieren sondeos SPT por debajo del nivel freático ({_REF}).")


def _esfuerzos(estratos: list[EstratoSPT], z: float, nf: Optional[float]) -> tuple[float, float]:
    """(σv, σ'v) a la profundidad z integrando γ sobre el nivel freático y γsat bajo él."""
    sigma = 0.0
    for e in estratos:
        a, b = e.z_top_m, min(e.z_base_m, z)
        if b <= a:
            break
        seco = (b - a) if nf is None else max(0.0, min(b, nf) - a)
        sigma += e.gamma_kn_m3 * seco + e.gamma_sat_kn_m3 * ((b - a) - seco)
    u = 0.0 if nf is None else GAMMA_AGUA_KN_M3 * max(0.0, z - nf)
    return sigma, sigma - u


def _clasificar_lpi(lpi: float) -> str:
    if lpi < _LPI_RUIDO:
        return "ninguno"
    return "bajo" if lpi <= 5.0 else "alto" if lpi <= 15.0 else "muy alto"


def _fila(e: EstratoSPT, categoria: str, estado: str, **extra) -> dict:
    return {"z_top_m": e.z_top_m, "z_base_m": e.z_base_m, "categoria": categoria, "estado": estado, "fs": None, **extra}


def _subcapas(z_sat: float, z_base: float, paso: float) -> list[tuple[float, float]]:
    n = max(1, math.ceil((z_base - z_sat) / paso - 1e-9))
    h = (z_base - z_sat) / n
    return [(z_sat + k * h, z_sat + (k + 1) * h) for k in range(n)]


def _evaluar_estrato(e: EstratoSPT, s: SolicitudLicuacionSPT) -> tuple[dict, list[tuple], bool]:
    """(fila de resultado, intervalos (z0, z1, FS) para el LPI, en_borde por este estrato)."""
    nf = s.nivel_freatico_m
    borde = e.finos_pct > _FINOS_BORDE_PCT
    v2 = s.metodo == "v2_bi2014"
    z_sat = max(e.z_top_m, nf)
    if z_sat >= e.z_base_m:
        return _fila(e, "sobre_nivel_freatico", "sobre el nivel freático"), [], borde
    if not e.no_plastico:
        return _fila(e, "fino_plastico", "fino plástico: método no aplicable (evaluar por otro criterio)"), [], True
    if v2:
        n_cs, borde_fc = corregir_finos_v2(n1_60=e.n1_60, finos_pct=e.finos_pct)
    else:
        n_cs, borde_fc = corregir_finos(n1_60=e.n1_60, finos_pct=e.finos_pct)
    borde = borde or borde_fc or _en_banda_ncs(n_cs)
    if n_cs >= N_NO_LICUABLE:
        return _fila(e, "no_licuable", "no licuable ((N1)60cs ≥ 30)", n1_60cs=n_cs), [], borde
    msf = msf_bi2014(s.mw, n_cs) if v2 else msf_idriss(s.mw)
    subcapas, intervalos = [], []
    for z0, z1 in _subcapas(z_sat, e.z_base_m, s.paso_m):
        zc = (z0 + z1) / 2.0
        if zc > Z_MAX_M:
            subcapas.append({"z_top_m": z0, "z_base_m": z1, "categoria": "fuera_de_dominio", "fs": None})
            borde = True
            continue
        sv, sve = _esfuerzos(s.estratos, zc, nf)
        csr = csr_seed_idriss(amax_g=s.amax_g, sigma_v_kpa=sv, sigma_v_efectivo_kpa=sve, z_m=zc)
        crr = crr_spt(n_cs)
        k_sigma = k_sigma_bi2014(sve, n_cs) if v2 else 1.0
        fs = crr * msf * k_sigma / csr
        borde = borde or (not v2 and sve > _SIGMA_REF_KPA)
        subcapas.append({"z_top_m": z0, "z_base_m": z1, "categoria": "evaluado", "z_evaluacion_m": zc, "sigma_v_kpa": sv,
                         "sigma_v_efectivo_kpa": sve, "csr": csr, "crr": crr, "msf": msf, "k_sigma": k_sigma, "fs": fs})
        intervalos.append((z0, z1, fs))
    evaluadas = [c for c in subcapas if c["categoria"] == "evaluado"]
    if not evaluadas:
        fila = _fila(e, "fuera_de_dominio", f"fuera del dominio del método (> {Z_MAX_M:g} m)", n1_60cs=n_cs, subcapas=subcapas)
        return fila, [], True
    fs_min = min(c["fs"] for c in evaluadas)
    n_lic = sum(1 for c in evaluadas if c["fs"] < 1.0)
    # #758: la etiqueta reporta la predicción del procedimiento simplificado, no el estado real del suelo. La v2 dejó sin
    # detectar 3 de 85 sondeos que licuaron (#330) y marcó FS < 1 en 19 de 22 que no: ni un lado ni el otro es certeza.
    m = len(evaluadas)
    estado = (f"criterio activado: FS < 1 en {n_lic} de {m} subcapas; no confirma que licúe" if n_lic
              else f"criterio no activado: FS ≥ 1 en las {m} subcapas; no descarta licuación")
    fila = _fila(e, "evaluado", estado, n1_60cs=n_cs, subcapas=subcapas)
    fila["fs"] = fs_min
    return fila, intervalos, borde


def licuacion_spt_contrato(s: SolicitudLicuacionSPT) -> ResultadoMotor:
    _validar_perfil(s.estratos)
    msf_idriss(s.mw)                                   # valida la magnitud antes de cualquier cálculo
    _exigir_datos_minimos(s)
    filas, intervalos, borde = [], [], False
    for e in s.estratos:
        fila, ivs, bandera = _evaluar_estrato(e, s)
        filas.append(fila)
        borde = borde or bandera
        intervalos.extend(ivs)
    lpi = indice_potencial_licuacion(intervalos) if intervalos else 0.0
    fs_vals = [f["fs"] for f in filas if f["fs"] is not None]
    fs_min = min(fs_vals) if fs_vals else None
    if fs_min is not None and _FS_BORDE[0] <= fs_min <= _FS_BORDE[1]:
        borde = True
    v2 = s.metodo == "v2_bi2014"
    if v2:
        supuestos = [
            "Solo SPT: (N1)60 ya corregido por energía, longitud de barra, diámetro y sobrecarga; el motor corrige por finos con "
            "ΔN1,60(FC) de Boulanger e Idriss (2014).",
            "Procedimiento simplificado de Seed e Idriss (1971) con rd y curva CRR de NCEER (Youd et al., 2001); MSF dependiente "
            "de la densidad y Kσ de Boulanger e Idriss (2014), con Kσ ≤ 1 (no se premia σ'v baja). No se aplica Kα (terreno inclinado).",
        ]
    else:
        supuestos = [
            "Solo SPT: (N1)60 ya corregido por energía, longitud de barra, diámetro y sobrecarga; el motor corrige solo por finos (Idriss y Seed, en NCEER).",
            "Procedimiento simplificado de Seed e Idriss (1971) con rd, MSF y CRR de NCEER (Youd et al., 2001); CRR para Mw 7,5 y σ'v = 100 kPa.",
            "No se aplican Kσ (σ'v > 100 kPa) ni Kα (terreno inclinado): ambas omisiones sobreestiman FS, es decir, sesgo no conservador. "
            "La marca de borde se activa donde σ'v supera 100 kPa.",
            "MSF de Idriss sin cota para Mw < 7,5 (Mw 5 da MSF 2,8): para magnitudes bajas los FS son optimistas.",
        ]
    supuestos += [
        f"FS(z) y LPI se integran por subcapas de a lo sumo {s.paso_m:g} m, evaluadas en su centro, como en el índice de Iwasaki; "
        f"dominio del método ≤ {Z_MAX_M:g} m: lo que quede más profundo se declara fuera de dominio y no se calcula.",
        "Nivel freático constante: no se analiza nivel alto ni estacional. Capilaridad ignorada: σ'v se calcula sin succión sobre el nivel freático.",
        "amax es la aceleración en superficie del estudio de respuesta de sitio o de la microzonificación; el motor no la calcula (NSR-10 Título A).",
        "Finos plásticos no se evalúan con este método y estratos con (N1)60cs ≥ 30 se declaran no licuables; el motor no tiene campo de "
        "granulometría y trata todo estrato no plástico como arena o limo arenoso.",
        "Los estratos no evaluados (secos, finos plásticos, N ≥ 30, fuera de dominio) aportan 0 al LPI: con finos plásticos saturados el LPI es una cota inferior.",
        "LPI de Iwasaki et al. (1978) hasta 20 m: ninguno 0 · bajo (0, 5] · alto (5, 15] · muy alto > 15. Mide potencial en superficie, no daño.",
        "No incluye asentamiento post-licuación ni desplazamiento lateral, ni CPT.",
        MEDIDO_330 if v2 else LIMITES_MEDIDOS_328,
    ] + ([MEDIDO_CHILE] if v2 else [])
    avisos: list[str] = []
    if v2 and fs_min is not None and fs_min < 1.0:
        avisos.append(AVISO_FS_MENOR_1)
    if s.mw < 7.0:
        avisos += _advertencias_registro({"tema": "licuacion", "magnitud": "mw_menor_7"})
    if v2 and any(e.finos_pct >= FINOS_ADVERTENCIA_PCT for e in s.estratos):
        avisos.append(AVISO_FINOS_330)
    if any(f.get("n1_60cs") is not None and _en_banda_ncs(f["n1_60cs"]) for f in filas):
        avisos.append(AVISO_BANDA_NCS)
    fondo = s.estratos[-1].z_base_m
    if fondo < PROF_LPI_M:
        avisos.append(f"El perfil llega a {fondo:g} m y el LPI se integra hasta {PROF_LPI_M:g} m: lo no explorado aporta 0, "
                      "así que el LPI es una cota inferior.")
    valor = {"metodo": s.metodo, "estratos": filas, "lpi": lpi, "clasificacion_lpi": _clasificar_lpi(lpi), "fs_minimo": fs_min}
    valor["memoria_calculo"] = _memoria(s, valor, avisos).model_dump()
    ecuacion = ("CSR = 0,65·(amax/g)·(σv/σ'v)·rd; FS = CRR(N1,60cs)·MSF·Kσ/CSR; (N1)60cs = (N1)60 + ΔN(FC); "
                "MSF = 1 + (MSFmáx−1)·(8,64·e^(−Mw/4) − 1,325); Kσ = 1 − Cσ·ln(σ'v/Pa) ≤ 1; LPI = ∫₀²⁰ (1−FS)·(10−0,5z) dz"
                if v2 else
                "CSR = 0,65·(amax/g)·(σv/σ'v)·rd; FS = CRR7,5·MSF/CSR; CRR = 1/(34−N) + N/135 + 50/(10N+45)² − 1/200; "
                "MSF = 10^2,24/Mw^2,56; LPI = ∫₀²⁰ (1−FS)·(10−0,5z) dz")
    referencia = ("Boulanger e Idriss (2014) UCD/CGM-14/01 · Youd et al. (2001) NCEER · Iwasaki et al. (1978) · NSR-10 Título H"
                  if v2 else "Youd et al. (2001) NCEER · Seed e Idriss (1971) · Iwasaki et al. (1978) · NSR-10 Título H")
    return ResultadoMotor(
        valor=valor,
        unidad_si="Esfuerzos en kPa; profundidades en m; CSR, CRR y FS adimensionales",
        ecuacion=ecuacion,
        referencia_normativa=referencia,
        supuestos=supuestos,
        en_borde_dominio=bool(borde),
        advertencias=avisos,
    )


def _nota_fs(fs: float) -> str:
    if fs < 1.0:
        return "FS < 1 no confirma licuación (la marcó en 19 de 22 sondeos sin ella, #330, y en 22 de 23 sitios de Chile)"
    return "FS ≥ 1 no descarta licuación (no detectó 3 de 85 sondeos que licuaron, #330, ni 1 de 16 sitios de Chile)"


def _memoria(s: SolicitudLicuacionSPT, valor: dict, avisos: list[str]) -> mc.MemoriaCalculo:
    """Memoria de cálculo (#275) de la evaluación: entradas, método, verificación CRR·MSF·Kσ ≥ CSR por subcapa."""
    L = mc.Linea
    datos = [L(concepto="Nivel freático de diseño", valor=s.nivel_freatico_m, unidad="m", estado="ENTRADA"),
             L(concepto="Profundidad explorada", valor=s.estratos[-1].z_base_m, unidad="m", estado="ENTRADA")]
    for e in s.estratos:
        datos.append(L(concepto=f"Estrato {e.z_top_m:g}–{e.z_base_m:g} m",
                       valor={"gamma_kn_m3": e.gamma_kn_m3, "gamma_sat_kn_m3": e.gamma_sat_kn_m3, "n1_60": e.n1_60,
                              "finos_pct": e.finos_pct, "no_plastico": e.no_plastico}, estado="ENTRADA"))
    cargas = [L(concepto="Aceleración máxima en superficie amax", valor=s.amax_g, unidad="g", estado="ENTRADA",
                referencia="estudio de respuesta de sitio o microzonificación (NSR-10 Título A)"),
              L(concepto="Magnitud de momento Mw", valor=s.mw, estado="ENTRADA")]
    v2 = s.metodo == "v2_bi2014"
    modelacion = [L(concepto="Método", valor=("v2: Boulanger e Idriss (2014) sobre la curva CRR de NCEER" if v2
                                              else "v1: NCEER (Youd et al. 2001)"),
                    referencia="#330" if v2 else "#137", estado="HIPÓTESIS"),
                  L(concepto="Espesor máximo de subcapa", valor=s.paso_m, unidad="m", estado="HIPÓTESIS")]
    diseno = []
    for f in valor["estratos"]:
        ev = [c for c in f.get("subcapas", []) if c["categoria"] == "evaluado"]
        if not ev:
            continue
        diseno.append(mc.ElementoDisenado(
            grupo=f"Estrato {f['z_top_m']:g}–{f['z_base_m']:g} m", tipo="otro", cantidad=1,
            seccion=f"SPT (N1)60cs = {f['n1_60cs']:.2f}", refuerzo={},
            verificaciones=[mc.Verificacion(
                nombre=f"CRR·MSF·Kσ frente a CSR a {c['z_evaluacion_m']:.2f} m (FS = {c['fs']:.3f})",
                demanda=c["csr"], capacidad=c["crr"] * c["msf"] * c["k_sigma"], unidad="adimensional", cumple=c["fs"] >= 1.0,
                referencia="FS = CRR·MSF·Kσ / CSR ≥ 1",
                nota=_nota_fs(c["fs"]) if v2 else "")
                for c in ev]))
    return mc.MemoriaCalculo(
        motor="motor-licuacion",
        proyecto={"tipo": "evaluacion_licuacion_spt"},
        datos_entrada=datos, cargas=cargas, modelacion=modelacion,
        resultados_analisis={"lpi": valor["lpi"], "clasificacion_lpi": valor["clasificacion_lpi"], "fs_minimo": valor["fs_minimo"]},
        diseno=diseno,
        no_verifica=["Asentamiento post-licuación y desplazamiento lateral", "Ensayos CPT o de onda de corte",
                     "Susceptibilidad de finos plásticos (requiere plasticidad y contenido de agua)",
                     "Nivel freático alto o estacional y terreno inclinado (Kα)", "Respuesta de sitio: amax es una entrada"],
        advertencias=list(avisos),
        caracteristicas={"metodo": s.metodo, "amax_g": s.amax_g, "mw": s.mw, "nivel_freatico_m": s.nivel_freatico_m,
                         "profundidad_m": s.estratos[-1].z_base_m, "n_estratos": len(s.estratos), "lpi": valor["lpi"],
                         "fs_minimo": valor["fs_minimo"]},
    )
