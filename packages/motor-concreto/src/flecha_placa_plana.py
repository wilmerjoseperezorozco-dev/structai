"""Flecha calculada de una placa plana en dos direcciones: NSR-10 C.9.5.3.4 (refs #713, #1591).

Método de franjas del pórtico equivalente (PCA Notes on ACI 318, 9.5.3.4): cada pórtico, con su columna equivalente (C.13.7), da la
flecha de su franja de columna y de su franja central; la del centro del panel suma la franja de columna de una dirección y la central
de la otra. Inercia efectiva de la ecuación C.9-8 en cada nivel de carga y flecha diferida con la C.9-11.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Literal, Optional, Sequence, Tuple

import numpy as np
from pydantic import Field

from . import losas_comunes as lc
from .flecha_losa import _XI, ES, XI_FINAL, inercia_efectiva, inercia_fisurada
from .schemas_salida import DeflexionPanel, DeflexionPlacaPlana

FACTOR_FISURACION_TEMPRANA = 2 / 3      # ACI 318-19 24.2.3.5 toma 2/3·Mcr; la NSR-10 usa Mcr completo. Aquí solo advierte


class DatosDeflexion(lc.Entrada):
    fraccion_viva_permanente: float = Field(..., ge=0, le=1, description="Parte de la viva que siempre está: la decide el ingeniero")
    altura_entrepiso_m: float = Field(..., ge=2, le=12, description="De losa a losa; da la rigidez de las columnas")
    columnas_siguen_arriba: bool = Field(..., description="False en la cubierta: solo frena la columna de abajo")
    uso: Literal["cubierta", "entrepiso"]
    elementos_apoyados: Literal["ninguno", "no_fragiles", "fragiles"] = Field(..., description="Tabiques, enchapes o vidrios ligados a la losa")
    meses_hasta_colocarlos: Literal[0, 3, 6, 12] = Field(..., description="Desde el descimbrado; 0 si no hay o no se sabe")


@dataclass(frozen=True)
class Portico:
    """Un pórtico equivalente. Inercias de TODO el ancho ℓ2, en mm⁴; rigideces en kN·m/rad."""
    luces: Tuple[float, ...]
    l2: float
    anchos_columna: Tuple[float, ...]               # franja de columna en cada vano, m
    ldf_columna: Tuple[float, ...]                  # parte de la carga que toma la franja de columna en cada vano
    icr_pos: Tuple[float, ...]
    icr_neg: Tuple[float, ...]                      # n + 1 apoyos
    kec: Tuple[float, ...]                          # n + 1 columnas equivalentes


def rigidez_columna_equivalente(ec_losa: float, ec_columna: float, h: float, c1: float, c2: float, lados_l2_m: Sequence[Optional[float]],
                                altura_m: float, n_columnas: int, k: float = 4.0) -> float:
    """Kec en kN·m/rad (C.13.7.4 y C.13.7.5). `c1` va en el sentido del pórtico; medidas en mm y módulos en MPa.

    k = 4 es la columna prismática; contar el nudo rígido (C.13.7.4.3) la sube a cerca de 4,7, así que 4 da más giro y más flecha.
    """
    kc = n_columnas * k * ec_columna * (c2 * c1 ** 3 / 12) / (altura_m * 1000) / 1e6
    x, y = min(h, c1), max(h, c1)
    C = (1 - 0.63 * x / y) * x ** 3 * y / 3                                                     # C.13-6
    kt = sum(9 * ec_losa * C / (l * 1000 * (1 - c2 / (l * 1000)) ** 3) / 1e6 for l in lados_l2_m if l is not None)
    return 1 / (1 / kc + 1 / kt)


def resolver_portico(luces: Sequence[float], w: Sequence[float], ei: float, kec: Sequence[float]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(giros, negativos a la izquierda, negativos a la derecha de cada vano): viga continua con resortes de giro. kN, m."""
    n = len(luces)
    K, F = np.diag(np.asarray(kec, float)), np.zeros(n + 1)
    for i, (L, q) in enumerate(zip(luces, w)):
        r = ei / L
        K[i:i + 2, i:i + 2] += r * np.array([[4.0, 2.0], [2.0, 4.0]])
        F[i:i + 2] += q * L ** 2 / 12 * np.array([1.0, -1.0])
    g = np.linalg.solve(K, F)
    L, q = np.asarray(luces), np.asarray(w)
    emp = q * L ** 2 / 12
    return g, emp - ei / L * (4 * g[:-1] + 2 * g[1:]), emp + ei / L * (2 * g[:-1] + 4 * g[1:])


def flecha_franjas(p: Portico, w: Sequence[float], ec: float, ig: float, mcr: float, peso_apoyo: Optional[float] = None,
                   contar_alivio: bool = False) -> List[Tuple[float, float, float]]:
    """(franja de columna mm, franja central mm, Ie/Ig) en el centro de cada vano, con la carga `w` (kN/m) por vano.

    `peso_apoyo`: peso de cada apoyo interior en la Ie media. None usa el promedio simple entre centro y apoyos (C.9.5.2.4); las PCA Notes
    usan 0,15, que da menos flecha.
    `contar_alivio`: resta la contraflecha que producen los vanos vecinos. Contra elementos finitos ese alivio deja los paneles interiores hasta
    26 % por debajo (casos de tests/test_flecha_placa_plana_713.py); por eso el diseño no lo cuenta.
    """
    ei = ec * ig * 1e-9
    g, izq, der = (v.tolist() for v in resolver_portico(p.luces, w, ei, p.kec))
    n = len(p.luces)
    neg = [max(izq[k] if k < n else -math.inf, der[k - 1] if k else -math.inf) for k in range(n + 1)]
    out = []
    for i, (L, q) in enumerate(zip(p.luces, w)):
        ma = q * L ** 2 / 8 - (izq[i] + der[i]) / 2
        ie_c = inercia_efectiva(abs(ma), mcr, ig, p.icr_pos[i])
        ap = [inercia_efectiva(abs(neg[k]), mcr, ig, p.icr_neg[k]) for k in (i, i + 1) if 0 < k < n]
        pa = 0.5 if peso_apoyo is None else peso_apoyo * len(ap)
        ie = ie_c if not ap else (1 - pa) * ie_c + pa * sum(ap) / len(ap)
        fija = 1000 * q * L ** 4 / (384 * ei) * ig / ie
        giro = 1000 * (g[i] - g[i + 1]) * L / 8 * ig / ie
        giro = giro if contar_alivio else max(0.0, giro)
        bc, f = p.anchos_columna[i], p.ldf_columna[i]
        # Ig del pórtico sobre Ig de la franja = razón de anchos: la fisuración queda dentro de `fija`
        out.append((f * fija * p.l2 / bc + giro, (1 - f) * fija * p.l2 / (p.l2 - bc) + giro, ie / ig))
    return out


def inercia_fisurada_franjas(franjas: Sequence[Tuple[float, float, float]], h: float, ec: float) -> float:
    """Suma de las franjas (ancho m, As mm²/m, d mm) de una sección."""
    return sum(inercia_fisurada(a * b, d, 1000 * b, h, 1000 * b, ES / ec) for b, a, d in franjas if b > 0)


def deflexion_placa(datos: DatosDeflexion, px: Sequence[Portico], py: Sequence[Portico], h: float, fc: float, muerta: float,
                    viva: float) -> DeflexionPlacaPlana:
    """`px[j]`: pórticos en X, uno por eje de Y; `py[i]`: al revés. Cargas de servicio en kN/m²."""
    ec, fr = 4700 * math.sqrt(fc), 0.62 * math.sqrt(fc)
    lx, ly = px[0].luces, py[0].luces
    psi = datos.fraccion_viva_permanente

    def tabla(porticos, extra, factor_mcr):
        """[pórtico][vano] → (columna, central, Ie/Ig) con D en todo y `extra` en el vano estudiado y los alternos."""
        res = []
        for p in porticos:
            ig, mcr = p.l2 * 1000 * h ** 3 / 12, factor_mcr * fr * p.l2 * 1000 * h ** 2 / 6 / 1e6
            n = len(p.luces)
            res.append([flecha_franjas(p, [(muerta + (extra if (k - i) % 2 == 0 else 0.0)) * p.l2 for k in range(n)], ec, ig, mcr)[i]
                        for i in range(n)])
        return res

    def paneles(factor_mcr):
        niveles = [[tabla(ps, extra, factor_mcr) for ps in (px, py)] for extra in (0.0, psi * viva, viva)]

        def centro(nivel, a, b):
            tx, ty = nivel
            dx, dy = (tx[b][a], tx[b + 1][a]), (ty[a][b], ty[a + 1][b])
            return max(0.0, sum(t[0] + t[1] for t in (*dx, *dy)) / 4), min(t[2] for t in (*dx, *dy))
        out = []
        for a in range(len(lx)):
            for b in range(len(ly)):
                (dm, _), (ds, _), (dt, razon) = (centro(nv, a, b) for nv in niveles)
                dv = max(0.0, dt - dm)
                luz = min(lx[a], ly[b])
                div = 180 if datos.uso == "cubierta" else 360
                comp = [lc.maximo("Flecha inmediata por viva", dv, 1000 * luz / div, "mm", "Tabla C.9.5(b)")]
                if datos.elementos_apoyados != "ninguno":
                    div = 480 if datos.elementos_apoyados == "fragiles" else 240
                    comp.append(lc.maximo("Flecha después de colocar los tabiques", (XI_FINAL - _XI[datos.meses_hasta_colocarlos]) * ds + dv,
                                          1000 * luz / div, "mm", "Tabla C.9.5(b)"))
                dif = XI_FINAL * ds                                          # ρ′ = 0: lado seguro
                out.append(DeflexionPanel(panel_x=a + 1, panel_y=b + 1, luz_comparada_m=luz, inmediata_muerta_mm=dm, inmediata_viva_mm=dv,
                                          diferida_mm=dif, total_mm=dt + dif, razon_inercia_minima=razon, comprobaciones=comp))
        return out

    def pasa(ps):
        return all(c.cumple for p in ps for c in p.comprobaciones)
    ps = paneles(1.0)
    crit = max(ps, key=lambda p: max(c.valor / c.limite for c in p.comprobaciones))
    return DeflexionPlacaPlana(cumple=pasa(ps), cumple_con_fisuracion_temprana=pasa(paneles(FACTOR_FISURACION_TEMPRANA)),
                               panel_critico_x=crit.panel_x, panel_critico_y=crit.panel_y, paneles=ps)
