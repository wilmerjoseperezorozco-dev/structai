"""Resuelve el caso de cada familia con tres divisiones cada vez más finas y lo compara con su solución independiente."""
from __future__ import annotations

import math

import numpy as np

from . import aguas_someras as ag
from . import boltzmann, contorno, diferencias, discretos, mef
from .schemas import (Magnitud, NivelMalla, Perfil, PuntoPerfil, ResultadoModeloNumerico, SolicitudModeloNumerico, ValorModeloNumerico)

FIRMA = "Un optimizador propone; el ingeniero firma."
# Error admitido con la división más fina, en %: cubre lo medido en tests/test_motor_numerico.py
TOLERANCIA = {"elementos_finitos": 1.5, "volumenes_finitos": 2.0, "diferencias_finitas": 1.0, "elementos_discretos": 0.5,
              "elementos_contorno": 1.0, "sin_malla": 2.0, "lattice_boltzmann": 5.0}


def _mag(nombre, unidad, calc, ref, base=None) -> Magnitud:
    return Magnitud(nombre=nombre, unidad=unidad, calculado=float(calc), referencia=float(ref),
                    error_porcentaje=float(100 * (calc - ref) / abs(ref if base is None else base)), fiable=False)   # se decide al final


def _perfil(eje, magnitud, x, c, r) -> Perfil:
    return Perfil(eje=eje, magnitud=magnitud, puntos=[PuntoPerfil(posicion=float(a), calculado=float(b), referencia=float(d))
                                                      for a, b, d in zip(x, c, r)])


def _finitos(p):
    t = p.espesor_mm / 1000
    D = p.modulo_elasticidad_mpa * 1000 * t ** 3 / 12 / (1 - p.poisson ** 2)
    arg = (p.luz_x_m, p.luz_y_m, D, p.poisson, p.carga_kn_m2, p.balasto_kn_m3)
    w0, mx0, my0 = mef.navier(*arg)
    conv, sol = [], None
    for n in (8, 16, 24):
        sol = mef.placa(*arg, n)
        conv.append(NivelMalla(divisiones=n, que_se_divide="elementos por lado", error_porcentaje=100 * abs(sol[0] / w0 - 1)))
    base = max(abs(mx0), abs(my0))
    res = [_mag("Flecha en el centro", "mm", 1000 * sol[0], 1000 * w0), _mag("Momento en el centro, dirección x", "kN·m/m", sol[1], mx0, base),
           _mag("Momento en el centro, dirección y", "kN·m/m", sol[2], my0, base)]
    # Perfil: cómo cambia la flecha del centro con el suelo, que es lo que se quiere entender
    ks = [0.0, 1000.0, 5000.0, 20000.0, 50000.0]
    perf = _perfil("Balasto del suelo (kN/m³)", "Flecha en el centro (mm)", ks, [1000 * mef.placa(*arg[:5], k, 16)[0] for k in ks],
                   [1000 * mef.navier(*arg[:5], k)[0] for k in ks])
    lleva = 1 - w0 / mef.navier(*arg[:5], 0.0)[0]
    lect = (f"El suelo quita el {100 * lleva:.0f} % de la flecha que tendría la placa sin él." if p.balasto_kn_m3 > 0 else
            f"Los momentos en x y en y están en relación {mx0 / my0:.2f}: así se ve cuánto trabaja la losa en cada dirección.")
    sup = ["Placa delgada, elástica y lineal, con sus cuatro bordes apoyados y libres de girar.",
           "Suelo como resortes independientes (Winkler) que también tiran hacia abajo: si la placa se despega, no vale."]
    return "Placa apoyada en sus cuatro bordes", res, conv, perf, "Serie doble de Navier", lect, sup, "∇²∇²w + k·w/D = q/D", True


def _presa(p, metodo, niveles, que):
    hl, hr, L, t = p.nivel_aguas_arriba_m, p.nivel_aguas_abajo_m, p.longitud_canal_m, p.tiempo_s
    conv = []
    masa = None
    for n in niveles:
        if metodo == "mvf":
            x, h, masa = ag.volumenes(hl, hr, L, t, n)
        else:
            x, h = ag.particulas(hl, hr, L, t, n)
            o = np.argsort(x)
            x, h = x[o], h[o]
        ex = ag.exacta(x, t, hl, hr)[0]
        peso = np.gradient(x)
        e = 100 * float((abs(h - ex) * peso).sum() / (ex * peso).sum())
        conv.append(NivelMalla(divisiones=n, que_se_divide=que, error_porcentaje=e))
    umbral = 0.01 * hl if hr == 0 else (hr + float(ag.exacta(0.0, t, hl, hr)[0])) / 2
    cl = math.sqrt(ag.G * hl)
    frente0 = (2 * cl - 3 * math.sqrt(ag.G * umbral)) * t if hr == 0 else ag.velocidad_frente(hl, hr) * t
    arriba = np.nonzero(h >= umbral)[0][-1]
    if arriba + 1 < len(x):
        frente = x[arriba] + (h[arriba] - umbral) / (h[arriba] - h[arriba + 1]) * (x[arriba + 1] - x[arriba])
    else:
        frente = x[arriba]
    h0 = float(ag.exacta(0.0, t, hl, hr)[0])
    res = [_mag("Lámina de agua en el sitio de la presa", "m", np.interp(0.0, x, h), h0),
           _mag("Avance del frente" + (" (lámina de 1 % del nivel inicial)" if hr == 0 else ""), "m", frente, frente0)]
    s = np.linspace(-0.45 * L, 0.45 * L, 37)
    perf = _perfil("Distancia desde la presa (m)", "Lámina de agua (m)", s, np.interp(s, x, h), ag.exacta(s, t, hl, hr)[0])
    lect = (f"A los {t:g} s el agua avanzó unos {frente0:.0f} m y en la presa quedan {h0:.2f} m de lámina. "
            f"El método ubica el frente con {abs(res[1].error_porcentaje):.0f} % de diferencia.")
    sup = ["Canal rectangular, horizontal y sin fricción; rotura completa e instantánea. Con fricción el frente avanza menos."]
    if masa is not None:
        sup.append(f"Masa conservada con un error de {masa:.0e}.")
    ref = "Ritter (1892), lecho seco" if hr == 0 else "Stoker (1957), con agua abajo"
    return "Rotura de presa", res, conv, perf, ref, lect, sup, "h_t + (hu)_x = 0; (hu)_t + (hu² + gh²/2)_x = 0", True


def _consolidacion(p):
    H = p.espesor_m if p.drenaje == "una_cara" else p.espesor_m / 2
    tv = p.cv_m2_ano * p.tiempo_anos / H / H                       # H² puede dar 0 con un espesor diminuto
    if tv > 2:
        raise ValueError(f"Tv = {tv:.2f} > 2: la consolidación ya terminó (U > 99 %). Reduzca el tiempo.")
    if tv < 0.02:
        raise ValueError(f"Tv = {tv:.4f} < 0,02: el drenaje apenas toca los bordes y la malla no lo resuelve. Aumente el tiempo.")
    U0 = diferencias.grado_exacto(tv)
    conv, estable, bueno = [], True, None
    for n in (10, 20, 40):
        z, u, U, ok = diferencias.explicito(tv, p.numero_difusion, n)
        estable &= ok
        conv.append(NivelMalla(divisiones=n, que_se_divide="tramos en el camino de drenaje", error_porcentaje=100 * abs(U / U0 - 1) if ok else None))
        if ok:
            bueno = (z, u, U)
    if bueno is None or not estable:                              # se muestra la solución estable para no dar números rotos
        z, u, U, _ = diferencias.explicito(tv, 0.25, 40)
        bueno = (z, u, U)
    z, u, U = bueno
    q = p.exceso_inicial_kpa
    ux = diferencias.presion_exacta(z, tv)
    res = [_mag("Grado de consolidación", "%", 100 * U, 100 * U0), _mag("Exceso de presión en el punto más lejano al drenaje", "kPa", q * u[-1], q * ux[-1], q)]
    perf = _perfil("Distancia al drenaje (m)", "Exceso de presión de poros (kPa)", z * H, q * u, q * ux)
    lect = (f"A los {p.tiempo_anos:g} años se ha dado el {100 * U0:.0f} % del asentamiento primario." if estable else
            f"Con r = {p.numero_difusion:g} el cálculo es INESTABLE: por encima de 0,5 el error crece en cada paso, aunque en una corrida corta no se note. Los resultados que se "
            "muestran son de una corrida estable con r = 0,25.")
    sup = ["Terzaghi en una dimensión: suelo saturado, cv constante y exceso inicial uniforme."]
    return "Consolidación de un estrato de arcilla", res, conv, perf, "Serie de Terzaghi", lect, sup, "∂u/∂t = cv·∂²u/∂z²", estable


def _roca(p):
    th, L = math.radians(p.pendiente_grados), p.recorrido_m
    t0, v0, w0, rueda = discretos.exacta(th, p.friccion, L)
    conv = []
    for n in (20, 40, 80):
        t, v, w, resb = discretos.simular(th, p.friccion, p.radio_m, L, n)
        conv.append(NivelMalla(divisiones=n, que_se_divide="pasos por periodo del contacto", error_porcentaje=100 * abs(v / v0 - 1)))
    res = [_mag("Velocidad al final", "m/s", v, v0), _mag("Tiempo de bajada", "s", t, t0), _mag("Giro por radio", "m/s", w, w0)]
    s = np.linspace(L / 5, L, 5)
    perf = _perfil("Distancia recorrida (m)", "Velocidad (m/s)", s, [discretos.simular(th, p.friccion, p.radio_m, float(x), 20)[1] for x in s],
                   [discretos.exacta(th, p.friccion, float(x))[1] for x in s])
    lect = (f"La roca {'RUEDA' if rueda else 'RESBALA'} porque tan θ = {math.tan(th):.2f} {'no pasa de' if rueda else 'pasa de'} 3,5·μ = "
            f"{3.5 * p.friccion:.2f}. Llega a {v0 * 3.6:.0f} km/h.")
    sup = ["Esfera sobre un plano, sin rebotes, vegetación ni resistencia a rodar: en el terreno real suele llegar más lenta y dispersa.",
           f"Fracción del recorrido resbalando en la simulación: {100 * resb:.0f} %."]
    return "Bajada de una roca por una ladera", res, conv, perf, "Dinámica del sólido rígido", lect, sup, "m·a = ΣF; I·α = T·R; |T| ≤ μ·N", True


def _pila(p):
    a, b, U = p.largo_paralelo_al_flujo_m / 2, p.ancho_transversal_m / 2, p.velocidad_m_s
    v0 = U * (1 + b / a)
    conv = []
    for n in (64, 128, 256):
        th, v = contorno.pila(a, b, U, n)
        conv.append(NivelMalla(divisiones=n, que_se_divide="paneles en el borde", error_porcentaje=100 * abs(abs(v).max() / v0 - 1)))
    res = [_mag("Velocidad máxima al costado de la pila", "m/s", abs(v).max(), v0)]
    sel = slice(0, 129, 8)
    perf = _perfil("Ángulo excéntrico desde la cola (grados)", "Velocidad en la superficie (m/s)", np.degrees(th[sel]), abs(v[sel]),
                   abs(contorno.exacta(a, b, U, th[sel])))
    lect = f"El agua se acelera {v0 / U:.2f} veces al costado de la pila. Alargarla en el sentido del río baja esa cifra; ensancharla la sube."
    sup = ["Agua sin viscosidad y sin límites: no hay estela ni vórtice de herradura, así que NO calcula la socavación.",
           "Pila elíptica alineada con el flujo."]
    return "Agua alrededor de una pila de puente", res, conv, perf, "Solución exacta de la elipse", lect, sup, "φ/2 + ∮φ·∂G/∂n = U·x", True


def _poroso(p):
    conv = []
    for n in (20, 30, 40):
        k, _, ok, u, creal, esc = boltzmann.permeabilidad(p.fraccion_solida, n)
        k0 = boltzmann.permeabilidad_exacta(creal)
        conv.append(NivelMalla(divisiones=n, que_se_divide="nudos por celda", error_porcentaje=100 * abs(k / k0 - 1) if ok else None))
    L = p.diametro_m * math.sqrt(math.pi / 4 / p.fraccion_solida)
    k0 = boltzmann.permeabilidad_exacta(p.fraccion_solida)
    kh = 9.80665 / 1.004e-6                                         # agua a 20 °C: K = k·g/ν
    res = [_mag("Permeabilidad intrínseca", "m²", k * L * L, k0 * L * L), _mag("Conductividad hidráulica con agua a 20 °C", "m/s", k * L * L * kh, k0 * L * L * kh)]
    cs = [0.05, 0.10, 0.15, 0.20]
    grueso = [boltzmann.permeabilidad(c, 20) for c in cs]
    perf = _perfil("Fracción sólida de la rejilla", "Permeabilidad / separación²", [r[4] for r in grueso], [r[0] for r in grueso],
                   [boltzmann.permeabilidad_exacta(r[4]) for r in grueso])
    lect = f"La permeabilidad equivale a una conductividad de {k0 * L * L * kh:.2g} m/s. Cae rápido al juntar los cilindros."
    sup = ["Cilindros paralelos en malla cuadrada y flujo lento (Stokes) perpendicular a ellos: es un medio ideal, no un suelo real.",
           "El borde circular queda en escalones: por eso la fracción sólida de la rejilla difiere un poco de la pedida y el error no baja siempre.",
           "El perfil usa la rejilla más gruesa (20 nudos)."]
    return "Permeabilidad de un medio poroso ideal", res, conv, perf, "Serie de Drummond y Tahir (1984)", lect, sup, "f_i(x + e_i, t + 1) = f_i + Ω_i + F_i", ok


def modelo_numerico(s: SolicitudModeloNumerico) -> ResultadoModeloNumerico:
    p = s.problema
    fam = p.familia
    if fam == "elementos_finitos":
        r = _finitos(p)
    elif fam == "volumenes_finitos":
        r = _presa(p, "mvf", (100, 200, 400), "celdas")
    elif fam == "sin_malla":
        r = _presa(p, "sph", (100, 150, 200), "partículas")
    elif fam == "diferencias_finitas":
        r = _consolidacion(p)
    elif fam == "elementos_discretos":
        r = _roca(p)
    elif fam == "elementos_contorno":
        r = _pila(p)
    else:
        r = _poroso(p)
    problema, res, conv, perf, ref, lect, sup, ec, estable = r
    tol = TOLERANCIA[fam]
    ult = conv[-1].error_porcentaje
    malla_ok = estable and ult is not None and ult <= tol
    res = [m.model_copy(update={"fiable": estable and abs(m.error_porcentaje) <= tol}) for m in res]
    malos = [m for m in res if not m.fiable]
    fiable = malla_ok and not malos                                  # #1632, #1633: cuenta cada resultado, no solo la malla
    adv = []
    if not estable:
        adv.append("Cálculo inestable con los datos pedidos: no use ese paso.")
    elif not malla_ok:
        adv.append(f"Con la división más fina el error es {ult:.1f} %, más de {tol:g} %: tome el resultado como cualitativo.")
    if estable and malos:
        adv.append("No tome como fiable: " + "; ".join(f"{m.nombre} (error {m.error_porcentaje:+.1f} %)" for m in malos)
                   + f". La tolerancia es {tol:g} %.")
    if fam in ("volumenes_finitos", "sin_malla") and abs(res[1].error_porcentaje) > 5:
        adv.append(f"El frente queda a {res[1].error_porcentaje:+.0f} % de la solución exacta: no lo use para tiempos de evacuación.")
    return ResultadoModeloNumerico(
        valor=ValorModeloNumerico(familia=fam, problema=problema, fiable=fiable, tolerancia_porcentaje=tol, resultados=res, convergencia=conv,
                                  perfil=perf, referencia=ref, lectura=lect),
        unidad_si="según cada resultado", ecuacion=ec, referencia_normativa=f"Sin norma: método numérico comparado con {ref}",
        supuestos=sup + ["Caso para entender el método; no reemplaza el modelo de un proyecto.", FIRMA],
        en_borde_dominio=not fiable, advertencias=adv)
