import { expect, test } from "./soporte";
import datos from "../src/data/edificio_portada.json";

/** Edificio 3D de la portada (#210): se elige, se mueve y, sin WebGL, la misma información sigue disponible. */

const pct = (u: number) => `${Math.round(u * 100)} %`;

test("con 3D: elegir una columna muestra su refuerzo y se vuelve al edificio", async ({ page }) => {
  const errores: string[] = [];
  page.on("pageerror", (e) => errores.push(e.message));
  await page.goto("/");
  await expect(page.locator("figure canvas")).toBeVisible({ timeout: 30_000 });

  const c = datos.columnas[0];
  await page.getByRole("button", { name: /^Columnas del piso 1,/ }).click();
  await expect(page.getByText("Columnas del piso 1", { exact: true })).toBeVisible();
  await expect(page.getByText(new RegExp(`${c.barras} barras n\\.º ${c.barra} y estribos`))).toBeVisible();
  await expect(page.getByText("NSR-10 C.10.3")).toBeVisible();
  await page.getByRole("button", { name: "Ver todo el edificio" }).click();
  await expect(page.getByText("Este edificio lo diseñó el motor")).toBeVisible();

  await page.getByRole("button", { name: "en X" }).click();
  await expect(page.getByText(/aumentados 8 veces/)).toBeVisible();
  expect(errores).toEqual([]);
});

test("con 3D: tocar el edificio elige una pieza y arrastrar no", async ({ page }, info) => {
  test.skip(info.project.name !== "escritorio", "arrastre con ratón");
  await page.goto("/");
  const lienzo = page.locator("figure canvas");
  await expect(lienzo).toBeVisible({ timeout: 30_000 });
  const r = (await lienzo.boundingBox())!;
  const [x, y] = [r.x + r.width / 2, r.y + r.height / 2];
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 90, y, { steps: 6 });
  await page.mouse.up();
  await expect(page.getByRole("button", { name: "Ver todo el edificio" })).toHaveCount(0);

  // La fachada tiene huecos: se recorre una línea hasta dar con una pieza.
  for (let k = 0; k < 12; k++) {
    await page.mouse.click(x - 120 + 20 * k, y);
    if (await page.getByRole("button", { name: "Ver todo el edificio" }).count()) break;
  }
  await expect(page.getByRole("button", { name: "Ver todo el edificio" })).toBeVisible();
});

test("sin WebGL queda la imagen y los botones siguen informando", async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, tipo: string, ...resto: unknown[]) {
      return tipo.startsWith("webgl") ? null : (original as (...a: unknown[]) => unknown).call(this, tipo, ...resto);
    } as typeof original;
  });
  await page.goto("/");
  await expect(page.getByRole("img", { name: /Pórtico de concreto de cinco pisos/ })).toBeVisible();
  await page.getByRole("button", { name: "Cortante", exact: true }).click();
  const cortante = datos.vigas[1].verificaciones.find((v) => v.nombre === "Cortante")!;
  await page.getByRole("button", { name: `Vigas del piso 2, ${pct(cortante.u)}` }).click();
  await expect(page.getByText("Vigas del piso 2", { exact: true })).toBeVisible();
  await expect(page.locator("figure canvas")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "en X" })).toHaveCount(0);
});
