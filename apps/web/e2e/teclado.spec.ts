import { etiqueta, filtrar, insertar, MAGNITUDES, tecladoVisible } from "../src/lib/magnitudes";
import { abrirChat, expect, test } from "./soporte";

const cual = (clave: string) => MAGNITUDES.find((m) => m.clave === clave)!;

test("está oculto si nadie lo enciende", () => {
  expect([undefined, "", "0", "true"].map(tecladoVisible)).toEqual([false, false, false, false]);
});

test("cada etiqueta dice el nombre, el símbolo y cómo se pronuncia, sin repetirse", () => {
  const todas = MAGNITUDES.map(etiqueta);
  expect(new Set(todas).size).toBe(MAGNITUDES.length);
  for (const m of MAGNITUDES) {
    expect(etiqueta(m)).toContain(m.nombre);
    expect(etiqueta(m)).toContain(m.simbolo);
    if (/[^A-Za-z0-9]/.test(m.simbolo)) expect(etiqueta(m), m.simbolo).toMatch(/\([a-záéíóúA-Z0-9 ]+\)/); // ningún signo sin pronunciar
  }
  expect(etiqueta(cual("cuantia"))).toBe("cuantía de refuerzo, símbolo ρ (ro)");
});

test("busca sin tildes, por símbolo y por como suena, y conserva los dos significados", () => {
  expect(filtrar("cuantia").map((m) => m.clave)).toEqual(["cuantia"]);
  for (const q of ["ρ", "ro"]) expect(filtrar(q).slice(0, 2).map((m) => m.clave)).toEqual(["cuantia", "densidad"]);
  expect(filtrar("zzz")).toEqual([]);
});

test("inserta en el cursor sin tocar lo demás", () => {
  expect(insertar("¿Cuál es la mínima?", 11, 11, cual("cuantia"))).toEqual({ texto: "¿Cuál es la cuantía de refuerzo ρ mínima?", cursor: 33 });
  expect(insertar("", 0, 0, cual("cuantia")).texto).toBe("cuantía de refuerzo ρ ");
});

test("se usa completo con el teclado y devuelve el foco", async ({ page }) => {
  await abrirChat(page);
  const cuadro = page.getByLabel("Tu pregunta");
  await cuadro.fill("mínima en vigas");
  await cuadro.press("Home");
  const boton = page.getByRole("button", { name: "Insertar una magnitud" });
  await expect(boton).toHaveAttribute("aria-expanded", "false");
  await boton.focus();
  await page.keyboard.press("Enter");
  const panel = page.getByRole("dialog", { name: "Insertar una magnitud" });
  const buscar = panel.getByRole("searchbox", { name: "Busca por nombre o símbolo" });
  await expect(buscar).toBeFocused();
  await expect(panel.getByRole("listitem")).toHaveCount(MAGNITUDES.length);

  await page.keyboard.press("ArrowDown");
  await expect(panel.getByRole("listitem").first().getByRole("button")).toBeFocused();
  await expect(panel.locator("li button[tabindex='0']")).toHaveCount(1);
  await page.keyboard.press("End");
  await expect(panel.getByRole("listitem").last().getByRole("button")).toBeFocused();
  await page.keyboard.press("Home");
  await page.keyboard.press("ArrowUp");
  await expect(buscar).toBeFocused();

  await page.keyboard.type("cuantia");
  await expect(panel.getByRole("status")).toHaveText(/^1 magnitud\./);
  await page.keyboard.press("ArrowDown");
  await expect(panel.getByRole("button", { name: "cuantía de refuerzo, símbolo ρ (ro)" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(cuadro).toHaveValue("cuantía de refuerzo ρ mínima en vigas");
  await expect(cuadro).toBeFocused();
  await expect(page.getByText("Se escribió cuantía de refuerzo")).toBeAttached();

  await boton.click();
  await page.keyboard.press("Escape");
  await expect(panel).toBeHidden();
  await expect(boton).toBeFocused();
});

test("contraste, tamaño de los botones y ancho de la pantalla", async ({ page }) => {
  await abrirChat(page);
  await page.getByRole("button", { name: "Insertar una magnitud" }).click();
  const r = await page.getByRole("dialog", { name: "Insertar una magnitud" }).evaluate((panel) => {
    const lienzo = document.createElement("canvas").getContext("2d")!;
    const lum = (css: string) => {
      lienzo.fillStyle = "#fff"; lienzo.fillRect(0, 0, 1, 1); lienzo.fillStyle = css; lienzo.fillRect(0, 0, 1, 1);
      const [r, g, b] = Array.from(lienzo.getImageData(0, 0, 1, 1).data).map((v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const razon = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)]; return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
    const fondo = getComputedStyle(panel).backgroundColor;
    const textos = Array.from(panel.querySelectorAll("h2, label, p, button, li span")).map((e) => razon(getComputedStyle(e).color, fondo));
    return { texto: Math.min(...textos), borde: razon(getComputedStyle(panel.querySelector("input")!).borderTopColor, fondo),
      alto: Math.min(...Array.from(panel.querySelectorAll("button, input")).map((e) => e.getBoundingClientRect().height)),
      cabe: panel.getBoundingClientRect().right <= innerWidth && panel.getBoundingClientRect().top >= 0,
      cuadro: document.querySelector("textarea")!.getBoundingClientRect().bottom <= innerHeight, lista: panel.querySelector("ul")!.clientHeight };
  });
  expect(r.texto).toBeGreaterThanOrEqual(4.5);
  expect(r.borde).toBeGreaterThanOrEqual(3);
  expect(r.alto).toBeGreaterThanOrEqual(44);
  expect(r.cabe).toBe(true);
  expect(r.cuadro).toBe(true);        // el cuadro de la pregunta sigue a la vista
  expect(r.lista).toBeGreaterThan(130); // se ven al menos tres magnitudes
});
