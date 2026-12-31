"""
AquaAI — Manning: Hidráulica de alcantarillado a gravedad
Referencia: RAS 2000 Título D / Resolución 0330/2017 Título D

Ecuación de Manning:
  Q = (1/n) · A · R^(2/3) · S^(1/2)
  V = (1/n) · R^(2/3) · S^(1/2)

Para tubo circular a sección parcial (θ en radianes):
  A  = (D²/8)(θ - sin θ)
  P  = D·θ/2
  R  = A/P
  Q/Qf y V/Vf se leen de curvas hidráulicas (tablas RAS)

Restricciones RAS D.3:
  - d/D ≤ 0.75 por defecto (tirante máximo; criterio de diseño heredado del RAS 2000 D.3.4 (Res. 1096/2000, derogada por la Res. 0330/2017 Art. 258), no norma vigente)
  - V ≥ 0.45 m/s (autolimpieza histórica; la vigente es τ ≥ 1 Pa en sanitario y 2 Pa en pluvial o combinado, Res. 0330 arts. 141 y 149)
  - V ≤ 3.0 m/s para PVC/HDPE, ≤ 5.0 m/s para concreto
  - Diámetro mínimo colector: 200 mm
  - Diámetro mínimo ramal domiciliario: 150 mm
"""

import math
from .schemas_hidraulica_avanzada import ManningRequest, ManningResponse, MaterialTuberia, SensibilidadDiametro
from .verificador_res0330 import diametro_interior_minimo_mm, verificar_autolimpieza, verificar_diametro_minimo, verificar_velocidad

# ─── Coeficientes de Manning (n) ─────────────────────────────────────────────
MANNING_N = {
    MaterialTuberia.PVC:                0.010,
    MaterialTuberia.HDPE:               0.010,
    MaterialTuberia.GRP:                0.011,
    MaterialTuberia.GRES:               0.012,
    MaterialTuberia.CONCRETO:           0.013,
    MaterialTuberia.CONCRETO_REFORZADO: 0.013,
    MaterialTuberia.ACERO:              0.012,
}

# Velocidad máxima (m/s) para no erosionar
V_MAX = {
    MaterialTuberia.PVC:                3.0,
    MaterialTuberia.HDPE:               3.0,
    MaterialTuberia.GRP:                4.0,
    MaterialTuberia.GRES:               4.0,
    MaterialTuberia.CONCRETO:           5.0,
    MaterialTuberia.CONCRETO_REFORZADO: 6.0,
    MaterialTuberia.ACERO:              5.0,
}

V_MIN = 0.45   # m/s — autolimpieza (RAS D.3.5, derogado): referencia, no veredicto
GAMMA_AGUA_N_M3 = 9810.0

# Diámetros nominales comerciales de alcantarillado (mm)
DIAMETROS_SANEAMIENTO_MM = [
    150, 200, 250, 300, 350, 400, 450, 500, 600, 700,
    800, 900, 1000, 1100, 1200, 1400, 1600, 1800, 2000,
]

# Interior/nominal supuesto por material cuando el usuario no da el interior de la ficha. No existe una razón universal: cambia
# con el producto y la clase/SDR (hay líneas que se nombran por el interior y otras por el exterior). Por eso el resultado con
# estos factores sale como preliminar y advertido (#1143). El 0.955 aproxima un PVC SDR-41.
FACTOR_DIAMETRO_INTERNO = {
    MaterialTuberia.PVC:                0.955,
    MaterialTuberia.HDPE:               0.940,
    MaterialTuberia.GRP:                0.960,
    MaterialTuberia.GRES:               0.960,
    MaterialTuberia.CONCRETO:           1.000,   # nominal = interno
    MaterialTuberia.CONCRETO_REFORZADO: 1.000,
    MaterialTuberia.ACERO:              0.960,
}


def _hidraulica_seccion_llena(D_int_m: float, S: float, n: float) -> tuple[float, float]:
    """Devuelve (Qf [m³/s], Vf [m/s]) para tubo circular a sección llena."""
    A  = math.pi * D_int_m**2 / 4.0
    R  = D_int_m / 4.0           # radio hidráulico a sección llena
    Vf = (1.0 / n) * R**(2/3) * S**0.5
    Qf = Vf * A
    return Qf, Vf


def _angulo_desde_relacion_q(q_qf: float) -> float:
    """
    Dado Q/Qf, calcula θ (ángulo central en radianes) por iteración.
    Relación: Q/Qf = (θ - sinθ) / (2π) · (4 / (1 - cosθ))^(2/3)
    Se resuelve por bisección.
    """
    def f(theta):
        area_ratio = (theta - math.sin(theta)) / (2 * math.pi)
        R_ratio    = ((theta - math.sin(theta)) / theta)**(2/3) if theta > 0 else 0
        return area_ratio * R_ratio - q_qf / (1.0)   # Q/Qf normalizado a Qf=1

    # Relación exacta: Q/Qf = [(θ-sinθ)^(5/3)] / [2π · θ^(2/3)]
    def q_ratio(theta):
        if theta < 1e-9:
            return 0.0
        num = (theta - math.sin(theta))**(5/3)
        den = 2 * math.pi * theta**(2/3)
        return num / den

    lo, hi = 0.001, 5.0     # rama ascendente: la curva pasa por Q/Qf = 1 en θ ≈ 4,53 y baja otra vez a 1 en θ = 2π
    for _ in range(60):
        mid = (lo + hi) / 2
        if q_ratio(mid) < q_qf:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _relaciones_seccion_parcial(Q_m3s: float, Qf: float, Vf: float, D_int_m: float):
    """
    Dado Q/Qf, devuelve (d/D, V_real) usando la geometría de sección circular.
    """
    q_qf = Q_m3s / Qf
    if q_qf > 1.0 + 1e-9:
        return 1.0, Vf   # sección llena
    q_qf = min(q_qf, 1.0)   # en Q = Qf el flujo libre va a d/D ≈ 0,82, no a tubo lleno (#139)

    theta = _angulo_desde_relacion_q(q_qf)
    d_D   = (1 - math.cos(theta / 2)) / 2   # relación de tirante d/D
    # Velocidad relativa V/Vf = (R_parcial/R_lleno)^(2/3)
    R_parcial = D_int_m * (theta - math.sin(theta)) / (4 * theta) if theta > 0 else 0
    R_lleno   = D_int_m / 4.0
    v_ratio   = (R_parcial / R_lleno)**(2/3) if R_lleno > 0 else 1.0
    V_real    = Vf * v_ratio
    return d_D, V_real


SENSIBILIDAD_PCT = (-5.0, 5.0)   # variación del interior que se reporta; ilustra el efecto, no es tolerancia de fábrica


def _diametro_interior_mm(req: ManningRequest, D_nom_mm: float) -> float:
    if req.diametro_interior_mm is not None:
        return req.diametro_interior_mm
    return D_nom_mm * FACTOR_DIAMETRO_INTERNO[req.material]


def _estado_hidraulico(Q_m3s: float, D_int_mm: float, S: float, n: float) -> tuple[float, float, float, float, float]:
    """(Qf, Vf, Q/Qf, d/D, V) para un interior dado. Con Q > Qf se toma lleno: d/D = 1 y V = Q/A.

    Criterio conservador (#139): una circular alcanza ~1,076·Qf con lámina libre cerca de d/D = 0,94, en un régimen inestable que no se usa para diseñar."""
    D_int_m = D_int_mm / 1000.0
    Qf, Vf = _hidraulica_seccion_llena(D_int_m, S, n)
    q_qf = Q_m3s / Qf
    d_D, V = _relaciones_seccion_parcial(Q_m3s, Qf, Vf, D_int_m)
    return Qf, Vf, q_qf, d_D, (Vf * q_qf if q_qf > 1.0 else V)


def sensibilidad_diametro(Q_m3s: float, D_int_mm: float, S: float, n: float, tirante_max: float) -> list[SensibilidadDiametro]:
    """Qué pasa con el mismo tubo si el interior real difiere del usado."""
    salida = []
    for pct in SENSIBILIDAD_PCT:
        d = D_int_mm * (1 + pct / 100.0)
        Qf, _, q_qf, d_D, V = _estado_hidraulico(Q_m3s, d, S, n)
        salida.append(SensibilidadDiametro(
            variacion_pct=pct, diametro_interno_mm=round(d, 2), caudal_llena_seccion_ls=round(Qf * 1000, 3),
            relacion_q_qf=round(q_qf, 4), relacion_tirante_d_D=round(d_D, 4), velocidad_real_ms=round(V, 3),
            cumple_capacidad_y_tirante=q_qf <= 1.0 and d_D <= tirante_max))
    return salida


def esfuerzo_cortante_pa(D_int_m: float, S: float, q_qf: float) -> float:
    """τ = γ·R·S con el radio hidráulico de la sección mojada (#139). Con Q ≥ Qf se toma la sección llena."""
    if q_qf > 1.0:
        return GAMMA_AGUA_N_M3 * D_int_m / 4.0 * S
    theta = _angulo_desde_relacion_q(q_qf)
    return GAMMA_AGUA_N_M3 * D_int_m * (theta - math.sin(theta)) / (4 * theta) * S


def _pendiente_minima(D_int_m: float, n: float) -> float:
    """Pendiente mínima para alcanzar V=0.45 m/s a sección llena."""
    R = D_int_m / 4.0
    return (V_MIN * n / R**(2/3))**2


def calcular_manning(req: ManningRequest) -> ManningResponse:
    n_mann = MANNING_N[req.material]
    S      = req.pendiente_m_m
    Q_m3s  = req.caudal_diseno_ls / 1000.0
    advertencias: list[str] = []

    candidatos = DIAMETROS_SANEAMIENTO_MM.copy()

    # Si se especifica diámetro, usar solo ese
    if req.diametro_nominal_mm:
        candidatos = [req.diametro_nominal_mm]

    diametro_elegido  = None
    resultado_elegido = None

    if req.relacion_tirante_max > 0.75:
        advertencias.append(
            f"relacion_tirante_max = {req.relacion_tirante_max} supera el 0.75 que usa el motor para saneamiento "
            "(criterio de diseño heredado del RAS 2000 D.3.4 (Res. 1096/2000, derogada por la Res. 0330/2017 Art. 258), no norma vigente). Justifique el límite de diseño aplicable; el motor no lo valida como norma."
        )

    minimo_mm = None if req.diametro_nominal_mm else diametro_interior_minimo_mm(req.tipo_sistema)
    pequeno = None                     # el menor con capacidad, si el mínimo de la Res. 0330 lo descarta (#139)
    primero = None                     # el menor que cumple capacidad y tirante, aunque su velocidad se pase
    for D_nom_mm in candidatos:
        D_int_mm = _diametro_interior_mm(req, D_nom_mm)
        Qf, Vf, q_qf, d_D, V_real = _estado_hidraulico(Q_m3s, D_int_mm, S, n_mann)

        if q_qf > 1.0:
            continue   # tubo insuficiente — probar el siguiente

        if d_D > req.relacion_tirante_max:
            continue   # tirante excedido

        if minimo_mm is not None and D_int_mm < minimo_mm:
            pequeno = pequeno or D_nom_mm
            continue

        # #818: se elige el menor que además respeta la velocidad máxima. Si ninguno la respeta, vale el primero, con su aviso.
        if not req.diametro_nominal_mm and (
                V_real > V_MAX[req.material] or verificar_velocidad(
                    V_real, req.pendiente_terreno_m_m, D_nom_mm, req.caudal_diseno_ls).estado == "no_cumple"):
            primero = primero or (D_nom_mm, (D_int_mm, Qf, Vf, q_qf, d_D, V_real))
            continue

        # Sin tipo de red no se sabe qué mínimo rige: se avisa con el criterio histórico
        if D_nom_mm < 200 and req.tipo_sistema is None:
            advertencias.append(
                f"Diámetro nominal {D_nom_mm} mm < 200 mm, el mínimo histórico para colectores (RAS 2000 D.3.3, derogado). "
                "Declare tipo_sistema para comprobar el mínimo vigente de la Res. 0330/2017."
            )

        diametro_elegido  = D_nom_mm
        resultado_elegido = (D_int_mm, Qf, Vf, q_qf, d_D, V_real)
        break

    if pequeno:
        advertencias.append(f"Con {pequeno:g} mm nominales alcanzan la capacidad y el tirante, pero la Res. 0330/2017 exige al menos "
                            f"{minimo_mm:g} mm de diámetro interior en alcantarillado {req.tipo_sistema}: no se ofrece ese tubo.")
    if primero and diametro_elegido is not None:
        advertencias.append(
            f"Con {primero[0]:g} mm alcanzan la capacidad y el tirante, pero la velocidad sería {primero[1][5]:.2f} m/s, sobre "
            f"el máximo: se pasó a {diametro_elegido:g} mm. Con menos pendiente podría servir el menor.")
    elif primero:
        diametro_elegido, resultado_elegido = primero

    estado = "cumple_capacidad_y_tirante"
    if diametro_elegido is None:
        # Diámetro pedido por el usuario: se reporta ESE tubo, nunca otro. Sin diámetro pedido: el mayor del catálogo.
        D_nom_mm  = candidatos[-1]
        D_int_mm  = _diametro_interior_mm(req, D_nom_mm)
        # #818: d/D, V y Q/Qf salen del mismo caudal.
        Qf, Vf, q_qf, d_D, V_real = _estado_hidraulico(Q_m3s, D_int_mm, S, n_mann)
        diametro_elegido  = D_nom_mm
        resultado_elegido = (D_int_mm, Qf, Vf, q_qf, d_D, V_real)
        if q_qf > 1.0:
            estado = "capacidad_insuficiente"
            cual = "pedido" if req.diametro_nominal_mm else "máximo disponible"
            advertencias.append(
                f"El caudal de diseño supera la capacidad a sección llena del diámetro {cual} "
                f"({D_nom_mm:g} mm; Q/Qf = {q_qf:.3f}). Considerar colector doble o canal abierto."
            )
        else:
            estado = "sin_diametro_que_cumpla_tirante"
            alcance = ("El diámetro pedido no cumple" if req.diametro_nominal_mm
                       else "Ningún diámetro del catálogo cumple")
            advertencias.append(
                f"{alcance} d/D ≤ {req.relacion_tirante_max}: hay capacidad hidráulica (Q/Qf = {q_qf:.3f}), "
                f"pero el tirante es d/D = {d_D:.3f}. No es un exceso de capacidad del tubo."
            )

    D_int_mm, Qf, Vf, q_qf, d_D, V_real = resultado_elegido
    D_nom_mm_final = diametro_elegido
    D_int_m = D_int_mm / 1000.0
    v_max   = V_MAX[req.material]
    S_min   = _pendiente_minima(D_int_m, n_mann)

    cumple_v_min = V_real >= V_MIN
    # #1058: un solo estado de velocidad máxima. Cumple solo si respeta el límite del material Y el Art. 142 (5 m/s, o la
    # excepción acreditada hasta el tope absoluto); antes el booleano del material podía decir sí y la verificación no.
    ver_velocidad = verificar_velocidad(V_real, req.pendiente_terreno_m_m, D_nom_mm_final, req.caudal_diseno_ls)
    cumple_v_max = V_real <= v_max and ver_velocidad.estado != "no_cumple"
    cumple_tir   = d_D    <= req.relacion_tirante_max

    if not cumple_v_min:
        advertencias.append(
            f"Velocidad {V_real:.2f} m/s < {V_MIN} m/s, mínimo del RAS 2000 (derogado; solo referencia). A sección llena esa velocidad "
            f"pide S ≥ {S_min*1000:.1f}‰; con este caudal parcial puede hacer falta más. El criterio vigente es el esfuerzo cortante."
        )
    tau = esfuerzo_cortante_pa(D_int_m, S, q_qf)
    ver_autolimpieza = verificar_autolimpieza(tau, req.tipo_sistema)
    if ver_autolimpieza.estado == "no_cumple":
        advertencias.append(f"⚠ Autolimpieza: {ver_autolimpieza.detalle} ({ver_autolimpieza.fuente}). Aumente la pendiente.")
    elif req.tipo_sistema is None:
        advertencias.append(f"Autolimpieza sin veredicto: {ver_autolimpieza.detalle}")
    ver_diametro = verificar_diametro_minimo(D_int_mm, req.tipo_sistema)
    if ver_diametro.estado in ("no_cumple", "requiere_criterio"):
        advertencias.append(f"⚠ Diámetro interior mínimo: {ver_diametro.detalle} ({ver_diametro.fuente}).")
    if V_real <= v_max and ver_velocidad.estado == "no_cumple":
        advertencias.append(
            f"⚠ Velocidad {V_real:.2f} m/s dentro del límite del material ({v_max} m/s) pero por encima del máximo de la "
            "Res. 0330/2017 Art. 142 sin excepción acreditada: no cumple. Reducir pendiente, aumentar diámetro o acreditar "
            "la excepción (pendiente del terreno > 30 %, D ≥ 600 mm o Q > 500 L/s)."
        )
    elif not cumple_v_max:
        advertencias.append(
            f"⚠ Velocidad {V_real:.2f} m/s > {v_max} m/s máximo para {req.material.value}. "
            "Reducir pendiente o aumentar diámetro."
        )
    if d_D > 0.85:
        advertencias.append(
            "Tirante d/D > 0.85: el colector estará casi lleno. Verificar con caudales punta "
            "incluyendo aguas de infiltración (criterio heredado del RAS 2000 D.3.4, derogado)."
        )

    declarado = req.diametro_interior_mm is not None
    sensibilidad = sensibilidad_diametro(Q_m3s, D_int_mm, S, n_mann, req.relacion_tirante_max)
    if not declarado:
        factor = FACTOR_DIAMETRO_INTERNO[req.material]
        advertencias.append(
            f"PRELIMINAR: el diámetro interior ({D_int_mm:.1f} mm) es una estimación: nominal × {factor:g}, supuesto para "
            f"{req.material.value}. El real depende del producto y de la clase/SDR. Dé el nominal y diametro_interior_mm de "
            "la ficha técnica para verificar (#1143)."
        )
        if estado == "cumple_capacidad_y_tirante" and not sensibilidad[0].cumple_capacidad_y_tirante:
            advertencias.append(
                "Con un interior 5 % menor este tubo ya no cumple la capacidad o el tirante: la elección depende del "
                "diámetro interior real."
            )
    elif req.diametro_interior_mm > D_nom_mm_final:
        advertencias.append(
            f"El diámetro interior dado ({req.diametro_interior_mm:g} mm) supera el nominal ({D_nom_mm_final:g} mm). Solo es "
            "posible en tubos que se nombran por su interior: compruébelo en la ficha."
        )

    return ManningResponse(
        diametro_nominal_mm=diametro_elegido,
        diametro_interno_mm=round(D_int_mm, 2),
        estado_diametro="interior_declarado" if declarado else "preliminar_factor_material",
        factor_diametro_interior=None if declarado else FACTOR_DIAMETRO_INTERNO[req.material],
        referencia_diametro_interior=req.referencia_diametro_interior,
        sensibilidad_diametro=sensibilidad,
        caudal_llena_seccion_ls=round(Qf * 1000, 3),
        velocidad_llena_seccion_ms=round(Vf, 3),
        relacion_q_qf=round(q_qf, 4),
        relacion_tirante_d_D=round(d_D, 4),
        velocidad_real_ms=round(V_real, 3),
        cumple_velocidad_min=cumple_v_min,
        cumple_velocidad_max=cumple_v_max,
        esfuerzo_cortante_pa=round(tau, 3),
        cumple_autolimpieza=None if req.tipo_sistema is None else ver_autolimpieza.estado == "cumple",
        cumple_tirante=cumple_tir,
        estado_seleccion=estado,
        pendiente_minima_m_m=round(S_min, 6),
        coeficiente_manning_n=n_mann,
        normas_aplicadas=[
            "Resolución 0330/2017 — Alcantarillado (Art. 142, velocidad máxima; Arts. 141 y 149, autolimpieza)",
            "RAS 2000 Título D (Res. 1096/2000, derogada por la Res. 0330/2017, Art. 258) — solo como referencia metodológica histórica",
        ],
        advertencias=advertencias,
        verificaciones_normativas=[ver_velocidad, ver_autolimpieza, ver_diametro],
    )
