"""Cartilla de hierros de un pórtico diseñado por pisos (#1269): del diseño de cada viga y columna a las barras que se
cortan, con su figura, cantidad y longitud de corte.

Cada regla sale de una función de `motor_concreto.figuras_acero`, que cita su numeral y está cotejada con el PDF oficial
(C.7.1 ganchos, C.7.2 doblado, C.12.2 ℓd, C.12.3 ℓdc, C.12.5 ℓdh, C.12.15 traslapos). Además:

- Arranques (#1295): el primer piso arranca con barras ancladas en la cimentación con gancho de 90° (C.21.12.2.2), con un
  embebido que desarrolla la barra en tracción (ℓdh, C.12.5; C.21.12.2.1) y en compresión (ℓdc, C.12.3.2, solo el tramo
  recto: C.12.5.5).
- Traslapos de columna: en DES solo en la mitad central del piso (C.21.6.3.2); se ubican a hp/4 sobre la losa y el flujo
  se abstiene si el traslapo no cabe en hp/2 (hay que usar empalme mecánico). En DMO y DMI, sobre la losa.
- Nudos (#1296): los juegos de estribo dentro del núcleo de cada nudo tienen renglón propio.

Lo que la v1 NO detalla se declara en SUPUESTOS_CARTILLA.
"""
from __future__ import annotations

import importlib
import math
from dataclasses import dataclass
from typing import Optional

from . import diseno_portico as _dp

_fig = importlib.import_module("motor_concreto.figuras_acero")
_dv = _dp._dv
_KG_M3 = 7850.0
_AREA_MM2 = importlib.import_module("motor_concreto.viga").AREA_MM2
REC_CONTRA_SUELO_MM = 75.0      # C.7.7.1(a): concreto colocado contra el suelo y expuesto permanentemente a él
LDC_MINIMO_MM = 200.0           # C.12.3.1

SUPUESTOS_CARTILLA = (
    "Traslapos de columna: ℓd de C.12.2.2 con la fila de buenas condiciones solo cuando la geometría la demuestra "
    "(separación libre entre empalmes ≥ db contando las dos barras lado a lado, recubrimiento libre ≥ db y los estribos "
    "mínimos que impone el diseño de la columna); si no, la fila de otros casos (#1300).",
    "Vigas: las barras continuas van de cara exterior a cara exterior del pórtico (menos el recubrimiento), con gancho "
    "estándar de 90° en los extremos (C.7.1.2: 12db; doblado de la Tabla C.7.2); el resto se corta en bastones por la "
    "envolvente de momentos (#1294; con bastones=False, todas corridas). Los empalmes de las barras largas los ubica el "
    "despiece.",
    "Columnas: traslapo clase B en tracción (C.12.15.1); entre diámetros distintos, el mayor entre ℓd de la barra mayor y "
    "el traslapo de la menor (C.12.15.3). En DES, el "
    "traslapo empieza a hp/4 sobre la losa, dentro de la mitad central (C.21.6.3.2); en DMO y DMI, sobre la losa. En el "
    "último piso la barra termina en el nudo con gancho de 90° bajo el recubrimiento. Si el piso de arriba tiene menos "
    "barras, todas las de abajo se prolongan el traslapo (del lado conservador en peso).",
    "Arranques: tantos como barras tenga la columna del primer piso, del mismo diámetro, con gancho de 90° en el fondo de la "
    "cimentación orientado hacia el centro de la columna (C.21.12.2.2), embebido = altura de la cimentación − 75 mm "
    "(C.7.7.1) y proyección hasta el final del traslapo con la columna. No se incluye el refuerzo de la cimentación ni el "
    "transversal dentro de ella (C.21.12.2.3).",
    "Estribos cerrados con ganchos sísmicos de 135° (C.7.1.3, C.21.6.4.2) medidos sobre el núcleo; ganchos suplementarios "
    "135°/90° (C.21.5.3.6) los que supuso el diseño de cada elemento. Los juegos dentro del nudo usan el estribo de la "
    "columna (C.21.7.3).",
    "Luz libre de viga entre caras de la columna más angosta de las dos que llegan al nudo (la misma del diseño por pisos).",
)

# Numeral del refuerzo transversal según la capacidad de disipación del elemento
_NORMA_ESTRIBO_VIGA = {"DES": "C.21.5.3", "DMO": "C.21.3.4", "DMI": "C.11.4.5"}
_NORMA_ESTRIBO_COLUMNA = {"DES": "C.21.6.4", "DMO": "C.21.3.5", "DMI": "C.7.10.5"}
_NORMA_NUDO = {"DES": "C.21.7.3", "DMO": "C.11.10.2", "DMI": "C.11.10.2"}


@dataclass(frozen=True)
class Renglon:
    marca: str
    elemento: str          # "viga" | "columna" | "nudo" | "arranque"
    piso: int              # 1 = el primero desde la base (el nudo k es el de la cabeza del piso k; el arranque es el piso 1)
    uso: str               # "superior" | "inferior" | "superior_baston" | "inferior_baston" | "longitudinal" | "estribo" | ...
    barra: str
    figura: str            # "recta" | "L" | "C" | "estribo" | "gancho_suplementario"
    cantidad: int
    longitud_corte_m: float
    norma: str

    @property
    def kg(self) -> float:
        return _AREA_MM2[self.barra] * 1e-6 * _KG_M3 * self.longitud_corte_m * self.cantidad


@dataclass(frozen=True)
class Arranque:
    barra: str
    embebido_mm: float           # del nivel superior de la cimentación al exterior del gancho
    ldh_mm: float                # C.12.5 (tracción, C.21.12.2.1)
    ldc_mm: float                # C.12.3.2 (compresión; solo el tramo recto cuenta, C.12.5.5)
    tramo_recto_mm: float        # embebido − (radio interior + db)
    altura_minima_cimentacion_mm: float
    altura_cimentacion_mm: Optional[float]   # la declarada; None si no se declaró (se usa la mínima)
    proyeccion_mm: float         # sobre la cimentación: inicio del empalme + traslapo (0 si es mecánico)
    empalme: "Empalme" = None    # con las barras del primer piso


@dataclass(frozen=True)
class Empalme:
    """Empalme de las barras de una columna con las de arriba (o del arranque con las del primer piso), #1300."""
    tipo: str                    # "traslapo" | "mecanico_tipo_2" | "no_cabe" (solo informativo, abstenerse=False)
    traslapo_mm: float           # el que exigiría el traslapo (C.12.15.3 con la fila de C.12.2.2 demostrada)
    fila_c_12_2_2: str
    hp_mm: float                 # altura del piso donde queda el empalme
    hp_minima_traslapo_mm: Optional[float]   # DES: 2·traslapo, la altura de piso con la que el traslapo cabría
    n_mecanicos: int             # empalmes mecánicos de este nivel (todas las líneas de columna)


def pierna_gancho_90_m(dia: str) -> float:
    """Dimensión exterior de la pierna de un gancho estándar de 90°: 12db (C.7.1.2) + radio interior + db (C.7.2)."""
    db = _fig._db(dia)
    return (_fig.extension_90_mm(dia) + _fig.diametro_doblado_mm(dia) / 2.0 + db) / 1000.0


def ldc_mm(dia: str, fc: float, fy: float) -> float:
    """C.12.3.2: máx(0,24·fy/√f'c·db; 0,043·fy·db), nunca menor que 200 mm (C.12.3.1)."""
    db = _fig._db(dia)
    return max(0.24 * fy / math.sqrt(fc) * db, 0.043 * fy * db, LDC_MINIMO_MM)


def _traslapo_mm(dias: tuple[str, ...], fc: float, fy: float, buenas_condiciones: bool = False) -> float:
    """Traslapo clase B en tracción. Entre barras de diámetro distinto, C.12.15.3: el mayor entre ℓd de la barra mayor y
    el traslapo de la menor (antes se tomaba 1,3·ℓd de la mayor, #1300). `buenas_condiciones`: primera fila de C.12.2.2,
    solo si `condiciones_ld_columna` la demuestra."""
    bc = buenas_condiciones
    if len(set(dias)) == 1:
        return _fig.traslapo_traccion_mm(dias[0], fc, fy, "B", bc)
    mayor = max(dias, key=_fig._db)
    menor = min(dias, key=_fig._db)
    return max(_fig.longitud_desarrollo_traccion_mm(mayor, fc, fy, bc), _fig.traslapo_traccion_mm(menor, fc, fy, "B", bc))


@dataclass(frozen=True)
class CondicionesLd:
    buenas: bool
    separacion_libre_mm: float
    recubrimiento_libre_mm: float
    db_mayor_mm: float
    fila: str                      # "espaciamiento ≥ db con estribos mínimos", "espaciamiento ≥ 2db" u "otros casos"


def condiciones_ld_columna(columnas: tuple, lados_mm: tuple[float, ...], recubrimiento_mm: float) -> CondicionesLd:
    """C.12.2.2 para el traslapo de las barras de columna (#1300). Se demuestra con la geometría, no se supone:

    - separación libre entre empalmes adyacentes: las dos barras del traslapo se cuentan lado a lado sobre la cara (lado
      seguro), con la menor separación centro a centro de las columnas que se empalman: s − db₁ − db₂;
    - recubrimiento libre de la barra longitudinal: recubrimiento al estribo + diámetro del estribo;
    - estribos a lo largo de ℓd no menores que el mínimo del Título C: los impone el motor de columnas (C.7.10.5, C.21.3.5
      o C.21.6.4) en toda la altura del diseño.
    Primera fila si separación ≥ db y recubrimiento ≥ db (con esos estribos); segunda si separación ≥ 2db; si no, 'otros'."""
    dbs = [_fig._db(c.dia) for c in columnas]
    db = max(dbs)
    db_sum = dbs[0] + dbs[-1] if len(dbs) > 1 else 2 * dbs[0]
    seps = []
    for c, lado in zip(columnas, lados_mm):
        d_borde = recubrimiento_mm + _fig._db(c.estribo) + _fig._db(c.dia) / 2
        seps.append((lado - 2 * d_borde) / (c.n_cara - 1))
    libre = min(seps) - db_sum
    rec_libre = recubrimiento_mm + min(_fig._db(c.estribo) for c in columnas)
    if rec_libre + 1e-9 >= db and libre + 1e-9 >= db:
        fila = "espaciamiento ≥ 2db" if libre + 1e-9 >= 2 * db else "espaciamiento ≥ db con estribos mínimos"
        return CondicionesLd(True, libre, rec_libre, db, fila)
    return CondicionesLd(False, libre, rec_libre, db, "otros casos")


def inicio_traslapo_mm(nivel: str, hp_mm: float) -> float:
    """Altura sobre la losa a la que empieza el traslapo de la columna: hp/4 en DES (mitad central, C.21.6.3.2)."""
    return hp_mm / 4.0 if nivel == "DES" else 0.0


class TraslapoNoCabe(ValueError):
    """Abstención de C.21.6.3.2 con sus números, para el diagnóstico accionable (#1300)."""

    def __init__(self, piso: int, dias: tuple[str, ...], lap_mm: float, hp_mm: float):
        self.piso, self.dias, self.lap_mm, self.hp_mm = piso, tuple(dias), lap_mm, hp_mm
        self.dia = max(dias, key=_fig._db)                 # la barra mayor gobierna (C.12.15.3)
        barras = " con #".join(dict.fromkeys(dias))
        super().__init__(f"C.21.6.3.2: el traslapo de la barra #{barras} ({lap_mm:.0f} mm) no cabe en la mitad central del piso "
                         f"{piso} (hp/2 = {hp_mm / 2:.0f} mm); use empalme mecánico (C.21.1.6) o una barra menor")


class ArranqueNoCabe(ValueError):
    def __init__(self, dia: str, altura_mm: float, minima_mm: float, ldh_mm: float, ldc_mm: float):
        self.dia, self.altura_mm, self.minima_mm = dia, altura_mm, minima_mm
        super().__init__(f"La cimentación de {altura_mm:.0f} mm no desarrolla el arranque #{dia}: exige "
                         f"{minima_mm:.0f} mm (ℓdh = {ldh_mm:.0f} mm por C.12.5, ℓdc = {ldc_mm:.0f} mm por C.12.3.2 en el "
                         "tramo recto, más 75 mm de recubrimiento, C.7.7.1)")


def _verificar_mitad_central(nivel: str, hp_mm: float, lap_mm: float, piso: int, dias: tuple[str, ...]) -> None:
    if nivel == "DES" and lap_mm > hp_mm / 2.0 + 1e-9:
        raise TraslapoNoCabe(piso, dias, lap_mm, hp_mm)


def empalme(p: _dp.ProyectoPortico, nivel: str, hp_mm: float, columnas: tuple, lados_mm: tuple[float, ...], fc_mpa: float,
            piso: int, n_lineas: int, abstenerse: bool = True) -> Empalme:
    """Traslapo si cabe (en DES, en la mitad central, C.21.6.3.2); si no y el proyecto lo permite, empalme mecánico tipo 2
    (C.21.1.6.1(b): desarrolla la resistencia a tracción especificada; C.21.1.6.2: en cualquier localización). Si no se
    permite: abstención TraslapoNoCabe. `columnas`: (de abajo, de arriba) o solo la del arranque."""
    cond = condiciones_ld_columna(columnas, lados_mm, p.recubrimiento_mm)
    dias = tuple(c.dia for c in columnas)
    lap = _traslapo_mm(dias, fc_mpa, p.fy_mpa, cond.buenas)
    des = nivel == "DES"
    hp_min = 2.0 * lap if des else None
    if not des or lap <= hp_mm / 2.0 + 1e-9:
        return Empalme("traslapo", lap, cond.fila, hp_mm, hp_min, 0)
    if not p.empalme_mecanico_columnas:
        if abstenerse:
            raise TraslapoNoCabe(piso, dias, lap, hp_mm)
        return Empalme("no_cabe", lap, cond.fila, hp_mm, hp_min, 0)
    return Empalme("mecanico_tipo_2", lap, cond.fila, hp_mm, hp_min, n_lineas * columnas[0].n_barras)


def arranque(p: _dp.ProyectoPortico, piso1, fc_mpa: float, altura_cimentacion_mm: Optional[float]) -> Arranque:
    """Arranque del primer piso. Abstención (ValueError) si la cimentación declarada no desarrolla la barra."""
    dc = piso1.columna
    db = _fig._db(dc.dia)
    radio_mas_db = _fig.diametro_doblado_mm(dc.dia) / 2.0 + db
    ldh = _fig.longitud_gancho_ldh_mm(dc.dia, fc_mpa, p.fy_mpa)
    ldc = ldc_mm(dc.dia, fc_mpa, p.fy_mpa)
    emb_req = max(ldh, ldc + radio_mas_db)
    h_min = emb_req + REC_CONTRA_SUELO_MM
    if altura_cimentacion_mm is not None and altura_cimentacion_mm + 1e-9 < h_min:
        raise ArranqueNoCabe(dc.dia, altura_cimentacion_mm, h_min, ldh, ldc)
    emb = (altura_cimentacion_mm if altura_cimentacion_mm is not None else h_min) - REC_CONTRA_SUELO_MM
    hp = p.alturas_piso_m[0] * 1000.0
    emp = empalme(p, dc.nivel, hp, (dc,), (piso1.seccion.c,), fc_mpa, 1, len(p.luces_m) + 1)
    lap = emp.traslapo_mm if emp.tipo == "traslapo" else 0.0
    return Arranque(barra=dc.dia, embebido_mm=emb, ldh_mm=ldh, ldc_mm=ldc, tramo_recto_mm=emb - radio_mas_db,
                    altura_minima_cimentacion_mm=h_min, altura_cimentacion_mm=altura_cimentacion_mm,
                    proyeccion_mm=inicio_traslapo_mm(dc.nivel, hp) + lap, empalme=emp)


def empalmes(p: _dp.ProyectoPortico, pisos, fc_mpa: float) -> list[Optional[Empalme]]:
    """Empalme de las barras de cada piso con las del de arriba (None en el último), sin abstenerse: para informar."""
    nx = len(p.luces_m) + 1
    out: list[Optional[Empalme]] = []
    for j, rp in enumerate(pisos):
        if j + 1 >= len(pisos):
            out.append(None)
            continue
        arriba = pisos[j + 1]
        out.append(empalme(p, arriba.columna.nivel, p.alturas_piso_m[j + 1] * 1000.0, (rp.columna, arriba.columna),
                           (rp.seccion.c, arriba.seccion.c), fc_mpa, j + 2, nx, abstenerse=False))
    return out


def cartilla(p: _dp.ProyectoPortico, pisos, fc_mpa: float, altura_cimentacion_mm: Optional[float] = None,
             vigas_cortadas: Optional[dict] = None) -> list[Renglon]:
    """`pisos`: los `ResultadoPiso` factibles de la evaluación (viga y columna diseñadas). Devuelve los renglones de la
    cartilla de abajo arriba: arranques y, por piso, sus columnas, sus vigas y el nudo de su cabeza.

    `vigas_cortadas` (piso k → renglones longitudinales de su viga, de `bastones_viga`) reemplaza las barras corridas."""
    n = len(pisos)
    if n != len(p.alturas_piso_m):
        raise ValueError("Un resultado por piso")
    if any(x.viga is None or x.columna is None for x in pisos):
        raise ValueError("La cartilla exige que todos los pisos tengan viga y columna diseñadas")
    rec = p.recubrimiento_mm
    nx = len(p.luces_m) + 1
    out: list[Renglon] = []
    # --- arranques del primer piso
    a = arranque(p, pisos[0], fc_mpa, altura_cimentacion_mm)
    d0 = pisos[0].columna
    fa = _fig.barra_L(a.barra, (a.embebido_mm + a.proyeccion_mm) / 1000.0, pierna_gancho_90_m(a.barra))
    out.append(Renglon("A-L", "arranque", 1, "longitudinal", a.barra, "L", nx * d0.n_barras, fa.longitud_corte_m,
                       "C.21.12.2.1, C.21.12.2.2, C.12.5, C.12.3.2"))
    for j, rp in enumerate(pisos):
        k = j + 1
        dv, dc, c = rp.viga, rp.columna, rp.seccion.c
        hp = p.alturas_piso_m[j] * 1000.0
        z0 = inicio_traslapo_mm(dc.nivel, hp)
        # --- columnas del piso j (nx líneas de columna)
        if j + 1 < n:
            arriba = pisos[j + 1].columna
            hp_sup = p.alturas_piso_m[j + 1] * 1000.0
            emp = empalme(p, arriba.nivel, hp_sup, (dc, arriba), (c, pisos[j + 1].seccion.c), fc_mpa, k + 1, nx)
            lap = emp.traslapo_mm if emp.tipo == "traslapo" else 0.0
            fig_l = _fig.barra_recta(dc.dia, (hp - z0 + inicio_traslapo_mm(arriba.nivel, hp_sup) + lap) / 1000.0)
            norma_l = ("C.21.1.6 (empalme mecánico tipo 2), C.21.6.3.2" if emp.tipo != "traslapo" else
                       "C.12.15.1, " + ("C.12.2.2 (" + emp.fila_c_12_2_2 + "), " if emp.fila_c_12_2_2 != "otros casos"
                                        else "") + "C.21.6.3.2")
        else:
            fig_l = _fig.barra_L(dc.dia, (hp - z0 - rec) / 1000.0, pierna_gancho_90_m(dc.dia))
            norma_l = "C.7.1.2, C.12.5"
        out.append(Renglon(f"C{k}-L", "columna", k, "longitudinal", dc.dia, fig_l.tipo, nx * dc.n_barras,
                           fig_l.longitud_corte_m, norma_l))
        ec = _fig.estribo_cerrado(dc.estribo, c, c, rec)
        gan_por_estribo = 2 * max(dc.n_cara - 2, 0)
        g_col = _fig.gancho_suplementario(dc.estribo, c - 2.0 * rec) if gan_por_estribo else None
        out.append(Renglon(f"C{k}-E", "columna", k, "estribo", dc.estribo, "estribo", nx * dc.n_estribos,
                           ec.longitud_corte_m, "C.7.1.3, " + _NORMA_ESTRIBO_COLUMNA[dc.nivel]))
        if g_col is not None:
            out.append(Renglon(f"C{k}-G", "columna", k, "gancho_suplementario", dc.estribo, "gancho_suplementario",
                               nx * gan_por_estribo * dc.n_estribos, g_col.longitud_corte_m, "C.7.10.5.3, C.21.5.3.6"))
        # --- vigas de la cabeza del piso j: barras corridas con gancho de 90° en los extremos, o cortadas (#1294)
        if vigas_cortadas is not None:
            out.extend(vigas_cortadas[k])
        else:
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
        # --- nudo de la cabeza del piso j: juegos de estribo (y ganchos) dentro del núcleo, en las nx líneas
        if rp.juegos_nudo:
            out.append(Renglon(f"N{k}-E", "nudo", k, "estribo", dc.estribo, "estribo", nx * rp.juegos_nudo,
                               ec.longitud_corte_m, "C.7.1.3, " + _NORMA_NUDO[dc.nivel]))
            if g_col is not None:
                out.append(Renglon(f"N{k}-G", "nudo", k, "gancho_suplementario", dc.estribo, "gancho_suplementario",
                                   nx * gan_por_estribo * rp.juegos_nudo, g_col.longitud_corte_m,
                                   _NORMA_NUDO[dc.nivel] + ", C.21.5.3.6"))
    return out
