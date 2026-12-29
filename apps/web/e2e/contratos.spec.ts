import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import "./entorno";
import { campoVisible, construirEnvio } from "../src/components/PanelModulos";
import { AQUAI_MODULES } from "../src/components/aquai/moduleSpecs";
import { CIMENTACIONES_MODULES } from "../src/components/cimentaciones/moduleSpecs";
import { GEOPOT_MODULES } from "../src/components/geopot/moduleSpecs";
import { GERENCIA_MODULES } from "../src/components/gerencia/moduleSpecs";
import { VIAS_MODULES } from "../src/components/vias/moduleSpecs";
import { solicitudDe } from "../src/lib/edificio-api";
import { supabase } from "../src/lib/supabase";

/**
 * Los motores rechazan los campos que no conocen (#1506). Aquí se arma, con el código real de cada panel, lo que la web
 * enviaría en cada opción de cada formulario, y se compara con el contrato del API. No abre páginas ni usa la red.
 */
type Esquema = { $ref?: string; properties?: Record<string, Esquema>; required?: string[]; items?: Esquema; anyOf?: Esquema[]; oneOf?: Esquema[]; allOf?: Esquema[] };
const RAIZ = path.resolve(__dirname, "../../..");
const api = JSON.parse(readFileSync(path.join(RAIZ, "docs/api/openapi.json"), "utf-8"));
const comp: Record<string, Esquema> = api.components.schemas;
const deRef = (e: Esquema): Esquema => (e.$ref ? comp[e.$ref.split("/").pop()!] : e);

/** Campos que sobran o faltan en `v`; en una unión basta con que calce una opción. */
function problemas(v: unknown, esquema: Esquema, ruta = ""): string[] {
  const e = deRef(esquema);
  const opciones = e.anyOf ?? e.oneOf ?? e.allOf;
  if (opciones) {
    const r = opciones.map((o) => problemas(v, o, ruta));
    return r.find((x) => x.length === 0) ?? r.sort((a, b) => a.length - b.length)[0];
  }
  if (Array.isArray(v)) return e.items ? v.flatMap((x, i) => problemas(x, e.items!, `${ruta}[${i}]`)) : [];
  if (v === null || typeof v !== "object" || !e.properties) return [];
  const props = e.properties;
  const o = v as Record<string, unknown>;
  return [
    ...Object.keys(o).filter((k) => !(k in props)).map((k) => `sobra ${ruta}.${k}`),
    ...(e.required ?? []).filter((k) => !(k in o)).map((k) => `falta ${ruta}.${k}`),
    ...Object.keys(o).filter((k) => k in props).flatMap((k) => problemas(o[k], props[k], `${ruta}.${k}`)),
  ];
}

function revisar(ruta: string, cuerpo: unknown): string[] {
  const op = api.paths[ruta]?.post;
  if (!op) return [`la ruta ${ruta} no está en el contrato`];
  return problemas(cuerpo, op.requestBody.content["application/json"].schema).map((p) => `${ruta}: ${p}`);
}

test("los formularios solo envían campos que el API conoce", async () => {
  (supabase.auth as unknown as { getSession: unknown }).getSession = async () => ({ data: { session: null } });

  const envios: { ruta: string; cuerpo: unknown }[] = [];
  const original = globalThis.fetch;
  globalThis.fetch = (async (url: unknown, init?: { body?: string }) => {
    envios.push({ ruta: new URL(String(url)).pathname, cuerpo: JSON.parse(String(init?.body ?? "null")) });
    return new Response("{}", { status: 200, headers: { "content-type": "application/json" } });
  }) as typeof fetch;

  const sinEnvio: string[] = [];
  try {
    for (const mod of [...AQUAI_MODULES, ...GEOPOT_MODULES, ...VIAS_MODULES, ...GERENCIA_MODULES, ...CIMENTACIONES_MODULES] as Parameters<typeof construirEnvio>[0][]) {
      const base: Record<string, string> = {};
      for (const f of mod.fields) base[f.key] = f.default !== undefined ? String(f.default) : f.type === "number" ? "1" : (f.options?.[0]?.value ?? "");
      Object.assign(base, mod.ejemplo ?? {});
      // Los opcionales vacíos también se llenan: si no, un nombre equivocado no se vería.
      for (const f of mod.fields) if (base[f.key] === "" && f.type === "number") base[f.key] = "1";
      const casos = [base, ...mod.fields.flatMap((f) => (f.options ?? []).map((o) => ({ ...base, [f.key]: o.value })))];
      const antes = envios.length;
      for (const caso of casos) {
        let cuerpo: Record<string, unknown>;
        try { cuerpo = construirEnvio(mod, caso); } catch { continue; } // combinación que el propio formulario no deja enviar
        await mod.submit(cuerpo).catch(() => undefined);
      }
      if (envios.length === antes) sinEnvio.push(mod.id);
      expect(mod.fields.some((f) => campoVisible(f, base))).toBe(true);
    }
  } finally {
    globalThis.fetch = original;
  }
  expect(sinEnvio, "módulos que no llegaron a enviar nada").toEqual([]);
  expect(Array.from(new Set(envios.flatMap((e) => revisar(e.ruta, e.cuerpo))))).toEqual([]);
  expect(new Set(envios.map((e) => e.ruta)).size).toBeGreaterThan(45);
});

test("priorización y diseñador de edificios usan los nombres del contrato", async () => {
  const fuente = readFileSync(path.join(__dirname, "../src/lib/priorizacion-api.ts"), "utf-8");
  const campos = (nombre: string) => {
    const cuerpo = fuente.match(new RegExp(`export interface ${nombre} \\{([\\s\\S]*?)\\n\\}`))![1];
    return Array.from(cuerpo.matchAll(/^ {2}(\w+)\??:/gm), (m) => m[1]);
  };
  for (const [ts, py] of [["PriorizacionPedido", "PriorizacionRequest"], ["GrupoVivienda", "GrupoVivienda"], ["ObraGrupo", "ObraGrupo"], ["OpcionIntervencion", "OpcionIntervencion"]]) {
    const props = Object.keys(comp[py].properties!);
    expect(campos(ts).filter((c) => !props.includes(c)), ts).toEqual([]);
  }
  const cuerpo = solicitudDe({
    nombre: "", municipio: "Bogotá", departamento: "", divipola: null, aa: 0.15, av: 0.2, capacidad: "DMO", perfil_suelo: "D", grupo_uso: "I",
    luces_x_m: [5], luces_y_m: [5], pisos: [{ altura_m: 3, columna_mm: 400, viga_b_mm: 300, viga_h_mm: 400 }],
    carga_muerta_kpa: 5, carga_viva_kpa: 1.8, fc_mpa: 21, viento_m_s: 30, losa: "una_x",
  } as unknown as Parameters<typeof solicitudDe>[0]);
  expect(revisar("/orquestador/edificio-3d/diseno", cuerpo)).toEqual([]);
});
