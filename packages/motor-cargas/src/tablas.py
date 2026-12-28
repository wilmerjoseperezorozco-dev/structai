"""Parámetros de las tablas de cargas de la NSR-10, Título B, capítulos B.3 y B.4 (#444).

Son números con su referencia, no texto de la norma. Se leyeron del PDF oficial (Decreto 926 de 2010) y la prueba
tests/test_transcripcion_pdf.py los coteja contra ese PDF cuando está en la máquina (se salta en CI).

Se excluyen a propósito los ítems de asbesto-cemento de la Tabla B.3.4.1-4: la Ley 1968 de 2019 prohíbe el asbesto
en Colombia. Un fibrocemento sin asbesto se declara con su peso y su fuente (ElementoDeclarado).

Convenciones:
  - Elementos horizontales y verticales: (valor, por_mm). Si por_mm es True, el valor es kN/m² por cada mm de
    espesor y el espesor es obligatorio; si es False, el valor ya es kN/m².
  - Muros de la Tabla B.3.4.2-4: kN/m² de superficie vertical por espesor nominal en mm; solo se aceptan los
    espesores tabulados (sin interpolar ni extrapolar).
"""
from __future__ import annotations

G_M_S2 = 9.8   # B.3.2: densidad de masa (kg/m³) × 9,8 m/s² = peso (N/m³)

# Tabla B.3.2-1 (densidad de masa, kg/m³). Subconjunto de uso estructural frecuente.
DENSIDAD_KG_M3: dict[str, float] = {
    "concreto_reforzado": 2400, "concreto_simple": 2300, "acero": 7800, "aluminio": 2700,
    "mortero_pega_mamposteria": 2100, "mortero_inyeccion_mamposteria": 2250,
    "mamposteria_concreto": 2150, "mamposteria_ladrillo_macizo": 1850, "mamposteria_piedra": 2200,
    "baldosa_ceramica": 2400, "arena_limpia_seca": 1440, "arena_seca_rio": 1700, "grava_seca": 1660,
    "vidrio": 2600, "madera_laminada": 600, "yeso_tableros_muros": 800,
}

# Elementos no estructurales horizontales, kN/m² de área en planta (Tablas B.3.4.1-1 a B.3.4.1-4).
_CIELO_RASO = {
    "canales_suspendidas_acero": (0.10, False), "ductos_mecanicos": (0.20, False),
    "entramado_metalico_afinado_cemento": (0.70, False), "entramado_metalico_afinado_yeso": (0.50, False),
    "fibras_acusticas": (0.10, False), "panete_yeso_o_concreto": (0.25, False),
    "panete_entramado_madera": (0.80, False), "tableros_yeso": (0.0080, True), "suspension_madera": (0.15, False),
}
_RELLENO = {
    "arena": (0.0150, True), "concreto_escoria": (0.0200, True), "concreto_piedra": (0.0250, True),
    "concreto_ligero": (0.0150, True),
}
_PISO = {
    "acabado_concreto": (0.0200, True), "afinado_25mm_sobre_concreto": (1.50, False),
    "baldosa_ceramica_20mm_mortero_12mm": (0.80, False), "baldosa_ceramica_20mm_mortero_25mm": (1.10, False),
    "baldosa_mortero_25mm": (1.10, False), "bloque_asfalto_50mm_mortero_12mm": (1.50, False),
    "bloque_madera_75mm_sin_relleno": (0.50, False), "bloque_madera_75mm_mortero_12mm": (0.80, False),
    "durmientes_madera_20mm": (0.15, False), "madera_densa_25mm": (0.20, False),
    "marmol_y_mortero_sobre_concreto": (1.60, False), "asfaltico_o_linoleo_6mm": (0.05, False),
    "pizarra": (0.030, True), "terrazzo_25mm_concreto_50mm": (1.50, False),
    "terrazzo_40mm_sobre_losa": (0.90, False), "terrazzo_25mm_sobre_afinado": (1.50, False),
}
_CUBIERTA = {
    "cobre_o_laton": (0.05, False), "aislante_fibra_vidrio": (0.0020, True), "aislante_tableros_fibra": (0.0030, True),
    "aislante_perlita": (0.0015, True), "aislante_poliestireno": (0.0005, True),
    "aislante_poliuretano": (0.0010, True), "entablado_madera": (0.0060, True), "laminas_yeso_12mm": (0.10, False),
    "madera_laminada": (0.0100, True), "membrana_bituminosa_grava": (0.25, False),
    "membrana_bituminosa_lisa": (0.10, False), "membrana_liquida": (0.05, False),
    "tela_asfaltica_una_capa": (0.03, False), "marquesina_metalica_vidrio_10mm": (0.40, False),
    "tableros_fibra_12mm": (0.05, False), "tableros_madera_50mm": (0.25, False),
    "tableros_madera_75mm": (0.40, False), "tablero_metalico_calibre_20": (0.08, False),
    "tablero_metalico_calibre_18": (0.08, False), "tablillas_asfalto": (0.10, False),
    "tablillas_madera": (0.15, False), "teja_arcilla_con_mortero": (0.80, False),
}

ELEMENTOS_HORIZONTALES: dict[str, tuple[float, bool, str]] = {
    **{f"cielo_raso.{k}": (*v, "NSR-10 Tabla B.3.4.1-1") for k, v in _CIELO_RASO.items()},
    **{f"relleno.{k}": (*v, "NSR-10 Tabla B.3.4.1-2") for k, v in _RELLENO.items()},
    **{f"piso.{k}": (*v, "NSR-10 Tabla B.3.4.1-3") for k, v in _PISO.items()},
    **{f"cubierta.{k}": (*v, "NSR-10 Tabla B.3.4.1-4") for k, v in _CUBIERTA.items()},
}

# Elementos no estructurales verticales, kN/m² de superficie vertical (Tablas B.3.4.2-1, -2, -3 y -5).
_RECUBRIMIENTO = {
    "baldosin_cemento": (0.80, False), "entablado_madera": (0.0060, True), "madera_laminada": (0.0100, True),
    "aislante_poliestireno": (0.0005, True), "aislante_poliuretano": (0.0010, True),
    "aislante_fibra_o_acrilico": (0.0020, True), "aislante_perlita": (0.0015, True),
    "aislante_tableros_fibra": (0.0030, True), "tableros_fibra_12mm": (0.05, False),
    "tableros_yeso_12mm": (0.10, False),
}
_PARTICION = {
    "movil_acero_altura_parcial": (0.50, False), "movil_acero_altura_total": (0.20, False),
    "poste_madera_o_acero_yeso_12mm_cada_lado": (0.90, False), "poste_madera_50x100_sin_panetar": (0.30, False),
    "poste_madera_50x100_panete_un_lado": (0.60, False), "poste_madera_50x100_panete_ambos_lados": (2.00, False),
}
_ENCHAPE = {
    "ceramico": (0.015, True), "arenisca": (0.013, True), "caliza": (0.015, True), "granito": (0.017, True),
}
_VENTANA = {"muro_cortina_vidrio": (0.50, False), "vidrio_entramado_marco": (0.45, False)}

ELEMENTOS_VERTICALES: dict[str, tuple[float, bool, str]] = {
    **{f"recubrimiento.{k}": (*v, "NSR-10 Tabla B.3.4.2-1") for k, v in _RECUBRIMIENTO.items()},
    **{f"particion.{k}": (*v, "NSR-10 Tabla B.3.4.2-2") for k, v in _PARTICION.items()},
    **{f"enchape.{k}": (*v, "NSR-10 Tabla B.3.4.2-3") for k, v in _ENCHAPE.items()},
    **{f"ventana.{k}": (*v, "NSR-10 Tabla B.3.4.2-5") for k, v in _VENTANA.items()},
    "muro.panel_yeso_15mm_aislado_entablado_10mm": (1.00, False, "NSR-10 Tabla B.3.4.2-4"),
    "muro.panel_enchape_ladrillo": (2.50, False, "NSR-10 Tabla B.3.4.2-4"),
}

# Tabla B.3.4.2-4: muros de mampostería, kN/m² de superficie vertical por espesor nominal (mm).
MUROS_POR_ESPESOR: dict[str, dict[int, float]] = {
    "muro.bloque_arcilla_panetado_ambas_caras": {100: 1.80, 150: 2.50, 200: 3.10, 250: 3.80, 300: 4.40},
    "muro.bloque_arcilla_sin_panetar": {100: 1.30, 150: 2.00, 200: 2.60, 250: 3.30, 300: 3.90},
    "muro.bloque_concreto_sin_relleno": {100: 1.40, 150: 1.45, 200: 1.90, 250: 2.25, 300: 2.60},
    "muro.bloque_concreto_relleno_cada_1_2m": {150: 1.70, 200: 2.25, 250: 2.70, 300: 3.15},
    "muro.bloque_concreto_relleno_cada_1_0m": {150: 1.80, 200: 2.30, 250: 2.80, 300: 3.30},
    "muro.bloque_concreto_relleno_cada_0_8m": {150: 1.80, 200: 2.40, 250: 3.00, 300: 3.45},
    "muro.bloque_concreto_relleno_cada_0_6m": {150: 2.00, 200: 2.60, 250: 3.20, 300: 3.75},
    "muro.bloque_concreto_relleno_cada_0_4m": {150: 2.20, 200: 2.90, 250: 3.60, 300: 4.30},
    "muro.bloque_concreto_celdas_llenas": {150: 3.00, 200: 4.00, 250: 5.00, 300: 6.10},
    "muro.maciza_arcilla_sin_panetar": {100: 1.90, 150: 2.90, 200: 3.80, 250: 4.70, 300: 5.50},
    "muro.maciza_concreto_sin_panetar": {100: 2.00, 150: 3.10, 200: 4.20, 250: 5.30, 300: 6.40},
}
REF_MUROS = "NSR-10 Tabla B.3.4.2-4"

# Tabla B.3.4.3-1: mínimos alternativos (kN/m² en planta): (fachada y particiones, afinado de piso y cubierta).
# Solo con altura entre pisos terminados menor de 3 m (B.3.4.3).
MINIMOS_ALTERNATIVOS: dict[str, tuple[float, float]] = {
    "reunion.salon_menos_100_personas_sin_escenario": (1.0, 1.8),
    "oficinas.particiones_moviles_altura_total": (1.0, 1.8),
    "oficinas.particiones_fijas_mamposteria": (2.0, 1.8),
    "educativos.salones_clase": (2.0, 1.5),
    "fabricas.industrias_livianas": (0.8, 1.6),
    "institucional.internados": (2.0, 1.6),
    "institucional.prisiones_y_centros_detencion": (2.5, 1.8),
    "institucional.guarderias": (2.0, 1.6),
    "comercio.exhibicion_y_venta": (1.5, 1.4),
    "residencial.fachada_particiones_mamposteria": (3.0, 1.6),
    "residencial.fachada_particiones_livianas": (2.0, 1.4),
    "almacenamiento.materiales_livianos": (1.5, 1.5),
    "garajes.vehiculos_hasta_2000kg": (0.2, 1.0),
}
ALTURA_MAX_MINIMOS_M = 3.0   # B.3.4.3: "menores a 3 m"

# Tabla B.4.2.1-1: carga viva mínima uniformemente distribuida (kN/m² en planta).
CARGA_VIVA: dict[str, float] = {
    "reunion.balcones": 5.0, "reunion.corredores_escaleras": 5.0, "reunion.silleteria_fija": 3.0,
    "reunion.gimnasios": 5.0, "reunion.vestibulos": 5.0, "reunion.silleteria_movil": 5.0,
    "reunion.areas_recreativas": 5.0, "reunion.plataformas": 5.0, "reunion.escenarios": 7.5,
    "oficinas.corredores_escaleras": 3.0, "oficinas.oficinas": 2.0, "oficinas.restaurantes": 5.0,
    "educativos.salones_clase": 2.0, "educativos.corredores_escaleras": 5.0,
    "educativos.bibliotecas_salones_lectura": 2.0, "educativos.bibliotecas_estanterias": 7.0,
    "fabricas.industrias_livianas": 5.0, "fabricas.industrias_pesadas": 10.0,
    "institucional.cirugia_laboratorios": 4.0, "institucional.cuartos_privados": 2.0,
    "institucional.corredores_escaleras": 5.0,
    "comercio.minorista": 5.0, "comercio.mayorista": 6.0,
    "residencial.balcones": 5.0, "residencial.cuartos_privados_y_corredores": 1.8, "residencial.escaleras": 3.0,
    "almacenamiento.liviano": 6.0, "almacenamiento.pesado": 12.0,
    "garajes.automoviles_pasajeros": 2.5, "garajes.vehiculos_carga_hasta_2000kg": 5.0,
    "coliseos_estadios.graderias": 5.0, "coliseos_estadios.escaleras": 5.0,
}

# Tabla B.4.2.1-2: carga viva mínima en cubiertas (kN/m² en planta). None = la mayor del resto de la edificación
# (Nota 1 de la tabla).
CUBIERTA_VIVA: dict[str, float | None] = {
    "azotea_o_terraza": None,
    "jardin_o_reuniones": 5.00,
    "inclinada_mas_15_grados_liviana": 0.35,
    "inclinada_hasta_15_grados_liviana": 0.50,
}
# Cubiertas a las que se aplica la Nota 1 (no menor que la mayor viva usada en el resto de la edificación).
CUBIERTA_CON_NOTA_1 = frozenset({"azotea_o_terraza", "jardin_o_reuniones"})

# B.4.5.1: reducción por área de influencia.
REDUCCION_AREA_MIN_M2 = 35.0
REDUCCION_L_MIN = 1.80      # la carga viva debe ser superior a 1,80 kN/m²
REDUCCION_L_MAX = 3.00      # e inferior a 3,00 kN/m²
TOPE_UN_PISO = 0.50
TOPE_VARIOS_PISOS = 0.40
PISOS_MIN_REDUCCION_POR_PISOS = 5   # B.4.5.2: edificios de cinco pisos o más
