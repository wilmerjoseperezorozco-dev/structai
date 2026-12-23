import { expect, iniciarSesionFalsa, test } from "./soporte";
import { bitacoraHtml } from "../src/lib/bitacora";
import type { Page } from "@playwright/test";

const CORS = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" };
const YO = "00000000-0000-4000-8000-0000000000e2";

/** Supabase de mentira: notas y depósito de fotos en memoria. `estado.falla` corta las subidas. */
async function nube(page: Page) {
  const estado = { notas: [] as Record<string, unknown>[], fotos: new Map<string, Buffer>(), falla: "" as "" | "red" | "cupo" | "nota", orden: [] as string[] };
  await page.route("**/rest/v1/bitacora_notas*", async (ruta) => {
    const req = ruta.request();
    if (req.method() === "OPTIONS") return ruta.fulfill({ status: 204, headers: CORS });
    if (req.method() === "POST") {
      if (estado.falla === "nota") return ruta.fulfill({ status: 400, headers: CORS, json: { message: "caída" } });
      estado.orden.push("nota");
      (req.postDataJSON() as object[]).forEach((f) => estado.notas.push({ ...f, id: String(estado.notas.length + 1), creada_en: "2026-12-23T15:00:00Z", editada_en: null }));
    }
    if (req.method() === "DELETE") { estado.orden.push("borrar nota"); estado.notas.length = 0; }
    return ruta.fulfill({ status: 200, headers: CORS, json: req.method() === "GET" ? estado.notas : [] });
  });
  await page.route("**/storage/v1/object/**", async (ruta) => {
    const req = ruta.request();
    const camino = new URL(req.url()).pathname.replace("/storage/v1/object/", "");
    if (req.method() === "OPTIONS") return ruta.fulfill({ status: 204, headers: CORS });
    if (camino === "sign/bitacora") {
      const { paths } = req.postDataJSON() as { paths: string[] };
      return ruta.fulfill({ headers: CORS, json: paths.map((p) => (estado.fotos.has(p) ? { path: p, signedURL: `/object/sign/bitacora/${p}?token=x`, error: null } : { path: p, signedURL: null, error: "no existe" })) });
    }
    if (req.method() === "GET") return ruta.fulfill({ headers: { ...CORS, "content-type": "image/jpeg" }, body: estado.fotos.get(camino.replace("sign/bitacora/", "")) });
    if (req.method() === "DELETE") {
      estado.orden.push("borrar fotos");
      (req.postDataJSON() as { prefixes: string[] }).prefixes.forEach((p) => estado.fotos.delete(p));
      return ruta.fulfill({ headers: CORS, json: [] });
    }
    const id = camino.replace("bitacora/", "");
    if (estado.falla === "red") return ruta.abort();
    if (estado.falla === "cupo" || estado.fotos.has(id)) return ruta.fulfill({ status: 400, headers: CORS, json: { statusCode: "403", error: "Unauthorized", message: "new row violates row-level security policy" } });
    const cuerpo = req.postDataBuffer()!;
    const [a, b] = [cuerpo.indexOf(Buffer.from([0xff, 0xd8, 0xff])), cuerpo.lastIndexOf(Buffer.from([0xff, 0xd9]))];
    estado.fotos.set(id, cuerpo.subarray(a, b + 2));
    estado.orden.push("foto");
    return ruta.fulfill({ headers: CORS, json: { Key: camino, Id: "x" } });
  });
  return estado;
}

/** JPEG de 3000 × 2000 con una marca de ubicación en sus datos, como los de un celular. */
async function fotoDeCelular(page: Page) {
  const b64 = await page.evaluate(() => {
    const c = document.createElement("canvas");
    [c.width, c.height] = [3000, 2000];
    const g = c.getContext("2d")!;
    g.fillStyle = "#9a5b2d"; g.fillRect(0, 0, 3000, 2000);
    return c.toDataURL("image/jpeg", 0.9).split(",")[1];
  });
  const jpg = Buffer.from(b64, "base64");
  const dato = Buffer.from("GPS-10.9878,-74.7889");
  return { name: "obra.jpg", mimeType: "image/jpeg", buffer: Buffer.concat([jpg.subarray(0, 2), Buffer.from([0xff, 0xfe, 0, dato.length + 2]), dato, jpg.subarray(2)]) };
}

async function notaConFoto(page: Page) {
  await iniciarSesionFalsa(page);
  await page.goto("/bitacora");
  await page.getByLabel("Obra", { exact: true }).fill("Torre A");
  await page.getByRole("button", { name: "Escribir a mano" }).click();
  await page.locator('input[type="file"]').setInputFiles(await fotoDeCelular(page));
  await expect(page.getByRole("img", { name: "Foto 1 de la nota" })).toBeVisible();
}
const guardar = (page: Page) => page.getByRole("button", { name: "Guardar en la bitácora" });

test("la foto se reduce sin ubicación, sobrevive a recargar, se guarda y se borra con la nota", async ({ page }) => {
  const e = await nube(page);
  await notaConFoto(page);
  await expect(guardar(page)).toBeDisabled();
  await expect(page.getByText("Escribe o dicta qué muestra la foto")).toBeVisible();
  await page.getByLabel("Texto de la nota").fill("Fisura en la viga 3.");
  await page.reload();
  await expect(page.getByRole("img", { name: "Foto 1 de la nota" })).toBeVisible();
  await guardar(page).click();
  await expect(page.getByText("Nota guardada.")).toBeVisible();

  expect(e.orden).toEqual(["foto", "nota"]);
  const [[camino, jpg]] = [...e.fotos];
  expect(e.notas[0].fotos).toEqual([camino.replace(`${YO}/`, "").replace(".jpg", "")]);
  expect(e.notas[0]).not.toHaveProperty("clave");
  expect(jpg.includes("GPS")).toBe(false);
  expect(jpg.length).toBeLessThan(700 * 1024);
  const guardada = page.getByRole("img", { name: /^Foto 1: Fisura/ });
  await expect.poll(() => guardada.evaluate((i: HTMLImageElement) => [i.naturalWidth, i.naturalHeight])).toEqual([1600, 1067]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);

  await page.getByRole("button", { name: "Borrar nota" }).click();
  await page.getByRole("button", { name: "Borrar", exact: true }).click();
  await expect(guardada).toHaveCount(0);
  expect(e.fotos.size).toBe(0);
  expect(e.orden.slice(2)).toEqual(["borrar fotos", "borrar nota"]);
});

test("si la foto no sube no se guarda la nota, y reintentar no la duplica", async ({ page }) => {
  const e = await nube(page);
  e.falla = "red";
  await notaConFoto(page);
  await page.getByLabel("Texto de la nota").fill("Fisura en la viga 3.");
  await guardar(page).click();
  await expect(page.getByText("No se pudieron subir las fotos")).toBeVisible({ timeout: 15_000 });
  expect(e.notas).toHaveLength(0);
  e.falla = "cupo";
  await guardar(page).click();
  await expect(page.getByText("Llegaste al máximo de fotos")).toBeVisible();
  e.falla = "nota";
  await guardar(page).click();
  await expect.poll(() => e.fotos.size).toBe(1);
  await expect(guardar(page)).toBeEnabled();
  e.falla = "";
  await guardar(page).click();
  await expect(page.getByText("Nota guardada.")).toBeVisible();
  expect(e.fotos.size).toBe(1);
  expect(e.notas).toHaveLength(1);
});

test("un archivo que no es foto se rechaza, y quitar la foto la quita", async ({ page }) => {
  await nube(page);
  await notaConFoto(page);
  await page.locator('input[type="file"]').setInputFiles({ name: "x.jpg", mimeType: "image/jpeg", buffer: Buffer.from("no soy una foto") });
  await expect(page.getByText("Ese archivo no se puede abrir como foto")).toBeVisible();
  await page.getByRole("button", { name: "Quitar la foto 1" }).click();
  await expect(page.getByRole("img", { name: "Foto 1 de la nota" })).toHaveCount(0);
});

test("la hoja impresa lleva las fotos y avisa si falta una", async ({}, info) => {
  test.skip(info.project.name !== "escritorio", "sin navegador");
  const nota = { id: "1", obra: "Torre A", fecha: "2026-12-23", tipo: "novedad", texto: "Fisura", por_voz: false, creada_en: "2026-12-23T15:00:00Z", editada_en: null, fotos: ["a", "b"] };
  const html = bitacoraHtml("Torre A", [nota as Parameters<typeof bitacoraHtml>[1][number]], { a: 'https://x/a?t=1&u="2' });
  expect(html).toMatch(/<img src="https:\/\/x\/a\?t=1&amp;u=&(quot|#34);2"/);
  expect(html).toContain("[Foto no disponible]");
});
