import "./entorno";
import { expect, iniciarSesionFalsa, test } from "./soporte";
import { readFileSync } from "node:fs";
import datos from "../src/data/edificio_portada.json";
import { MODELO_PORTADA } from "../src/components/portada/edificio";
import { edificioDxf } from "../src/lib/edificio-dxf";
import { PLANTILLAS, RECUBRIMIENTO_MM, aEnlace, deEnlace, modeloDe, solicitudDe, type Diseno } from "../src/lib/edificio-api";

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

test("la dirección de la losa viaja al motor solo si se define", async ({ page, backend }) => {
  await page.goto("/edificio");
  await expect(page.getByText("Cumple lo que el motor verifica")).toBeVisible({ timeout: 40_000 });
  await page.getByRole("combobox", { name: /^Losa/ }).selectOption({ label: "Viguetas paralelas a X" });
  await page.getByRole("button", { name: "Diseñar", exact: true }).click();
  await expect.poll(() => backend.peticiones.filter((r) => r.ruta === "/orquestador/edificio-3d/diseno").map((r) => (r.cuerpo as { losa?: string }).losa)).toEqual([undefined, "una_x"]);
  // Un enlace compartido la conserva: perderla daría otro diseño, con menos carga en las vigas principales.
  const p = { ...PLANTILLAS[0].proyecto, losa: "una_y" as const };
  expect(deEnlace(aEnlace(p))).toEqual(p);
  expect(deEnlace(aEnlace({ ...p, losa: "otra" as never }))).toBeNull();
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

test("el DXF se descarga con el edificio en pantalla y no se ofrece si no cumple", async ({ page }) => {
  await page.goto("/edificio");
  const boton = page.getByRole("button", { name: "Descargar DXF" });
  await expect(boton).toBeEnabled({ timeout: 40_000 });
  await page.getByLabel("Nombre").fill("Torre Peñón/2");
  await expect(boton).toBeDisabled(); // los datos ya no son los del dibujo
  await page.getByRole("button", { name: "Diseñar", exact: true }).click();
  await expect(boton).toBeEnabled();
  const [bajada] = await Promise.all([page.waitForEvent("download"), boton.click()]);
  expect(bajada.suggestedFilename()).toBe("Torre-Penon-2.dxf");
  const dxf = readFileSync((await bajada.path())!, "latin1");
  expect(dxf).toContain("AC1009");
  expect(dxf).toContain("Torre Pe\\U+00F1\\U+00F3n/2");
  await page.getByRole("textbox", { name: "Altura de las vigas del piso 2, centímetros" }).fill("25");
  await page.getByRole("button", { name: "Diseñar", exact: true }).click();
  await expect(page.getByText("No cumple: 1 falla")).toBeVisible();
  await expect(boton).toBeDisabled();
});

test("el DXF dibuja las barras y las piezas que dio el motor", async ({}, info) => {
  test.skip(info.project.name !== "escritorio", "sin navegador");
  const dxf = edificioDxf(MODELO_PORTADA, "Ejemplo", "Barranquilla");
  const pares = dxf.split("\r\n");
  expect(pares.every((l) => /^[\x20-\x7e]*$/.test(l))).toBe(true);
  const entidades: string[][] = [];
  for (let i = 0; i + 1 < pares.length; i += 2) {
    if (pares[i] === "0") entidades.push([pares[i + 1]]);
    else entidades[entidades.length - 1]?.push(`${pares[i]}=${pares[i + 1]}`);
  }
  const cuantas = (tipo: string, capa: string) => entidades.filter((e) => e[0] === tipo && e.includes(`8=${capa}`)).length;
  const m = MODELO_PORTADA;
  const barras = m.columnas.reduce((s, c) => s + c.barras, 0) + m.vigas.reduce((s, v) => s + v.superiores + v.inferiores, 0);
  expect(cuantas("CIRCLE", "ESTR-REFUERZO")).toBe(barras);
  expect(() => edificioDxf({ ...m, vigas: m.vigas.map((v) => ({ ...v, cumple: false })) }, "x", "x")).toThrow(/sin un refuerzo/);
  expect(dxf).not.toContain(" 0 mm"); // sin zona de confinamiento no se habla de extremos
  const conZona = edificioDxf({ ...m, columnas: m.columnas.map((c) => ({ ...c, lo: 500, s_extremos: 100, s_centro: 150 })) }, "x", "x");
  expect(conZona).toContain("cada 100 mm en 500 mm");
  // Los avisos del motor van en el plano, partidos en renglones (#210).
  const conAviso = edificioDxf(m, "x", "x", ["Viento no evaluado", "palabra ".repeat(40).trim()]);
  expect(conAviso).toContain("ADVERTENCIAS DEL MOTOR");
  expect(conAviso).toContain("- Viento no evaluado");
  expect(dxf).not.toContain("ADVERTENCIAS DEL MOTOR");
});

test("el dibujo toma el veredicto y el recubrimiento del cálculo (#559)", async ({}, info) => {
  test.skip(info.project.name !== "escritorio", "sin navegador");
  const p = PLANTILLAS[0].proyecto;
  const cuerpo = solicitudDe(p);
  expect(cuerpo.recubrimiento_mm).toBe(RECUBRIMIENTO_MM);
  const d = respuesta(cuerpo as unknown as Cuerpo) as unknown as Diseno;
  expect(modeloDe(p, d).recubrimiento_mm).toBe(cuerpo.recubrimiento_mm);
  expect(modeloDe(p, d).columnas.every((c) => c.cumple)).toBe(true);
  d.valor.columnas[0].diseno!.verificaciones[0].cumple = false;
  d.valor.columnas[1].biaxial = 1.2;
  d.valor.vigas[0].diseno!.verificaciones[0].cumple = false;
  const m = modeloDe(p, d);
  expect(m.columnas.map((c) => c.cumple).slice(0, 2)).toEqual([false, false]);
  expect(m.vigas[0].cumple).toBe(false);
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
