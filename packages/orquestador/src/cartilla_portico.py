"""Cartilla de hierros de un pórtico diseñado por pisos (#1269): del diseño de cada viga y columna a las barras que se
cortan, con su figura, cantidad y longitud de corte.

Cada regla sale de una función de `motor_concreto.figuras_acero`, que cita su numeral y está cotejada con el PDF oficial
(C.7.1 ganchos, C.7.2 doblado, C.12.2 ℓd, C.12.15 traslapos). Lo que la v1 NO detalla se declara en SUPUESTOS_CARTILLA:
las barras de viga son corridas (sin bastones cortados por momento), las columnas del primer piso no traen el arranque
de la cimentación y el traslapo de columna se cuenta una vez por barra y por piso.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass

from . import diseno_portico as _dp

_fig = importlib.import_module("motor_concreto.figuras_acero")
_dv = _dp._dv
_KG_M3 = 7850.0
_AREA_MM2 = importlib.import_module("motor_concreto.viga").AREA_MM2

SUPUESTOS_CARTILLA = (
    "Vigas: barras superiores e inferiores corridas de cara exterior a cara exterior del pórtico (menos el recubrimiento), "
    "con gancho estándar de 90° en los dos extremos (C.7.1.2: 12db; doblado de la Tabla C.7.2). No se cortan bastones por "
    "momento: del lado conservador en peso. Los empalmes de las barras largas los ubica el despiece.",
    "Columnas: una barra por piso de longitud igual a la altura del piso más un traslapo clase B en tracción (C.12.15.1; en DES "
    "los empalmes de columna se diseñan como de tracción, C.21.6.3.2); en el último piso, la barra termina en el nudo con "
    "gancho de 90° bajo el recubrimiento. El arranque desde la cimentación del primer piso no se incluye (la cimentación no "
    "se diseña aquí).",
    "Estribos cerrados con ganchos sísmicos de 135° (C.7.1.3, C.21.6.4.2) medidos sobre el núcleo; ganchos suplementarios "
    "135°/90° (C.21.5.3.6) los que supuso el diseño de cada elemento.",
    "Luz libre de viga entre caras de la columna más angosta de las dos que llegan al nudo (la misma del diseño por pisos).",
)


# Numeral del refuerzo transversal según la capacidad de disipación del elemento
_NORMA_ESTRIBO_VIGA = {"DES": "C.21.5.3", "DMO": "C.21.3.4", "DMI": "C.11.4.5"}
_NORMA_ESTRIBO_COLUMNA = {"DES": "C.21.6.4", "DMO": "C.21.3.5", "DMI": "C.7.10.5"}

@dataclass(frozen=True)
class Renglon:
    marca: str
    elemento: str          # "viga" | "columna"
    piso: int              # 1 = el primero desde la base
    uso: str               # "superior" | "inferior" | "longitudinal" | "estribo" | "gancho_suplementario"
    barra: str
    figura: str            # "recta" | "L" | "C" | "estribo" | "gancho_suplementario"
    cantidad: int
    longitud_corte_m: float
    norma: str

    @property
    def kg(self) -> float:
        return _AREA_MM2[self.barra] * 1e-6 * _KG_M3 * self.longitud_corte_m * self.cantidad


def pierna_gancho_90_m(dia: str) -> float:
    """Dimensión exterior de la pierna de un gancho estándar de 90°: 12db (C.7.1.2) + radio interior + db (C.7.2)."""
    db = _fig._db(dia)
    return (_fig.extension_90_mm(dia) + _fig.diametro_doblado_mm(dia) / 2.0 + db) / 1000.0


def cartilla(p: _dp.ProyectoPortico, pisos, fc_mpa: float) -> list[Renglon]:
    """`pisos`: los `ResultadoPiso` factibles de la evaluación (viga y columna diseñadas). Devuelve los renglones de la
    cartilla de arriba abajo del pórtico: por piso, las vigas de su cabeza y sus columnas."""
    n = len(pisos)
    if n != len(p.alturas_piso_m):
        raise ValueError("Un resultado por piso")
    if any(x.viga is None or x.columna is None for x in pisos):
        raise ValueError("La cartilla exige que todos los pisos tengan viga y columna diseñadas")
    rec = p.recubrimiento_mm
    nx = len(p.luces_m) + 1
    out: list[Renglon] = []
    for j, rp in enumerate(pisos):
        k = j + 1
        dv, dc, c = rp.viga, rp.columna, rp.seccion.c
        # --- vigas de la cabeza del piso j: barras corridas con gancho de 90° en los extremos
        alma = (sum(p.luces_m) * 1000.0 + c - 2.0 * rec) / 1000.0
        pierna = pierna_gancho_90_m(dv.dia)
        lc = _fig.barra_C(dv.dia, alma, pierna, pierna).longitud_corte_m
        out.append(Renglon(f"V{k}-S", "viga", k, "superior", dv.dia, "C", dv.n_sup, lc, "C.7.1.2, C.7.2, C.12.5"))
        out.append(Renglon(f"V{k}-I", "viga", k, "inferior", dv.dia, "C", dv.n_inf, lc, "C.7.1.2, C.7.2, C.12.5"))
        c_cara = min(c, pisos[j + 1].seccion.c) if j + 1 < n else c
        n_est = n_gan = 0
        for L in p.luces_m:
            ln_mm = L * 1000.0 - c_cara
            n_est += max(2, _dv.contar_estribos(ln_mm, dv.h, dv.s_conf, dv.s_centro, dv.nivel != "DMI"))
            if dv.ganchos_por_estribo:
                n_gan += dv.ganchos_por_estribo * _dv.contar_estribos_confinamiento(ln_mm, dv.h, dv.s_conf)
        est = _fig.estribo_cerrado(dv.estribo_dia, dv.b, dv.h, rec)
        out.append(Renglon(f"V{k}-E", "viga", k, "estribo", dv.estribo_dia, "estribo", n_est, est.longitud_corte_m,
                           "C.7.1.3, " + _NORMA_ESTRIBO_VIGA[dv.nivel]))
        if n_gan:
            g = _fig.gancho_suplementario(dv.estribo_dia, dv.h - 2.0 * rec)
            out.append(Renglon(f"V{k}-G", "viga", k, "gancho_suplementario", dv.estribo_dia, "gancho_suplementario",
                               n_gan, g.longitud_corte_m, "C.21.5.3.6"))
        # --- columnas del piso j (nx líneas de columna)
        hp = p.alturas_piso_m[j]
        if j + 1 < n:
            lap = _fig.traslapo_traccion_mm(dc.dia, fc_mpa, p.fy_mpa, "B") / 1000.0
            fig_l = _fig.barra_recta(dc.dia, hp + lap)
            norma_l = "C.12.15.1, C.21.6.3.2"
        else:
            fig_l = _fig.barra_L(dc.dia, hp - rec / 1000.0, pierna_gancho_90_m(dc.dia))
            norma_l = "C.7.1.2, C.12.5"
        out.append(Renglon(f"C{k}-L", "columna", k, "longitudinal", dc.dia, fig_l.tipo, nx * dc.n_barras,
                           fig_l.longitud_corte_m, norma_l))
        ec = _fig.estribo_cerrado(dc.estribo, c, c, rec)
        n_ec = dc.n_estribos + rp.juegos_nudo
        out.append(Renglon(f"C{k}-E", "columna", k, "estribo", dc.estribo, "estribo", nx * n_ec, ec.longitud_corte_m,
                           "C.7.1.3, " + _NORMA_ESTRIBO_COLUMNA[dc.nivel]))
        n_gc = 2 * max(dc.n_cara - 2, 0) * n_ec
        if n_gc:
            g = _fig.gancho_suplementario(dc.estribo, c - 2.0 * rec)
            out.append(Renglon(f"C{k}-G", "columna", k, "gancho_suplementario", dc.estribo, "gancho_suplementario",
                               nx * n_gc, g.longitud_corte_m, "C.7.10.5.3, C.21.5.3.6"))
    return out
