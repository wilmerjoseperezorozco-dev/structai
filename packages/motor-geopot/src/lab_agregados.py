"""
MÓDULO: Laboratorio de Agregados
Normas: NTC 174 (requisitos), NTC 77 (granulometría), NTC 237 (densidad/absorción),
        NTC 218 (desgaste Los Ángeles), NTC 4205 (índice de aplanamiento y alargamiento)
"""

from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Optional

from .lab_concreto import NOTA_MINIMO_NO_EVALUABLE, estado_minimo_nsr10, fc_minimo_nsr10, validar_fc


# ─── Límites granulométricos NTC 174 ─────────────────────────────────────────
GRADACIONES_AGREGADO_GRUESO = {
    "Nº1": {37.5: 100, 25.0: 90, 19.0: 25, 12.5: 0, "nombre": "1\" a ½\""},
    "Nº2": {50.0: 100, 37.5: 90, 25.0: 35, 19.0: 10, 12.5: 0, "nombre": "2\" a ¾\""},
    "Nº3": {37.5: 100, 25.0: 90, 19.0: 40, 9.5: 0, "nombre": "1½\" a ½\""},
    "Nº4": {25.0: 100, 19.0: 90, 9.5: 20, 4.75: 0, "nombre": "¾\" a #4"},
    "Nº5": {19.0: 100, 12.5: 90, 9.5: 40, 4.75: 0, "nombre": "¾\" a #4"},
    "Nº6": {19.0: 100, 12.5: 90, 9.5: 40, 4.75: 15, 2.36: 0, "nombre": "¾\" a #8"},
    "Nº7": {12.5: 100, 9.5: 90, 4.75: 40, 2.36: 0, "nombre": "½\" a #8"},
    "Nº8": {9.5: 100, 4.75: 85, 2.36: 10, 1.18: 0, "nombre": "#4 a #16"},
}

def _mas_que(valor: float, limite: float) -> float:
    """El valor con los decimales que hacen falta para que no se confunda con el límite que incumple."""
    return next((round(valor, d) for d in range(2, 9) if round(valor, d) != limite), valor)


# ─── Dataclasses ──────────────────────────────────────────────────────────────

@dataclass
class AgregadoGrueso:
    """Propiedades del agregado grueso — NTC 174, 237, 218."""
    id_muestra:          str
    origen:              str              # "Triturado", "Rodado", "Mixto"
    masa_sss_g:          float            # Masa en SSS (superficie saturada seca)
    masa_seca_g:         float            # Masa seca en horno
    masa_sumergida_g:    float            # Masa bajo agua (canastilla)
    perdida_LA_pct:      Optional[float]  # Desgaste Los Ángeles (%)
    particulas_planas_pct: Optional[float] = None
    particulas_alargadas_pct: Optional[float] = None

    def __post_init__(self) -> None:
        # #559: con la seca mayor que la SSS la absorción sale negativa y «cumple»
        if self.masa_seca_g > self.masa_sss_g:
            raise ValueError(f"{self.id_muestra}: la masa seca ({self.masa_seca_g} g) no puede superar la saturada superficialmente seca "
                             f"({self.masa_sss_g} g): es la misma muestra con agua en los poros.")
        if self.masa_sumergida_g >= self.masa_seca_g:
            raise ValueError(f"{self.id_muestra}: la masa sumergida ({self.masa_sumergida_g} g) debe ser menor que la seca ({self.masa_seca_g} g).")

    @property
    def densidad_sss(self) -> float:
        """Densidad aparente SSS (g/cm³) — NTC 237."""
        vol = self.masa_sss_g - self.masa_sumergida_g
        return round(self.masa_sss_g / vol, 3) if vol > 0 else 0

    @property
    def densidad_aparente(self) -> float:
        """Densidad aparente seca (g/cm³)."""
        vol = self.masa_sss_g - self.masa_sumergida_g
        return round(self.masa_seca_g / vol, 3) if vol > 0 else 0

    @property
    def absorcion_pct(self) -> float:
        """Absorción (%) — NTC 237."""
        if self.masa_seca_g <= 0:
            return 0
        return round((self.masa_sss_g - self.masa_seca_g) / self.masa_seca_g * 100, 2)

    def verificar_ntc174(self, uso: str = "CONCRETO") -> dict:
        """
        Verifica cumplimiento de requisitos NTC 174 según uso.
        uso: "CONCRETO", "ASFALTO", "BASE_GRANULAR"
        """
        tabla_limites = {
            "CONCRETO":       {"abs_max": 3.0, "la_max": 40.0, "dens_min": 2.4},
            "ASFALTO":        {"abs_max": 2.0, "la_max": 35.0, "dens_min": 2.5},
            "BASE_GRANULAR":  {"abs_max": 4.0, "la_max": 50.0, "dens_min": 2.3},
        }
        if uso not in tabla_limites:
            raise ValueError(
                f"Uso de agregado '{uso}' no reconocido (NTC 174): "
                f"no se asumen límites por defecto. Usos válidos: {', '.join(tabla_limites)}."
            )
        limites = tabla_limites[uso]

        # se decide sin redondear: 3,004 % no cumple un máximo de 3 % (#559)
        absorcion = (self.masa_sss_g - self.masa_seca_g) / self.masa_seca_g * 100
        densidad = self.masa_seca_g / (self.masa_sss_g - self.masa_sumergida_g)
        fallas, pendientes = [], []
        if absorcion > limites["abs_max"] + 1e-9:
            fallas.append(f"Absorción {_mas_que(absorcion, limites['abs_max'])}% > máx {limites['abs_max']}%")
        if self.perdida_LA_pct is None:
            pendientes.append(f"Desgaste Los Ángeles sin ensayo: falta compararlo con el máximo de {limites['la_max']}%")
        elif self.perdida_LA_pct > limites["la_max"]:
            fallas.append(f"Desgaste LA {self.perdida_LA_pct}% > máx {limites['la_max']}%")
        if densidad < limites["dens_min"] - 1e-9:
            fallas.append(f"Densidad {_mas_que(densidad, limites['dens_min'])} g/cm³ < mín {limites['dens_min']}")
        if self.particulas_planas_pct and self.particulas_planas_pct > 15:
            fallas.append(f"Partículas planas {self.particulas_planas_pct}% > 15%")

        return {
            "id": self.id_muestra,
            "uso": uso,
            "densidad_sss_gcm3": self.densidad_sss,
            "densidad_aparente_gcm3": self.densidad_aparente,
            "absorcion_pct": self.absorcion_pct,
            "perdida_LA_pct": self.perdida_LA_pct,
            "fallas": fallas,
            "pendientes": pendientes,
            "veredicto": (f"NO CUMPLE — {len(fallas)} falla(s)" if fallas else
                          "SIN FALLAS EN LO ENSAYADO — falta el desgaste Los Ángeles" if pendientes else "CUMPLE NTC 174"),
        }


@dataclass
class AgregadoFino:
    """Propiedades del agregado fino (arena) — NTC 174, NTC 237, NTC 77."""
    id_muestra:       str
    masa_sss_g:       float
    masa_seca_g:      float
    masa_frasco_agua: float    # Masa frasco + agua (sin muestra)
    masa_frasco_agua_muestra: float  # Masa frasco + agua + muestra
    modulo_finura:    float
    impurezas_organicas: str = "CLARO"   # "CLARO", "MÁS CLARO", "OSCURO"

    def __post_init__(self) -> None:
        if self.masa_seca_g > self.masa_sss_g:                                                  # #559
            raise ValueError(f"{self.id_muestra}: la masa seca ({self.masa_seca_g} g) no puede superar la saturada superficialmente seca "
                             f"({self.masa_sss_g} g): es la misma muestra con agua en los poros.")
        desplazada = self.masa_sss_g - (self.masa_frasco_agua_muestra - self.masa_frasco_agua)
        if not 0 < desplazada < self.masa_sss_g:
            raise ValueError(f"{self.id_muestra}: las masas del picnómetro no son coherentes: el agua desplazada da {desplazada:g} g y debe "
                             f"estar entre 0 y la masa SSS ({self.masa_sss_g} g).")

    @property
    def densidad_sss(self) -> float:
        """Picnómetro — ASTM C128 / NTC 237."""
        vol = self.masa_sss_g - (self.masa_frasco_agua_muestra - self.masa_frasco_agua)
        return round(self.masa_sss_g / vol, 3) if vol > 0 else 0

    @property
    def absorcion_pct(self) -> float:
        if self.masa_seca_g <= 0:
            return 0
        return round((self.masa_sss_g - self.masa_seca_g) / self.masa_seca_g * 100, 2)

    def verificar_ntc174(self) -> dict:
        absorcion = (self.masa_sss_g - self.masa_seca_g) / self.masa_seca_g * 100               # sin redondear (#559)
        densidad = self.masa_sss_g / (self.masa_sss_g - (self.masa_frasco_agua_muestra - self.masa_frasco_agua))
        fallas = []
        if not (2.3 <= self.modulo_finura <= 3.1):
            fallas.append(f"MF = {self.modulo_finura} fuera rango 2.3–3.1 NTC 174")
        if absorcion > 5.0 + 1e-9:
            fallas.append(f"Absorción {_mas_que(absorcion, 5.0)}% > 5% máx")
        if densidad < 2.3 - 1e-9:
            fallas.append(f"Densidad SSS {_mas_que(densidad, 2.3)} < 2.3 g/cm³")
        if self.impurezas_organicas == "OSCURO":
            fallas.append("Impurezas orgánicas: Color OSCURO — posible rechazo")

        return {
            "id": self.id_muestra,
            "densidad_sss_gcm3": self.densidad_sss,
            "absorcion_pct": self.absorcion_pct,
            "modulo_finura": self.modulo_finura,
            "impurezas": self.impurezas_organicas,
            "fallas": fallas,
            "veredicto": "CUMPLE NTC 174" if not fallas else f"NO CUMPLE — {len(fallas)} falla(s)",
        }

    def clasificacion_mf(self) -> str:
        mf = self.modulo_finura
        if mf < 2.3:   return "Arena MUY FINA — no recomendada para concreto"
        if mf < 2.6:   return "Arena FINA"
        if mf < 2.9:   return "Arena MEDIA"
        if mf <= 3.1:  return "Arena GRUESA"
        return "Arena MUY GRUESA — verificar NTC 174"


# ─── Diseño de mezcla (ACI 211.1) ─────────────────────────────────────────────

def fcr_sin_historial(fc_MPa: float) -> float:
    """Resistencia promedio requerida sin datos para la desviación estándar, NSR-10 Tabla C.5.3.2.2 (#524 F0):
    f'c + 7,0 si f'c < 21; f'c + 8,3 si 21 ≤ f'c ≤ 35; 1,10·f'c + 5,0 si f'c > 35 (MPa)."""
    if fc_MPa < 21.0:
        return fc_MPa + 7.0
    if fc_MPa <= 35.0:
        return fc_MPa + 8.3
    return 1.10 * fc_MPa + 5.0


class DisenoMezclaACI:
    """
    Diseño básico de mezcla de concreto por método ACI 211.1.
    Para diseño definitivo se requiere ajuste en laboratorio.
    """

    # Tablas del ACI 211.1 para concreto sin aire incluido. Cotejadas el 2026-12-29 con dos copias publicadas: el manual
    # de la UFPS (tablas 2.2, 2.3 y 2.5, adaptadas de ACI 2002) y el del NCDOT (tabla A1.5.3.6). Antes la a/c iba por
    # encima de la tabla (0,62 a 28 MPa en vez de 0,57): la mezcla salía con menos cemento del debido (#524).
    TABLA_AC = [(14.0, 0.82), (21.0, 0.68), (28.0, 0.57), (35.0, 0.48), (42.0, 0.41)]
    # TMA (mm): volumen de grueso seco y varillado por m³ de concreto con módulo de finura 2,8; baja 0,01 por cada 0,1 de MF
    VOLUMEN_GRUESO = {9.5: 0.46, 12.5: 0.55, 19.0: 0.62, 25.0: 0.67, 37.5: 0.71, 50.0: 0.74, 75.0: 0.78}
    AIRE_ATRAPADO = {9.5: 0.03, 12.5: 0.025, 19.0: 0.02, 25.0: 0.015, 37.5: 0.01, 50.0: 0.005, 75.0: 0.003}
    MODULO_FINURA_SUPUESTO = 2.8
    MASA_VARILLADA_SUPUESTA = 1600.0      # kg/m³; se declara en la respuesta y debe medirse (NTC 92)

    def __init__(
        self,
        fc_MPa: float,
        tamaño_max_agregado_mm: float = 19.0,
        asentamiento_mm: float = 75.0,
        zona_sismica: str = "ALTA",
        capacidad_disipacion: Optional[str] = None,
        muros_carga_hasta_3_pisos: bool = False,
    ):
        self.fc = validar_fc("fc_MPa", fc_MPa)                  # #710: 0 o negativo no se "eleva" al mínimo
        self.tma = tamaño_max_agregado_mm
        self.slump = asentamiento_mm
        self.zona_sismica = zona_sismica
        self.fc_minimo = fc_minimo_nsr10(zona_sismica, capacidad_disipacion, muros_carga_hasta_3_pisos)  # #1008

    def _relacion_ac(self, f: float) -> float:
        """Interpola relación a/c desde tabla ACI para la resistencia f (MPa); se llama con f'cr (#524 F0)."""
        tabla = self.TABLA_AC
        if f <= tabla[0][0]:
            return tabla[0][1]
        if f >= tabla[-1][0]:
            return tabla[-1][1]
        for i in range(len(tabla) - 1):
            fc0, ac0 = tabla[i]
            fc1, ac1 = tabla[i + 1]
            if fc0 <= f <= fc1:
                t = (f - fc0) / (fc1 - fc0)
                return round(ac0 + t * (ac1 - ac0), 3)
        return 0.55

    @staticmethod
    def volumen_arena(agua_kg: float, cemento_kg: float, grueso_kg: float, densidad_grueso: float, aire: float) -> float:
        """m³ de arena que completan 1 m³ de concreto (método del volumen absoluto; cemento de 3,15)."""
        return 1.0 - agua_kg / 1000 - cemento_kg / 3150 - grueso_kg / (densidad_grueso * 1000) - aire

    def calcular(self, densidad_fino: float = 2.65, densidad_grueso: float = 2.70, modulo_finura: Optional[float] = None,
                 masa_varillada_grueso_kgm3: Optional[float] = None) -> dict:
        """Proporciones por m³ (ACI 211.1, volumen absoluto). Lo que no se declare se supone y se dice en `supuestos`."""
        supuestos = []
        if modulo_finura is None:
            modulo_finura = self.MODULO_FINURA_SUPUESTO
            supuestos.append(f"Módulo de finura de la arena {modulo_finura:g}: no se declaró; tómelo de la granulometría.")
        if masa_varillada_grueso_kgm3 is None:
            masa_varillada_grueso_kgm3 = self.MASA_VARILLADA_SUPUESTA
            supuestos.append(f"Masa unitaria seca y varillada de la grava {masa_varillada_grueso_kgm3:g} kg/m³: no se declaró; mídala (NTC 92).")
        for nombre, x in (("densidad_fino", densidad_fino), ("densidad_grueso", densidad_grueso),
                          ("masa_varillada_grueso_kgm3", masa_varillada_grueso_kgm3), ("modulo_finura", modulo_finura)):
            if not math.isfinite(x) or x <= 0:
                raise ValueError(f"{nombre} debe ser un número finito y > 0; se recibió {x!r}")
        if masa_varillada_grueso_kgm3 >= densidad_grueso * 1000:
            raise ValueError(f"La masa varillada de la grava ({masa_varillada_grueso_kgm3:g} kg/m³) debe ser menor que la densidad de sus "
                             f"partículas ({densidad_grueso * 1000:g} kg/m³): entre las piedras quedan vacíos.")
        crit = self.fc_minimo
        fc_min = crit["fc_min_MPa"]
        fc_real = max(self.fc, fc_min)
        if fc_real > self.fc:
            nota_fc = (f"⚠️ fc aumentado de {self.fc} a {fc_real} MPa por NSR-10 {crit['numeral']}: {crit['motivo']}")
        else:
            nota_fc = f"fc_diseño cumple el mínimo NSR-10 {crit['numeral']} ({fc_min:g} MPa): {crit['motivo']}"

        # #1162: la mezcla se calcula, pero sin capacidad declarada en zona baja su conformidad estructural con el
        # mínimo de f'c no se puede afirmar.
        estado_min = estado_minimo_nsr10(fc_real, crit)
        if estado_min == "no_evaluable":
            nota_fc += f" | {NOTA_MINIMO_NO_EVALUABLE} La dosificación es un cálculo, no una conformidad estructural."

        fcr = round(fcr_sin_historial(fc_real), 2)          # C.5.3.2: se dosifica para f'cr, no para f'c (#524 F0)
        ac = self._relacion_ac(fcr)
        if fcr > self.TABLA_AC[-1][0]:
            nota_fc += f" | f'cr {fcr} MPa supera la tabla a/c ({self.TABLA_AC[-1][0]} MPa): a/c en su extremo, ajustar en laboratorio"

        # Contenido de agua (tabla ACI según TMA y slump)
        agua_base = {
            9.5:  {"S1": 207, "S2": 228, "S3": 243},
            12.5: {"S1": 199, "S2": 216, "S3": 228},
            19.0: {"S1": 190, "S2": 205, "S3": 216},
            25.0: {"S1": 179, "S2": 193, "S3": 202},
            37.5: {"S1": 166, "S2": 181, "S3": 190},
            50.0: {"S1": 154, "S2": 169, "S3": 178},
            75.0: {"S1": 130, "S2": 145, "S3": 160},
        }
        slump_key = "S1" if self.slump <= 50 else "S2" if self.slump <= 100 else "S3"
        tma_key = min(agua_base.keys(), key=lambda x: abs(x - self.tma))
        agua_kg = agua_base[tma_key][slump_key]

        cemento_kg = round(agua_kg / ac, 1)
        # #524: antes 0,67 × 2 700 (la densidad de la piedra, no la masa varillada) para cualquier tamaño: 1 809 kg de grava,
        # y arena casi nula o negativa
        b_b0 = self.VOLUMEN_GRUESO[tma_key] - 0.1 * (modulo_finura - 2.8)
        agregado_grueso_kg = round(b_b0 * masa_varillada_grueso_kgm3, 1)
        vol_fino = self.volumen_arena(agua_kg, cemento_kg, agregado_grueso_kg, densidad_grueso, self.AIRE_ATRAPADO[tma_key])
        if vol_fino <= 0:
            raise ValueError("Con estos datos el agua, el cemento y la grava ya llenan el metro cúbico y no queda espacio para la arena: "
                             "revise la densidad y la masa varillada de la grava, el tamaño máximo y el asentamiento.")
        if not 9.0 <= self.tma <= 80.0:
            nota_fc += f" | Tamaño máximo {self.tma:g} mm fuera de las tablas usadas (9,5 a 75 mm): se tomó {tma_key:g} mm"
        if self.slump > 175 or self.slump < 25:
            nota_fc += f" | Asentamiento {self.slump:g} mm fuera de la tabla de agua (25 a 175 mm): requiere mezcla de prueba"
        agregado_fino_kg = round(vol_fino * densidad_fino * 1000, 1)

        return {
            "fc_diseno_MPa": fc_real,
            "fcr_MPa": fcr,
            "zona_sismica": self.zona_sismica,
            "nota_nsr10": nota_fc,
            "criterio_fc_min": crit,
            "estado_minimo_nsr10": estado_min,
            "relacion_a_c": ac,
            "slump_mm": self.slump,
            "tma_mm": self.tma,
            "proporciones_por_m3": {
                "agua_kg":             agua_kg,
                "cemento_kg":          cemento_kg,
                "agregado_fino_kg":    agregado_fino_kg,
                "agregado_grueso_kg":  agregado_grueso_kg,
            },
            "relacion_masa": {
                "cemento": 1.0,
                "fino":    round(agregado_fino_kg / cemento_kg, 2),
                "grueso":  round(agregado_grueso_kg / cemento_kg, 2),
                "agua":    round(agua_kg / cemento_kg, 2),
            },
            "volumen_grueso_varillado_m3": round(b_b0, 3),
            "aire_atrapado_pct": round(self.AIRE_ATRAPADO[tma_key] * 100, 2),
            "supuestos": supuestos,
            "nota_diseno": "Diseño ACI 211.1 simplificado — ajustar con ensayos de laboratorio reales",
        }


# ─── Demo ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    print("=== AGREGADO GRUESO — NTC 174 ===")
    ag = AgregadoGrueso(
        id_muestra="AG-01", origen="Triturado",
        masa_sss_g=2000.0, masa_seca_g=1958.0, masa_sumergida_g=1222.0,
        perdida_LA_pct=28.5
    )
    print(json.dumps(ag.verificar_ntc174("CONCRETO"), ensure_ascii=False, indent=2))

    print("\n=== AGREGADO FINO — NTC 174 ===")
    af = AgregadoFino(
        id_muestra="AF-01",
        masa_sss_g=500.0, masa_seca_g=487.0,
        masa_frasco_agua=670.0, masa_frasco_agua_muestra=984.0,
        modulo_finura=2.75, impurezas_organicas="CLARO"
    )
    print(json.dumps(af.verificar_ntc174(), ensure_ascii=False, indent=2))
    print(f"Clasificación MF: {af.clasificacion_mf()}")

    print("\n=== DISEÑO DE MEZCLA ACI 211.1 ===")
    diseno = DisenoMezclaACI(fc_MPa=21.0, tamaño_max_agregado_mm=19.0,
                              asentamiento_mm=75, zona_sismica="ALTA")
    print(json.dumps(diseno.calcular(), ensure_ascii=False, indent=2))
