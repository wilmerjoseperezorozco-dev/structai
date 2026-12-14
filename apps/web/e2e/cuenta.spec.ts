import type { Page, Request } from "@playwright/test";
import { SUPABASE_FALSO } from "./constantes";
import { expect, iniciarSesionFalsa, test } from "./soporte";

/**
 * Pantallas de cuenta y ayuda (#210): Ajustes, Ayuda, guía de la API y sus accesos en la navegación.
 * Supabase se simula aquí mismo: page.route tiene prioridad sobre el bloqueo general de soporte.ts.
 */

interface SupabaseFalso {
  perfiles: unknown[];
  usuario: unknown[];
}

async function simularSupabase(page: Page, perfil: Record<string, unknown>, conteos = { consultas: 3, apu: 5 }) {
  const visto: SupabaseFalso = { perfiles: [], usuario: [] };
  await page.route(`${SUPABASE_FALSO}/**`, async (route) => {
    const req: Request = route.request();
    const url = new URL(req.url());
    const cors = { "access-control-allow-origin": "*", "access-control-expose-headers": "content-range" };
    if (req.method() === "OPTIONS") {
      return route.fulfill({ status: 204, headers: { ...cors, "access-control-allow-headers": "*", "access-control-allow-methods": "*" } });
    }
    if (url.pathname === "/rest/v1/profiles" && req.method() === "GET") return route.fulfill({ headers: cors, json: perfil });
    if (url.pathname === "/rest/v1/profiles" && req.method() === "PATCH") {
      visto.perfiles.push(req.postDataJSON());
      return route.fulfill({ headers: cors, json: [{ id: "u" }] });
    }
    const conteo = url.pathname.endsWith("consultas_history") ? conteos.consultas : url.pathname.endsWith("apu_calculations") ? conteos.apu : null;
    if (conteo !== null) return route.fulfill({ status: 200, headers: { ...cors, "content-range": `*/${conteo}` }, body: "" });
    if (url.pathname === "/auth/v1/user" && req.method() === "PUT") {
      visto.usuario.push(req.postDataJSON());
      return route.fulfill({ headers: cors, json: { id: "u", email: "ingeniero@e2e.test" } });
    }
    return route.fulfill({ status: 404, headers: cors, json: {} });
  });
  return visto;
}

test.beforeEach(async ({ page }) => {
  await iniciarSesionFalsa(page);
});

test("ajustes: muestra el uso del mes y guarda solo nombre, empresa y ciudad", async ({ page }) => {
  const visto = await simularSupabase(page, { nombre: "Ana", empresa: null, ciudad: "Barranquilla", plan: "free" });
  await page.goto("/ajustes");
  await expect(page.getByText("3 de 10")).toBeVisible();
  await expect(page.getByText("5 de 5")).toBeVisible();

  const guardar = page.getByRole("button", { name: "Guardar cambios" });
  await expect(guardar).toBeDisabled();
  await page.getByLabel("Empresa o universidad").fill("  Uninorte  ");
  await guardar.click();
  await expect(page.getByText("Cambios guardados.")).toBeVisible();
  expect(visto.perfiles).toEqual([{ nombre: "Ana", empresa: "Uninorte", ciudad: "Barranquilla" }]);
});

test("ajustes: la contraseña exige 8 caracteres y que coincidan", async ({ page }) => {
  const visto = await simularSupabase(page, { nombre: null, empresa: null, ciudad: null, plan: "pro" });
  await page.goto("/ajustes");
  await expect(page.getByText("sin tope").first()).toBeVisible();

  const cambiar = page.getByRole("button", { name: "Cambiar contraseña" });
  await page.getByLabel("Nueva contraseña", { exact: true }).fill("corta");
  await expect(page.getByText("Usa al menos 8 caracteres.")).toBeVisible();
  await page.getByLabel("Nueva contraseña", { exact: true }).fill("una-clave-larga");
  await page.getByLabel("Repite la nueva contraseña").fill("otra-clave-larga");
  await expect(page.getByText("Las dos contraseñas no coinciden.")).toBeVisible();
  await expect(cambiar).toBeDisabled();

  await page.getByLabel("Repite la nueva contraseña").fill("una-clave-larga");
  await cambiar.click();
  await expect(page.getByText(/Contraseña cambiada/)).toBeVisible();
  expect(visto.usuario).toEqual([expect.objectContaining({ password: "una-clave-larga" })]);
});

test("ayuda: reportar un resultado abre un correo con la plantilla", async ({ page }) => {
  await page.goto("/ayuda");
  const reporte = page.getByRole("link", { name: "Reportar un resultado" });
  const href = decodeURIComponent((await reporte.getAttribute("href")) ?? "");
  expect(href).toContain("mailto:ventas@structai.online");
  expect(href).toContain("Resultado dudoso en StructAI");
  expect(href).toContain("Datos que ingresé:");
  await page.getByText("¿Cuántas consultas y APU tengo?").click();
  await expect(page.getByText(/10 consultas al chat y 5 APU al mes/)).toBeVisible();
});

test("API: los ejemplos muestran el marcador y no el token", async ({ page }) => {
  await page.goto("/desarrolladores");
  await expect(page.getByRole("heading", { name: "Calcular un APU" })).toBeVisible();
  await expect(page.locator("pre").filter({ hasText: "/consultar" })).toContainText("Bearer $TOKEN");
  await expect(page.locator("pre").filter({ hasText: "e2e-token" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: /documentación de la API/ })).toHaveAttribute("href", /\/docs$/);
});

test("API: copiar pone el token de la sesión en el ejemplo", async ({ page, context }, info) => {
  test.skip(info.project.name !== "escritorio", "portapapeles probado en escritorio");
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/desarrolladores");
  const bloque = page.locator("section").filter({ hasText: "Calcular un APU" });
  await bloque.getByRole("button", { name: "Copiar con mi token" }).click();
  await expect(bloque.getByRole("button", { name: "Copiado" })).toBeVisible();
  const copiado = await page.evaluate(() => navigator.clipboard.readText());
  expect(copiado).not.toContain("$TOKEN");
  expect(copiado).toMatch(/Authorization: Bearer \S+/);
});

test("navegación: Conectar en la barra lateral y accesos desde Perfil en el celular", async ({ page }, info) => {
  if (info.project.name === "escritorio") {
    await page.goto("/ayuda");
    const lateral = page.getByRole("navigation", { name: "Secciones de la app" });
    await expect(lateral.getByText("Conectar", { exact: true })).toBeVisible();
    await expect(lateral.getByRole("link", { name: "API" })).toBeVisible();
    await expect(lateral.getByRole("link", { name: "Ayuda" })).toHaveAttribute("aria-current", "page");
  } else {
    await simularSupabase(page, { email: "ingeniero@e2e.test", nombre: null, empresa: null, ciudad: null, plan: "free", consultas_mes: 0 });
    await page.goto("/perfil");
    await page.getByRole("navigation", { name: "Cuenta" }).getByRole("link", { name: /Ayuda/ }).click();
    await expect(page).toHaveURL(/\/ayuda$/, { timeout: 30_000 });
  }
});
