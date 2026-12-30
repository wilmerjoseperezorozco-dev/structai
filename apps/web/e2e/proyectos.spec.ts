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
      (tablas[tabla] ??= []).push({ id: `nuevo${tablas[tabla].length}`, created_at: "2026-12-23T12:00:00Z", ...(req.postDataJSON() as object) });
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
  // El mismo resultado no se guarda dos veces; con otro nombre sí (#956).
  await expect(page.getByRole("button", { name: "Guardado" })).toBeDisabled();
  await page.getByLabel("Nombre del proyecto").fill("Vía La Playa 2");
  await expect(page.getByRole("button", { name: "Guardar en Proyectos" })).toBeEnabled();
  await page.goto("/proyectos");
  const proyecto = page.getByRole("region", { name: "Vía La Playa" });
  await expect(proyecto).toBeVisible({ timeout: 30_000 });
  await proyecto.getByText("Cierre de nivelación").click();
  await expect(proyecto.getByText("Error permitido (mm)")).toBeVisible();
});

test("una zapata guardada se abre con su dibujo y su memoria; una incompleta lista los campos", async ({ page, backend }) => {
  backend.ruta("GET /health", () => ({ json: { status: "ok", motores: { geopot: "g1", concreto: "c2" } } }));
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
  await expect(page.locator("#memoria-imprimir")).toHaveAttribute("srcdoc", /no dice con qué versión del motor/); // #957
  await vieja.locator("summary").first().click();
  await expect(vieja.getByText("Datos con que se calculó")).toBeVisible();
  await expect(vieja.getByText("no registra si el motor supuso")).toBeVisible();
});

test("avisa de un cálculo hecho con otra versión del motor, y guarda la versión de los nuevos", async ({ page, backend }) => {
  backend.ruta("GET /health", () => ({ json: { status: "ok", motores: { vias: "nueva", geopot: "g1", concreto: "c2" } } }));
  // La respuesta la dio otro despliegue que el que contesta /health: vale la suya (#1608).
  let motores: Record<string, string> | undefined = { "X-StructAI-Motores": JSON.stringify({ vias: "la-que-calculo" }) };
  backend.ruta("POST /vias/topografia/cierre", () => ({ json: { cumple: true, error_permitido_mm: 19 }, headers: motores }));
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
  const notas = () => (tablas.vias_proyectos.at(-1) as { notas: object }).notas;
  expect(notas()).toMatchObject({ version_motor: "la-que-calculo" });

  motores = undefined; // sin versión en la respuesta no se inventa una
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect(page.getByRole("button", { name: "Guardar en Proyectos" })).toBeVisible();
  await page.getByRole("button", { name: "Guardar en Proyectos" }).click();
  await expect(page.getByRole("link", { name: "Verlo en Proyectos" })).toBeVisible();
  expect(tablas.vias_proyectos).toHaveLength(5);
  expect(notas()).not.toHaveProperty("version_motor");
});

test("un cálculo reabierto conserva lo que el motor supuso, también en la memoria (#1610)", async ({ page, backend }) => {
  await simular(page, {});
  const c = JSON.parse(readFileSync(join(__dirname, "datos", "cimentaciones.json"), "utf-8")).zapata;
  const supuestos = { lista: [{ campo: "x_raro", nombre: "Nivel freatico", tipo: "no_revisa", texto: "la subpresion" }], omitidos: 2 };
  let cabecera = JSON.stringify(supuestos);
  backend.ruta(`POST ${c.ruta}`, () => ({ json: c.respuesta, headers: { "X-StructAI-Supuestos": cabecera } }));
  await page.goto("/cimentaciones");
  const calcular = async (nombre: string) => {
    await page.getByRole("button", { name: "Llenar con un ejemplo" }).click();
    await page.getByRole("button", { name: "Calcular", exact: true }).click();
    await page.getByLabel("Nombre del proyecto").fill(nombre);
    await page.getByRole("button", { name: "Guardar en Proyectos" }).click();
    await expect(page.getByRole("link", { name: "Verlo en Proyectos" })).toBeVisible();
  };
  await calcular("Completo");
  cabecera = cabecera.slice(0, 40); // cortada en el camino
  await calcular("Cortado");
  await page.goto("/proyectos");
  const region = (n: string) => page.getByRole("region", { name: n, exact: true });
  await region("Completo").locator("summary").first().click({ timeout: 30_000 });
  await expect(region("Completo").getByText("no se revisó la subpresion")).toBeVisible();
  await expect(region("Completo").getByText("Hay 2 más que no se muestran")).toBeVisible();
  await region("Completo").getByRole("button", { name: "Imprimir memoria" }).click();
  await expect(page.locator("#memoria-imprimir")).toHaveAttribute("srcdoc", /no se revisó la subpresion[\s\S]*Hay 2 más/);
  await region("Cortado").locator("summary").first().click();
  await expect(region("Cortado").getByText(/No se pudo leer qué supuso el motor/)).toBeVisible();
});

test("trae todos los cálculos aunque la base corte cada respuesta, y no muestra una lista a medias (#1611)", async ({ page }) => {
  const todas = Array.from({ length: 5 }, (_, i) => fila(`v${i}`, `Obra ${i}`, "x", "2026-12-02T00:00:00Z"));
  let falla = false;
  await simular(page, {});
  await page.route("**/rest/v1/vias_proyectos**", (r) => {
    if (r.request().method() === "OPTIONS") return r.fulfill({ status: 204, headers: cors });
    const desde = Number(new URL(r.request().url()).searchParams.get("offset") ?? 0);
    if (falla && desde > 0) return r.fulfill({ status: 500, headers: cors, json: { message: "caída" } });
    const parte = todas.slice(desde, desde + 2); // la base solo entrega dos por vez
    return r.fulfill({ status: 206, headers: { ...cors, "access-control-expose-headers": "content-range", "content-range": `${desde}-${desde + parte.length - 1}/5` }, json: parte });
  });
  await page.goto("/proyectos");
  await expect(page.getByRole("region")).toHaveCount(5, { timeout: 30_000 });
  falla = true;
  await page.reload();
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toContainText("No se pudo cargar: Vías", { timeout: 30_000 });
  await expect(page.getByRole("region")).toHaveCount(0);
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
