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
