import { expect, iniciarSesionFalsa, test } from "./soporte";

/**
 * Texto legible sobre su fondo real (WCAG 1.4.3). La web pasó de tema oscuro a claro y quedaron rojos, azules y verdes
 * pensados para fondo oscuro: avisos y pestañas activas no se leían. Se mide el color ya compuesto, no el nombre de la clase.
 */

const RUTAS = ["/nsr10", "/apu", "/aquai", "/geopot", "/cimentaciones", "/vias", "/gerencia", "/priorizacion", "/dashboard", "/catalogo", "/edificio", "/pago", "/bitacora"];

for (const ruta of RUTAS) {
  test(`${ruta}: todo el texto se lee`, async ({ page }, info) => {
    test.skip(info.project.name !== "escritorio", "los colores no cambian con el ancho");
    await iniciarSesionFalsa(page);
    await page.goto(ruta);
    await expect(page.locator("main button, main a, main input").first()).toBeVisible({ timeout: 40_000 });
    const malos = await page.evaluate(() => {
      type C = [number, number, number, number];
      const lienzo = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
      const leer = (css: string): C => {
        lienzo.clearRect(0, 0, 1, 1);
        lienzo.fillStyle = css;
        lienzo.fillRect(0, 0, 1, 1);
        const [r, g, b, a] = lienzo.getImageData(0, 0, 1, 1).data;
        return [r, g, b, a / 255];
      };
      const sobre = (a: C, b: C): C => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat(1) as C;
      const fondo = (e: Element | null): C => {
        if (!e) return [255, 255, 255, 1];
        const c = leer(getComputedStyle(e).backgroundColor);
        return c[3] === 1 ? c : sobre(c, fondo(e.parentElement));
      };
      const lum = (c: C) => {
        const [r, g, b] = c.slice(0, 3).map((v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
      };
      const out: string[] = [];
      for (const e of Array.from(document.querySelectorAll("main *"))) {
        const texto = Array.from(e.childNodes).filter((n) => n.nodeType === 3).map((n) => n.textContent!.trim()).join("");
        const s = getComputedStyle(e);
        // Se excluye lo inactivo (WCAG lo exime), lo oculto y lo que va sobre SVG o degradado.
        if (!texto || !e.getClientRects().length || s.visibility === "hidden" || e.closest("svg, [disabled], [aria-hidden=true], [class*=gradient]")) continue;
        const f = fondo(e);
        const [a, b] = [lum(sobre(leer(s.color), f)), lum(f)];
        const razon = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
        const grande = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.6 && Number(s.fontWeight) >= 700);
        if (razon < (grande ? 3 : 4.5)) out.push(`${razon.toFixed(2)} «${texto.slice(0, 40)}» ${e.className}`.slice(0, 160));
      }
      return Array.from(new Set(out));
    });
    expect(malos).toEqual([]);
  });
}

test("/motores no se sale del ancho del celular", async ({ page }, info) => {
  test.skip(info.project.name !== "celular", "solo celular");
  await page.goto("/motores");
  await expect(page.locator("article").first()).toBeVisible();
  const fuera = await page.locator("article").evaluateAll((as) => as.filter((a) => a.getBoundingClientRect().right > innerWidth).length);
  expect(fuera).toBe(0);
});

test("el error de inicio de sesión se lee", async ({ page }, info) => {
  test.skip(info.project.name !== "escritorio", "los colores no cambian con el ancho");
  await page.goto("/login");
  await page.getByLabel("Correo electrónico").fill("alguien@e2e.test");
  await page.getByLabel("Contraseña", { exact: true }).fill("clave-de-prueba-1");
  await page.locator("form").getByRole("button", { name: "Ingresar" }).click();
  const aviso = page.locator("form").getByRole("alert");
  await expect(aviso).toBeVisible();
  await expect(aviso).toHaveCSS("background-color", "rgb(254, 242, 242)");
});
