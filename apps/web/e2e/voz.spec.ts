import { cifras, ordenar, tipoProbable } from "../src/lib/bitacora";
import { textoHablado } from "../src/lib/texto-hablado";
import { abrirChat, expect, iniciarSesionFalsa, test } from "./soporte";
import type { Page } from "@playwright/test";

test.use({ launchOptions: { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] }, permissions: ["microphone"] });

const DICTADO = "Vaciamos las columnas del eje B con concreto de 21 MPa. Llovió a las 3. Falta curar la losa del piso 2.";

/** Supabase de mentira con una tabla en memoria. */
async function tabla(page: Page, falla = false) {
  const filas: Record<string, unknown>[] = [];
  await page.route("**/rest/v1/bitacora_notas*", async (ruta) => {
    const req = ruta.request();
    const id = new URL(req.url()).searchParams.get("id")?.replace("eq.", "");
    const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" };
    if (req.method() === "OPTIONS") return ruta.fulfill({ status: 204, headers: cors });
    if (falla) return ruta.fulfill({ status: 500, headers: cors, json: { message: "caída" } });
    if (req.method() === "POST") (req.postDataJSON() as object[]).forEach((f) => filas.push({ ...f, id: String(filas.length + 1), creada_en: "2026-12-23T15:00:00Z", editada_en: null }));
    if (req.method() === "PATCH") Object.assign(filas.find((f) => f.id === id)!, req.postDataJSON(), { editada_en: "2026-12-23T16:00:00Z" });
    if (req.method() === "DELETE") filas.splice(filas.findIndex((f) => f.id === id), 1);
    return ruta.fulfill({ status: 200, headers: cors, json: req.method() === "GET" ? filas : [] });
  });
  return filas;
}

async function dictar(page: Page) {
  await page.getByRole("button", { name: "Dictar" }).click();
  const permiso = page.getByRole("dialog", { name: "Permiso para usar tu voz" });
  await expect(permiso).toContainText("Groq");
  await permiso.getByRole("button", { name: "Autorizar y grabar" }).click();
  await expect(page.getByText("0:01")).toBeVisible();
  await page.getByRole("button", { name: "Terminar de dictar" }).click();
}

test("dictar, corregir, guardar, editar y borrar", async ({ page, backend }) => {
  const filas = await tabla(page);
  backend.ruta("POST /voz/transcribir", () => ({ json: { texto: DICTADO, duracion_s: 6 } }));
  await iniciarSesionFalsa(page);
  await page.goto("/bitacora");
  await dictar(page);

  await expect(page.getByLabel("Texto de la nota")).toHaveCount(3);
  await expect(page.getByLabel("Tipo de nota").nth(1)).toHaveValue("clima");
  await expect(page.getByLabel("Tipo de nota").nth(2)).toHaveValue("pendiente");
  await expect(page.getByText("Confirma las cifras: 21 MPa")).toBeVisible();
  const guardar = page.getByRole("button", { name: "Guardar en la bitácora" });
  await expect(guardar).toBeDisabled();
  await page.getByLabel("Obra", { exact: true }).fill("Torre A");

  // Lo dictado sobrevive a cerrar la página sin guardar.
  await page.reload();
  await expect(page.getByLabel("Texto de la nota")).toHaveCount(3);
  await page.getByLabel("Texto de la nota").first().fill("Vaciamos las columnas del eje B con concreto de 28 MPa.");
  await guardar.click();
  await expect(page.getByText("3 notas guardadas.")).toBeVisible();
  expect(filas[0]).toMatchObject({ obra: "Torre A", tipo: "actividad", por_voz: true, texto: "Vaciamos las columnas del eje B con concreto de 28 MPa." });
  expect(filas[0]).not.toHaveProperty("user_id");

  await page.getByRole("button", { name: "Editar nota" }).nth(1).click();
  await page.getByLabel("Texto de la nota").fill("Llovió a las 4.");
  await page.getByRole("button", { name: "Guardar cambio" }).click();
  await expect(page.getByText("Clima (editada)")).toBeVisible();
  await page.getByRole("button", { name: "Borrar nota" }).last().click();
  await page.getByRole("button", { name: "Borrar", exact: true }).click();
  await expect(page.getByText("Falta curar la losa")).toHaveCount(0);
  expect(filas).toHaveLength(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
});

test("si falla el dictado o el guardado, se dice y no se pierde nada", async ({ page, backend }) => {
  await tabla(page, true);
  backend.ruta("POST /voz/transcribir", () => ({ status: 402, json: { detail: "Ya usaste las notas de voz de tu plan este mes." } }));
  await iniciarSesionFalsa(page);
  await page.goto("/bitacora");
  await dictar(page);
  await expect(page.getByText("Ya usaste las notas de voz")).toBeVisible();
  await page.getByRole("button", { name: "Escribir a mano" }).click();
  await page.getByLabel("Texto de la nota").fill("Llegó el acero.");
  await page.getByLabel("Obra", { exact: true }).fill("Torre A");
  await page.getByRole("button", { name: "Guardar en la bitácora" }).click();
  await expect(page.getByText("No se pudo conectar con tu bitácora")).toBeVisible();
  await expect(page.getByLabel("Texto de la nota")).toHaveValue("Llegó el acero.");
});

test("en el chat, lo dictado queda escrito y no se envía solo", async ({ page, backend }) => {
  backend.ruta("POST /voz/transcribir", () => ({ json: { texto: "¿Cuál es la cuantía mínima de una columna?", duracion_s: 3 } }));
  await iniciarSesionFalsa(page);
  await abrirChat(page);
  await dictar(page);
  await expect(page.getByRole("textbox")).toHaveValue("¿Cuál es la cuantía mínima de una columna?");
  expect(backend.peticiones.filter((p) => p.ruta === "/consultar")).toHaveLength(0);
});

test("lo que se dicta mientras guarda no se pierde, y se cargan más de mil notas", async ({ page, backend }) => {
  let soltar = () => {};
  const espera = new Promise<void>((r) => { soltar = r; });
  const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" };
  await page.route("**/rest/v1/bitacora_notas*", async (ruta) => {
    const req = ruta.request();
    if (req.method() === "OPTIONS") return ruta.fulfill({ status: 204, headers: cors });
    if (req.method() === "POST") { await espera; return ruta.fulfill({ status: 201, headers: cors, json: [] }); }
    const desde = Number(new URL(req.url()).searchParams.get("offset") ?? 0);
    const n = desde === 0 ? 1000 : 5;
    return ruta.fulfill({ headers: cors, json: Array.from({ length: n }, (_, i) => ({ id: `${desde + i}`, obra: desde ? "Obra antigua" : "Torre A", fecha: "2026-12-01", tipo: "clima", texto: `nota ${desde + i}`, por_voz: false, creada_en: "2026-12-01T10:00:00Z", editada_en: null })) });
  });
  backend.ruta("POST /voz/transcribir", () => ({ json: { texto: "Llegó el acero.", duracion_s: 2 } }));
  await iniciarSesionFalsa(page);
  await page.goto("/bitacora");
  await expect(page.getByLabel("Ver obra").locator("option", { hasText: "Obra antigua" })).toHaveCount(1);
  await page.getByLabel("Obra", { exact: true }).fill("Torre A");
  await page.getByRole("button", { name: "Escribir a mano" }).click();
  await page.getByLabel("Texto de la nota").fill("Primera.");
  await page.getByRole("button", { name: "Dictar" }).click();
  await page.getByRole("button", { name: "Autorizar y grabar" }).click();
  await expect(page.getByText("0:01")).toBeVisible();
  await page.getByRole("button", { name: "Guardar en la bitácora" }).click();
  await expect(page.getByLabel("Texto de la nota")).toBeDisabled();
  await page.getByRole("button", { name: "Terminar de dictar" }).click(); // guardando, pero el micrófono se puede apagar
  await expect(page.getByLabel("Texto de la nota")).toHaveCount(2);
  soltar();
  await expect(page.getByText("Nota guardada.")).toBeVisible();
  await expect(page.getByLabel("Texto de la nota")).toHaveValue("Llegó el acero.");
});

test("reglas de la bitácora", async ({}, info) => {
  test.skip(info.project.name !== "escritorio", "sin navegador");
  expect(ordenar("Se fundió la zapata de 1.50 m. Llegaron 40 bultos.").map((r) => r.tipo)).toEqual(["actividad", "material"]);
  expect(tipoProbable("Mañana solicitar ensayo")).toBe("pendiente");
  expect(tipoProbable("Tomamos seis cilindros")).toBe("ensayo");
  expect(tipoProbable("Se instaló solera en el piso 2")).toBe("actividad");
  expect(cifras("Concreto de 21 MPa, 1,5 m y 3/8 de 12 mm")).toEqual(["21 MPa", "1,5 m", "3/8", "12 mm"]);
  expect(cifras("Temperatura -5 °C, carga 2,5 kN/m², viga V-3, 210 kgf/cm2")).toEqual(["-5 °C", "2,5 kN/m²", "3", "210 kgf/cm2"]);
  const largo = Array.from({ length: 900 }, (_, i) => `dato${i}`).join(" ");
  const partes = ordenar(largo).map((r) => r.texto);
  expect(partes.length).toBeGreaterThan(1);
  expect(partes.every((x) => x.length <= 2000)).toBe(true);
  expect(partes.join(" ")).toBe(largo);
  expect(textoHablado("## Cuantía\n\n- **0,01** según [C.10.9](http://x)\n\n| a | b |\n|---|---|\n")).toBe("Cuantía. 0,01 según C.10.9.");
});
