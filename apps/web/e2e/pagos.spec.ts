import type { Page } from "@playwright/test";
import { COBROS_ACTIVOS } from "../src/lib/freemium";
import { SUPABASE_FALSO } from "./constantes";
import { expect, iniciarSesionFalsa, test } from "./soporte";

/** Compra de Pro (#210): la API fija el monto, Wompi cobra y el plan depende de lo que la API registró. */

const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" };

async function supabaseCon(page: Page, ruta: string, respuesta: () => unknown) {
  await page.route(`${SUPABASE_FALSO}/**`, (route) => {
    if (route.request().method() === "OPTIONS") return route.fulfill({ status: 204, headers: cors });
    const esta = new URL(route.request().url()).pathname === `/rest/v1/${ruta}`;
    return route.fulfill({ status: esta ? 200 : 404, headers: cors, json: esta ? respuesta() : {} });
  });
}

test("con las compras en pausa no hay ningún camino para pagar", async ({ page, backend }) => {
  test.skip(COBROS_ACTIVOS, "Las compras están activas");
  await iniciarSesionFalsa(page);
  await supabaseCon(page, "profiles", () => [{ email: "a@e2e.test", nombre: "Ana", plan: "free", plan_vence: null }]);
  await page.goto("/pricing");
  await expect(page.getByText("Compras en pausa")).toBeVisible();
  await expect(page.getByRole("button", { name: /Pagar/ })).toHaveCount(0);
  expect(await page.content()).not.toContain("checkout.wompi.co");
  await page.goto("/perfil");
  await expect(page.getByText("Consultas este mes")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/Activa Pro/)).toHaveCount(0);
  expect(backend.peticiones.some((r) => r.ruta === "/pagos/checkout")).toBe(false);
});

test.describe("compra activa", () => {
test.skip(!COBROS_ACTIVOS, "Las compras están en pausa (COBROS_ACTIVOS en lib/freemium.ts)");

test("comprar lleva a la página firmada de Wompi con el período elegido", async ({ page, backend }) => {
  await iniciarSesionFalsa(page);
  backend.ruta("POST /pagos/checkout", () => ({ json: { url: "https://checkout.wompi.co/p/?reference=structai-x", referencia: "structai-x", monto_cop: 59900, dias: 30, es_prueba: true } }));
  await page.route("https://checkout.wompi.co/**", (r) => r.fulfill({ contentType: "text/html", body: "<h1>Wompi</h1>" }));
  await page.goto("/pricing");
  await expect(page.getByRole("button", { name: /^Pagar \$\s?599\.000$/ })).toBeVisible();
  await page.getByText("Para un proyecto o una entrega").click();
  await page.getByRole("button", { name: /^Pagar \$\s?59\.900$/ }).click();
  await page.waitForURL("https://checkout.wompi.co/p/?reference=structai-x");
  expect(backend.peticiones.find((r) => r.ruta === "/pagos/checkout")?.cuerpo).toEqual({ periodo: "mensual" });
});

for (const [caso, r] of [
  ["la API responde 503", { status: 503, json: { detail: "apagado" } }],
  ["la API manda a otro sitio", { status: 200, json: { url: "https://checkout.wompi.co.malo.test/p/" } }],
] as const) {
  test(`si ${caso}, ofrece el link de precio fijo y dice que se activa a mano`, async ({ page, backend }) => {
    await iniciarSesionFalsa(page);
    backend.ruta("POST /pagos/checkout", () => r);
    await page.goto("/pricing");
    await page.getByRole("button", { name: /^Pagar/ }).click();
    await expect(page.getByText(/activamos Pro a mano/)).toBeVisible();
    await expect(page.getByRole("link", { name: /con el link$/ })).toHaveAttribute("href", "https://checkout.wompi.co/l/JcrLsr");
  });
}

test("sin sesión, pagar pide entrar primero", async ({ page, backend }) => {
  await page.goto("/pricing");
  await page.getByRole("button", { name: /^Pagar/ }).click();
  await page.waitForURL("**/login");
  expect(backend.peticiones.some((r) => r.ruta === "/pagos/checkout")).toBe(false);
});

test("quien ya no necesita pagar ve el motivo", async ({ page, backend }) => {
  await iniciarSesionFalsa(page);
  backend.ruta("POST /pagos/checkout", () => ({ status: 409, json: { detail: "Tu plan ya incluye todo lo de Pro y no vence. No necesitas pagar." } }));
  await page.goto("/pricing");
  await page.getByRole("button", { name: /^Pagar/ }).click();
  await expect(page.getByText(/No necesitas pagar/)).toBeVisible();
});

});

test("la vuelta del pago espera la confirmación registrada, aunque la dirección diga aprobado", async ({ page }) => {
  await iniciarSesionFalsa(page);
  let filas: unknown[] = [];
  await supabaseCon(page, "pagos", () => filas);
  await page.goto("/pago?id=1-2-3&status=APPROVED");
  await expect(page.getByRole("heading", { name: "Esperando la confirmación" })).toBeVisible({ timeout: 30_000 });
  filas = [{ estado: "APPROVED", dias_aplicados: 30, vigente_hasta: "2099-01-01T00:00:00+00:00" }];
  await expect(page.getByRole("heading", { name: "Pago aprobado" })).toBeVisible({ timeout: 10_000 });
});

for (const [titulo, fila] of [
  ["Pago aprobado, plan por activar", { dias_aplicados: 0, vigente_hasta: null }],
  ["Ese pago ya se usó", { dias_aplicados: 30, vigente_hasta: "2026-01-01T00:00:00+00:00" }],
] as const) {
  test(`un pago aprobado que no da Pro no dice que está activo: ${titulo}`, async ({ page }) => {
    await iniciarSesionFalsa(page);
    await supabaseCon(page, "pagos", () => [{ estado: "APPROVED", ...fila }]);
    await page.goto("/pago?id=1-2-3");
    await expect(page.getByRole("heading", { name: titulo })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText("ya está activo")).toHaveCount(0);
  });
}

test("si no se puede consultar el pago, no dice que está pendiente", async ({ page }) => {
  await page.clock.install();
  await iniciarSesionFalsa(page);
  let caida = true;
  await page.route(`${SUPABASE_FALSO}/**`, (r) => r.fulfill(caida
    ? { status: 500, headers: cors, json: { message: "caída" } }
    : { status: 200, headers: cors, json: [{ estado: "APPROVED", dias_aplicados: 30, vigente_hasta: "2099-01-01T00:00:00+00:00" }] }));
  await page.goto("/pago?id=1-2-3");
  await expect(page.getByText("Consultando tu pago…")).toBeVisible({ timeout: 30_000 });
  const titulo = page.getByRole("heading", { name: "No pudimos consultar tu pago" });
  for (let i = 0; i < 40 && !(await titulo.isVisible()); i++) { await page.clock.runFor(3000); await page.waitForTimeout(100); }
  await expect(titulo).toBeVisible();
  caida = false;
  await page.getByRole("button", { name: "Volver a consultar" }).click();
  await expect(page.getByRole("heading", { name: "Pago aprobado" })).toBeVisible();
});

test("un período vencido se muestra como Gratis", async ({ page }) => {
  await iniciarSesionFalsa(page);
  await supabaseCon(page, "profiles", () => [{ email: "a@e2e.test", nombre: "Ana", plan: "pro", plan_vence: "2026-01-01T00:00:00+00:00" }]);
  await page.goto("/perfil");
  await expect(page.getByText("Gratis", { exact: true })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/^Activa Pro/)).toHaveCount(COBROS_ACTIVOS ? 1 : 0);
});
