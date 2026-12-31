"""
AquaAI — Estación de Bombeo
Referencia: RAS 2000 Título B Sección B.8

Curva del sistema:
  H_sistema = Hg + hf_succion + hf_descarga + hf_menores

Pérdidas por fricción — Hazen-Williams (líneas a presión):
  hf = 10.67 · L · Q^1.852 / (C^1.852 · D^4.871)

Pérdidas menores (codos, válvulas):
  hf_menor = K · V² / (2g)   con K estimado por accesorios

TDH (Total Dynamic Head):
  TDH = H_sistema

Potencia:
  P_hidráulica = ρ·g·Q·TDH           (W)
  P_freno      = P_hid / η_bomba      (W)
  P_instalada  = P_freno / η_motor    (W)

NPSH disponible (#722), misma convención que motor-incendios:
  NPSHa = (P_atm(altitud) - P_vapor(T)) / (ρ·g) - (z_eje - z_agua,mín) - hf_succion - ΣK_suc·V_suc²/(2g)
  Se evalúa solo con NPSHr del fabricante, cota del eje sobre el agua, temperatura y ΣK de la succión (#1059);
  si falta alguno, el estado es "no_evaluable" (no hay regla universal de NPSHr ni de margen).
  Las pérdidas locales de la succión van una sola vez en la TDH, con el caudal y el diámetro de la succión.

Bombas en paralelo (#756): cada tubería usa el caudal que realmente lleva, Q/n en un ramal por bomba y
Q total en un colector común; la topología se declara, no se infiere.
"""

import math
from .schemas_hidraulica_avanzada import (
    BombeoRequest, BombeoResponse, MaterialTuberia, TipoFluidoBombeo
)
from .hidraulica import _hazen_perdida_total
from .ariete import presion_vapor_pa, presion_atmosferica_pa

G   = 9.81
RHO = 1000.0

# Coeficientes Hazen-Williams por material
C_HW = {
    MaterialTuberia.PVC:                150,
    MaterialTuberia.HDPE:               150,
    MaterialTuberia.GRP:                140,
    MaterialTuberia.GRES:               110,
    MaterialTuberia.CONCRETO:           100,
    MaterialTuberia.CONCRETO_REFORZADO: 100,
    MaterialTuberia.ACERO:              120,
}

# Coeficientes de pérdidas menores estimadas
K_CODO_90    = 0.9
K_VALVULA_CH = 2.5   # válvula de cheque (retención)
K_VALVULA_CO = 0.3   # válvula de compuerta abierta
K_ENTRADA    = 0.5
K_SALIDA     = 1.0


def _hf_hw(Q_m3s: float, L: float, D_mm: float, C: int) -> float:
    """Pérdida de carga Hazen-Williams (m)."""
    D_m = D_mm / 1000.0
    if D_m <= 0 or Q_m3s <= 0:
        return 0.0
    return _hazen_perdida_total(Q_m3s, C, D_m, L)


def _carga_velocidad(Q_m3s: float, D_mm: float) -> float:
    """V²/2g (m) en una tubería circular llena."""
    D_m = D_mm / 1000.0
    A   = math.pi * D_m**2 / 4.0
    V   = Q_m3s / A if A > 0 else 0
    return V**2 / (2 * G)


def _hf_menores(Q_m3s: float, D_mm: float,
                n_codos: int, n_valvulas: int) -> float:
    """Pérdidas menores de la impulsión (m): codos, válvulas y salida. La entrada es de la succión (#1059)."""
    K_total = (
        n_codos    * K_CODO_90
      + n_valvulas * (K_VALVULA_CH + K_VALVULA_CO)
      + K_SALIDA
    )
    return K_total * _carga_velocidad(Q_m3s, D_mm)


def calcular_bombeo(req: BombeoRequest) -> BombeoResponse:
    advertencias: list[str] = []

    # Bombas en operación + 1 de reserva (N+1). Con varias en operación no es «100 % de reserva» (#722)
    n_op  = req.n_bombas_paralelo
    n_res = 1
    Q_total_m3s = req.caudal_diseno_ls / 1000.0
    Q_bomba     = Q_total_m3s / n_op     # caudal por bomba
    # #756: caudal de cada tubería según la topología declarada (con una sola bomba ambos son Q total)
    Q_suc = Q_total_m3s if (n_op == 1 or req.tramo_succion == "colector_comun") else Q_bomba
    Q_des = Q_total_m3s if (n_op == 1 or req.tramo_descarga == "colector_comun") else Q_bomba

    C_suc = C_HW[req.material_succion]
    C_des = C_HW[req.material_descarga]

    # ── Pérdidas de fricción ────────────────────────────────────────────────
    hf_suc = _hf_hw(Q_suc, req.longitud_succion_m,
                    req.diametro_succion_mm, C_suc)
    hf_des = _hf_hw(Q_des, req.longitud_descarga_m,
                    req.diametro_descarga_mm, C_des)

    # ── Pérdidas locales: las de la succión con su caudal y diámetro (#1059), las de la impulsión con los suyos
    k_suc = K_ENTRADA if req.suma_k_succion is None else req.suma_k_succion
    hl_suc = k_suc * _carga_velocidad(Q_suc, req.diametro_succion_mm)
    if req.suma_k_succion is None:
        advertencias.append(
            "ΣK de la succión no declarada: en la TDH se usa solo la entrada (K = 0,5). Codos, válvula de pie y "
            "colador pueden sumar varias veces eso; declare suma_k_succion para evaluar la cavitación (#1059).")
    hf_men = _hf_menores(Q_des, req.diametro_descarga_mm,
                         req.n_accesorios_codos, req.n_accesorios_valvulas)

    hf_total = hf_suc + hl_suc + hf_des + hf_men
    TDH      = req.altura_geometrica_m + hf_total
    if not TDH > 0:                                              # #723: daba potencia y costo de energía negativos
        raise ValueError(f"TDH = {TDH:.2f} m ≤ 0: el desnivel a favor supera las pérdidas y la línea fluye por gravedad; no hay "
                         "bomba que dimensionar para este caudal")

    # ── Potencias ────────────────────────────────────────────────────────────
    eta_b = req.eficiencia_bomba_pct / 100.0
    eta_m = req.eficiencia_motor_pct / 100.0

    # Fluidos residuales tienen menor eficiencia efectiva
    if req.tipo_fluido == TipoFluidoBombeo.AGUA_RESIDUAL:
        eta_b *= 0.92
        advertencias.append(
            "Agua residual: eficiencia bomba reducida 8% para considerar desgaste y sólidos. "
            "Especificar bomba de aguas residuales con paso de sólidos ≥ 50 mm (RAS B.8.3)."
        )

    P_hid       = RHO * G * Q_bomba * TDH       # W
    P_freno     = P_hid / eta_b                  # W
    P_electrica = P_freno / eta_m                # W — lo que el motor toma de la red

    # #724: la placa del motor da su potencia de SALIDA en el eje: se compara con P_freno más un 15 % (práctica), sin dividir por
    # la eficiencia del motor. Dividirla mezclaba potencia mecánica con eléctrica.
    P_instalada_final = P_freno * 1.15

    horas_dia = 20.0   # bombeo típico 20 h/día en Colombia
    # #724: el margen del 15 % es para elegir el motor; no se consume
    kwh_mes   = (P_electrica / 1000.0) * horas_dia * 30 * n_op
    advertencias.append(f"El consumo supone {horas_dia:g} h/día de bombeo, 30 días al mes; ajústelo a la operación real.")

    # ── NPSH (#722): sin NPSHr del fabricante, cota del eje ni temperatura no hay veredicto ──────────────
    P_atm = None if req.altitud_msnm is None else presion_atmosferica_pa(req.altitud_msnm)
    geometria = (req.altura_eje_sobre_agua_min_m is not None and req.temperatura_agua_c is not None
                 and req.suma_k_succion is not None and P_atm is not None)
    NPSHd = ((P_atm - presion_vapor_pa(req.temperatura_agua_c)) / (RHO * G) - req.altura_eje_sobre_agua_min_m
             - hf_suc - hl_suc if geometria else None)
    NPSHr_min = None if req.npshr_fabricante_m is None else req.npshr_fabricante_m + req.margen_npsh_m
    if NPSHd is None or NPSHr_min is None:
        estado_cav, alerta_cav = "no_evaluable", None
        faltan = [n for n, v in (("npshr_fabricante_m", req.npshr_fabricante_m),
                                 ("altura_eje_sobre_agua_min_m", req.altura_eje_sobre_agua_min_m),
                                 ("temperatura_agua_c", req.temperatura_agua_c),
                                 ("suma_k_succion", req.suma_k_succion),
                                 ("altitud_msnm", req.altitud_msnm)) if v is None]
        advertencias.append(f"Cavitación NO evaluada: faltan {', '.join(faltan)}. NPSHr es propio de la bomba "
                            "elegida (curva del fabricante) y NPSHa depende de cotas reales, no de la longitud (#722).")
    else:
        alerta_cav = NPSHd < NPSHr_min
        estado_cav = "riesgo_cavitacion" if alerta_cav else "margen_suficiente"
        if alerta_cav:
            advertencias.append(
                f"⚠ NPSHa={NPSHd:.2f} m < NPSHr {req.npshr_fabricante_m:g} m + margen {req.margen_npsh_m:g} m: "
                "riesgo de cavitación. Bajar la bomba respecto del agua, reducir pérdidas de succión o elegir "
                "otra bomba.")
        if req.margen_npsh_m == 0:
            advertencias.append("Margen NPSH = 0: verifique el margen recomendado para la aplicación (ANSI/HI 9.6.1).")
    if req.altitud_msnm is not None and req.altitud_msnm > 2000:
        advertencias.append(
            f"Altitud {req.altitud_msnm:.0f} msnm: P_atm reducida a "
            f"{P_atm/1e5:.3f} bar. El NPSHd disminuye significativamente "
            "respecto al nivel del mar — crítico en municipios andinos."
        )

    if TDH > 100:
        advertencias.append(
            f"TDH={TDH:.1f} m > 100 m: evaluar bomba multietapa o partición de la línea "
            "en tramos con estaciones intermedias (RAS B.8.2)."
        )

    # ── Configuración recomendada ─────────────────────────────────────────────
    config = (
        f"{n_op} bomba(s) en operación + {n_res} bomba(s) de reserva "
        f"(N+1: cubre una unidad fuera de servicio, {100 / n_op:.0f} % del caudal de diseño; la redundancia exigida la fija el proyecto)"
    )

    return BombeoResponse(
        caudal_por_bomba_ls=round(Q_bomba * 1000, 3),
        perdidas_friccion_succion_m=round(hf_suc, 3),
        perdidas_locales_succion_m=round(hl_suc, 3),
        perdidas_friccion_descarga_m=round(hf_des, 3),
        perdidas_menores_m=round(hf_men, 3),
        perdidas_totales_m=round(hf_total, 3),
        tdh_m=round(TDH, 2),
        potencia_hidraulica_kw=round(P_hid / 1000, 3),
        potencia_al_freno_kw=round(P_freno / 1000, 3),
        potencia_instalada_kw=round(P_instalada_final / 1000, 2),
        consumo_kwh_mes=round(kwh_mes, 1),
        caudal_succion_ls=round(Q_suc * 1000, 3),
        caudal_descarga_ls=round(Q_des * 1000, 3),
        npsh_disponible_m=None if NPSHd is None else round(NPSHd, 2),
        npsh_recomendado_min_m=None if NPSHr_min is None else round(NPSHr_min, 2),
        estado_cavitacion=estado_cav,
        alerta_cavitacion=alerta_cav,
        n_bombas_operacion=n_op,
        n_bombas_reserva=n_res,
        configuracion=config,
        normas_aplicadas=[
            "RAS 2000 Título B Sección B.8 — Estaciones de bombeo (método histórico; Res. 1096/2000 derogada por Res. 0330/2017 Art. 258)",
            "RAS 2000 Título B Sección B.7 — Líneas de impulsión (método histórico; Res. 1096/2000 derogada por Res. 0330/2017 Art. 258)",
            "Hydraulic Institute — NPSHa / NPSHr (NPSHr del fabricante; margen adoptado por el ingeniero)",
            "NTC-IEC 60034 — Motores eléctricos",
        ],
        advertencias=advertencias,
    )
