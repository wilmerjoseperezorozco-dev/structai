"""Nudos viga-columna, NSR-10: cortante y refuerzo transversal DES (C.21.7, #418), refuerzo transversal DMO
(C.21.3.5.12 → C.11.10) y anclaje con gancho en nudos exteriores (C.21.7.5 / C.12.5) (#516).

Texto cotejado con el PDF oficial (C.21.7: págs. 489–490; C.9.3.4: pág. 371). Solo concreto de peso normal.

- Demanda (C.21.7.2.1): fuerzas en el refuerzo de las vigas en la cara del nudo con 1,25·fy, menos el cortante de la columna:
  nudo interior Vu = 1,25·fy·máx(As⁻izq + As⁺der; As⁻der + As⁺izq) − Vcol; nudo exterior Vu = 1,25·fy·máx(As⁻; As⁺) − Vcol.
- Capacidad (C.21.7.4.1): Vn = γ·√f'c·Aj con γ = 1,7 (cuatro caras confinadas), 1,2 (tres caras o dos opuestas) o 1,0;
  Aj = hc·bj, bj = bc salvo que la columna sea más ancha que la viga: bj ≤ mín(bw + hc; 2·x).
- φ = 0,85 para cortante en nudos (C.9.3.4(c)).

En DMO la NSR-10 no pide el chequeo de cortante: C.21.3.5.12 remite a C.11.10 (refuerzo transversal, abajo). Vcol viene del análisis del
ingeniero; si no se da, se toma 0 (lado seguro: aumenta Vu).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal, Optional

from .viga import FYT_MAX_CORTANTE_MPA, Verificacion


def _positivo(nombre: str, v: float) -> None:
    """#559 lote 2b (N-04): `v <= 0` dejaba pasar NaN, y con NaN un nudo que fallaba pasaba a cumplir."""
    if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
        raise ValueError(f"{nombre} debe ser un número finito y positivo (recibido {v!r})")


def _no_negativo(nombre: str, v: float) -> None:
    if not (isinstance(v, (int, float)) and math.isfinite(v) and v >= 0):
        raise ValueError(f"{nombre} debe ser un número finito y no negativo (recibido {v!r})")

PHI_NUDO = 0.85                                   # C.9.3.4(c)
FACTOR_FY_PROBABLE = 1.25                         # C.21.7.2.1
GAMMA_CONFINAMIENTO = {"cuatro_caras": 1.7, "tres_caras_o_dos_opuestas": 1.2, "otro": 1.0}   # C.21.7.4.1
Confinamiento = Literal["cuatro_caras", "tres_caras_o_dos_opuestas", "otro"]
FRACCION_CARA_CONFINADA = 0.75         # C.21.7.4.1 (pág. C-188) y C.21.7.3.2 (pág. C-187): ≥ 3/4 de la cara cubierta


@dataclass(frozen=True)
class VigasNudo:
    """Anchos bw (mm) de las vigas que llegan a cada cara del nudo; None = no llega viga a esa cara (#559 N-03).

    paralela_1/2: vigas en la dirección analizada (paralelas a hc); llegan a las caras de ancho bc.
    ortogonal_1/2: vigas de la dirección ortogonal; llegan a las caras de ancho hc."""
    paralela_1: Optional[float] = None
    paralela_2: Optional[float] = None
    ortogonal_1: Optional[float] = None
    ortogonal_2: Optional[float] = None

    def __post_init__(self):
        for nombre in ("paralela_1", "paralela_2", "ortogonal_1", "ortogonal_2"):
            v = getattr(self, nombre)
            if v is not None:
                _positivo(f"bw {nombre}", v)


@dataclass(frozen=True)
class CarasConfinadas:
    confinamiento: Confinamiento
    caras: tuple[bool, bool, bool, bool]       # paralela_1, paralela_2, ortogonal_1, ortogonal_2
    detalle: str

    @property
    def n(self) -> int:
        return sum(self.caras)


def caras_confinadas(hc: float, bc: float, vigas: Optional[VigasNudo]) -> CarasConfinadas:
    """Clasificación de C.21.7.4.1: una cara está confinada si la viga que llega cubre al menos 3/4 de ella.

    Sin información de las vigas (vigas=None) el nudo se toma NO confinado (γ = 1,0): el lado seguro (#559 N-03)."""
    _positivo("hc", hc), _positivo("bc", bc)
    if vigas is None:
        return CarasConfinadas("otro", (False,) * 4, "sin dimensiones de vigas: nudo no confinado (γ = 1,0)")
    anchos = ((vigas.paralela_1, bc), (vigas.paralela_2, bc), (vigas.ortogonal_1, hc), (vigas.ortogonal_2, hc))
    caras = tuple(bw is not None and bw >= FRACCION_CARA_CONFINADA * cara - 1e-9 for bw, cara in anchos)
    n = sum(caras)
    opuestas = (caras[0] and caras[1]) or (caras[2] and caras[3])
    conf: Confinamiento = ("cuatro_caras" if n == 4 else
                           "tres_caras_o_dos_opuestas" if n == 3 or (n == 2 and opuestas) else "otro")
    det = ", ".join(f"{nom} {'—' if bw is None else f'{bw:.0f}'}/{cara:.0f} mm{' ✓' if c else ''}"
                    for (bw, cara), c, nom in zip(anchos, caras, ("par1", "par2", "ort1", "ort2")))
    return CarasConfinadas(conf, caras, f"{n} cara(s) con bw ≥ 0,75·cara: {det}")


@dataclass(frozen=True)
class ResultadoNudo:
    vu_n: float                  # demanda de cortante en el nudo (C.21.7.2.1)
    bj_mm: float                 # ancho efectivo del nudo
    aj_mm2: float                # área efectiva Aj = hc·bj
    gamma: float                 # coeficiente de confinamiento de C.21.7.4.1
    vn_n: float                  # resistencia nominal γ·√f'c·Aj
    phi_vn_n: float              # φ·Vn con φ = 0,85
    cumple: bool
    verificaciones: tuple[Verificacion, ...]

    @property
    def utilizacion(self) -> float:
        return self.vu_n / self.phi_vn_n


def ancho_efectivo(bc: float, hc: float, bw: float, x: Optional[float] = None) -> float:
    """bj de C.21.7.4.1. x: menor distancia perpendicular del eje de la viga al lado de la columna (centrada: bc/2)."""
    if x is None:
        x = bc / 2
    if not 0 < x <= bc / 2 + 1e-9:
        raise ValueError("x debe estar entre 0 y bc/2 (el eje de la viga dentro de la columna)")
    if bc <= bw:
        return bc
    return min(bc, bw + hc, 2 * x)


def demanda_nudo(fy: float, as_neg_izq: float, as_pos_izq: float, as_neg_der: float = 0.0, as_pos_der: float = 0.0,
                 vcol_n: float = 0.0) -> float:
    """Vu de C.21.7.2.1. Para nudo exterior deje as_neg_der = as_pos_der = 0.

    Vcol es el cortante de la columna en la MISMA dirección de desplazamiento que gobierna (la de mayor fuerza en las
    barras). Si Vcol ≥ esa fuerza los datos son incompatibles con el equilibrio del nudo y se rechazan: antes se publicaba
    Vu ≤ 0 o una utilización negativa (#559 lote 2b, N-02)."""
    _positivo("fy", fy)
    for nombre, v in (("As⁻izq", as_neg_izq), ("As⁺izq", as_pos_izq), ("As⁻der", as_neg_der),
                      ("As⁺der", as_pos_der), ("Vcol", vcol_n)):
        _no_negativo(nombre, v)
    t = FACTOR_FY_PROBABLE * fy
    fuerza = max(t * (as_neg_izq + as_pos_der), t * (as_neg_der + as_pos_izq))
    if fuerza == 0 and vcol_n == 0:
        return 0.0                                   # sin refuerzo de vigas no hay demanda por C.21.7.2.1
    if vcol_n >= fuerza:
        raise ValueError(f"Vcol = {vcol_n / 1000:.1f} kN ≥ fuerza de las barras {fuerza / 1000:.1f} kN: Vcol debe ser el "
                         "cortante de la columna en la misma dirección de desplazamiento (C.21.7.2.1)")
    return fuerza - vcol_n


def chequear_nudo(*, nivel: str, fc: float, fy: float, hc: float, bc: float, bw: float,
                  as_neg_izq: float, as_pos_izq: float, as_neg_der: float = 0.0, as_pos_der: float = 0.0,
                  vcol_n: float = 0.0, x: Optional[float] = None, vigas: Optional[VigasNudo] = None,
                  confinamiento: Optional[Confinamiento] = None) -> ResultadoNudo:
    """Cortante del nudo DES (C.21.7.2.1, C.21.7.4.1, C.9.3.4(c)). hc: dimensión de la columna paralela a la viga.

    #559 N-03: γ sale de la geometría (`vigas`, regla de 3/4 de C.21.7.4.1), no de una etiqueta. Sin `vigas` el nudo se
    toma no confinado (γ = 1,0). `confinamiento` es opcional y solo se acepta si no supera lo que la geometría
    demuestra; antes una columna de 500 mm con vigas de 200 mm se aceptaba como «cuatro_caras» (γ 1,7 en vez de 1,0)."""
    if nivel != "DES":
        raise ValueError("C.21.7 aplica solo a nudos de pórticos DES; en DMO la NSR-10 remite a C.11.10 (C.21.3.5.12), "
                         "que pide refuerzo transversal y no este chequeo de cortante")
    if confinamiento is not None and confinamiento not in GAMMA_CONFINAMIENTO:
        raise ValueError(f"confinamiento '{confinamiento}' no válido: {tuple(GAMMA_CONFINAMIENTO)}")
    for nombre, v in (("f'c", fc), ("hc", hc), ("bc", bc), ("bw", bw)):
        _positivo(nombre, v)
    clas = caras_confinadas(hc, bc, vigas)
    if (vigas is not None and confinamiento is not None
            and GAMMA_CONFINAMIENTO[confinamiento] > GAMMA_CONFINAMIENTO[clas.confinamiento]):
        raise ValueError(f"confinamiento declarado '{confinamiento}' contradice la geometría ({clas.detalle}): "
                         f"C.21.7.4.1 da '{clas.confinamiento}'")
    vu = demanda_nudo(fy, as_neg_izq, as_pos_izq, as_neg_der, as_pos_der, vcol_n)
    bj = ancho_efectivo(bc, hc, bw, x)
    aj = hc * bj
    nota_conf = clas.detalle
    if vigas is None and confinamiento not in (None, "otro"):
        nota_conf += f"; se ignoró la etiqueta '{confinamiento}' porque no llegaron las dimensiones de las vigas"
    gamma = GAMMA_CONFINAMIENTO[clas.confinamiento]
    vn = gamma * math.sqrt(fc) * aj
    phi_vn = PHI_NUDO * vn
    v = (Verificacion("Cortante del nudo φVn ≥ Vu", vu / 1000, phi_vn / 1000, "kN", phi_vn >= vu,
                      "C.21.7.4.1 / C.21.7.2.1 / C.9.3.4(c)",
                      f"Vu con 1,25·fy en las vigas menos Vcol; Vn = {gamma}·√f'c·Aj, Aj = {hc:.0f}·{bj:.0f} mm²; φ = 0,85; "
                      f"{nota_conf}"),)
    return ResultadoNudo(vu, bj, aj, gamma, vn, phi_vn, phi_vn >= vu, v)


# ── C.21.7.3: refuerzo transversal del nudo (#418 F3b) ────────────────────────────────────────────────────────────────
TOPE_S_NUDO_CONFINADO = 150.0          # C.21.7.3.2: el espaciamiento de C.21.6.4.3 se puede incrementar a 150 mm
FRACCION_ASH_CONFINADO = 0.5           # C.21.7.3.2: al menos la mitad de C.21.6.4.4(b)
RECUBRIMIENTO_MAX = 100.0              # C.21.6.4.7
HX_MAX = 350.0                         # C.21.6.4.2


@dataclass(frozen=True)
class RefuerzoNudo:
    s_mm: float                  # separación de los juegos dentro del nudo
    n_juegos: int                # juegos de estribo + ganchos dentro de la altura de la viga menos alta
    ash_prov_mm2: float          # área por dirección: una rama por barra de la cara (estribo + ganchos)
    ash_req_mm2: float           # Ash exigido a esa separación (completo o la mitad, C.21.7.3.2)
    reducido: bool               # True si aplica C.21.7.3.2 (vigas en las cuatro caras con bw ≥ 0,75·c)
    cumple: bool
    verificaciones: tuple[Verificacion, ...]


def refuerzo_transversal_nudo(*, nivel: str, h: float, b: float, n_cara: int, dia: str, estribo: str, fc: float,
                              fyt: float, h_viga_min: float, cuatro_caras: bool, bw_max: float = 0.0,
                              recubrimiento: float = 40.0, vigas: Optional[VigasNudo] = None) -> RefuerzoNudo:
    """Refuerzo transversal del nudo DES (C.21.7.3), con el mismo estribo y ganchos de la columna (una rama por barra).

    cuatro_caras: llegan vigas a los cuatro lados y cada una mide al menos 3/4 del ancho de la columna (C.21.7.3.2).
    bw_max: ancho de la viga más ancha; si supera la columna, sus barras pasan fuera del núcleo (C.21.7.3.3, fuera de
    alcance: se reporta como verificación que no cumple).
    vigas: si llega, cuatro_caras=True exige que la geometría lo demuestre (h = lado paralelo a paralela_*; #559 N-03)."""
    from .columna import PASO_S, SeccionColumna, ash_requerido, so_des   # import local: columna no depende de nudo
    from .viga import AREA_MM2, DIAMETRO_MM, Materiales

    if nivel != "DES":
        raise ValueError("C.21.7.3 aplica a nudos de pórticos DES; en DMO la NSR-10 remite a C.11.10 (C.21.3.5.12): "
                         "use refuerzo_transversal_nudo_dmo")
    for nombre, v in (("h", h), ("b", b), ("f'c", fc), ("fyt", fyt), ("h_viga_min", h_viga_min)):
        _positivo(nombre, v)
    _no_negativo("bw_max", bw_max)
    if vigas is not None and cuatro_caras and caras_confinadas(h, b, vigas).n < 4:
        raise ValueError(f"cuatro_caras=True contradice la geometría ({caras_confinadas(h, b, vigas).detalle}): "
                         "C.21.7.3.2 exige vigas en los cuatro lados con ancho ≥ 3/4 del de la columna")
    _no_negativo("recubrimiento", recubrimiento)
    if n_cara < 2:
        raise ValueError("n_cara debe ser ≥ 2")
    sec = SeccionColumna(h, b, n_cara, dia, estribo, recubrimiento)
    m = Materiales(fc=fc, fy=420.0, fyt=fyt)
    ash_prov = n_cara * AREA_MM2[estribo]
    ash_por_mm = ash_requerido(sec, 1.0, m, "DES")
    frac = FRACCION_ASH_CONFINADO if cuatro_caras else 1.0
    s_ash = ash_prov / (frac * ash_por_mm)
    if cuatro_caras:
        s_lim, ref_s = TOPE_S_NUDO_CONFINADO, "C.21.7.3.2"
    else:
        s_lim, ref_s = min(min(h, b) / 4, 6 * DIAMETRO_MM[dia], so_des(sec.hx)), "C.21.7.3.1 / C.21.6.4.3 / C-21-5"
    s = math.floor(min(s_lim, s_ash) / PASO_S) * PASO_S
    if s <= 0:
        raise ValueError("el estribo de la columna no alcanza el Ash del nudo ni con la separación mínima")
    n = math.ceil(h_viga_min / s - 1e-9)
    ash_req = frac * ash_por_mm * s
    ref_ash = "C.21.7.3.2 (mitad de C.21.6.4.4(b))" if cuatro_caras else "C.21.7.3.1 / C.21.6.4.4(b) / C-21-7, C-21-8"
    vs = (
        Verificacion("Ash del nudo ≥ Ash requerido", ash_prov, ash_req, "mm²", ash_prov + 1e-9 >= ash_req, ref_ash,
                     f"{n_cara} ramas #{estribo} por dirección a s = {s:.0f} mm"),
        Verificacion("s en el nudo ≤ s máxima", s, s_lim, "mm", s <= s_lim + 1e-9, ref_s),
        Verificacion("hx entre ramas ≤ 350 mm", sec.hx, HX_MAX, "mm", sec.hx <= HX_MAX + 1e-9, "C.21.7.3.1 / C.21.6.4.2"),
        Verificacion("Recubrimiento del refuerzo transversal ≤ 100 mm", recubrimiento, RECUBRIMIENTO_MAX, "mm",
                     recubrimiento <= RECUBRIMIENTO_MAX, "C.21.7.3.1 / C.21.6.4.7"),
        Verificacion("Viga no más ancha que la columna (barras de viga dentro del núcleo)", bw_max, b, "mm",
                     bw_max <= b + 1e-9, "C.21.7.3.3",
                     "si la viga es más ancha, el confinamiento de sus barras exteriores queda fuera de alcance"),
    )
    return RefuerzoNudo(s, n, ash_prov, ash_req, cuatro_caras, all(v.cumple for v in vs), vs)


# ── C.21.3.5.12 → C.11.10: refuerzo transversal del nudo DMO (#516) ──────────────────────────────────────────────────
COEF_AV_MIN = 0.062                    # C.11-13: Av,min = 0,062·√f'c·bw·s/fyt
PISO_AV_MIN = 0.35                     # C.11-13: pero no menor que 0,35·bw·s/fyt


def so_dmo(h: float, b: float, dia: str, estribo: str) -> float:
    """C.21.3.5.6: so ≤ mín(8·db; 16·dest; c/3; 150 mm)."""
    from .viga import DIAMETRO_MM
    return min(8 * DIAMETRO_MM[dia], 16 * DIAMETRO_MM[estribo], min(h, b) / 3, 150.0)


def refuerzo_transversal_nudo_dmo(*, h: float, b: float, n_cara: int, dia: str, estribo: str, fc: float, fyt: float,
                                  h_viga_max: float) -> RefuerzoNudo:
    """Refuerzo transversal del nudo DMO (C.21.3.5.12 → C.11.10.2): Av ≥ Av,min de C.11-13 con el estribo y los ganchos
    de la columna (n_cara ramas por dirección) en una altura ≥ la de la viga más alta.

    bw = el lado mayor de la columna (lado seguro en columnas rectangulares). La excepción de C.11.10.2 (conexión fuera
    del sistema de resistencia sísmica y confinada en cuatro lados) no aplica a los pórticos de los motores. C.11.10 no
    fija separación: se toma so de C.21.3.5.6 (el tramo confinado de la columna sigue a través del nudo; supuesto
    declarado en #516)."""
    from .columna import PASO_S
    from .viga import AREA_MM2

    for nombre, v in (("h", h), ("b", b), ("f'c", fc), ("fyt", fyt), ("h_viga_max", h_viga_max)):
        _positivo(nombre, v)
    if n_cara < 2:
        raise ValueError("n_cara debe ser ≥ 2")
    fyt = min(fyt, FYT_MAX_CORTANTE_MPA)          # C.11.4.2: fyt de cortante ≤ 420 MPa (#559 lote 2b, N-01)
    bw = max(h, b)
    av = n_cara * AREA_MM2[estribo]
    coef = max(COEF_AV_MIN * math.sqrt(fc), PISO_AV_MIN)
    s_lim = so_dmo(h, b, dia, estribo)
    s_av = av * fyt / (coef * bw)
    s = math.floor(min(s_lim, s_av) / PASO_S) * PASO_S
    if s <= 0:
        raise ValueError("el estribo de la columna no alcanza Av,min del nudo ni con la separación mínima")
    av_min = coef * bw * s / fyt
    vs = (
        Verificacion("Av del nudo ≥ Av,min", av, av_min, "mm²", av + 1e-9 >= av_min, "C.21.3.5.12 / C.11.10.2 / C.11-13",
                     f"{n_cara} ramas #{estribo} por dirección a s = {s:.0f} mm; bw = {bw:.0f} mm"),
        Verificacion("s en el nudo ≤ so de la columna", s, s_lim, "mm", s <= s_lim + 1e-9, "C.21.3.5.6",
                     "C.11.10 no fija separación: se continúa la del tramo confinado (supuesto, #516)"),
    )
    return RefuerzoNudo(s, math.ceil(h_viga_max / s - 1e-9), av, av_min, False, all(v.cumple for v in vs), vs)


# ── C.21.7.5 / C.12.5: anclaje con gancho de 90° de las barras de viga en nudos exteriores (#516) ────────────────────
FACTOR_LDH_DES = 5.4                   # C.21-9: ℓdh = fy·db/(5,4·√f'c)
FACTOR_LDH_GENERAL = 0.24              # C.12.5.2: ℓdh = 0,24·ψe·λ·fy/√f'c·db (ψe = λ = 1, peso normal)
BARRAS_C2175 = ("3", "4", "5", "6", "7", "8", "9", "10", "11")


@dataclass(frozen=True)
class AnclajeNudo:
    ldh_mm: float                # longitud de desarrollo exigida al gancho de 90°
    disponible_mm: float         # hc − recubrimiento: el gancho dentro del núcleo de la columna
    cumple: bool
    verificaciones: tuple[Verificacion, ...]


def ldh_gancho(*, nivel: str, dia: str, fy: float, fc: float) -> float:
    """ℓdh de una barra con gancho estándar de 90° en concreto de peso normal. DES: C.21.7.5.1 (C.21-9). DMO/DMI:
    C.12.5.1–.2 con ψe = λ = 1, sin los factores de reducción de C.12.5.3 (lado seguro)."""
    from .viga import DIAMETRO_MM
    _positivo("fy", fy)
    _positivo("f'c", fc)
    if dia not in DIAMETRO_MM:
        raise ValueError(f"barra #{dia} desconocida")
    db = DIAMETRO_MM[dia]
    if nivel == "DES":
        if dia not in BARRAS_C2175:
            raise ValueError("C.21.7.5.1 cubre barras #3 a #11")
        base = fy * db / (FACTOR_LDH_DES * math.sqrt(fc))
    elif nivel in ("DMO", "DMI"):
        base = FACTOR_LDH_GENERAL * fy / math.sqrt(fc) * db
    else:
        raise ValueError(f"nivel '{nivel}' no válido")
    return max(8 * db, 150.0, base)


def anclaje_gancho_nudo(*, nivel: str, dia: str, fy: float, fc: float, hc: float,
                        recubrimiento: float = 40.0) -> AnclajeNudo:
    """Anclaje de las barras de una viga que termina en un nudo exterior con gancho de 90° (C.21.7.5.1 en DES; C.12.5 en
    DMO/DMI). hc: dimensión de la columna paralela a la viga. Disponible = hc − recubrimiento (hasta el borde exterior
    del estribo de la columna, es decir, dentro del núcleo)."""
    _positivo("hc", hc)
    _no_negativo("recubrimiento", recubrimiento)
    ldh = ldh_gancho(nivel=nivel, dia=dia, fy=fy, fc=fc)
    disp = hc - recubrimiento
    ref = "C.21.7.5.1 / C-21-9" if nivel == "DES" else "C.12.5.1 / C.12.5.2"
    v = (Verificacion("Anclaje del gancho de 90° en el nudo exterior ℓdh ≤ hc − recubrimiento", ldh, disp, "mm",
                      ldh <= disp + 1e-9, ref,
                      f"barra #{dia}; gancho dentro del núcleo de la columna" + ("" if nivel == "DES" else
                      "; sin los factores de C.12.5.3 (lado seguro)")),)
    return AnclajeNudo(ldh, disp, ldh <= disp + 1e-9, v)
