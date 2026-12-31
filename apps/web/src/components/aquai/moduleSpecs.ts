/**
 * AquAI — especificación de los módulos (Res. 0330 de 2017, que reemplazó al RAS 2000)
 * Formularios data-driven: cada módulo declara sus campos una sola vez y
 * `AquAIPanel` los renderiza genéricamente (evita 11 formularios casi
 * idénticos copy-pasteados).
 */
import {
  proyectarPoblacion,
  calcularCaudales,
  calcularHazenWilliams,
  calcularHidrologia,
  calcularManning,
  calcularAriete,
  calcularBombeo,
  calcularPTAP,
  calcularPTAR,
  calcularLagunas,
  calcularTarifa,
  generarReporteSUI,
} from "@/lib/aquai-api";

export type FieldType = "number" | "text" | "select";

export interface FieldOption {
  value: string;
  label: string;
}

export interface FieldSpec {
  key: string;
  label: string;
  type: FieldType;
  options?: FieldOption[];
  default?: number | string;
  step?: number;
  min?: number;
  max?: number;
  required?: boolean; // default true — si es false y queda vacío, se omite del payload
  help?: string;
  /** Resultado de otro módulo que puede llenar este campo (ver PanelModulos). */
  desde?: { modulo: string; resultado: string };
}

export interface ModuleSpec {
  id: string;
  label: string;
  grupo: "Demanda" | "Hidráulica" | "Hidrología" | "Saneamiento" | "Tarifario";
  descripcion: string;
  normaRef: string;
  fields: FieldSpec[];
  submit: (payload: Record<string, unknown>) => Promise<Record<string, unknown>>;
  /** Recompone el payload crudo del formulario antes de enviarlo (para campos agrupados, ej. suscriptores_por_estrato) */
  transform?: (raw: Record<string, string>) => Record<string, unknown>;
}

// ── Opciones de enums compartidas (deben calzar exacto con schemas*.py) ───────

const NIVEL_COMPLEJIDAD: FieldOption[] = [
  { value: "bajo", label: "Bajo" },
  { value: "medio", label: "Medio" },
  { value: "medio_alto", label: "Medio-alto" },
  { value: "alto", label: "Alto" },
];

const ZONA_INCENDIO: FieldOption[] = [
  { value: "unifamiliar", label: "Residencial unifamiliar" },
  { value: "densa_multifamiliar_comercial_industrial", label: "Densa / multifamiliar / comercial / industrial" },
];


const ALTITUD: FieldOption[] = [
  { value: "frio", label: "Más de 2.000 m s. n. m." },
  { value: "templado", label: "De 1.000 a 2.000 m s. n. m." },
  { value: "calido", label: "Menos de 1.000 m s. n. m." },
];

const METODO_POBLACION: FieldOption[] = [
  { value: "geometrico", label: "Geométrico" },
  { value: "aritmetico", label: "Aritmético" },
  { value: "exponencial", label: "Exponencial" },
];

const MATERIAL_TUBERIA: FieldOption[] = [
  { value: "PVC", label: "PVC" },
  { value: "HDPE", label: "HDPE" },
  { value: "concreto", label: "Concreto" },
  { value: "concreto_reforzado", label: "Concreto reforzado" },
  { value: "acero", label: "Acero" },
  { value: "grp", label: "GRP (fibra de vidrio)" },
  { value: "gres", label: "Gres vitrificado" },
];

const MATERIAL_HAZEN: FieldOption[] = [
  { value: "PVC", label: "PVC" },
  { value: "HDPE", label: "HDPE" },
  { value: "ACERO", label: "Acero" },
  { value: "AC", label: "Asbesto-cemento" },
  { value: "CONCRETO", label: "Concreto" },
];

const REGION_IDF: FieldOption[] = [
  { value: "caribe", label: "Caribe" },
  { value: "andina_norte", label: "Andina norte" },
  { value: "andina_sur", label: "Andina sur" },
  { value: "pacifico", label: "Pacífico" },
  { value: "orinoquia", label: "Orinoquía" },
  { value: "amazonia", label: "Amazonía" },
];

const METODO_TC: FieldOption[] = [
  { value: "kirpich", label: "Kirpich" },
  { value: "temez", label: "Témez" },
  { value: "bransby_williams", label: "Bransby-Williams" },
];

const TRAMO_BOMBEO: FieldOption[] = [
  { value: "ramal_por_bomba", label: "Ramal de cada bomba (Q/n)" },
  { value: "colector_comun", label: "Colector común (Q total)" },
];

const TIPO_ALCANTARILLADO: FieldOption[] = [
  { value: "", label: "Sin definir (sin veredicto de diámetro mínimo ni autolimpieza)" },
  { value: "sanitario", label: "Sanitario" },
  { value: "pluvial", label: "Pluvial" },
  { value: "combinado", label: "Combinado" },
];

const TIPO_FLUIDO: FieldOption[] = [
  { value: "agua_potable", label: "Agua potable" },
  { value: "agua_cruda", label: "Agua cruda" },
  { value: "agua_residual", label: "Agua residual" },
];

const COAGULANTE: FieldOption[] = [
  { value: "alumbre", label: "Alumbre (sulfato de aluminio)" },
  { value: "pac", label: "PAC (poli-cloruro de aluminio)" },
  { value: "sulfato_ferrico", label: "Sulfato férrico" },
  { value: "cloruro_ferrico", label: "Cloruro férrico" },
];

const TECNOLOGIA_PTAR: FieldOption[] = [
  { value: "uasb", label: "UASB (reactor anaerobio)" },
  { value: "lodos_activados", label: "Lodos activados" },
  { value: "filtro_percolador", label: "Filtro percolador" },
  { value: "laguna_facultativa", label: "Laguna facultativa" },
];

const CUERPO_RECEPTOR: FieldOption[] = [
  { value: "rio", label: "Río" },
  { value: "quebrada", label: "Quebrada" },
  { value: "lago", label: "Lago o embalse" },
];
// Sin "suelo": la Res. 0631/2015 no aplica a vertimientos al suelo (art. 1, parágrafo); la API responde 422.

const SI_NO: FieldOption[] = [
  { value: "si", label: "Sí" },
  { value: "no", label: "No" },
];

const TIPO_PRESTADOR: FieldOption[] = [
  { value: "grande", label: "Grande (> 5.000 suscriptores)" },
  { value: "pequeno", label: "Pequeño (≤ 5.000 suscriptores)" },
  { value: "rural", label: "Rural (esquema diferencial)" },
];

const SERVICIO: FieldOption[] = [
  { value: "acueducto", label: "Acueducto" },
  { value: "alcantarillado", label: "Alcantarillado" },
  { value: "ambos", label: "Ambos" },
];

// ── Los 11 módulos ─────────────────────────────────────────────────────────

export const AQUAI_MODULES: ModuleSpec[] = [
  {
    id: "poblacion",
    label: "1. Población",
    grupo: "Demanda",
    descripcion: "Proyección de población de diseño por método aritmético, geométrico o exponencial.",
    normaRef: "RAS 2000 Título B.2 (método histórico: Res. 1096/2000 derogada por Res. 0330/2017 Art. 258; no sustenta cumplimiento)",
    submit: proyectarPoblacion,
    fields: [
      { key: "poblacion_censal", label: "Población censal", type: "number", default: 8000 },
      { key: "anio_censo", label: "Año del censo", type: "number", default: 2018 },
      { key: "anio_diseno", label: "Año de diseño", type: "number", default: 2045 },
      { key: "tasa_crecimiento", label: "Tasa de crecimiento anual (decimal)", type: "number", step: 0.001, required: false, help: "Ej. 0.022 = 2.2%. Si se omite, se estima por nivel de complejidad." },
      { key: "nivel_complejidad", label: "Nivel de complejidad", type: "select", options: NIVEL_COMPLEJIDAD, default: "medio_alto" },
      { key: "metodo", label: "Método", type: "select", options: METODO_POBLACION, default: "geometrico" },
    ],
  },
  {
    id: "caudales",
    label: "2. Caudales",
    grupo: "Demanda",
    descripcion: "Dotación neta/bruta y caudales de diseño Qmd, Qmh y contra incendio.",
    normaRef: "Resolución 0330 de 2017 Arts. 43, 44, 47 y 70",
    submit: calcularCaudales,
    fields: [
      { key: "poblacion_diseno", label: "Población de diseño", type: "number", default: 13784 },
      { key: "altura_msnm", label: "Altura s.n.m. de la zona atendida (m)", type: "number", default: 1200, help: "Determina el tope legal de dotación neta (Art. 43, Tabla 1): >2000m → 120 L/hab·día, 1000-2000m → 130, <1000m → 140." },
      { key: "zona_incendio", label: "Tipo de zona (hidrantes)", type: "select", options: ZONA_INCENDIO, default: "unifamiliar", help: "Determina hidrantes simultáneos exigidos para el caudal contra incendio (Art. 70)." },
      { key: "dotacion_manual", label: "Dotación manual (L/hab/día)", type: "number", required: false, help: "Si se provee, omite la tabla normativa (debe sustentarse en datos históricos reales de consumo)." },
      { key: "perdidas_pct", label: "Pérdidas en la red (%)", type: "number", default: 25, max: 25, help: "Tope legal 25% (Art. 44, Parágrafo)." },
      { key: "factor_k1", label: "Factor de día máximo K1", type: "number", step: 0.01, required: false, help: "De la macromedición o justificado (Art. 47). Si lo omite se usa el tope y el resultado es preliminar. Llene los cuatro campos de factores o ninguno." },
      { key: "factor_k2", label: "Factor de hora máxima K2", type: "number", step: 0.01, required: false },
      {
        key: "origen_factores", label: "Origen de K1 y K2", type: "select", required: false, default: "",
        options: [
          { value: "", label: "No los declaro (escenario preliminar)" },
          { value: "macromedicion", label: "Registros de macromedición" },
          { value: "seleccion_justificada", label: "Valor justificado: no hay registros" },
        ],
      },
      { key: "respaldo_factores", label: "Respaldo de K1 y K2", type: "text", required: false, help: "Macromedición: período, cobertura y método. Valor justificado: por qué no hay registros y de dónde sale." },
    ],
  },
  {
    id: "hidraulica",
    label: "3. Hazen-Williams",
    grupo: "Hidráulica",
    descripcion: "Diámetro, velocidad y pérdida de carga en tuberías de conducción/distribución.",
    normaRef: "RAS 2000 Título B.6.4 (método histórico: Res. 1096/2000 derogada por Res. 0330/2017 Art. 258; no sustenta cumplimiento)",
    submit: calcularHazenWilliams,
    fields: [
      { key: "caudal_ls", label: "Caudal de diseño (L/s)", type: "number", default: 32.5 },
      { key: "longitud_m", label: "Longitud del tramo (m)", type: "number", default: 500 },
      { key: "diametro_mm", label: "Diámetro nominal (mm)", type: "number", required: false, help: "Si se omite, el motor calcula el mínimo que cumple." },
      { key: "diametro_interior_mm", label: "Diámetro interior real (mm)", type: "number", required: false, help: "Del fabricante, según material y clase/SDR. Sin él el resultado es preliminar (se usa el nominal como interior)." },
      { key: "cota_inicio_m", label: "Cota piezométrica aguas arriba (m)", type: "number", required: false, help: "Con el mismo cero que la cota de la entrega. Sin ella no se calcula ni se verifica la presión." },
      { key: "cota_nodo_salida_m", label: "Cota de la tubería en la entrega (m)", type: "number", required: false, help: "Sin ella solo se reporta la carga piezométrica; la presión es carga piezométrica menos esta cota." },
      { key: "cota_estatica_m", label: "Nivel sin flujo, p. ej. lámina del tanque (m)", type: "number", required: false, help: "Permite verificar la presión estática máxima de 50 m.c.a. (Res. 0330/2017 Art. 62)." },
      {
        key: "componente", label: "Componente", type: "select", default: "distribucion",
        options: [
          { value: "distribucion", label: "Red de distribución (Art. 61)" },
          { value: "aduccion_conduccion", label: "Aducción o conducción (Art. 56)" },
        ],
      },
      { key: "poblacion_diseno_hab", label: "Población de diseño (hab.)", type: "number", required: false, help: "En distribución fija el mínimo: 10 m.c.a. hasta 12.500 hab., 15 m.c.a. por encima." },
      { key: "presion_minima_mca", label: "Presión mínima del proyecto (m.c.a.)", type: "number", required: false, help: "Opcional; nunca baja el mínimo normativo." },
      { key: "presion_maxima_mca", label: "Presión dinámica máxima del proyecto (m.c.a.)", type: "number", required: false, help: "Criterio propio; no es el límite estático del Art. 62." },
      { key: "material", label: "Material", type: "select", options: MATERIAL_HAZEN, default: "PVC" },
    ],
  },
  {
    id: "hidrologia",
    label: "4. Hidrología",
    grupo: "Hidrología",
    descripcion: "Caudal de diseño por el Método Racional usando curvas IDF regionales.",
    normaRef: "Vigente: Res. 0330/2017 Art. 135 · Método: RAS 2000 Título D.4 (método histórico: Res. 1096/2000 derogada por Res. 0330/2017 Art. 258; no sustenta cumplimiento)",
    submit: calcularHidrologia,
    fields: [
      { key: "area_cuenca_ha", label: "Área de la cuenca (ha)", type: "number", default: 45 },
      { key: "longitud_cauce_m", label: "Longitud del cauce principal (m)", type: "number", default: 850 },
      { key: "pendiente_media", label: "Pendiente media del cauce (m/m)", type: "number", step: 0.001, default: 0.02 },
      { key: "periodo_retorno", label: "Período de retorno (años)", type: "number", default: 25 },
      { key: "coeficiente_escorrentia", label: "Coeficiente de escorrentía C", type: "number", step: 0.01, default: 0.55 },
      { key: "region_idf", label: "Región IDF", type: "select", options: REGION_IDF, default: "caribe" },
      { key: "metodo_tc", label: "Método tiempo de concentración", type: "select", options: METODO_TC, default: "kirpich" },
      {
        key: "acepta_idf_referencial", label: "Curvas IDF ilustrativas", type: "select", default: "false",
        options: [
          { value: "false", label: "No: exijo la curva oficial del IDEAM" },
          { value: "true", label: "Sí: reconozco que son ilustrativas y no dimensionables" },
        ],
        help: "Las curvas IDF embebidas no tienen cita verificable a un estudio IDEAM. Sin este reconocimiento el cálculo se rechaza (método histórico RAS 2000 Título D).",
      },
    ],
  },
  {
    id: "manning",
    label: "5. Manning (alcantarillado)",
    grupo: "Hidráulica",
    descripcion: "Verificación hidráulica a flujo parcial en tuberías de alcantarillado a gravedad.",
    normaRef: "Vigente: Res. 0330/2017 Arts. 140, 141, 142, 148, 149 y 150 · Método: RAS 2000 Título D.3 (método histórico: Res. 1096/2000 derogada por Res. 0330/2017 Art. 258; no sustenta cumplimiento)",
    submit: calcularManning,
    fields: [
      { key: "tipo_sistema", label: "Tipo de red", type: "select", options: TIPO_ALCANTARILLADO, required: false, default: "",
        help: "Fija el diámetro interior mínimo (170 mm en sanitario, 260 mm en pluvial o combinado) y el esfuerzo de autolimpieza." },
      { key: "caudal_diseno_ls", label: "Caudal de diseño (L/s)", type: "number", default: 18 },
      { key: "pendiente_m_m", label: "Pendiente longitudinal (m/m)", type: "number", step: 0.001, default: 0.008 },
      { key: "material", label: "Material", type: "select", options: MATERIAL_TUBERIA, default: "PVC" },
      { key: "diametro_nominal_mm", label: "Diámetro nominal (mm)", type: "number", required: false, help: "Si se omite, el motor selecciona el mínimo." },
      { key: "diametro_interior_mm", label: "Diámetro interior real (mm)", type: "number", required: false, help: "De la ficha técnica del tubo; requiere el nominal. Sin él se estima con un factor por material y el resultado es preliminar." },
      { key: "referencia_diametro_interior", label: "Fuente del diámetro interior", type: "text", required: false, help: "Fabricante, producto, clase/SDR y edición de la ficha." },
      { key: "relacion_tirante_max", label: "Relación tirante máxima d/D", type: "number", step: 0.05, default: 0.75,
        help: "0,75 es un criterio heredado del RAS 2000 D.3.4 (derogado), no norma vigente. Un valor mayor se acepta con advertencia: justifique el límite que aplique." },
    ],
  },
  {
    id: "ariete",
    label: "6. Golpe de ariete",
    grupo: "Hidráulica",
    descripcion: "Sobrepresión transitoria (Joukowski) y riesgo de cavitación ante cierre de válvula.",
    normaRef: "RAS 2000 Título B (método histórico: Res. 1096/2000 derogada por Res. 0330/2017 Art. 258; no sustenta cumplimiento)",
    submit: calcularAriete,
    fields: [
      { key: "caudal_ls", label: "Caudal circulante (L/s)", type: "number", default: 32.5 },
      { key: "diametro_interno_mm", label: "Diámetro interno (mm)", type: "number", default: 200 },
      { key: "longitud_m", label: "Longitud de la línea (m)", type: "number", default: 800 },
      { key: "velocidad_cierre_s", label: "Tiempo de cierre válvula/paro bomba (s)", type: "number", default: 2 },
      { key: "material", label: "Material", type: "select", options: MATERIAL_TUBERIA, default: "PVC" },
      { key: "espesor_pared_mm", label: "Espesor de pared (mm)", type: "number", default: 6 },
      { key: "presion_estatica_m", label: "Presión estática de trabajo (m.c.a.)", type: "number", default: 45 },
      { key: "temperatura_agua_c", label: "Temperatura del agua (°C)", type: "number", default: 20 },
      { key: "altitud_msnm", label: "Altitud del punto de presión mínima (msnm)", type: "number", required: false, help: "Sin ella no se evalúa la cavitación: el límite depende de la presión atmosférica y de vapor." },
    ],
  },
  {
    id: "bombeo",
    label: "7. Estación de bombeo",
    grupo: "Hidráulica",
    descripcion: "TDH, potencia y NPSH disponible para configurar la estación de bombeo.",
    normaRef: "RAS 2000 Título B.8 (método histórico: Res. 1096/2000 derogada por Res. 0330/2017 Art. 258; no sustenta cumplimiento)",
    submit: calcularBombeo,
    fields: [
      { key: "caudal_diseno_ls", label: "Caudal de diseño (L/s)", type: "number", default: 32.5 },
      { key: "altura_geometrica_m", label: "Altura geométrica Hg (m)", type: "number", default: 25 },
      { key: "longitud_succion_m", label: "Longitud línea succión (m)", type: "number", default: 10 },
      { key: "longitud_descarga_m", label: "Longitud línea impulsión (m)", type: "number", default: 600 },
      { key: "diametro_succion_mm", label: "Diámetro succión (mm)", type: "number", default: 200 },
      { key: "diametro_descarga_mm", label: "Diámetro descarga (mm)", type: "number", default: 150 },
      { key: "material_succion", label: "Material succión", type: "select", options: MATERIAL_TUBERIA, default: "HDPE" },
      { key: "material_descarga", label: "Material descarga", type: "select", options: MATERIAL_TUBERIA, default: "HDPE" },
      { key: "n_accesorios_codos", label: "N° codos en la impulsión", type: "number", default: 2 },
      { key: "n_accesorios_valvulas", label: "N° juegos de válvulas en la impulsión", type: "number", default: 2, help: "Cada juego: cheque + compuerta." },
      { key: "suma_k_succion", label: "ΣK de la succión", type: "number", required: false, help: "Entrada, codos, válvula de pie y colador de la succión. Sin él no se evalúa la cavitación." },
      { key: "altitud_msnm", label: "Altitud de la estación (msnm)", type: "number", help: "Fija la presión atmosférica con que se revisa la cavitación: escriba la del sitio." },
      { key: "tipo_fluido", label: "Tipo de fluido", type: "select", options: TIPO_FLUIDO, default: "agua_potable" },
      { key: "eficiencia_bomba_pct", label: "Eficiencia hidráulica bomba (%)", type: "number", default: 75 },
      { key: "eficiencia_motor_pct", label: "Eficiencia motor eléctrico (%)", type: "number", default: 92 },
      { key: "n_bombas_paralelo", label: "N° bombas en paralelo", type: "number", default: 1 },
      { key: "tramo_succion", label: "Tubería de succión dada", type: "select", options: TRAMO_BOMBEO, required: false, help: "Obligatorio con 2 o más bombas." },
      { key: "tramo_descarga", label: "Tubería de impulsión dada", type: "select", options: TRAMO_BOMBEO, required: false, help: "Obligatorio con 2 o más bombas." },
      { key: "npshr_fabricante_m", label: "NPSHr del fabricante (m)", type: "number", required: false, help: "En el punto de operación de la bomba elegida. Sin él no se evalúa la cavitación." },
      { key: "altura_eje_sobre_agua_min_m", label: "Eje de bomba sobre nivel mínimo del agua (m)", type: "number", required: false, help: "Negativo si la bomba está ahogada." },
      { key: "temperatura_agua_c", label: "Temperatura del agua (°C)", type: "number", required: false },
      { key: "margen_npsh_m", label: "Margen NPSH adoptado (m)", type: "number", default: 0, help: "Según la aplicación (ANSI/HI 9.6.1)." },
    ],
  },
  {
    id: "ptap",
    label: "8. PTAP",
    grupo: "Saneamiento",
    descripcion: "Dimensionamiento de planta de potabilización: coagulación, floculación, filtración y desinfección.",
    normaRef: "Res. 0330/2017 Título C · Res. 2115/2007",
    submit: calcularPTAP,
    fields: [
      { key: "caudal_diseno_ls", label: "Caudal de diseño Qmd (L/s)", type: "number", desde: { modulo: "caudales", resultado: "Qmd_ls" } },
      { key: "turbidez_cruda_ntu", label: "Turbidez agua cruda (NTU)", type: "number", default: 80 },
      { key: "color_crudo_uc", label: "Color aparente agua cruda (UC)", type: "number", default: 15 },
      { key: "ph_crudo", label: "pH agua cruda", type: "number", step: 0.1, default: 7 },
      { key: "temperatura_c", label: "Temperatura media del agua (°C)", type: "number", default: 27 },
      { key: "coagulante", label: "Coagulante", type: "select", options: COAGULANTE, default: "alumbre" },
      { key: "nivel_complejidad", label: "Nivel de complejidad", type: "select", options: NIVEL_COMPLEJIDAD, default: "medio_alto" },
    ],
  },
  {
    id: "ptar",
    label: "9. PTAR",
    grupo: "Saneamiento",
    descripcion: "Dimensionamiento de planta de tratamiento de aguas residuales y balance de lodos.",
    normaRef: "Res. 0330/2017 arts. 166-199 · Res. 0631/2015 art. 8",
    submit: calcularPTAR,
    fields: [
      { key: "poblacion_diseno", label: "Población de diseño", type: "number", default: 13784 },
      { key: "caudal_acueducto_ls", label: "Caudal acueducto Qmd (L/s)", type: "number", desde: { modulo: "caudales", resultado: "Qmd_ls" } },
      { key: "factor_retorno", label: "Factor de retorno", type: "number", step: 0.01, default: 0.8 },
      { key: "dbo5_cruda_mg_l", label: "DBO₅ cruda (mg/L)", type: "number", required: false, help: "Si se omite, se estima per cápita." },
      { key: "sst_crudo_mg_l", label: "SST crudo (mg/L)", type: "number", required: false },
      { key: "tecnologia", label: "Tecnología", type: "select", options: TECNOLOGIA_PTAR, default: "uasb" },
      { key: "nivel_complejidad", label: "Nivel de complejidad", type: "select", options: NIVEL_COMPLEJIDAD, default: "medio_alto" },
      { key: "tipo_cuerpo_receptor", label: "Cuerpo receptor", type: "select", options: CUERPO_RECEPTOR, default: "rio" },
      { key: "temperatura_agua_c", label: "Temperatura del agua residual (°C)", type: "number", default: 25, required: false, help: "Obligatoria para UASB (tabla 31) y laguna." },
      { key: "profundidad_laguna_m", label: "Profundidad laguna facultativa (m)", type: "number", step: 0.1, required: false, help: "Obligatoria para laguna: 1,5 a 2,5 m (art. 199)." },
      { key: "factor_pico", label: "Factor pico Qmax/Qmed", type: "number", step: 0.1, required: false, help: "Si se da, se verifica la velocidad del UASB a caudal máximo." },
      { key: "eficiencia_requerida_dbo_pct", label: "Eficiencia mínima remoción DBO (%)", type: "number", required: false, help: "Si se omite, se calcula desde la Res. 0631/2015." },
    ],
  },
  {
    id: "lagunas",
    label: "9b. Lagunas de estabilización",
    grupo: "Saneamiento",
    descripcion: "Sistema lagunar en serie (anaerobia, facultativa y maduración) con el número y tamaño de lagunas de maduración de área mínima, balance de lodos y verificación de vertimiento.",
    normaRef: "Res. 0330/2017 arts. 198-202 y 218 · Res. 0631/2015 art. 8",
    submit: calcularLagunas,
    fields: [
      { key: "caudal_medio_m3_dia", label: "Caudal medio (m³/día)", type: "number", default: 2765 },
      { key: "poblacion_equivalente", label: "Población equivalente", type: "number", default: 13784 },
      { key: "dbo5_afluente_mg_l", label: "DBO₅ afluente (mg/L)", type: "number", default: 250 },
      { key: "coliformes_afluente_nmp_100ml", label: "Coliformes fecales afluente (NMP/100 mL)", type: "number", default: 10000000 },
      { key: "coliformes_objetivo_nmp_100ml", label: "Coliformes objetivo (NMP/100 mL)", type: "number", default: 1000, help: "Lo fija la autoridad ambiental o el reúso." },
      { key: "temperatura_agua_c", label: "Temperatura del agua, mes más frío (°C)", type: "number", default: 25 },
      { key: "incluir_anaerobia", label: "Incluir laguna anaerobia", type: "select", options: SI_NO, default: "si" },
      { key: "profundidad_anaerobia_m", label: "Profundidad anaerobia (m)", type: "number", step: 0.1, default: 3, required: false, help: "2,5 a 5 m (art. 198)." },
      { key: "profundidad_facultativa_m", label: "Profundidad facultativa (m)", type: "number", step: 0.1, default: 1.5, help: "1,5 a 2,5 m (art. 199)." },
      { key: "profundidad_maduracion_m", label: "Profundidad maduración (m)", type: "number", step: 0.05, default: 1, help: "0,9 a 1 m (art. 200)." },
      { key: "borde_libre_m", label: "Borde libre (m)", type: "number", step: 0.05, default: 0.4, help: "0,3 a 0,5 m; 0,51 a 0,8 m con alta turbulencia (art. 201)." },
      { key: "alta_turbulencia_atmosferica", label: "Alta turbulencia atmosférica", type: "select", options: SI_NO, default: "no" },
      { key: "tasa_acumulacion_lodos_m3_hab_ano", label: "Acumulación de lodos (m³/hab·año)", type: "number", step: 0.01, default: 0.04, help: "Mara (2003): 0,04 en lagunas anaerobias." },
      { key: "area_disponible_m2", label: "Espejo de agua disponible (m²)", type: "number", required: false, help: "Si se omite, no se restringe el área." },
      { key: "cuerpo_receptor", label: "Cuerpo receptor", type: "select", options: CUERPO_RECEPTOR, default: "rio" },
    ],
  },
  {
    id: "tarifas",
    label: "10. Tarifas CRA",
    grupo: "Tarifario",
    descripcion: "Cargo fijo y cargo por consumo por estrato según metodología tarifaria CRA.",
    normaRef: "CRA 688/2014 · CRA 825/2017 · CRA 750/2016 · Ley 1450/2011, art. 125",
    submit: calcularTarifa,
    fields: [
      { key: "tipo_prestador", label: "Tipo de prestador", type: "select", options: TIPO_PRESTADOR, default: "pequeno" },
      { key: "clima", label: "Altitud del municipio", type: "select", options: ALTITUD, default: "calido", help: "Define el consumo básico: 11, 13 o 16 m³ al mes" },
      { key: "servicio", label: "Servicio", type: "select", options: SERVICIO, default: "acueducto" },
      { key: "costo_medio_inversion_cmi", label: "CMI — costo medio inversión ($/m³)", type: "number", default: 1800 },
      { key: "costo_medio_operacion_cmo", label: "CMO — costo medio operación ($/m³)", type: "number", default: 900 },
      { key: "costo_medio_tasas_cmt", label: "CMT — tasas ambientales ($/m³ facturado)", type: "number", default: 0 },
      {
        key: "base_costos", label: "CMI y CMO están por", type: "select", default: "m3_producido",
        options: [{ value: "m3_producido", label: "m³ producido" }, { value: "m3_facturado", label: "m³ facturado" }],
        help: "Si ya están por m³ facturado, las pérdidas no se suman otra vez",
      },
      { key: "costo_medio_administracion_cma", label: "CMA — costo medio admin. ($/suscriptor/mes)", type: "number", default: 4500 },
      { key: "consumo_medio_facturado_m3", label: "Consumo medio facturado (m³/mes)", type: "number", default: 15 },
      { key: "factor_perdidas", label: "Factor de pérdidas (IANC)", type: "number", step: 0.01, default: 0.25 },
      { key: "anio_calculo", label: "Año de cálculo", type: "number", default: 2026 },
    ],
  },
  {
    id: "sui",
    label: "11. Reporte SUI",
    grupo: "Tarifario",
    descripcion: "Estructura de indicadores lista para el portal SUI: IANC, IRCA y alertas regulatorias.",
    normaRef: "Res. CRA · Res. 2115/2007",
    submit: generarReporteSUI,
    fields: [
      { key: "municipio", label: "Municipio", type: "text", default: "Tubará" },
      { key: "departamento", label: "Departamento", type: "text", default: "Atlántico" },
      { key: "nit_prestador", label: "NIT del prestador", type: "text", default: "" },
      { key: "periodo", label: "Período (YYYY-MM)", type: "text", default: "2026-06" },
      { key: "servicio", label: "Servicio", type: "select", options: SERVICIO, default: "acueducto" },
      { key: "suscriptores_totales", label: "Suscriptores totales", type: "number", default: 3200 },
      { key: "estrato_1", label: "Suscriptores estrato 1", type: "number", default: 900 },
      { key: "estrato_2", label: "Suscriptores estrato 2", type: "number", default: 1400 },
      { key: "estrato_3", label: "Suscriptores estrato 3", type: "number", default: 700 },
      { key: "estrato_4", label: "Suscriptores estrato 4", type: "number", default: 150 },
      { key: "estrato_5", label: "Suscriptores estrato 5", type: "number", default: 30 },
      { key: "estrato_6", label: "Suscriptores estrato 6", type: "number", default: 20 },
      { key: "comercial", label: "Suscriptores comerciales", type: "number", default: 0 },
      { key: "industrial", label: "Suscriptores industriales", type: "number", default: 0 },
      { key: "oficial", label: "Suscriptores oficiales", type: "number", default: 0 },
      { key: "volumen_producido_m3", label: "Volumen producido en el período (m³)", type: "number", default: 42000 },
      { key: "volumen_facturado_m3", label: "Volumen facturado (m³)", type: "number", default: 31500 },
      { key: "recaudo_total_cop", label: "Recaudo total (COP)", type: "number", default: 45000000 },
      { key: "irca_promedio", label: "IRCA promedio (0–100)", type: "number", required: false },
      { key: "muestras_tomadas", label: "Muestras tomadas", type: "number", required: false },
      { key: "muestras_no_conformes", label: "Muestras no conformes", type: "number", required: false },
      { key: "tarifa_cargo_fijo_estrato3", label: "Tarifa cargo fijo estrato 3 ($/mes)", type: "number", default: 8500 },
      { key: "tarifa_cargo_consumo_basico_estrato3", label: "Tarifa cargo consumo básico estrato 3 ($/m³)", type: "number", default: 3200 },
    ],
    transform: (raw) => {
      const suscriptores_por_estrato: Record<string, number> = {
        "1": Number(raw.estrato_1 || 0),
        "2": Number(raw.estrato_2 || 0),
        "3": Number(raw.estrato_3 || 0),
        "4": Number(raw.estrato_4 || 0),
        "5": Number(raw.estrato_5 || 0),
        "6": Number(raw.estrato_6 || 0),
        comercial: Number(raw.comercial || 0),
        industrial: Number(raw.industrial || 0),
        oficial: Number(raw.oficial || 0),
      };
      const { estrato_1, estrato_2, estrato_3, estrato_4, estrato_5, estrato_6, comercial, industrial, oficial, ...rest } = raw;
      void estrato_1; void estrato_2; void estrato_3; void estrato_4; void estrato_5; void estrato_6; void comercial; void industrial; void oficial;
      return { ...rest, suscriptores_por_estrato };
    },
  },
];
