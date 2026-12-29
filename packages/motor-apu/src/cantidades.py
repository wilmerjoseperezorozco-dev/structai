"""
══════════════════════════════════════════════════════════════
MOTOR APU — CÓMPUTO DE CANTIDADES PARAMÉTRICO
Columnas y vigas de concreto reforzado: cantidades calculadas desde
dimensiones geométricas reales, no un catálogo de tamaños fijos.
══════════════════════════════════════════════════════════════

Alcance deliberado: este módulo NO diseña el refuerzo de acero (eso es
diseño estructural en concreto reforzado — un módulo separado y más
grande, fuera de este alcance). Toma el refuerzo que el usuario ya
definió (número de barras, diámetro, espaciamiento de estribos) y
calcula las cantidades reales de concreto/acero/formaleta para ESA
geometría específica — a diferencia del catálogo anterior, que tenía
un único valor fijo pensado para un solo tamaño de columna/viga
(ej. "columna 40×30cm" con 0.12 m³/ml hardcodeado).

motor-deformacion (paquete hermano) verifica si una sección con su
acero YA definido cumple deflexión/pandeo — tampoco diseña refuerzo.
Ninguno de los dos motores reemplaza un diseño estructural completo
por un ingeniero; ambos asumen que el refuerzo ya fue definido.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .catalogue import DESENC_KG, DESENC_KG_M2, P, S, engine
from .engine import MotorAPU
from .models import (
    AIU,
    APUResult,
    CategoriaObrero,
    EquipoItem,
    ManoObraItem,
    MaterialItem,
    UnidadMedida,
)

DENSIDAD_ACERO_KG_M3 = 7850.0

# Diámetros nominales de barras corrugadas (NTC 2289 / ASTM A706), en
# metros. El peso por metro se DERIVA de la geometría (área × densidad
# del acero) en vez de copiarse de una tabla de memoria — así cualquier
# diámetro que se agregue queda correcto automáticamente y es
# verificable: peso_kg_m = (π/4 × d²) × 7850.
DIAMETRO_BARRA_M: dict[str, float] = {
    "3": 0.00953,   # #3 — 3/8"
    "4": 0.01270,   # #4 — 1/2"
    "5": 0.01588,   # #5 — 5/8"
    "6": 0.01905,   # #6 — 3/4"
    "7": 0.02223,   # #7 — 7/8"
    "8": 0.02540,   # #8 — 1"
    # #460 F3: NSR-10 Tabla C.3.5.3-2 (mismos valores que `motor-concreto/viga.DIAMETRO_MM`)
    "9": 0.0287,    # #9 — 1-1/8"
    "10": 0.0323,   # #10 — 1-1/4"
    "11": 0.0358,   # #11 — 1-3/8"
    "14": 0.0430,   # #14 — 1-3/4"
    "18": 0.0573,   # #18 — 2-1/4"
}


def peso_barra_kg_m(diametro_pulg: str) -> float:
    """Peso nominal por metro de una barra corrugada (kg/m).

    Derivado de la geometría: peso = área_transversal × densidad_acero.
    No es un valor de tabla memorizado — es reproducible a mano.
    """
    if diametro_pulg not in DIAMETRO_BARRA_M:
        disponibles = ", ".join(sorted(DIAMETRO_BARRA_M))
        raise ValueError(f"Diámetro '{diametro_pulg}' no reconocido. Disponibles: {disponibles}")
    d = DIAMETRO_BARRA_M[diametro_pulg]
    area_m2 = math.pi / 4 * d**2
    return area_m2 * DENSIDAD_ACERO_KG_M3


class TipoElementoConcreto(str, Enum):
    COLUMNA = "columna"
    VIGA = "viga"


@dataclass
class RefuerzoLongitudinal:
    """Acero longitudinal ya definido por el usuario (no se diseña aquí)."""
    numero_barras: int
    diametro_pulg: str  # clave de DIAMETRO_BARRA_M

    def __post_init__(self) -> None:
        if isinstance(self.numero_barras, bool) or self.numero_barras != int(self.numero_barras) or self.numero_barras <= 0:   # #775
            raise ValueError("numero_barras debe ser un entero positivo")


@dataclass
class Estribos:
    """Refuerzo transversal (flejes) ya definido por el usuario."""
    diametro_pulg: str
    espaciamiento_m: float
    # Longitud adicional por los 2 ganchos a 135° (desarrollo sísmico
    # NSR-10 C.7.10 / C.21) — aproximación razonable, no un valor exacto
    # de norma; ajustable si el diseño real usa otra longitud de gancho.
    gancho_desarrollo_m: float = 0.10
    # Longitud total de ganchos suplementarios del elemento (mismo diámetro), p. ej. los de soporte lateral de
    # C.21.5.3.3 / C.21.3.4.7 con C.7.10.5.3 en vigas DES y DMO (#476, #504). 0 = sin ganchos.
    longitud_ganchos_m: float = 0.0

    def __post_init__(self) -> None:
        for nombre in ("espaciamiento_m", "gancho_desarrollo_m", "longitud_ganchos_m"):
            if not math.isfinite(getattr(self, nombre)):
                raise ValueError(f"{nombre} debe ser finito")
        if self.espaciamiento_m <= 0:
            raise ValueError("espaciamiento_m debe ser positivo")
        if self.gancho_desarrollo_m < 0:
            raise ValueError("gancho_desarrollo_m no puede ser negativa")
        if self.longitud_ganchos_m < 0:
            raise ValueError("longitud_ganchos_m no puede ser negativa")


@dataclass
class GeometriaElementoConcreto:
    tipo: TipoElementoConcreto
    base_m: float
    altura_m: float
    longitud_m: float
    # Recubrimiento libre — NSR-10 C.7.7 (4 cm típico para elementos
    # interiores no expuestos a intemperie ni contacto con el suelo).
    recubrimiento_m: float = 0.04
    refuerzo_longitudinal: Optional[RefuerzoLongitudinal] = None
    estribos: Optional[Estribos] = None
    # False (defecto) = viga colada monolítica con losa, no se forma la
    # cara superior. True = viga aislada, se forman las 4 caras.
    incluye_cara_superior_formaleta: bool = False

    def __post_init__(self) -> None:
        for nombre in ("base_m", "altura_m", "longitud_m", "recubrimiento_m"):
            if not math.isfinite(getattr(self, nombre)):
                raise ValueError(f"{nombre} debe ser finito")
        if self.base_m <= 0 or self.altura_m <= 0 or self.longitud_m <= 0:
            raise ValueError("base_m, altura_m y longitud_m deben ser positivos")
        if self.recubrimiento_m <= 0:
            raise ValueError("recubrimiento_m debe ser positivo")
        if self.recubrimiento_m * 2 >= min(self.base_m, self.altura_m):
            raise ValueError("El recubrimiento es demasiado grande para esta sección")


@dataclass
class CantidadesConcreto:
    volumen_concreto_m3: float
    peso_acero_longitudinal_kg: float
    peso_acero_estribos_kg: float
    peso_acero_total_kg: float
    area_formaleta_m2: float
    numero_estribos: int


def calcular_cantidades(geo: GeometriaElementoConcreto) -> CantidadesConcreto:
    """Cómputo de cantidades reales a partir de la geometría del elemento.

    Reemplaza el catálogo estático de tamaños fijos: la misma fórmula
    sirve para cualquier b, h, L — no hace falta un caso hardcodeado
    por cada tamaño de columna o viga.
    """
    volumen = geo.base_m * geo.altura_m * geo.longitud_m

    peso_longitudinal = 0.0
    if geo.refuerzo_longitudinal is not None:
        rl = geo.refuerzo_longitudinal
        peso_longitudinal = rl.numero_barras * geo.longitud_m * peso_barra_kg_m(rl.diametro_pulg)

    peso_estribos = 0.0
    numero_estribos = 0
    if geo.estribos is not None:
        est = geo.estribos
        razon_estribos = geo.longitud_m / est.espaciamiento_m
        if not math.isfinite(razon_estribos):
            raise ValueError("La razón longitud/espaciamiento de estribos debe ser finita")
        # 0,3/0,1 = 2,9999999999999996 en coma flotante: sin la holgura se perdía el último estribo (#528)
        numero_estribos = math.floor(razon_estribos * (1 + 1e-9)) + 1
        perimetro_estribo = 2 * (
            (geo.base_m - 2 * geo.recubrimiento_m) + (geo.altura_m - 2 * geo.recubrimiento_m)
        )
        longitud_por_estribo = perimetro_estribo + est.gancho_desarrollo_m
        peso_estribos = (numero_estribos * longitud_por_estribo + est.longitud_ganchos_m) * peso_barra_kg_m(est.diametro_pulg)

    if geo.tipo == TipoElementoConcreto.COLUMNA:
        # Las 4 caras laterales se forman siempre en una columna.
        area_formaleta = 2 * (geo.base_m + geo.altura_m) * geo.longitud_m
    else:
        # Viga: 2 caras laterales + fondo. La cara superior normalmente
        # no se forma (se funde monolítica con la losa) salvo que el
        # usuario indique lo contrario.
        caras_m = 2 * geo.altura_m + geo.base_m
        if geo.incluye_cara_superior_formaleta:
            caras_m += geo.base_m
        area_formaleta = caras_m * geo.longitud_m

    magnitudes = {
        "volumen_concreto_m3": volumen,
        "peso_acero_longitudinal_kg": peso_longitudinal,
        "peso_acero_estribos_kg": peso_estribos,
        "peso_acero_total_kg": peso_longitudinal + peso_estribos,
        "area_formaleta_m2": area_formaleta,
    }
    for nombre, valor in magnitudes.items():
        if not math.isfinite(valor):
            raise ValueError(f"{nombre} calculado debe ser finito")

    return CantidadesConcreto(
        volumen_concreto_m3=round(volumen, 4),
        peso_acero_longitudinal_kg=round(peso_longitudinal, 2),
        peso_acero_estribos_kg=round(peso_estribos, 2),
        peso_acero_total_kg=round(peso_longitudinal + peso_estribos, 2),
        area_formaleta_m2=round(area_formaleta, 3),
        numero_estribos=numero_estribos,
    )


# ── Precio de concreto por resistencia (mismas claves del catálogo P) ──
CALIDAD_CONCRETO_A_CLAVE_PRECIO: dict[str, str] = {
    "2000": "CTO_2000",
    "2500": "CTO_2500",
    "3000": "CTO_3000",
    "4000": "CTO_4000",
}

# Rendimientos de referencia (ml de elemento por día-cuadrilla), tomados
# de las mismas cuadrillas/rendimientos que ya usaba el catálogo estático
# para columnas y vigas de concreto — razonables como constantes dentro
# de un rango de tamaño típico, a diferencia de las CANTIDADES de
# materiales (que sí dependen fuertemente del tamaño y por eso se
# calculan arriba en vez de copiarse).
_RENDIMIENTO_ML_DIA = {
    TipoElementoConcreto.COLUMNA: 4.0,
    TipoElementoConcreto.VIGA: 5.0,
}
_VIBRADOR_DIA_POR_ML = 0.08


# ── Mano de obra del acero (#528 F1) ──
# Fuente: datos de campo de Wilmer (costa Caribe, 2026-12-04), registrados en el issue #528; son rangos reportados, no
# medidos. Destajo 800–1.500 COP/kg (figurado, corte e instalación, 1 oficial + 1 ayudante). La regla por tipo de barra es
# propia y declarada antes del barrido: las barras delgadas y los estribos llevan más cortes, dobleces y amarres por kg.
TARIFA_DESTAJO_LONGITUDINAL_COP_KG = 1150.0   # punto medio de 800–1.500, barras longitudinales de 1/2" o más
TARIFA_DESTAJO_ESTRIBOS_COP_KG = 1500.0       # extremo alto: estribos, ganchos y barras de 3/8" o menos
# Rendimiento a jornal (kg/día, 1 oficial + 1 ayudante, 8 h): punto medio de los rangos de Wilmer.
# columna 120–180 en obra / 220–300 figurado en planta; viga 120–160 / 200–280.
FACTOR_PRESTACIONES = ManoObraItem.__dataclass_fields__["factor_prestaciones"].default   # el mismo del APU
RENDIMIENTO_ACERO_KG_DIA = {
    (TipoElementoConcreto.COLUMNA, "obra"): 150.0, (TipoElementoConcreto.COLUMNA, "planta"): 260.0,
    (TipoElementoConcreto.VIGA, "obra"): 140.0, (TipoElementoConcreto.VIGA, "planta"): 240.0,
}


@dataclass(frozen=True)
class ManoObraAcero:
    """Cómo se cobra la mano de obra del acero, aparte de la cuadrilla por ml (que queda para formaleta, colocación del
    concreto y vibrado, interpretación declarada en #528).

    modo "destajo": tarifa COP/kg sobre los kg colocados (sin desperdicio ni prestaciones: es un precio por obra hecha).
    modo "jornal": 1 oficial + 1 ayudante con el jornal y las prestaciones del catálogo y `RENDIMIENTO_ACERO_KG_DIA`.
    """
    modo: str = "destajo"
    tarifa_longitudinal_cop_kg: float = TARIFA_DESTAJO_LONGITUDINAL_COP_KG
    tarifa_estribos_cop_kg: float = TARIFA_DESTAJO_ESTRIBOS_COP_KG
    origen: str = "obra"

    def __post_init__(self) -> None:
        if self.modo not in ("destajo", "jornal"):
            raise ValueError("mano_obra_acero.modo debe ser 'destajo' o 'jornal'")
        if self.origen not in ("obra", "planta"):
            raise ValueError("mano_obra_acero.origen debe ser 'obra' o 'planta'")
        for t in (self.tarifa_longitudinal_cop_kg, self.tarifa_estribos_cop_kg):
            if not (math.isfinite(t) and t > 0):
                raise ValueError("Las tarifas de destajo deben ser positivas y finitas")

    def tarifa_longitudinal(self, diametro_pulg: str) -> float:
        """Barras longitudinales #3 (3/8") o menores van a la tarifa de estribos (regla declarada en #528)."""
        return self.tarifa_estribos_cop_kg if int(diametro_pulg) <= 3 else self.tarifa_longitudinal_cop_kg


def costo_mano_obra_acero(tipo: TipoElementoConcreto, kg_longitudinal: float, kg_estribos: float,
                          diametro_longitudinal: Optional[str], mo: ManoObraAcero) -> float:
    """COP de mano de obra del acero de un elemento (o de unos kg sueltos, como los de un traslapo)."""
    if kg_longitudinal < 0 or kg_estribos < 0:
        raise ValueError("Los kg de acero no pueden ser negativos")
    if mo.modo == "destajo":
        t_long = mo.tarifa_longitudinal(diametro_longitudinal) if diametro_longitudinal else mo.tarifa_longitudinal_cop_kg
        return kg_longitudinal * t_long + kg_estribos * mo.tarifa_estribos_cop_kg
    rend = RENDIMIENTO_ACERO_KG_DIA[(tipo, mo.origen)]
    jornal = (S["OFICIAL"] + S["AYUDANTE"]) * FACTOR_PRESTACIONES
    return (kg_longitudinal + kg_estribos) / rend * jornal


# ── Ítems de obra (#528 F2) ──
# Fuente: desglose de costo directo de Wilmer (2026-12-06) para una columna de 0,30 × 0,30 × 3 m, registrado y
# preregistrado en el issue #528. Son valores reportados por una persona, no medidos; la validación externa es posterior.
@dataclass(frozen=True)
class ItemsObra:
    """Costo por ítems, como se contrata en obra: acero (kg), formaleta (m² de contacto) y concreto (m³).

    Reemplaza la cuadrilla única por ml. La formaleta es un precio todo incluido por m² (madera, tacos, clavos, mano de
    obra y desencofrado); el concreto lleva su material con desperdicio más la mano de obra de vaciado y vibrado por m³;
    el acero lleva el material con su desperdicio y la mano de obra de F1 (`ManoObraAcero`), si se indica.
    """
    formaleta_cop_m2: float = 45000.0
    mo_concreto_cop_m3: float = 105000.0
    desperdicio_concreto: float = 0.05
    desperdicio_acero: float = 0.07
    precio_acero_cop_kg: Optional[float] = None      # None = precio del catálogo (ACE_FIG_KG, ya figurado)

    def __post_init__(self) -> None:
        for nombre in ("formaleta_cop_m2", "mo_concreto_cop_m3"):
            v = getattr(self, nombre)
            if not (math.isfinite(v) and v > 0):
                raise ValueError(f"{nombre} debe ser un número finito positivo")
        for nombre in ("desperdicio_concreto", "desperdicio_acero"):
            v = getattr(self, nombre)
            if not (math.isfinite(v) and 0 <= v < 0.5):
                raise ValueError(f"{nombre} debe estar entre 0 y 0,5")
        if self.precio_acero_cop_kg is not None and not (math.isfinite(self.precio_acero_cop_kg) and self.precio_acero_cop_kg > 0):
            raise ValueError("precio_acero_cop_kg debe ser un número finito positivo")

    @property
    def precio_acero(self) -> float:
        return P["ACE_FIG_KG"] if self.precio_acero_cop_kg is None else self.precio_acero_cop_kg


# Desperdicio según cómo llega el material (#528, datos de campo de Wilmer, 2026-12-27). Premezclado 3–4 % y acero figurado en planta 2–3 %:
# se conserva el 3 % que ya usaba el APU, que está dentro de los dos rangos. Los demás son el punto medio de 7–8 % y de 8–12 %.
DESPERDICIO_CONCRETO = {"premezclado": 0.03, "mezclado_en_obra": 0.075}
DESPERDICIO_ACERO = {"figurado_en_planta": 0.03, "cortado_en_obra": 0.10}


def calcular_apu_dinamico(
    geo: GeometriaElementoConcreto,
    calidad_concreto: str = "3000",
    aiu: Optional[AIU] = None,
    run_montecarlo: bool = True,
    mano_obra_acero: Optional[ManoObraAcero] = None,
    items_obra: Optional[ItemsObra] = None,
    concreto_origen: str = "premezclado",
    acero_origen: str = "figurado_en_planta",
) -> APUResult:
    """Calcula el APU completo (materiales + mano de obra + equipo +
    Monte Carlo) de una columna o viga de concreto reforzado a partir de
    su geometría real, en vez de un tamaño fijo de catálogo.

    Reutiliza el motor matemático existente (MotorAPU.calcular_apu) sin
    modificarlo — solo cambia CÓMO se arman las cantidades de entrada.
    """
    if calidad_concreto not in CALIDAD_CONCRETO_A_CLAVE_PRECIO:
        disponibles = ", ".join(sorted(CALIDAD_CONCRETO_A_CLAVE_PRECIO))
        raise ValueError(f"calidad_concreto '{calidad_concreto}' no reconocida. Disponibles: {disponibles}")

    if concreto_origen not in DESPERDICIO_CONCRETO or acero_origen not in DESPERDICIO_ACERO:
        raise ValueError(f"concreto_origen debe ser uno de {sorted(DESPERDICIO_CONCRETO)} y acero_origen uno de {sorted(DESPERDICIO_ACERO)}")
    if items_obra is not None and (concreto_origen, acero_origen) != ("premezclado", "figurado_en_planta"):
        raise ValueError("Con items_obra, el desperdicio se declara en items_obra, no con concreto_origen ni acero_origen")
    cant = calcular_cantidades(geo)
    precio_concreto = P[CALIDAD_CONCRETO_A_CLAVE_PRECIO[calidad_concreto]]

    materiales = [
        MaterialItem(
            "CTO", f"Concreto {calidad_concreto} PSI", UnidadMedida.M3,
            cant.volumen_concreto_m3, precio_concreto, desperdicio=DESPERDICIO_CONCRETO[concreto_origen] if items_obra is None else items_obra.desperdicio_concreto,
        ),
    ]
    if cant.peso_acero_total_kg > 0:
        materiales.append(
            MaterialItem(
                "ACE", "Acero corrugado figurado (long. + estribos)", UnidadMedida.KG,
                cant.peso_acero_total_kg,
                P["ACE_FIG_KG"] if items_obra is None else items_obra.precio_acero,
                desperdicio=DESPERDICIO_ACERO[acero_origen] if items_obra is None else items_obra.desperdicio_acero,
            )
        )
        materiales.append(
            MaterialItem(
                "ALM", "Alambre negro #18 para amarre", UnidadMedida.KG,
                cant.peso_acero_total_kg * 0.02, P["ALM_18_KG"], desperdicio=0.05,
            )
        )
    if items_obra is None:
        materiales.append(
            MaterialItem(
                "FORM", "Formaleta con accesorios", UnidadMedida.M2,
                cant.area_formaleta_m2, P["FORM_M2"], desperdicio=0.10,
            )
        )
        materiales.append(
            MaterialItem(
                "DESENC", "Desencofrante emulsionado", UnidadMedida.KG,
                cant.area_formaleta_m2 * DESENC_KG_M2, DESENC_KG,
            )
        )
        rendimiento_ml_dia = _RENDIMIENTO_ML_DIA[geo.tipo]
        rendimiento_efectivo = rendimiento_ml_dia / geo.longitud_m
        mano_obra = [
            ManoObraItem(CategoriaObrero.OFICIAL, 1.0, rendimiento_efectivo, S["OFICIAL"]),
            ManoObraItem(CategoriaObrero.AYUDANTE, 2.0, rendimiento_efectivo, S["AYUDANTE"]),
        ]
    else:
        # #528 F2: sin cuadrilla por ml. Precio por obra hecha: "jornal" = costo del ítem, rendimiento 1, sin prestaciones.
        mano_obra = [
            ManoObraItem(CategoriaObrero.FORMALETA_M2, 1.0, 1.0, cant.area_formaleta_m2 * items_obra.formaleta_cop_m2,
                         factor_prestaciones=1.0),
            ManoObraItem(CategoriaObrero.CONCRETO_M3, 1.0, 1.0, cant.volumen_concreto_m3 * items_obra.mo_concreto_cop_m3,
                         factor_prestaciones=1.0),
        ]
    if mano_obra_acero is not None and cant.peso_acero_total_kg > 0:
        dia_long = geo.refuerzo_longitudinal.diametro_pulg if geo.refuerzo_longitudinal else None
        if mano_obra_acero.modo == "destajo":
            costo = costo_mano_obra_acero(geo.tipo, cant.peso_acero_longitudinal_kg, cant.peso_acero_estribos_kg,
                                          dia_long, mano_obra_acero)
            # Precio por obra hecha: un "jornal" igual al costo total con rendimiento 1 elemento/día y sin prestaciones.
            mano_obra.append(ManoObraItem(CategoriaObrero.ACERO_DESTAJO, 1.0, 1.0, costo, factor_prestaciones=1.0))
        else:
            rend_elem = RENDIMIENTO_ACERO_KG_DIA[(geo.tipo, mano_obra_acero.origen)] / cant.peso_acero_total_kg
            mano_obra.append(ManoObraItem(CategoriaObrero.OFICIAL, 1.0, rend_elem, S["OFICIAL"]))
            mano_obra.append(ManoObraItem(CategoriaObrero.AYUDANTE, 1.0, rend_elem, S["AYUDANTE"]))
    equipo = [
        EquipoItem(
            "VIB", "Vibrador de concreto a gasolina", UnidadMedida.DIA,
            _VIBRADOR_DIA_POR_ML * geo.longitud_m, 1.0, P["VIB_DIA"],
        ),
    ]

    tipo_label = "Columna" if geo.tipo == TipoElementoConcreto.COLUMNA else "Viga"
    dims_cm = f"{round(geo.base_m * 100)}×{round(geo.altura_m * 100)}cm"
    return engine.calcular_apu(
        actividad_id=f"C.{geo.tipo.value.upper()[:3]}.DIN",
        descripcion=(
            f"{tipo_label} {dims_cm} × {geo.longitud_m:.2f}m — "
            f"concreto {calidad_concreto} PSI, cantidades calculadas por geometría"
        ),
        unidad=UnidadMedida.UN,
        materiales=materiales, mano_obra=mano_obra, equipo=equipo,
        aiu=aiu,
        capitulo="C — Concreto Estructural",
        norma_ref="NSR-10 C.21 (columnas) / C.11 (vigas) — cantidades calculadas, no de catálogo",
        run_montecarlo=run_montecarlo,
    )
