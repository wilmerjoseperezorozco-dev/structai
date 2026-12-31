import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, iniciarSesionFalsa, test } from "./soporte";

/**
 * Paneles de dominio (Vías, Priorización) con la API simulada (#210). Cada prueba fija una corrección:
 * un vacío nunca se envía como 0, el pavimento rígido pide k y S'c, una respuesta tardía no aparece bajo otro
 * módulo y una bandera no se presenta como veredicto.
 */

test.beforeEach(async ({ page }) => {
  await iniciarSesionFalsa(page);
});

async function abrirVias(page: import("@playwright/test").Page, modulo: string) {
  await page.goto("/vias");
  await page.getByRole("button", { name: modulo, exact: true }).click();
}

test("pavimento de concreto: pide k y S'c antes de calcular y los envía", async ({ page, backend }) => {
  backend.ruta("POST /vias/pavimentos", () => ({ json: { espesor_concreto: 22, cumple: true, errores: [] } }));
  await abrirVias(page, "Diseño de pavimento");

  await expect(page.getByLabel(/^k — módulo de reacción/)).toHaveCount(0); // asfáltico: no se muestran
  await page.getByLabel("Tipo de pavimento").selectOption("concreto");
  await expect(page.getByLabel(/^k — módulo de reacción/)).toBeVisible();

  await page.getByRole("button", { name: "Calcular" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toContainText("escribe k y S'c");
  expect(backend.peticiones.filter((p) => p.ruta === "/vias/pavimentos")).toHaveLength(0);

  await page.getByLabel(/^k — módulo de reacción/).fill("60");
  await page.getByLabel(/^S'c — módulo de rotura/).fill("4.2");
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect(page.getByText("Resultado — Diseño de pavimento")).toBeVisible();
  const envio = backend.peticiones.find((p) => p.ruta === "/vias/pavimentos");
  expect(envio?.cuerpo).toMatchObject({ tipo_pavimento: "concreto", modulo_reaccion_k: 60, modulo_rotura_concreto: 4.2 });
});

test("un número obligatorio vacío detiene el cálculo y no se envía como 0", async ({ page, backend }) => {
  backend.ruta("POST /vias/topografia/cierre", () => ({ json: { cumple: true } }));
  await abrirVias(page, "Cierre de nivelación");
  await page.getByLabel("Error de cierre medido (mm)").fill("");
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toContainText("Completa estos datos: Error de cierre medido (mm)");
  expect(backend.peticiones.filter((p) => p.ruta === "/vias/topografia/cierre")).toHaveLength(0);
});

test("una respuesta que llega después de cambiar de módulo no se muestra", async ({ page, backend }) => {
  backend.ruta("POST /vias/topografia/cierre", async () => {
    await new Promise((r) => setTimeout(r, 1500));
    return { json: { cumple: true, error_permitido_mm: 19 } };
  });
  await abrirVias(page, "Cierre de nivelación");
  await page.getByRole("button", { name: "Calcular" }).click();
  await page.getByRole("button", { name: "Diseño geométrico", exact: true }).click();
  await page.waitForTimeout(2500);
  await expect(page.getByText(/^Resultado — /)).toHaveCount(0);
});

test("si se cambia un dato mientras calcula, el resultado avisa que es del dato anterior", async ({ page, backend }) => {
  backend.ruta("POST /vias/topografia/cierre", async () => {
    await new Promise((r) => setTimeout(r, 1000));
    return { json: { cumple: true } };
  });
  await abrirVias(page, "Cierre de nivelación");
  await page.getByRole("button", { name: "Calcular" }).click();
  await page.getByLabel("Error de cierre medido (mm)").fill("99");
  await expect(page.getByText(/este resultado es del cálculo anterior/)).toBeVisible();
});

test("una bandera se muestra como Sí/No y solo «cumple» como veredicto", async ({ page, backend }) => {
  backend.ruta("POST /vias/topografia/cierre", () => ({ json: { cumple: false, requiere_municipio: true } }));
  await abrirVias(page, "Cierre de nivelación");
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect(page.getByText("No cumple")).toHaveCount(1); // solo «cumple» es veredicto; antes la bandera salía como «Cumple»
  await expect(page.getByText("Sí", { exact: true })).toBeVisible();
});

test("priorización: borrar «riesgo después» no lo convierte en 0", async ({ page, backend }) => {
  backend.ruta("POST /priorizacion/vivienda", () => ({ status: 500, json: { detail: "no debería llamarse" } }));
  await page.goto("/priorizacion");
  await page.getByLabel("Riesgo después").first().fill("");
  await page.getByRole("button", { name: "Priorizar" }).click();
  await expect(page.getByText(/Completa estos datos: .*riesgo después/)).toBeVisible();
  expect(backend.peticiones.filter((p) => p.ruta === "/priorizacion/vivienda")).toHaveLength(0);
});

test("cortes y rellenos: pide las densidades que faltan y envía lo que espera el motor", async ({ page, backend }) => {
  // Salida real de estados_volumetricos() para esta entrada (#1460).
  const caso = JSON.parse(readFileSync(join(__dirname, "datos", "tierras.json"), "utf-8"));
  backend.ruta("POST /geopot/tierras/estados-volumetricos", () => ({ json: caso.salida }));
  await page.goto("/geopot");
  await page.getByRole("button", { name: "Cortes y rellenos (esponjamiento)", exact: true }).click();
  const alerta = page.getByRole("alert").filter({ hasText: /\S/ });
  const calcular = page.getByRole("button", { name: "Calcular", exact: true });

  await calcular.click();
  await expect(alerta).toContainText("Falta la densidad del estado");
  await page.getByLabel(/^Densidad seca máxima del Proctor/).fill("1.794");
  await calcular.click();
  await expect(alerta).toContainText("la compactación exigida");
  await page.getByLabel(/^Compactación exigida/).fill("95");
  await calcular.click();
  await expect(alerta).toContainText("otro estado");
  expect(backend.peticiones.filter((p) => p.ruta === "/geopot/tierras/estados-volumetricos")).toHaveLength(0);

  await page.getByLabel(/^Densidad seca en banco/).fill("1.698");
  await page.getByLabel(/^Densidad seca suelta/).fill("1.233");
  await page.getByLabel(/^Humedad del material suelto/).fill("17.2");
  await calcular.click();
  await expect(page.getByText("Resultado — Cortes y rellenos (esponjamiento)")).toBeVisible();
  await expect(page.getByText("1.000 m³ compactados equivalen a 1.004 m³ en banco y 1.382 m³ sueltos")).toBeVisible();
  await expect(page.getByRole("row", { name: /^Suelto/ })).toContainText("1.997 t");
  await expect(page.getByText("Falta una verificación")).toHaveCount(0); // una conversión no lleva veredicto
  const envio = backend.peticiones.find((p) => p.ruta === "/geopot/tierras/estados-volumetricos");
  expect(envio?.cuerpo).toEqual(caso.entrada);
});

test("PTAP: el Qmd no trae un número de muestra, se trae del módulo de caudales y avisa si aquel cambió (#1223)", async ({ page, backend }) => {
  backend.ruta("POST /aquai/caudales", () => ({ json: { Qp_ls: 25.52, Qmd_ls: 33.18, Qmh_ls: 53.09 } }));
  backend.ruta("POST /aquai/saneamiento/ptap", () => ({ json: { caudal_diseno_ls: 33.18 } }));
  await page.goto("/aquai");
  const modulo = (nombre: string) => page.getByRole("button", { name: nombre, exact: true });
  await page.getByRole("button", { name: "Ver todos" }).click();
  const campo = page.getByLabel("Caudal de diseño Qmd (L/s)");
  const envios = () => backend.peticiones.filter((p) => p.ruta === "/aquai/saneamiento/ptap");

  await modulo("8. PTAP").click();
  await expect(campo).toHaveValue("");
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toContainText("Caudal de diseño Qmd");
  expect(envios()).toHaveLength(0);

  await modulo("2. Caudales").click();
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect(page.getByText("Resultado — 2. Caudales")).toBeVisible();
  await modulo("8. PTAP").click();
  await page.getByRole("button", { name: "Traer 33,18 de «2. Caudales»" }).click();
  await expect(campo).toHaveValue("33.18");
  await expect(page.getByText("Traído de «2. Caudales».")).toBeVisible();
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect(page.getByText("Resultado — 8. PTAP")).toBeVisible();
  expect(envios()[0].cuerpo).toMatchObject({ caudal_diseno_ls: 33.18 });

  await modulo("2. Caudales").click();
  await page.getByLabel("Población de diseño").fill("20000");
  await modulo("8. PTAP").click();
  await expect(page.getByText(/«2. Caudales» cambió después de traer este valor/)).toBeVisible();

  await campo.fill("30");
  await expect(page.getByText(/cambió después de traer/)).toHaveCount(0);
});

test("no calcula con un valor traído de un módulo que cambió, salvo que se fije a propósito (#1612)", async ({ page, backend }) => {
  await iniciarSesionFalsa(page);
  const guardados: { notas: { origenes: Record<string, { valor: string; fijado?: string; entradas: { poblacion_diseno: number } }> } }[] = [];
  const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" };
  await page.route("**/rest/v1/aquai_proyectos**", (r) => {
    if (r.request().method() === "POST") guardados.push(r.request().postDataJSON());
    return r.fulfill({ status: r.request().method() === "OPTIONS" ? 204 : 201, headers: cors, json: [] });
  });
  backend.ruta("POST /aquai/caudales", () => ({ json: { Qp_ls: 25.52, Qmd_ls: 33.18, Qmh_ls: 53.09 } })); // siempre el mismo número
  backend.ruta("POST /aquai/saneamiento/ptap", () => ({ json: { caudal_diseno_ls: 33.18 } }));
  await page.goto("/aquai");
  const modulo = (nombre: string) => page.getByRole("button", { name: nombre, exact: true }).click();
  const calcular = () => page.getByRole("button", { name: "Calcular", exact: true }).click();
  const envios = () => backend.peticiones.filter((p) => p.ruta === "/aquai/saneamiento/ptap").length;
  const alerta = page.getByRole("alert").filter({ hasText: "Tráelo otra vez o elige seguir" });
  await page.getByRole("button", { name: "Ver todos" }).click();
  await modulo("2. Caudales");
  await calcular();
  await expect(page.getByText("Resultado — 2. Caudales")).toBeVisible();
  await modulo("8. PTAP");
  await page.getByRole("button", { name: /^Traer 33,18/ }).click();

  // Cambian los datos de origen y no se recalcula.
  await modulo("2. Caudales");
  await page.getByLabel("Población de diseño").fill("20000");
  await modulo("8. PTAP");
  await calcular();
  await expect(alerta).toContainText("«2. Caudales», que cambió");
  expect(envios()).toBe(0);

  // Se recalcula y da el mismo número: sigue siendo de otros datos.
  await modulo("2. Caudales");
  await calcular();
  await expect(page.getByText("Resultado — 2. Caudales")).toBeVisible();
  await modulo("8. PTAP");
  await calcular();
  await expect(alerta).toBeVisible();
  expect(envios()).toBe(0);
  await page.getByRole("button", { name: /^Traer 33,18/ }).click();
  await calcular();
  await expect(page.getByText("Resultado — 8. PTAP")).toBeVisible();
  await page.getByRole("button", { name: "Guardar en Proyectos" }).click();
  await expect.poll(() => guardados.length).toBe(1);
  expect(Object.values(guardados[0].notas.origenes)[0]).toMatchObject({ valor: "33.18", entradas: { poblacion_diseno: 20000 } });

  // Fijarlo es una decisión del usuario y queda escrita con su fecha.
  await modulo("2. Caudales");
  await page.getByLabel("Población de diseño").fill("30000");
  await modulo("8. PTAP");
  await page.getByRole("button", { name: "Seguir con 33,18 como dato fijo" }).click();
  await expect(page.getByText(/33,18 quedó fijo/)).toBeVisible();
  await calcular();
  await expect(page.getByText("Resultado — 8. PTAP")).toBeVisible();
  await page.getByRole("button", { name: "Guardar en Proyectos" }).click();
  await expect.poll(() => guardados.length).toBe(2);
  expect(Object.values(guardados[1].notas.origenes)[0]).toMatchObject({ valor: "33.18", fijado: expect.stringMatching(/^\d{4}-/), entradas: { poblacion_diseno: 20000 } });
});

test("AquAI: un caudal no apto para diseño no se lleva a otro módulo", async ({ page, backend }) => {
  backend.ruta("POST /aquai/caudales", () => ({ json: { Qmd_ls: 33.18, cumple_dotacion_maxima: false } }));
  await page.goto("/aquai");
  await page.getByRole("button", { name: "Ver todos" }).click();
  await page.getByRole("button", { name: "2. Caudales", exact: true }).click();
  await page.getByRole("button", { name: "Calcular", exact: true }).click();
  await expect(page.getByText("Resultado — 2. Caudales")).toBeVisible();
  await page.getByRole("button", { name: "8. PTAP", exact: true }).click();
  await expect(page.getByText(/dio 33,18, pero ese resultado no es apto para diseño/)).toBeVisible();
  await expect(page.getByRole("button", { name: /^Traer 33,18/ })).toHaveCount(0);
});

test("alcantarillado: el tipo de red viaja al motor solo si se elige (#139)", async ({ page, backend }) => {
  backend.ruta("POST /aquai/hidraulica/manning", () => ({ json: { diametro_nominal_mm: 315, advertencias: [] } }));
  await page.goto("/aquai");
  await page.getByRole("button", { name: /Manning \(alcantarillado\)/ }).click();
  const envios = () => backend.peticiones.filter((p) => p.ruta === "/aquai/hidraulica/manning");
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect.poll(() => envios().length).toBe(1);
  expect((envios()[0].cuerpo as Record<string, unknown>).tipo_sistema ?? null).toBeNull();
  await page.getByLabel("Tipo de red").selectOption("pluvial");
  await page.getByRole("button", { name: "Calcular" }).click();
  await expect.poll(() => envios().length).toBe(2);
  expect(envios()[1].cuerpo).toMatchObject({ tipo_sistema: "pluvial" });
});
