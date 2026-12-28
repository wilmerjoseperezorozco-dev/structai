import { expect, iniciarSesionFalsa, test } from "./soporte";

/** Todo campo, botón y enlace visible dice qué es a un lector de pantalla, y ningún campo hace que iOS amplíe la página. */
const RUTAS = ["/?tab=chat", "/?tab=detect", "/nsr10", "/apu", "/aquai", "/geopot", "/cimentaciones", "/vias", "/gerencia", "/priorizacion", "/dashboard", "/catalogo", "/edificio", "/bitacora", "/ajustes", "/perfil", "/proyectos", "/ayuda", "/motores", "/pricing", "/login"];

for (const ruta of RUTAS) {
  test(`${ruta}: los controles tienen nombre`, async ({ page }, info) => {
    await page.route("**/rest/v1/**", (r) => r.fulfill({ json: [], headers: { "access-control-allow-origin": "*", "access-control-allow-headers": "*" } }));
    if (ruta !== "/login") await iniciarSesionFalsa(page);
    await page.goto(ruta);
    await expect(page.locator("button:visible, a:visible, input:visible").first()).toBeVisible({ timeout: 40_000 });
    await expect(page.locator(".animate-spin")).toHaveCount(0, { timeout: 15_000 }).catch(() => undefined);
    const malos = await page.evaluate((celular) => {
      const out: string[] = [];
      for (const e of Array.from(document.querySelectorAll<HTMLElement>("input, select, textarea, button, a[href]"))) {
        if (!e.getClientRects().length || e.closest("nextjs-portal, [aria-hidden=true]") || (e as HTMLInputElement).type === "file") continue;
        const campo = e.matches("input, select, textarea");
        const etiquetas = Array.from((e as HTMLInputElement).labels ?? []).map((l) => l.textContent).join("");
        const imagen = Array.from(e.querySelectorAll("img[alt], svg title, svg[aria-label]")).map((i) => i.getAttribute("alt") ?? i.getAttribute("aria-label") ?? i.textContent).join("");
        const ref = (e.getAttribute("aria-labelledby") ?? "").split(" ").map((id) => document.getElementById(id)?.textContent ?? "").join("");
        const nombre = [e.getAttribute("aria-label"), ref, etiquetas, e.title, campo ? "" : (e.textContent ?? "") + imagen].join("").trim();
        if (!nombre) out.push(`sin nombre: ${e.outerHTML.slice(0, 140)}`);
        if (celular && campo && !e.matches("[type=checkbox], [type=radio], [type=range]") && parseFloat(getComputedStyle(e).fontSize) < 16) out.push(`letra pequeña: ${e.outerHTML.slice(0, 100)}`);
      }
      return Array.from(new Set(out));
    }, info.project.name === "celular");
    expect(malos).toEqual([]);
  });
}
