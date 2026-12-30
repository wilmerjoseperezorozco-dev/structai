import { expect, test } from "@playwright/test";
import "./entorno";
import type { Diseno } from "../src/lib/edificio-api";
import { memoriaHtml } from "../src/lib/memoria-html";

const diseno = (cumple: boolean | null, demanda: number, avisos: string[]): Diseno => ({
  valor: {
    cumple: false, fallas: [], deriva: { uso_max: 0, cumple }, columnas: [], vigas: [],
    cantidades: { concreto_m3: 1, acero_kg: 1, encofrado_m2: 1, costo_cop: 1, co2_kg: 1, area_construida_m2: 1 },
    memoria: {
      generado: "2026-12-29T00:00:00+00:00", motor: "m", aviso: "a", proyecto: {}, datos_entrada: [], cargas: [], modelacion: [],
      diseno: [{ grupo: "Vigas", cantidad: 1, seccion: "300×500", refuerzo: {},
                 verificaciones: [{ nombre: "Flexión", demanda, capacidad: 1, unidad: "kN", cumple: demanda <= 1, referencia: "C.9" }] }],
      no_verifica: ["x"], advertencias: ["Aviso de la memoria"],
    },
  },
  advertencias: avisos, supuestos: [],
});

test("la memoria impresa no oculta una falla por redondeo ni una deriva sin evaluar (#826)", () => {
  const h = memoriaHtml("E", "B", diseno(null, 1.00001, []), null);
  expect(h).toContain("no evaluada");
  expect(h).not.toContain("0 % del límite");
  expect(h).toMatch(/1,00001 kN/);
  expect(memoriaHtml("E", "B", diseno(false, 2, []), null)).toContain("% del límite");
});

test("la memoria impresa lleva los avisos de la respuesta, sin repetirlos (#1202)", () => {
  const h = memoriaHtml("E", "B", diseno(true, 0.5, ["Aviso de la memoria", "Viento no evaluado"]), null);
  expect(h).toContain("Viento no evaluado");
  expect(h.split("Aviso de la memoria").length).toBe(2);
});
