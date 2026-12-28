import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, iniciarSesionFalsa, test } from "./soporte";

/** «Guardar en Proyectos» de los paneles: lo guardado aparece en Proyectos. Antes la página solo leía los APU. */
const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" };
const fila = (id: string, nombre: string, modulo: string, creado: string) => ({
  id, nombre_proyecto: nombre, notas: { modulo }, created_at: creado, entradas: { error_cierre_mm: 5 }, resultados: { cumple: true, error_permitido_mm: 19 },
});

async function simular(page: import("@playwright/test").Page, tablas: Record<string, unknown[]>, falla?: string) {
  const borrados: string[] = [];
  await page.route("**/rest/v1/**", async (r) => {
    const req = r.request(), tabla = new URL(req.url()).pathname.split("/").pop()!;
    if (req.method() === "OPTIONS") return r.fulfill({ status: 204, headers: cors });
    if (tabla === falla) return r.fulfill({ status: 500, headers: cors, json: { message: "caída" } });
    if (req.method() === "DELETE") {
      borrados.push(`${tabla} ${new URL(req.url()).searchParams.get("id")}`);
      return r.fulfill({ headers: cors, json: [{ id: "v1" }] });
    }
    if (req.method() === "POST") {
      (tablas[tabla] ??= []).push({ id: "nuevo", created_at: "2026-12-23T12:00:00Z", ...(req.postDataJSON() as object) });
      return r.fulfill({ status: 201, headers: cors, json: [] });
    }
    return r.fulfill({ headers: cors, json: tablas[tabla] ?? [] });
  });
  return borrados;
}

test.beforeEach(async ({ page }) => {
  await iniciarSesionFalsa(page);
});

test("un cálculo guardado en un panel aparece en Proyectos", async ({ page, backend }) => {
  await simular(page, {});
  backend.ruta("POST /vias/topografia/cierre", () => ({ json: { cumple: true, error_permitido_mm: 19 } }));
  await page.goto("/vias");
  await page.getByRole("button", { name: "Cierre de nivelación", exact: true }).click();
  await page.getByRole("button", { name: "Calcular" }).click();
  await page.getByLabel("Nombre del proyecto").fill("Vía La Playa");
  await page.getByRole("button", { name: "Guardar en Proyectos" }).click();
  await page.getByRole("link", { name: "Verlo en Proyectos" }).click();
  const proyecto = page.getByRole("region", { name: "Vía La Playa" });
  await expect(proyecto).toBeVisible({ timeout: 30_000 });
  await proyecto.getByText("Cierre de nivelación").click();
  await expect(proyecto.getByText("Error permitido (mm)")).toBeVisible();
});

test("una zapata guardada se abre con su dibujo y su memoria; una incompleta lista los campos", async ({ page }) => {
  const c = JSON.parse(readFileSync(join(__dirname, "datos", "cimentaciones.json"), "utf-8")).zapata;
  const base = { created_at: "2026-12-02T00:00:00Z", entradas: c.solicitud };
  await simular(page, { geopot_proyectos: [
    { ...base, id: "z1", nombre_proyecto: "Casa", notas: { modulo: "zapata", datos: [{ etiqueta: "Capacidad admisible (kPa)", valor: "200" }] }, resultados: c.respuesta },
    { ...base, id: "z2", nombre_proyecto: "Vieja", notas: { modulo: "zapata" }, resultados: { cumple: true } },
  ] });
  await page.goto("/proyectos");
  const casa = page.getByRole("region", { name: "Casa" }), vieja = page.getByRole("region", { name: "Vieja" });
  await casa.locator("summary").first().click({ timeout: 30_000 });
  await expect(casa.getByText("Zapata de 2,20 × 2,20 m, espesor 45 cm")).toBeVisible();
  await expect(casa.locator("svg[role=img]")).toBeVisible();
  await casa.getByRole("button", { name: "Imprimir memoria" }).click();
  await expect(page.locator("#memoria-imprimir")).toHaveAttribute("srcdoc", /Capacidad admisible \(kPa\)/);
  await vieja.locator("summary").first().click();
  await expect(vieja.getByText("Datos con que se calculó")).toBeVisible();
});

test("avisa de un cálculo hecho con otra versión del motor, y guarda la versión de los nuevos", async ({ page, backend }) => {
  backend.ruta("GET /health", () => ({ json: { status: "ok", motores: { vias: "nueva", geopot: "g1", concreto: "c2" } } }));
  backend.ruta("POST /vias/topografia/cierre", () => ({ json: { cumple: true, error_permitido_mm: 19 } }));
  const con = (id: string, nombre: string, modulo: string, version_motor?: string) => ({ ...fila(id, nombre, modulo, "2026-12-02T00:00:00Z"), notas: { modulo, version_motor } });
  const tablas: Record<string, unknown[]> = {
    vias_proyectos: [con("v1", "Vieja", "cierre_nivelacion", "vieja"), con("v2", "Al día", "cierre_nivelacion", "nueva"), con("v3", "Sin registro", "cierre_nivelacion")],
    geopot_proyectos: [con("g1", "Muro", "muro", "c1")],
    aquai_proyectos: [con("a1", "Sin dato de hoy", "caudales", "x")],
  };
  await simular(page, tablas);
  await page.goto("/proyectos");
  const region = (n: string) => page.getByRole("region", { name: n, exact: true });
  await expect(region("Vieja")).toContainText("Calculado con una versión anterior", { timeout: 30_000 });
  await expect(region("Muro")).toContainText("Calculado con una versión anterior");
  for (const n of ["Al día", "Sin registro", "Sin dato de hoy"]) await expect(region(n)).not.toContainText("versión anterior");
  for (const n of ["Vieja", "Al día", "Sin registro", "Sin dato de hoy"]) await region(n).locator("summary").first().click();
  await expect(region("Vieja").getByRole("note")).toContainText("Vuelve a calcularlo");
  await expect(region("Sin registro").getByRole("note")).toContainText("no dice con qué versión");
  await expect(region("Al día").getByRole("note")).toHaveCount(0);
  await expect(region("Sin dato de hoy").getByRole("note")).toHaveCount(0);

  await page.goto("/vias");
  await page.getByRole("button", { name: "Cierre de nivelación", exact: true }).click();
  await page.getByRole("button", { name: "Calcular" }).click();
  await page.getByLabel("Nombre del proyecto").fill("Reciente");
  await page.getByRole("button", { name: "Guardar en Proyectos" }).click();
  await expect(page.getByRole("link", { name: "Verlo en Proyectos" })).toBeVisible();
  expect((tablas.vias_proyectos.at(-1) as { notas: object }).notas).toMatchObject({ version_motor: "nueva" });
});

test("APU y cálculos con el mismo nombre quedan en un solo proyecto", async ({ page }) => {
  await simular(page, {
    apu_calculations: [{ id: "a1", actividad_id: "3.1", descripcion: "Concreto", precio_unitario: 1000, cantidad: 2, proyecto_nombre: "Casa", created_at: "2026-12-01T00:00:00Z" }],
    vias_proyectos: [fila("v1", "Casa", "cierre_nivelacion", "2026-12-02T00:00:00Z")],
  });
  await page.goto("/proyectos");
  await expect(page.getByRole("region")).toHaveCount(1, { timeout: 30_000 });
  await expect(page.getByRole("region", { name: "Casa" })).toContainText("Concreto");
  await expect(page.getByRole("region", { name: "Casa" })).toContainText("Vías");
});

test("borrar pide confirmación y quita solo ese cálculo", async ({ page }) => {
  const borrados = await simular(page, { vias_proyectos: [fila("v1", "Casa", "x", "2026-12-02T00:00:00Z")], geopot_proyectos: [fila("g1", "Torre", "x", "2026-12-01T00:00:00Z")] });
  await page.goto("/proyectos");
  const casa = page.getByRole("region", { name: "Casa" });
  await casa.locator("summary").click({ timeout: 30_000 });
  await casa.getByRole("button", { name: "Borrar" }).click();
  expect(borrados).toEqual([]);
  await casa.getByRole("button", { name: "Sí, borrar" }).click();
  await expect(casa).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Torre" })).toBeVisible();
  expect(borrados).toEqual(["vias_proyectos eq.v1"]);
});

test("si una parte no carga, lo dice y muestra el resto", async ({ page }) => {
  await simular(page, { vias_proyectos: [fila("v1", "Casa", "x", "2026-12-02T00:00:00Z")] }, "geopot_proyectos");
  await page.goto("/proyectos");
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toContainText("No se pudo cargar: Geotecnia y sismo", { timeout: 30_000 });
  await expect(page.getByRole("region", { name: "Casa" })).toBeVisible();
});
