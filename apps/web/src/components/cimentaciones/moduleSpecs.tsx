import type { CampoSpec, ModuloSpec } from "@/components/PanelModulos";
import { DibujoMuro, DibujoPilotes, DibujoZapata, m2 } from "@/components/cimentaciones/dibujos";
import { capacidadPilotes, disenarMuro, disenarZapata, type ResultadoMotor, type ValorMuro, type ValorPilotes, type ValorZapata } from "@/lib/cimentaciones-api";
import { cifra, comparar, type Informe } from "@/lib/informe";

type Crudo = Record<string, string>;
const n = (r: Crudo, k: string): number | null => ((r[k] ?? "").trim() === "" ? null : Number(r[k]));

const SI_NO = [{ value: "no", label: "No" }, { value: "si", label: "Sí" }];
const FC = ["21", "24", "28", "35"].map((v) => ({ value: v, label: `${v} MPa` }));
const FY = [{ value: "420", label: "420 MPa (grado 60)" }, { value: "240", label: "240 MPa (grado 40)" }];
const materiales: CampoSpec[] = [
  { key: "fc_mpa", label: "Concreto f'c", type: "select", options: FC, default: "21", seccion: "Materiales" },
  { key: "fy_mpa", label: "Acero fy", type: "select", options: FY, default: "420", seccion: "Materiales" },
];

// Las notas del motor citan su registro interno (#966) y repiten lo que la pantalla ya dice con palabras: se limpian aquí.
const limpiar = (xs: string[], omitir?: RegExp) =>
  xs.filter((x) => !omitir?.test(x)).map((x) => x.replace(/\s*\((?:issue\s*)?#\d+\)/g, "").replace(/\s*\(#\d+[;,]\s*/g, " ("));
const comun = (r: ResultadoMotor<unknown>, omitir?: RegExp) => ({
  advertencias: limpiar(r.advertencias, omitir),
  supuestos: limpiar(r.supuestos),
  norma: r.referencia_normativa,
  aviso: r.aviso_responsabilidad_profesional,
});

// ── Zapata ──────────────────────────────────────────────────────────────────────────────────────────────────────
const conMomento = (r: Crudo) => r.momentos === "si";
const barrasZapata = (t: string) => t.replace(/^(\d+)#(\d+) c\/([\d.,]+) mm$/, "$1 barras #$2 cada $3 mm");

function informeZapata(datos: Record<string, unknown>, e: Record<string, unknown>): Informe {
  const r = datos as unknown as ResultadoMotor<ValorZapata>, v = r.valor;
  return {
    estado: !v.cumple_verificaciones_ejecutadas || v.cumple === false ? "no_cumple" : v.cumple === null ? "sin_verificar" : "cumple",
    falta: v.cumple === null ? "No se revisó el asentamiento: escribe el módulo de balasto del estudio de suelos y recalcula." : undefined,
    titular: `Zapata de ${m2(v.Lx_m)} × ${m2(v.Ly_m)} m, espesor ${cifra(v.h_mm / 10)} cm`,
    cifras: [
      { nombre: "Refuerzo en x (abajo)", valor: barrasZapata(v.barras_x) },
      { nombre: "Refuerzo en y (abajo)", valor: barrasZapata(v.barras_y) },
      { nombre: "Recubrimiento", valor: cifra(v.recubrimiento_mm, "mm") },
      { nombre: "Concreto", valor: cifra(v.volumen_concreto_m3, "m³") },
      { nombre: "Acero de la parrilla", valor: cifra(v.masa_acero_kg, "kg") },
    ],
    dibujo: <DibujoZapata v={v} c1={Number(e.c1_mm)} c2={Number(e.c2_mm)} desplante={Number(e.profundidad_desplante_m)} />,
    verificaciones: v.verificaciones.map((x) => ({ nombre: x.nombre, norma: x.norma, cumple: x.cumple, ...comparar(x.demanda, x.capacidad, x.sentido, x.unidad) })),
    tablas: [],
    ...comun(r, /^Asentamientos NO evaluados/),
  };
}

const ZAPATA: ModuloSpec = {
  id: "zapata",
  label: "Zapata aislada",
  grupo: "Superficial",
  descripcion: "Tamaño, espesor y acero de una zapata concéntrica para una columna de concreto.",
  normaRef: "NSR-10 C.11, C.15 y H.4",
  ejemplo: {
    P_serv: "800", P_u: "1100", momentos: "no", c1_mm: "400", c2_mm: "400", q_adm_kpa: "200", profundidad_desplante_m: "1.5",
    peso_unitario_relleno_kn_m3: "17", ks_kn_m3: "8000", asentamiento_max_mm: "25", fc_mpa: "21", fy_mpa: "420",
  },
  fields: [
    { key: "P_serv", label: "Carga de servicio (kN)", type: "number", seccion: "Cargas de la columna", help: "Sin mayorar" },
    { key: "P_u", label: "Carga última (kN)", type: "number", seccion: "Cargas de la columna", help: "Mayorada, NSR-10 B.2.4" },
    { key: "momentos", label: "¿Llegan momentos?", type: "select", options: SI_NO, default: "no", seccion: "Cargas de la columna" },
    { key: "Mx_serv", label: "Mx de servicio (kN·m)", type: "number", seccion: "Cargas de la columna", visibleSi: conMomento, help: "Excentricidad en y" },
    { key: "My_serv", label: "My de servicio (kN·m)", type: "number", seccion: "Cargas de la columna", visibleSi: conMomento, help: "Excentricidad en x" },
    { key: "Mx_u", label: "Mx último (kN·m)", type: "number", seccion: "Cargas de la columna", visibleSi: conMomento },
    { key: "My_u", label: "My último (kN·m)", type: "number", seccion: "Cargas de la columna", visibleSi: conMomento },
    { key: "c1_mm", label: "Lado de la columna en x (mm)", type: "number", seccion: "Columna" },
    { key: "c2_mm", label: "Lado de la columna en y (mm)", type: "number", seccion: "Columna" },
    { key: "q_adm_kpa", label: "Capacidad admisible (kPa)", type: "number", seccion: "Suelo", help: "Del estudio de suelos. 1 t/m² ≈ 9,81 kPa" },
    { key: "profundidad_desplante_m", label: "Profundidad de desplante (m)", type: "number", seccion: "Suelo" },
    { key: "peso_unitario_relleno_kn_m3", label: "Peso del relleno (kN/m³)", type: "number", seccion: "Suelo" },
    { key: "ks_kn_m3", label: "Módulo de balasto (kN/m³)", type: "number", required: false, seccion: "Suelo", help: "Sin él no se revisa el asentamiento" },
    { key: "asentamiento_max_mm", label: "Asentamiento permitido (mm)", type: "number", default: 25, seccion: "Suelo" },
    ...materiales,
  ],
  transform: (r) => ({
    P_serv: n(r, "P_serv"), P_u: n(r, "P_u"), c1_mm: n(r, "c1_mm"), c2_mm: n(r, "c2_mm"),
    ...(conMomento(r) ? { Mx_serv: n(r, "Mx_serv"), My_serv: n(r, "My_serv"), Mx_u: n(r, "Mx_u"), My_u: n(r, "My_u") } : {}),
    q_adm_kpa: n(r, "q_adm_kpa"), profundidad_desplante_m: n(r, "profundidad_desplante_m"),
    peso_unitario_relleno_kn_m3: n(r, "peso_unitario_relleno_kn_m3"), ks_kn_m3: n(r, "ks_kn_m3"),
    asentamiento_max_mm: n(r, "asentamiento_max_mm"), fc_mpa: n(r, "fc_mpa"), fy_mpa: n(r, "fy_mpa"),
  }),
  validar: (r) => (Number(r.P_u) < Number(r.P_serv) ? "La carga última es menor que la de servicio: revisa si están cambiadas." : null),
  submit: disenarZapata,
  informe: informeZapata,
};

// ── Muro de contención ──────────────────────────────────────────────────────────────────────────────────────────
const conSismo = (r: Crudo) => r.sismo === "si";
const PARTE = { pantalla: "Pantalla", puntera: "Puntera", talon: "Talón", dentellon: "Dentellón" } as const;

function informeMuro(datos: Record<string, unknown>, e: Record<string, unknown>): Informe {
  const r = datos as unknown as ResultadoMotor<ValorMuro>, v = r.valor, g = v.geometria;
  return {
    estado: !v.cumple ? "no_cumple" : v.sismo_revisado ? "cumple" : "sin_verificar",
    falta: v.sismo_revisado ? undefined : "Cumple con cargas estáticas, pero no se revisó con sismo.",
    titular: `Muro con base de ${m2(g.ancho_base_m)} m y zapata de ${cifra(g.espesor_zapata_m * 100)} cm`,
    cifras: [
      { nombre: "Desnivel que contiene", valor: `${m2(g.desnivel_m)} m` },
      { nombre: "Puntera", valor: `${m2(g.puntera_m)} m` },
      { nombre: "Talón", valor: `${m2(g.talon_m)} m` },
      { nombre: "Pantalla arriba", valor: `${cifra(g.espesor_corona_m * 100)} cm` },
      { nombre: "Pantalla abajo", valor: `${cifra(g.espesor_base_m * 100)} cm` },
      ...(g.dentellon_profundidad_m > 0 ? [{ nombre: "Dentellón (ancho × profundidad)", valor: `${cifra(g.dentellon_ancho_m * 100)} × ${cifra(g.dentellon_profundidad_m * 100)} cm` }] : []),
      { nombre: "Concreto por metro", valor: cifra(v.cantidades.concreto_m3_m, "m³") },
      { nombre: "Acero por metro", valor: cifra(v.cantidades.acero_kg_m, "kg") },
      { nombre: "Encofrado por metro", valor: cifra(v.cantidades.encofrado_m2_m, "m²") },
    ],
    dibujo: <DibujoMuro v={v} beta={Number(e.beta_deg ?? 0)} />,
    verificaciones: v.verificaciones.map((x) => ({
      nombre: x.condicion === "sismica" ? `${x.nombre} (con sismo)` : x.nombre, norma: x.norma, cumple: x.cumple, ...comparar(x.valor, x.limite, x.sentido, x.unidad),
    })),
    tablas: [{
      titulo: "Refuerzo",
      cabeza: ["Parte", "Barras", "Cara", "Acero puesto", "Acero necesario"],
      filas: [
        ...v.refuerzo.map((x) => [PARTE[x.elemento], `${x.barra} cada ${cifra(x.separacion_mm)} mm`, x.cara, cifra(x.as_provisto_mm2_m, "mm²/m"), cifra(Math.max(x.as_requerido_mm2_m, x.as_minimo_mm2_m), "mm²/m")]),
        ["Pantalla, horizontal", v.acero_horizontal_pantalla.replace("c/", "cada "), "—", "—", "—"],
        ["Pantalla, vertical del frente", v.acero_vertical_frontal_pantalla.replace("c/", "cada "), "—", "—", "—"],
      ],
    }],
    ...comun(r, /^Sismo NO revisado/),
  };
}

const MURO: ModuloSpec = {
  id: "muro",
  label: "Muro de contención",
  grupo: "Contención",
  descripcion: "Dimensiones y acero de un muro en voladizo: volcamiento, deslizamiento, presión en el suelo y sismo.",
  normaRef: "NSR-10 H.6, B.2.4 y Título C",
  ejemplo: {
    altura_pantalla_m: "3", tipologia: "estandar", gamma_relleno_kn_m3: "18", phi_relleno_deg: "30", beta_deg: "0", sobrecarga_kpa: "10",
    phi_apoyo_deg: "28", c_apoyo_kpa: "0", q_adm_kpa: "150", sismo: "si", a_max_g: "0.15", fc_mpa: "28", fy_mpa: "420",
  },
  fields: [
    { key: "altura_pantalla_m", label: "Altura de la pantalla (m)", type: "number", seccion: "Muro", help: "Desde la zapata hasta la corona, entre 1 y 8 m" },
    { key: "tipologia", label: "Tipo de muro", type: "select", options: [{ value: "estandar", label: "En voladizo" }, { value: "dentellon", label: "En voladizo con dentellón" }], default: "estandar", seccion: "Muro" },
    { key: "gamma_relleno_kn_m3", label: "Peso del relleno (kN/m³)", type: "number", seccion: "Relleno detrás del muro" },
    { key: "phi_relleno_deg", label: "Fricción del relleno φ (°)", type: "number", seccion: "Relleno detrás del muro" },
    { key: "beta_deg", label: "Inclinación del relleno (°)", type: "number", default: 0, seccion: "Relleno detrás del muro", help: "0 = plano" },
    { key: "sobrecarga_kpa", label: "Sobrecarga encima (kPa)", type: "number", seccion: "Relleno detrás del muro", help: "Vehículos o construcciones; 0 si no hay" },
    { key: "phi_apoyo_deg", label: "Fricción del suelo de apoyo φ (°)", type: "number", seccion: "Suelo de apoyo" },
    { key: "c_apoyo_kpa", label: "Adherencia en la base (kPa)", type: "number", default: 0, seccion: "Suelo de apoyo", help: "0 = no se cuenta" },
    { key: "q_adm_kpa", label: "Capacidad admisible (kPa)", type: "number", seccion: "Suelo de apoyo", help: "Del estudio de suelos" },
    { key: "sismo", label: "¿Revisar con sismo?", type: "select", options: SI_NO, default: "si", seccion: "Sismo" },
    { key: "a_max_g", label: "Aceleración máxima del terreno (g)", type: "number", step: 0.01, seccion: "Sismo", visibleSi: conSismo, help: "Del estudio de suelos, entre 0 y 0,6" },
    ...materiales,
  ],
  transform: (r) => ({
    altura_pantalla_m: n(r, "altura_pantalla_m"), tipologia: r.tipologia, gamma_relleno_kn_m3: n(r, "gamma_relleno_kn_m3"), phi_relleno_deg: n(r, "phi_relleno_deg"),
    beta_deg: n(r, "beta_deg"), sobrecarga_kpa: n(r, "sobrecarga_kpa"), phi_apoyo_deg: n(r, "phi_apoyo_deg"), c_apoyo_kpa: n(r, "c_apoyo_kpa"),
    q_adm_kpa: n(r, "q_adm_kpa"), a_max_g: conSismo(r) ? n(r, "a_max_g") : null, fc_mpa: n(r, "fc_mpa"), fy_mpa: n(r, "fy_mpa"),
  }),
  submit: disenarMuro,
  informe: informeMuro,
};

// ── Pilotes ─────────────────────────────────────────────────────────────────────────────────────────────────────
const MAX_ESTRATOS = 4;
const TIPO_SUELO = [
  { value: "no_drenado", label: "Arcilla, con resistencia Su" },
  { value: "granular_spt", label: "Arena, limo o grava, con ensayo SPT" },
  { value: "drenado", label: "Con c' y φ' del estudio" },
];
const SPT = [{ value: "arena", label: "Arena" }, { value: "limo_no_plastico", label: "Limo no plástico" }, { value: "grava", label: "Grava" }];
const NOMBRE_SUELO: Record<string, string> = { no_drenado: "Arcilla", granular_spt: "Granular", drenado: "Suelo drenado", arena: "Arena", limo_no_plastico: "Limo", grava: "Grava" };
const variosPilotes = (r: Crudo) => Number(r.filas) * Number(r.columnas) > 1;

function camposEstrato(i: number): CampoSpec[] {
  const existe = (r: Crudo) => Number(r.estratos) >= i;
  const es = (t: string) => (r: Crudo) => existe(r) && r[`e${i}_tipo`] === t;
  const c = (k: string, label: string, extra: Partial<CampoSpec> = {}): CampoSpec => ({ key: `e${i}_${k}`, label: `${label}, estrato ${i}`, type: "number", seccion: `Estrato ${i}${i === 1 ? " (el de arriba)" : ""}`, visibleSi: existe, ...extra });
  return [
    c("tipo", "Tipo de suelo", { type: "select", options: TIPO_SUELO, default: "no_drenado" }),
    c("espesor", "Espesor (m)"),
    c("gamma", "Peso unitario (kN/m³)"),
    c("gamma_sat", "Peso saturado (kN/m³)", { visibleSi: (r) => existe(r) && (r.nf ?? "").trim() !== "", help: "Para la parte bajo el agua" }),
    c("su", "Su (kPa)", { visibleSi: es("no_drenado") }),
    c("suelo", "Material", { type: "select", options: SPT, default: "arena", visibleSi: es("granular_spt") }),
    c("n60", "N60 del SPT", { visibleSi: es("granular_spt"), help: "Golpes corregidos al 60 % de energía" }),
    c("c", "Cohesión c' (kPa)", { visibleSi: es("drenado") }),
    c("phi", "Fricción φ' (°)", { visibleSi: es("drenado") }),
    c("k", "K del fuste", { visibleSi: es("drenado"), help: "Del estudio de suelos" }),
    c("qp", "Punta última qp (kPa)", { visibleSi: es("drenado"), required: false, help: "Necesaria si la punta queda en este estrato" }),
  ];
}

function estratoDe(r: Crudo, i: number): Record<string, unknown> {
  const v = (k: string) => n(r, `e${i}_${k}`), tipo = r[`e${i}_tipo`];
  const propio = tipo === "no_drenado" ? { su_kpa: v("su") }
    : tipo === "granular_spt" ? { suelo_spt: r[`e${i}_suelo`], n60: v("n60") }
    : { c_kpa: v("c"), phi_deg: v("phi"), k_lateral: v("k"), qp_ult_kpa: v("qp") };
  return { comportamiento: tipo, espesor_m: v("espesor"), gamma_kn_m3: v("gamma"), gamma_sat_kn_m3: v("gamma_sat"), ...propio };
}

const MODO: Record<string, string> = { suma_individuales: "Suma de los pilotes", bloque: "Falla en bloque", eficiencia: "Suma reducida por eficiencia" };
const nombreModo = (k: string) => MODO[k] ?? k.replace(/_/g, " ");

function informePilotes(datos: Record<string, unknown>, e: Record<string, unknown>): Informe {
  const r = datos as unknown as ResultadoMotor<ValorPilotes>, v = r.valor, ind = v.individual;
  const carga = Number(e.reaccion_vertical_kn), num = Number(e.filas) * Number(e.columnas);
  const estratos = (e.estratos as Record<string, unknown>[]).map((s) => ({ nombre: NOMBRE_SUELO[String(s.suelo_spt ?? s.comportamiento)] ?? "Suelo", espesor: Number(s.espesor_m) }));
  return {
    estado: v.estado_verificacion === "no_verificado" ? "sin_verificar" : v.estado_verificacion,
    falta: v.estado_verificacion === "no_verificado" ? "La carga cabe en lo que se pudo calcular, pero falta revisar un modo de falla: lee el aviso." : undefined,
    titular: `${num === 1 ? "El pilote" : `Los ${num} pilotes`} ${num === 1 ? "admite" : "admiten"} ${cifra(v.capacidad_grupo_kn)} kN y ${num === 1 ? "recibe" : "reciben"} ${cifra(carga)} kN`,
    cifras: [
      { nombre: "Uso de la capacidad", valor: cifra(v.razon_demanda_capacidad * 100, "%") },
      { nombre: "Capacidad admisible por pilote", valor: cifra(v.capacidad_pilote_kn, "kN") },
      { nombre: "Manda", valor: nombreModo(v.gobierna) },
      { nombre: "Fricción admisible por pilote", valor: cifra(ind.qs_adm_kn, "kN") },
      { nombre: "Punta admisible por pilote", valor: cifra(ind.qp_adm_kn, "kN") },
      { nombre: "Método de la punta", valor: ind.metodo_punta },
    ],
    dibujo: <DibujoPilotes estratos={estratos} longitud={Number(e.longitud_m)} ancho={Number(e.ancho_m)} columnas={Number(e.columnas)} separacion={Number(e.separacion_m ?? 0)} freatico={e.nivel_freatico_m === null ? null : Number(e.nivel_freatico_m)} />,
    verificaciones: Object.entries(v.modos_adm_kn).map(([k, cap]) => ({ nombre: `Carga del grupo: ${nombreModo(k).toLowerCase()}`, norma: "H.4.4.1", cumple: carga <= cap, ...comparar(carga, cap, "maximo", "kN") })),
    tablas: [{
      titulo: "Fricción última por estrato, un pilote",
      cabeza: ["Estrato", "Suelo", "Fricción última"],
      filas: Object.entries(ind.qs_ult_por_estrato_kn).map(([k, q]) => [String(Number(k) + 1), estratos[Number(k)]?.nombre ?? "—", cifra(q, "kN")]),
    }],
    ...comun(r),
  };
}

const PILOTES: ModuloSpec = {
  id: "pilotes",
  label: "Pilotes",
  grupo: "Profunda",
  descripcion: "Capacidad a compresión de un pilote o de un grupo, con el perfil del estudio de suelos.",
  normaRef: "NSR-10 H.4.4 y H.4.7",
  ejemplo: {
    reaccion_vertical_kn: "2000", combinacion: "cm_cv_normal", tipo: "hincado", seccion: "cuadrada", ancho_m: "0.4", longitud_m: "15", filas: "3", columnas: "3", separacion_m: "1.2",
    eficiencia_grupo: "ninguna", nf: "2", estratos: "1", e1_tipo: "no_drenado", e1_espesor: "30", e1_gamma: "18", e1_gamma_sat: "19", e1_su: "50",
  },
  fields: [
    { key: "reaccion_vertical_kn", label: "Carga de servicio (kN)", type: "number", seccion: "Carga", help: "Compresión sin mayorar que baja de la columna" },
    { key: "combinacion", label: "Combinación", type: "select", options: [{ value: "cm_cv_normal", label: "Muerta + viva normal" }, { value: "cm_cv_maxima", label: "Muerta + viva máxima" }, { value: "cm_cv_sismo", label: "Muerta + viva + sismo" }], default: "cm_cv_normal", seccion: "Carga" },
    { key: "tipo", label: "Construcción", type: "select", options: [{ value: "hincado", label: "Hincado" }, { value: "excavado", label: "Excavado y vaciado" }], default: "hincado", seccion: "Pilotes" },
    { key: "seccion", label: "Sección", type: "select", options: [{ value: "circular", label: "Circular" }, { value: "cuadrada", label: "Cuadrada" }], default: "circular", seccion: "Pilotes" },
    { key: "ancho_m", label: "Diámetro o lado (m)", type: "number", seccion: "Pilotes" },
    { key: "longitud_m", label: "Longitud (m)", type: "number", seccion: "Pilotes" },
    { key: "filas", label: "Filas", type: "number", step: 1, default: 1, seccion: "Pilotes" },
    { key: "columnas", label: "Columnas", type: "number", step: 1, default: 1, seccion: "Pilotes" },
    { key: "separacion_m", label: "Separación entre ejes (m)", type: "number", seccion: "Pilotes", visibleSi: variosPilotes },
    { key: "eficiencia_grupo", label: "Eficiencia del grupo", type: "select", options: [{ value: "converse_labarre", label: "Reducir (Converse-Labarre)" }, { value: "ninguna", label: "No reducir" }], default: "converse_labarre", seccion: "Pilotes", visibleSi: variosPilotes },
    { key: "nf", label: "Profundidad del agua (m)", type: "number", required: false, seccion: "Suelo", help: "Desde la superficie; vacío = sin agua" },
    { key: "estratos", label: "Número de estratos", type: "select", options: ["1", "2", "3", "4"].map((v) => ({ value: v, label: v })), default: "1", seccion: "Suelo" },
    ...Array.from({ length: MAX_ESTRATOS }, (_, i) => camposEstrato(i + 1)).flat(),
  ],
  transform: (r) => ({
    reaccion_vertical_kn: n(r, "reaccion_vertical_kn"), combinacion: r.combinacion, tipo: r.tipo, seccion: r.seccion, ancho_m: n(r, "ancho_m"), longitud_m: n(r, "longitud_m"),
    filas: n(r, "filas"), columnas: n(r, "columnas"), separacion_m: n(r, "separacion_m"),
    eficiencia_grupo: variosPilotes(r) ? r.eficiencia_grupo : "ninguna", nivel_freatico_m: n(r, "nf"),
    estratos: Array.from({ length: Number(r.estratos) }, (_, i) => estratoDe(r, i + 1)),
  }),
  validar: (r) => {
    const total = Array.from({ length: Number(r.estratos) }, (_, i) => Number(r[`e${i + 1}_espesor`])).reduce((a, b) => a + b, 0);
    return total < Number(r.longitud_m) ? `Los estratos suman ${cifra(total)} m y el pilote mide ${cifra(Number(r.longitud_m))} m: agrega el suelo que falta.` : null;
  },
  submit: capacidadPilotes,
  informe: informePilotes,
};

export const CIMENTACIONES_MODULES: ModuloSpec[] = [ZAPATA, MURO, PILOTES];
