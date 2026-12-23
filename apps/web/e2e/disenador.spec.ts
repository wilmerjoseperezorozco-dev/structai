import { expect, iniciarSesionFalsa, test } from "./soporte";
import datos from "../src/data/edificio_portada.json";

/** Diseñador de edificios (#210). La respuesta falsa se arma con el edificio de la portada, que generó el motor. */

const verif = (nombre: string, v: { demanda: number; capacidad: number; unidad: string; norma: string }) =>
  ({ nombre, demanda: v.demanda, capacidad: v.capacidad, unidad: v.unidad, cumple: true, norma: v.norma, nota: "" });

type Cuerpo = { nombre: string; columnas_mm: number[]; vigas_mm: number[][]; divipola: string | null; aa: number };

function respuesta(cuerpo: Cuerpo) {
  const falla = cuerpo.vigas_mm[1][1] < 400; // en esta respuesta falsa, una viga baja del piso 2 no cumple
  return {
    valor: {
      cumple: !falla, fallas: falla ? ["Vigas del nivel 2: ningún refuerzo cumple"] : [],
      deriva: { uso_max: falla ? 1.47 : 0.97, cumple: !falla },
      columnas: datos.columnas.slice(0, cuerpo.columnas_mm.length).map((c) => ({
        piso: c.piso, c: c.cx, c_y: null, n: c.cantidad, biaxial: c.verificaciones[0].demanda,
        diseno: { n_barras: c.barras, n_por_cara: c.por_cara, barra: c.barra, estribo: c.estribo, s_confinamiento_mm: c.s_extremos, s_fuera_mm: c.s_centro, lo_mm: c.lo, verificaciones: [verif("Cortante φ(Vc+Vs) ≥ Ve", c.verificaciones[1])] },
      })),
      vigas: datos.vigas.slice(0, cuerpo.columnas_mm.length).map((v) => ({
        nivel: v.nivel, b: v.b, h: v.h, n: v.cantidad,
        diseno: falla && v.nivel === 2 ? null : { barra: v.barra, n_superior: v.superiores, n_inferior: v.inferiores, estribo: v.estribo, s_confinamiento_mm: v.s_extremos, s_centro_mm: v.s_centro,
          verificaciones: [verif("Flexión superior φMn ≥ Mu", v.verificaciones[0]), verif("Flexión inferior φMn ≥ Mu", v.verificaciones[1]), verif("Cortante φ(Vc+Vs) ≥ Vu", v.verificaciones[2])] },
      })),
      cantidades: { concreto_m3: 115.2, acero_kg: 17615, encofrado_m2: 925, costo_cop: 189600000, co2_kg: 78300, area_construida_m2: 900 },
      memoria: { generado: "2026-12-22T12:00:00+00:00", motor: "orquestador", aviso: "Apoyo al diseño", proyecto: { nombre: cuerpo.nombre },
        datos_entrada: [{ concepto: "Aa / Av", valor: "0.1 / 0.1", unidad: "", referencia: "A.2.3", estado: "ENTRADA", ecuacion: "" }], cargas: [], modelacion: [], diseno: [], no_verifica: ["Cimentación"], advertencias: [] },
      desplazamientos: datos.sismo,
    },
    advertencias: ["Viento no evaluado: queda en NO VERIFICA.", ...(falla ? ["NO CUMPLE: Vigas del nivel 2"] : [])], supuestos: [],
  };
}

const RUTA = "POST /orquestador/edificio-3d/diseno";

test.beforeEach(async ({ page, backend }) => {
  await iniciarSesionFalsa(page);
  backend.ruta(RUTA, (req) => ({ json: respuesta(req.postDataJSON() as Cuerpo) }));
});

test("abre con un edificio diseñado; al fallar una viga lo dice, no muestra cantidades y se comparan las dos", async ({ page, backend }) => {
  await page.goto("/edificio");
  await expect(page.getByText("Cumple lo que el motor verifica")).toBeVisible({ timeout: 40_000 });
  await expect(page.getByText("115,2 m³").first()).toBeVisible();
  await page.getByText("Por revisar: 1 advertencia del motor").click();
  await expect(page.getByText(/Viento no evaluado/)).toBeVisible();
  await expect(page.locator("figure canvas")).toBeVisible({ timeout: 30_000 });

  await page.getByRole("textbox", { name: "Altura de las vigas del piso 2, centímetros" }).fill("25");
  await expect(page.getByText(/Cambiaste los datos/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Imprimir memoria" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Copiar enlace" })).toBeDisabled();
  await page.getByRole("button", { name: "Diseñar", exact: true }).click();
  await expect(page.getByText("No cumple: 1 falla")).toBeVisible();
  await expect(page.getByText(/Las cantidades aparecen cuando/)).toBeVisible();
  await page.getByRole("button", { name: "Vigas del piso 2, no cumple" }).click();
  await expect(page.getByText(/ningún refuerzo cumple. Aumenta la sección de la viga/)).toBeVisible();
  await expect(page.getByText("Faltan piezas por diseñar")).toBeVisible();

  await page.getByRole("button", { name: /^1\. 5 pisos/ }).click();
  await expect(page.getByText("Cumple lo que el motor verifica")).toBeVisible();
  const cuerpos = backend.peticiones.filter((r) => r.ruta === "/orquestador/edificio-3d/diseno").map((r) => r.cuerpo as Cuerpo);
  expect(cuerpos).toHaveLength(2);
  expect(cuerpos[1].vigas_mm[1]).toEqual([350, 250]);
});

test("cambiar de municipio borra el código anterior hasta traer la amenaza nueva", async ({ page, backend }) => {
  backend.ruta("POST /geopot/sismica", () => ({ json: { municipio: "Cali", departamento: "Valle del Cauca", codigo_dane: "76001", aa: 0.25, av: 0.25, zona: "Alta", capacidad_minima: "DES" } }));
  await page.goto("/edificio");
  await expect(page.getByText("Cumple lo que el motor verifica")).toBeVisible({ timeout: 40_000 });
  await page.getByLabel("Municipio").fill("Cali");
  await expect(page.getByText(/Cambiaste el lugar/)).toBeVisible();
  await expect(page.getByLabel("Aa", { exact: true })).toHaveValue("");
  await expect(page.getByRole("button", { name: "Diseñar", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Traer amenaza sísmica" }).click();
  await expect(page.getByText(/amenaza alta, capacidad mínima DES/)).toBeVisible();
  await page.getByRole("button", { name: "Diseñar", exact: true }).click();
  await expect.poll(() => backend.peticiones.filter((r) => r.ruta === "/orquestador/edificio-3d/diseno").length).toBe(2);
  expect(backend.peticiones[backend.peticiones.length - 1].cuerpo).toMatchObject({ divipola: "76001", aa: 0.25, capacidad: "DES" });
});

test("la memoria escapa el nombre que escribe el usuario, y un enlace dañado no rompe la pantalla", async ({ page }) => {
  await page.addInitScript(() => { window.print = () => undefined; });
  await page.goto("/edificio#p=esto-no-es-un-proyecto");
  await expect(page.getByText("Cumple lo que el motor verifica")).toBeVisible({ timeout: 40_000 });
  await page.getByLabel("Nombre").fill('<img src=x onerror="alert(1)">');
  await page.getByRole("button", { name: "Diseñar", exact: true }).click();
  await expect(page.getByText(/Cambiaste los datos/)).toHaveCount(0);
  await page.getByRole("button", { name: "Imprimir memoria" }).click();
  const memoria = page.frameLocator("#memoria-imprimir");
  await expect(memoria.getByText('<img src=x onerror="alert(1)">').first()).toBeAttached({ timeout: 15_000 });
  await expect(memoria.locator("img[src=x]")).toHaveCount(0);
  await expect(memoria.getByText("Lo que esta memoria no verifica")).toBeAttached();
});

test("quitar pisos con el último seleccionado no rompe la vista", async ({ page }) => {
  await page.goto("/edificio");
  await expect(page.getByText("Cumple lo que el motor verifica")).toBeVisible({ timeout: 40_000 });
  await page.getByRole("button", { name: /^Columnas del piso 5/ }).click();
  await expect(page.getByText("Columnas del piso 5", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Quitar piso" }).click();
  await page.getByRole("button", { name: "Quitar piso" }).click();
  await page.getByRole("button", { name: "Diseñar", exact: true }).click();
  await expect(page.getByText(/^3 pisos y/)).toBeVisible();
  await expect(page.getByText("Columnas del piso 5", { exact: true })).toHaveCount(0);
});
