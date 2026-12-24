import { expect, iniciarSesionFalsa, test } from "./soporte";

/**
 * Navegación de la app con sesión (#210, F2): barra lateral por sección en escritorio, barra inferior en celular y
 * paleta Ctrl+K que salta a pantallas y motores (los motores salen de motores.json).
 */

test.beforeEach(async ({ page }) => {
  await iniciarSesionFalsa(page);
});

test("escritorio: barra lateral por sección con la pantalla actual marcada", async ({ page }, info) => {
  test.skip(info.project.name !== "escritorio", "la barra lateral es de escritorio");
  await page.goto("/catalogo");
  const lateral = page.getByRole("navigation", { name: "Secciones de la app" });
  await expect(lateral).toBeVisible();
  for (const seccion of ["Calcular", "Obra y costos", "Consultar", "Tu cuenta"]) await expect(lateral.getByText(seccion, { exact: true })).toBeVisible();
  await expect(lateral.getByRole("link", { name: "Catálogo de motores" })).toHaveAttribute("aria-current", "page");
  await expect(lateral.getByRole("link", { name: "Chat normativo" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Navegación principal" })).toBeHidden();
});

test("celular: barra inferior y sin barra lateral", async ({ page }, info) => {
  test.skip(info.project.name !== "celular", "la barra inferior es del celular");
  await page.goto("/catalogo");
  await expect(page.getByRole("navigation", { name: "Navegación principal" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Secciones de la app" })).toBeHidden();
});

test("el chat conserva el mismo menú y las pestañas siguen la dirección", async ({ page }, info) => {
  await page.goto("/?tab=chat");
  const menu = page.getByRole("navigation", { name: info.project.name === "celular" ? "Navegación principal" : "Secciones de la app" });
  await expect(menu.getByRole("link", { name: /^Chat/ })).toHaveAttribute("aria-current", "page");
  await expect(page.getByLabel("Tu pregunta")).toBeInViewport({ ratio: 1 });
  await page.getByRole("button", { name: "Analizar foto" }).click();
  await expect(page).toHaveURL(/tab=detect/);
  await expect(page.getByLabel("Tu pregunta")).toBeHidden();
  await page.getByRole("button", { name: "Pregunta", exact: true }).click();
  await expect(page.getByLabel("Tu pregunta")).toBeVisible();
  await page.getByRole("button", { name: "Analizar foto" }).click();
  await menu.getByRole("link", { name: /^Chat/ }).click();
  await expect(page.getByLabel("Tu pregunta")).toBeVisible({ timeout: 30_000 }); // en `next dev` el enlace sí pide la página
  // El cuadro de la pregunta no queda debajo de la barra inferior.
  const caja = (await page.getByLabel("Tu pregunta").boundingBox())!;
  const barra = info.project.name === "celular" ? (await menu.boundingBox())!.y : page.viewportSize()!.height;
  expect(caja.y + caja.height).toBeLessThanOrEqual(barra);
});

for (const ruta of ["/vias", "/geopot", "/cimentaciones", "/aquai", "/gerencia"]) {
  test(`${ruta}: al final de la página, la barra no tapa el botón`, async ({ page }, info) => {
    test.skip(info.project.name !== "celular", "la barra inferior es del celular");
    await page.goto(ruta);
    const boton = page.getByRole("button", { name: "Calcular", exact: true });
    await expect(boton).toBeVisible({ timeout: 30_000 });
    await page.locator("main").evaluate((m) => m.scrollTo(0, m.scrollHeight));
    const [b, barra] = [await boton.boundingBox(), await page.getByRole("navigation", { name: "Navegación principal" }).boundingBox()];
    expect(b!.y + b!.height).toBeLessThanOrEqual(barra!.y);
  });
}

test.describe("paleta Ctrl+K", () => {
  test.skip(({ isMobile }) => isMobile, "atajo de teclado de escritorio");

  test("busca sin tildes y abre una pantalla con Enter", async ({ page }) => {
    await page.goto("/catalogo");
    await page.keyboard.press("Control+k");
    const caja = page.getByRole("combobox", { name: "Buscar pantalla o motor" });
    await expect(caja).toBeFocused();
    await caja.fill("perfil");
    await expect(page.getByRole("option").first()).toContainText("Perfil");
    await caja.press("Enter");
    // Margen amplio: en `next dev` la primera visita compila la página de destino.
    await expect(page).toHaveURL(/\/perfil$/, { timeout: 30_000 });
    await expect(page.getByRole("dialog")).toHaveCount(0);
  });

  test("un motor sin pantalla abre su ficha filtrada en el catálogo, también estando ya ahí", async ({ page }) => {
    await page.goto("/catalogo");
    await page.keyboard.press("Control+k");
    const caja = page.getByRole("combobox", { name: "Buscar pantalla o motor" });
    await caja.fill("licuacion"); // sin tilde
    await expect(page.getByRole("option", { name: /Potencial de licuación/ })).toBeVisible();
    await caja.press("Enter");
    await expect(page).toHaveURL(/\/catalogo\?q=Potencial/, { timeout: 30_000 });
    await expect(page.getByRole("searchbox")).toHaveValue("Potencial de licuación");

    await page.keyboard.press("Control+k");
    await page.getByRole("combobox", { name: "Buscar pantalla o motor" }).fill("viento");
    await expect(page.getByRole("option").first()).toContainText("Cargas de viento");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/catalogo\?q=Cargas/, { timeout: 30_000 });
    await expect(page.getByRole("searchbox")).toHaveValue("Cargas de viento");
  });

  test("flechas, Esc y búsqueda sin resultados", async ({ page }) => {
    await page.goto("/catalogo");
    await page.getByRole("button", { name: /Buscar/ }).click();
    const caja = page.getByRole("combobox", { name: "Buscar pantalla o motor" });
    await caja.press("ArrowDown");
    await expect(page.getByRole("option").nth(1)).toHaveAttribute("aria-selected", "true");
    await caja.fill("zzzz");
    await expect(page.getByText("Nada coincide con «zzzz»")).toBeVisible();
    await caja.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.getByRole("button", { name: /Buscar/ })).toBeFocused();
  });
});
