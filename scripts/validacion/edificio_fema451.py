"""Edificio de 12 pisos de FEMA 451, capítulo 6 (F. A. Charney), contra el motor 3D (#1588).

Reglas fijadas antes de calcular: docs/validacion_edificio/PREREGISTRO_EDIFICIO_FEMA451.md. Los datos publicados están en
unidades inglesas y se convierten una sola vez. Uso, desde la raíz: python -X utf8 scripts/validacion/edificio_fema451.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "packages" / "orquestador"))

from src import diseno_edificio_3d as de  # noqa: E402

IN, FT, KIP = 0.0254, 0.3048, 4.4482216152605
KIN, KLF, KSI = KIP * IN, KIP / FT, KIP / IN**2        # kN·m por kip·in; kN/m por kip/ft; kN/m² por ksi
MPA = KSI / 1000

# ---- datos publicados (piso 1 → 12)
H_FT = [18.0] + [12.5] * 11
W_KIP = [3169.0] + [3051.0] * 10 + [2783.0]                                                # Tabla 6-2
FX_KIP = [2.8, 7.3, 14.1, 22.8, 33.4, 46.0, 60.4, 76.7, 94.8, 114.6, 136.2, 145.6]         # Tabla 6-8
DERIVA_NS_IN = [0.297, 0.184, 0.176, 0.171, 0.168, 0.160, 0.149, 0.136, 0.118, 0.097, 0.069, 0.040]      # Tabla 6-11a
V_NS_KIP = [609.8, 607.6, 601.6, 590.3, 571.9, 544.9, 507.7, 458.9, 396.9, 320.4, 227.7, 117.7]          # Tabla 6-12a
P_NS_KIP = [41502, 37913, 34442, 30971, 27500, 24029, 20558, 17087, 13616, 10145, 6674, 3203]
THETA_NS = [0.0937, 0.0766, 0.0672, 0.0599, 0.0539, 0.0470, 0.0401, 0.0337, 0.0270, 0.0205, 0.0136, 0.0073]
FACTOR_DERIVA = 0.808


def inercia_t(bw: float, h: float, bf: float, hf: float) -> tuple[float, float]:
    """(A, I) de una sección T o L respecto a su centroide."""
    partes = [(bw * h, h / 2, bw * h**3 / 12), ((bf - bw) * hf, h - hf / 2, (bf - bw) * hf**3 / 12)]
    a = sum(p[0] for p in partes)
    y = sum(p[0] * p[1] for p in partes) / a
    return a, sum(i + ar * (yi - y) ** 2 for ar, yi, i in partes)


def _con_cortante(i: float, area_v: float, largo: float, e_g: float) -> float:
    """Inercia que, sin deformación por cortante, da la rigidez lateral 12EI/L³/(1+Φ) de la barra con ella."""
    return i / (1 + 12 * e_g * i / (area_v * largo**2))


def marco_ns(ec: float, factor_i: float, *, rigida: float = 0.5, sotano: bool = True, vigas_t: bool = True,
             cortante: bool = False):
    """Mitad del edificio en N-S: un marco de borde, uno interior y dos columnas sin viga (A', C'). Devuelve Portico3D."""
    p3 = de._p3
    g = ec / 2.4
    c, bw, h, hf, L = 30 * IN, 22.5 * IN, 32 * IN, 4 * IN, 30 * FT
    alturas = ([15 * FT] if sotano else []) + [x * FT for x in H_FT]
    z = [0.0] + list(np.cumsum(alturas))
    nodos, els, apoyos, por_nivel = [], [], {}, [[] for _ in z]
    plano = (False, True, False, True, False, True)                 # solo ux, uz, ry
    ac, ic = c * c, c**4 / 12
    secciones = {"borde": inercia_t(bw, h, bw + min(6 * hf, L / 12), hf),
                 "interior": inercia_t(bw, h, min(L / 4, bw + 16 * hf), hf)}
    if not vigas_t:
        secciones = dict.fromkeys(secciones, (bw * h, bw * h**3 / 12))

    def nodo(x, y, zz, r=plano):
        nodos.append(p3.Nodo3D(x, y, zz))
        apoyos[len(nodos) - 1] = r
        return len(nodos) - 1

    def barra(i, j, a, iz, ix_rigida=False):
        k = 1e4 if ix_rigida else 1.0
        els.append(p3.Elemento3D(i, j, ec, g, a * (100.0 if ix_rigida else 1.0), iz * k, iz * k, iz * k))

    lineas = [("borde", 0.0, [L * i for i in range(8)]), ("interior", 40 * FT, [L * i for i in range(8)]),
              (None, 20 * FT, [0.0, 7 * L])]
    for tipo, y, xs in lineas:
        ant = None
        for nv, zz in enumerate(z):
            fila = []
            for x in xs:
                r = list(plano)
                if nv == 0:
                    r = [True] * 6
                elif sotano and nv == 1:
                    r[0] = True                                     # el primer piso se apoya en los muros del sótano
                fila.append(nodo(x, y, zz, tuple(r)))
            por_nivel[nv] += fila
            if ant is not None:
                zona = rigida * h / 2 if tipo else 0.0
                for x, ni, nj in zip(xs, ant, fila):
                    zi, zj = z[nv - 1] + (zona if nv > 1 else 0.0), zz - zona
                    ia = nodo(x, y, zi) if zi > z[nv - 1] else ni
                    ja = nodo(x, y, zj) if zj < zz else nj
                    i_col = _con_cortante(ic, ac / 1.2, zj - zi, 2.4) if cortante else ic
                    if ia != ni:
                        barra(ni, ia, ac, ic, True)
                    barra(ia, ja, ac, factor_i * i_col)
                    if ja != nj:
                        barra(ja, nj, ac, ic, True)
            if nv > 0 and tipo:
                av, iv = secciones[tipo]
                zona = rigida * c / 2
                for x, ni, nj in zip(xs, fila, fila[1:]):
                    i_v = _con_cortante(iv, bw * h / 1.2, L - 2 * zona, 2.4) if cortante else iv
                    ia, ja = (nodo(x + zona, y, zz), nodo(x + L - zona, y, zz)) if zona else (ni, nj)
                    if zona:
                        barra(ni, ia, av, iv, True)
                        barra(ja, nj, av, iv, True)
                    barra(ia, ja, av, factor_i * i_v)
            ant = fila
    n0 = 2 if sotano else 1
    return p3.Portico3D(nodos, els, apoyos, []), por_nivel[n0:]


def respuesta_ns(ec: float, factor_i: float, **kw) -> tuple[float, list[float]]:
    """(T1 en s con las masas publicadas; derivas en pulgadas con las fuerzas de deriva publicadas), N-S.

    La matriz de flexibilidad lateral por nivel sale de cargas unitarias resueltas con Portico3D: el periodo y las derivas
    usan el mismo modelo. El diafragma se impone igualando el desplazamiento de las tres líneas de cada nivel."""
    m, niveles = marco_ns(ec, factor_i, **kw)
    n = len(niveles)
    grupos = [[g for g in (nv[:8], nv[8:16], nv[16:])] for nv in niveles]
    claves = [(a, b) for a in range(n) for b in range(3)]
    B = np.zeros((6 * len(m.nodos), 3 * n))                          # cargas unitarias repartidas en los nudos de cada línea
    for col, (a, b) in enumerate(claves):
        B[[6 * i for i in grupos[a][b]], col] = 1.0 / len(grupos[a][b])
    Br = m._C.T @ B                                                  # un solo factor para las 36 cargas (Portico3D.resolver las haría una a una)
    F = Br.T @ np.linalg.solve(m._Kr, Br)
    K = np.linalg.inv(0.5 * (F + F.T))                               # por línea y nivel
    G = np.zeros((3 * n, n))
    for fila, (a, _) in enumerate(claves):
        G[fila, a] = 1.0
    Kp = 2 * G.T @ K @ G                                             # las dos mitades del edificio
    masas = np.array(W_KIP) * KIP / 9.80665
    s = 1 / np.sqrt(masas)
    w2 = np.linalg.eigvalsh(s[:, None] * Kp * s[None, :])
    u = np.linalg.solve(Kp, FACTOR_DERIVA * KIP * np.array(FX_KIP)) / IN
    return 2 * math.pi / math.sqrt(w2[0]), np.diff(np.concatenate([[0.0], u])).tolist()


def ec_liviano(wc_pcf: float) -> float:
    return 33 * wc_pcf**1.5 * math.sqrt(4000) / 1000 * KSI


def fila(etapa: str, que: str, publicado: float, motor: float, tol: float) -> dict:
    e = motor / publicado - 1
    return dict(etapa=etapa, que=que, publicado=round(publicado, 5), motor=round(motor, 5), error=round(e, 4), tol=tol,
                pasa=bool(abs(e) <= tol))


def comparar(marcos: bool = True) -> dict:
    """`marcos=False` omite lo que resuelve el marco completo (E2, E3 y los adicionales)."""
    gp, dv, vg, col = de._gp, de._dv, de._vg, de._col
    s = []
    hn = sum(H_FT) * FT
    ta = gp.periodo_aproximado(hn, "porticos_concreto")
    s.append(fila("E1", "Ta (s)", 1.5, ta, 0.02))
    T = 2.28
    s.append(fila("E1", "k", 1.89, gp.exponente_k(T), 0.01))
    fx = gp.distribuir_fuerzas(sum(FX_KIP), tuple(W_KIP), tuple(np.cumsum(H_FT) * FT), T)
    s += [fila("E1", f"Fx piso {i + 1} (kip)", a, b, 0.01) for i, (a, b) in enumerate(zip(FX_KIP, fx))]

    ec = ec_liviano(115)
    if marcos:
        t, _ = respuesta_ns(ec, 1.0)
        s.append(fila("E2", "T N-S inercia bruta (s)", 1.78, t, 0.05))
        _, der = respuesta_ns(ec, 0.5)
        s += [fila("E3", f"deriva N-S piso {i + 1} (in)", a, b, 0.10) for i, (a, b) in enumerate(zip(DERIVA_NS_IN, der))]
    s += [fila("E4", f"Qi piso {i + 1}", q, p * d / (v * h * 12), 0.02) for i, (q, p, d, v, h) in
          enumerate(zip(THETA_NS, P_NS_KIP, DERIVA_NS_IN, V_NS_KIP, H_FT))]

    # E5: viguetas en N-S (x). La carga por pie² sale de la publicada dividida por su ancho aferente. "sin declarar" es lo único
    # que hacía el motor al publicar las reglas; "una_x" es la opción que se agregó por este resultado (#1588).
    def carga(ly, wd, wl, ancho, j, i, losa=None):
        p = de.ProyectoEdificio3D((30.0,) * 7, tuple(ly), (12.5,), (762,), ((572, 813),), 1.0, 1.0, 0.1, 0.1, "C", losa=losa)
        media = de._media([t[2:] for t in de.aportes_losa(p, "vy", i, j)], ly[j])
        return wd / ancho * media, wl / ancho * media
    for nom, ly, wd, wl, ancho, j, i in (("Marco 1", [20.0] * 5, 2.14, 0.66, 15.0, 1, 0),
                                         ("interior 40 ft", [40.0, 20.0, 40.0], 3.38, 0.90, 30.0, 0, 3)):
        for losa in (None, "una_x"):
            d, viva = carga(ly, wd, wl, ancho, j, i, losa)
            r = losa or "sin declarar"
            s += [fila("E5", f"wD {nom}, {r} (kip/ft)", wd, d, 0.05), fila("E5", f"wL {nom}, {r} (kip/ft)", wl, viva, 0.05)]

    fc, fy = 4.0 * MPA, 60 * MPA
    def mn(as_in2, b, d, f=1.0):
        return dv._mn_nominal(as_in2 * 645.16, b * 25.4, d * 25.4, fc, f * fy)[0] / KIN
    for q, pub, val in (("Mn 3#7+2#8, b 20", 5295, mn(3.38, 20, 27.6)), ("Mn 3#8, b 40", 3850, mn(2.37, 40, 27.6)),
                        ("Mn 4#8+1#7, b 20", 5852, mn(3.76, 20, 27.6)), ("Mpr 6#8, b 22,5", 9697, mn(4.74, 22.5, 29.6, 1.25)),
                        ("Mpr 6#8, b 42,5", 10085, mn(4.74, 42.5, 29.6, 1.25)),
                        ("Mpr 5#8, b 22,5", 8195, mn(3.95, 22.5, 29.6, 1.25)),
                        ("Mpr 3#8+2#9, b 22,5", 8999, mn(4.37, 22.5, 29.6, 1.25)),
                        ("Mpr 3#8+2#7, b 42,5", 7677, mn(3.57, 42.5, 29.6, 1.25)),
                        ("Mn 6#10, b 20", 11031, mn(7.62, 20, 27.49)), ("Mn 8#10, b 20", 13996, mn(10.16, 20, 27.49)),
                        ("Mn 4#9, b 84", 4113, mn(4.0, 84, 17.56))):
        s.append(fila("E6", q + " (kip·in)", pub, val, 0.02))
    ve = dv.cortante_por_capacidad(5852 * KIN, 3850 * KIN, 212 * IN, (1.3 * 2.14 + 0.5 * 0.66) * KLF)
    s.append(fila("E6", "Ve DMO (kip)", 73.3, ve[0] / KIP, 0.02))
    ve = dv.cortante_por_capacidad(9696 * KIN, 7677 * KIN, 210 * IN, (1.42 * 2.14 + 0.5 * 0.66) * KLF)
    s.append(fila("E6", "Ve DES (kip)", 112.2, ve[0] / KIP, 0.02))

    c = 30 * 25.4
    cv = col.curva(c, c, 4, "8", "4", 1.5 * 25.4, fc, fy)
    for pu in (275, 861):
        m = col.mn_a(cv, pu * KIP) / KIN
        s.append(dict(etapa="E7", que=f"Mn con Pu = {pu} kip ≥ 8095 kip·in", publicado=8095, motor=round(m, 1),
                      error=round(m / 8095 - 1, 4), tol=None, pasa=bool(m >= 8095)))
    sec = col.SeccionColumna(c, c, 4, "8", "4", 1.5 * 25.4)
    mat = vg.Materiales(fc=fc, fy=fy, fyt=fy)
    s.append(fila("E7", "s por Ash (in)", 5.03, 4 * vg.AREA_MM2["4"] / col.ash_requerido(sec, 1.0, mat, "DES") / 25.4, 0.03))
    s.append(fila("E7", "so por hx (in)", 5.72, col.so_des(sec.hx) / 25.4, 0.03))

    vu = de._nudo.demanda_nudo(fy, 4.74 * 645.16, 4.74 * 645.16, 4.74 * 645.16, 4.74 * 645.16, 150.5 * KIP * 1000)
    s.append(fila("E8", "Vu del nudo (kip)", 560.5, vu / 1000 / KIP, 0.02))
    s.append(fila("E9", "k con Ψ = 0,39", 1.15, de._k_jackson_moreland(0.39, 0.39), 0.05))

    if not marcos:
        return {"filas": s, "extra": {}}
    extra = {f"Ec con wc = {w}": dict(zip(("T_s", "derivas_in"), respuesta_ns(ec_liviano(w), 1.0))) for w in (110, 120)}
    extra["ejes, vigas rectangulares, base al nivel del terreno"] = dict(zip(
        ("T_s", "derivas_in"), respuesta_ns(ec, 1.0, rigida=0.0, sotano=False, vigas_t=False)))
    extra["exploratorio: con deformación por cortante, Ig"] = dict(zip(("T_s", "derivas_in"), respuesta_ns(ec, 1.0, cortante=True)))
    extra["exploratorio: con deformación por cortante, 0,5 Ig"] = dict(zip(
        ("T_s", "derivas_in"), respuesta_ns(ec, 0.5, cortante=True)))
    return {"filas": s, "extra": extra}


if __name__ == "__main__":
    r = comparar()
    for f in r["filas"]:
        print(f"{'  ' if f['pasa'] else 'X '}{f['etapa']} {f['que']:42s} {f['publicado']:>10g} {f['motor']:>10g} {100 * f['error']:+7.1f} %")
    for k, v in r["extra"].items():
        print(k, round(v["T_s"], 3), [round(x, 3) for x in v["derivas_in"]])
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
