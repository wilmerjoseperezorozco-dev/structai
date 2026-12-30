import { expect, iniciarSesionFalsa, test } from "./soporte";

/**
 * Lo que recibe un buscador: el texto tiene que venir en el HTML del servidor, sin ejecutar JavaScript. La portada llegó
 * vacía a producción (solo un indicador de carga) sin que ninguna prueba lo notara.
 */

/** Texto visible del HTML, sin scripts ni estilos. */
const texto = (html: string) => html.replace(/<(script|style)[\s\S]*?<\/\1>/g, " ").replace(/<[^>]*>/g, " ").replace(/\s+/g, " ");

for (const [ruta, frases, minimo] of [
  ["/", ["Calcula estructuras y consulta normas", "Diseña pórticos de concreto", "Resolución 0330"], 400],
  ["/diagnostico", ["Diagnóstico de vulnerabilidad sísmica de tu vivienda", "10 preguntas", "No sé"], 250],
] as const) {
  test(`${ruta}: el contenido viene en el HTML del servidor`, async ({ request }) => {
    const html = await (await request.get(ruta)).text();
    const t = texto(html);
    for (const f of frases) expect(t).toContain(f);
    expect(t.split(" ").length).toBeGreaterThan(minimo);
    expect(html.match(/<h1[\s>]/g)).toHaveLength(1);
    expect(html).not.toMatch(/<meta name="robots" content="noindex/);
  });
}

test("la portada no da errores de arranque y se queda para quien no tiene sesión", async ({ page }) => {
  const errores: string[] = [];
  page.on("pageerror", (e) => errores.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && /hydrat|did not match/i.test(m.text())) errores.push(m.text());
  });
  await page.goto("/");
  await expect(page.locator("figure canvas")).toBeVisible({ timeout: 30_000 }); // React ya arrancó
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Calcula estructuras y consulta normas");
  expect(errores).toEqual([]);
});

/** Anota si el titular de la portada llega a verse en algún cuadro. */
const vigilarPortada = () => {
  const w = window as unknown as { vioPortada: boolean };
  w.vioPortada = false;
  const mirar = () => {
    const p = document.querySelector(".portada-visitante");
    if (p && p.getClientRects().length > 0) w.vioPortada = true;
    requestAnimationFrame(mirar);
  };
  requestAnimationFrame(mirar);
};
const vioPortada = () => (window as unknown as { vioPortada: boolean }).vioPortada;

test("con sesión no se ve la portada ni un instante", async ({ page }) => {
  await iniciarSesionFalsa(page);
  await page.addInitScript(vigilarPortada);
  await page.goto("/");
  await expect(page.getByLabel("Tu pregunta")).toBeVisible({ timeout: 30_000 });
  expect(await page.evaluate(vioPortada)).toBe(false);
});

test("sin sesión y con ?tab=chat se abre el chat sin pasar por la portada", async ({ page }) => {
  await page.addInitScript(vigilarPortada);
  await page.goto("/?tab=chat");
  await expect(page.getByLabel("Tu pregunta")).toBeVisible({ timeout: 30_000 });
  expect(await page.evaluate(vioPortada)).toBe(false);
});

test("con la sesión vencida la portada vuelve a verse", async ({ page, context }) => {
  await context.addCookies([{ name: "sb-vencida-auth-token", value: "x", domain: "localhost", path: "/" }]);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 30_000 });
});
