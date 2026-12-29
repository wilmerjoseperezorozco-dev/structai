import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "@playwright/test";
import { expect, iniciarSesionFalsa, test } from "./soporte";

/**
 * Zapata, muro y pilotes. Las respuestas de datos/cimentaciones.json son de los motores reales:
 * apps/api/tests/test_formularios_cimentaciones.py comprueba que siguen saliendo iguales.
 */
type Caso = { ruta: string; solicitud: Record<string, unknown>; respuesta: { valor: Record<string, unknown> } };
const CASOS = JSON.parse(readFileSync(join(__dirname, "datos", "cimentaciones.json"), "utf-8")) as Record<string, Caso>;

test.beforeEach(async ({ page }) => {
  await iniciarSesionFalsa(page);
});

async function abrir(page: Page, modulo: string) {
  await page.goto("/cimentaciones");
  await page.getByRole("button", { name: modulo, exact: true }).click({ timeout: 40_000 });
}
const calcular = (page: Page) => page.getByRole("button", { name: "Calcular", exact: true }).click();
const alerta = (page: Page) => page.getByRole("alert").filter({ hasText: /\S/ });

for (const [caso, modulo, titular, estado] of [
  ["zapata", "Zapata aislada", "Zapata de 2,20 × 2,20 m, espesor 45 cm", "Cumple lo que se verificó"],
  ["muro", "Muro de contención", /^Muro con base de \d,\d\d m y zapata de \d+ cm$/, "Cumple lo que se verificó"],
  ["pilotes", "Pilotes", /^Los 9 pilotes admiten 3\.95\d kN y reciben 2\.000 kN$/, "Cumple lo que se verificó"],
] as const) {
  test(`${modulo}: el ejemplo envía los datos del motor y muestra diseño, dibujo y verificaciones`, async ({ page, backend }, info) => {
    const c = CASOS[caso];
    backend.ruta(`POST ${c.ruta}`, () => ({ json: c.respuesta }));
    await abrir(page, modulo);
    await page.getByRole("button", { name: "Llenar con un ejemplo" }).click();
    await calcular(page);
    await expect(page.getByText(titular)).toBeVisible();
    await expect(page.getByText(estado, { exact: true })).toBeVisible();
    // JSON no distingue ausente de null: el dato opcional vacío viaja como null y el motor lo trata igual.
    const quitar = (x: unknown): unknown => (Array.isArray(x) ? x.map(quitar) : x && typeof x === "object" ? Object.fromEntries(Object.entries(x).filter(([, v]) => v !== null).map(([k, v]) => [k, quitar(v)])) : x);
    expect(quitar(backend.peticiones.find((p) => p.ruta === c.ruta)?.cuerpo)).toEqual(quitar(c.solicitud));
    await expect(page.locator("main svg[role=img]")).toBeVisible();
    await expect(page.getByRole("group", { name: "Verificaciones" }).getByRole("row").nth(1)).toContainText("Cumple");
    await expect(page.locator("main").getByText(/#\d{3}/)).toHaveCount(0); // sin números de registro interno
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    if (process.env.CAPTURAS) await page.locator("main svg[role=img]").evaluate((e) => e.closest(".space-y-5")!.scrollIntoView()).then(() => page.screenshot({ path: `${process.env.CAPTURAS}/${caso}-${info.project.name}.png` }));
  });
}

test("muro sin sismo: no dice que cumple, dice que falta el sismo", async ({ page, backend }, info) => {
  const c = CASOS.muro_dentellon;
  backend.ruta(`POST ${c.ruta}`, () => ({ json: c.respuesta }));
  await abrir(page, "Muro de contención");
  await page.getByRole("button", { name: "Llenar con un ejemplo" }).click();
  await page.getByLabel("Tipo de muro").selectOption("dentellon");
  await page.getByLabel("¿Revisar con sismo?").selectOption("no");
  await expect(page.getByLabel(/^Aceleración máxima/)).toHaveCount(0);
  await calcular(page);
  await expect(page.getByText("Falta una verificación", { exact: true })).toBeVisible();
  await expect(page.getByText(/no se revisó con sismo/)).toBeVisible();
  expect(backend.peticiones.find((p) => p.ruta === c.ruta)?.cuerpo).toMatchObject({ a_max_g: null, tipologia: "dentellon" });
  if (process.env.CAPTURAS) await page.locator("main svg[role=img]").screenshot({ path: `${process.env.CAPTURAS}/dentellon-${info.project.name}.png` });
});

test("zapata que no cumple en conjunto: nunca sale en verde", async ({ page, backend }) => {
  const c = CASOS.zapata;
  backend.ruta(`POST ${c.ruta}`, () => ({ json: { ...c.respuesta, valor: { ...c.respuesta.valor, cumple: false, cumple_verificaciones_ejecutadas: true } } }));
  await abrir(page, "Zapata aislada");
  await page.getByRole("button", { name: "Llenar con un ejemplo" }).click();
  await calcular(page);
  await expect(page.getByText("No cumple", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Cumple lo que se verificó", { exact: true })).toHaveCount(0);
});

test("zapata sin módulo de balasto: queda pendiente el asentamiento", async ({ page, backend }) => {
  const c = CASOS.zapata;
  backend.ruta(`POST ${c.ruta}`, () => ({ json: { ...c.respuesta, valor: { ...c.respuesta.valor, cumple: null, estado_asentamiento: "no_evaluado" } } }));
  await abrir(page, "Zapata aislada");
  await page.getByRole("button", { name: "Llenar con un ejemplo" }).click();
  await page.getByLabel(/^Módulo de balasto/).fill("");
  await calcular(page);
  await expect(page.getByText("Falta una verificación", { exact: true })).toBeVisible();
  expect(backend.peticiones.find((p) => p.ruta === c.ruta)?.cuerpo).toMatchObject({ ks_kn_m3: null });
});

test("pilotes: dos estratos distintos y el modo sin revisar no sale como cumple", async ({ page, backend }, info) => {
  const c = CASOS.pilotes_mixto;
  backend.ruta(`POST ${c.ruta}`, () => ({ json: c.respuesta }));
  await abrir(page, "Pilotes");
  const llenar = async (d: Record<string, string>) => { for (const [k, v] of Object.entries(d)) await page.getByLabel(k, { exact: true }).fill(v); };
  await page.getByLabel("Construcción").selectOption("excavado");
  await llenar({ "Diámetro o lado (m)": "0.6", "Longitud (m)": "14", Filas: "2", Columnas: "2", "Separación entre ejes (m)": "1.8" });
  await page.getByLabel(/^Carga de servicio/).fill("900");
  await page.getByLabel("Número de estratos").selectOption("2");
  await llenar({ "Espesor (m), estrato 1": "8", "Peso unitario (kN/m³), estrato 1": "17", "Su (kPa), estrato 1": "40", "Espesor (m), estrato 2": "3", "Peso unitario (kN/m³), estrato 2": "19" });
  await page.getByLabel("Tipo de suelo, estrato 2").selectOption("granular_spt");
  await page.getByLabel(/^N60 del SPT/).fill("25");
  await calcular(page);
  await expect(alerta(page)).toContainText("Los estratos suman 11 m y el pilote mide 14 m");
  expect(backend.peticiones.filter((p) => p.ruta === c.ruta)).toHaveLength(0);
  await page.getByLabel("Espesor (m), estrato 2").fill("20");
  await calcular(page);
  await expect(page.getByText("Falta una verificación", { exact: true })).toBeVisible();
  expect(backend.peticiones.find((p) => p.ruta === c.ruta)?.cuerpo).toMatchObject({ estratos: [{ comportamiento: "no_drenado", su_kpa: 40 }, { comportamiento: "granular_spt", n60: 25, suelo_spt: "arena" }] });
  if (process.env.CAPTURAS) await page.locator("main svg[role=img]").screenshot({ path: `${process.env.CAPTURAS}/mixto-${info.project.name}.png` });
});

test("cargas cambiadas: avisa antes de calcular", async ({ page, backend }) => {
  await abrir(page, "Zapata aislada");
  await page.getByRole("button", { name: "Llenar con un ejemplo" }).click();
  await page.getByLabel(/^Carga última/).fill("500");
  await calcular(page);
  await expect(alerta(page)).toContainText("La carga última es menor que la de servicio");
  expect(backend.peticiones.filter((p) => p.ruta === "/concreto/zapata")).toHaveLength(0);
});

test("la memoria lleva datos, dibujo y firma, y escapa el nombre del proyecto", async ({ page, backend }) => {
  const c = CASOS.zapata;
  backend.ruta(`POST ${c.ruta}`, () => ({ json: c.respuesta }));
  await abrir(page, "Zapata aislada");
  await page.getByRole("button", { name: "Llenar con un ejemplo" }).click();
  await calcular(page);
  await page.getByLabel("Nombre del proyecto").fill("<b>Casa</b>");
  await page.getByRole("button", { name: "Imprimir memoria" }).click();
  const html = (await page.locator("#memoria-imprimir").getAttribute("srcdoc"))!;
  for (const t of ["Zapata de 2,20", "Capacidad admisible (kPa)", "Punzonamiento", "Matrícula profesional", "<svg"]) expect(html).toContain(t);
  expect(html).not.toContain("<b>Casa</b>");
});

test("lo que el motor supuso o no revisó se ve antes del resultado y va en la memoria", async ({ page, backend }) => {
  const c = CASOS.muro;
  const lista = [
    { campo: "mu_base", nombre: "Rozamiento de la base", tipo: "supone", texto: "un rozamiento igual a tan(2φ/3) (HIPÓTESIS)" },
    { campo: "otro", nombre: "Otro dato", tipo: "no_revisa", texto: "el giro" },
    { campo: "fy_mpa", nombre: "fy_mpa", tipo: "por_defecto", texto: "420.0" },
  ];
  let conCabecera = true;
  const ascii = JSON.stringify({ lista, omitidos: 2 }).replace(/[^\x20-\x7e]/g, (x) => "\\u" + x.charCodeAt(0).toString(16).padStart(4, "0"));
  backend.ruta(`POST ${c.ruta}`, () => ({ json: c.respuesta, ...(conCabecera && { headers: { "X-StructAI-Supuestos": ascii } }) }));
  await abrir(page, "Muro de contención");
  await page.getByRole("button", { name: "Llenar con un ejemplo" }).click();
  await calcular(page);
  const aviso = page.getByRole("region", { name: "Datos que faltaron" });
  await expect(aviso).toContainText("se supuso un rozamiento igual a tan(2φ/3) (HIPÓTESIS).");
  await expect(aviso).toContainText("no se revisó el giro.");
  await expect(aviso).toContainText("Valores por defecto que se usaron (1)");
  await expect(aviso).toContainText("Hay 2 más que no se muestran.");
  await page.getByRole("button", { name: "Imprimir memoria" }).click();
  await expect(page.locator("#memoria-imprimir")).toHaveAttribute("srcdoc", /Rozamiento de la base[\s\S]*Sin dato: se supuso un rozamiento/);
  conCabecera = false;
  await calcular(page);
  await expect(page.getByText(/^Muro con base de/)).toBeVisible();
  await expect(aviso).toHaveCount(0);
});
