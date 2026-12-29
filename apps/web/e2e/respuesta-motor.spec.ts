import "./entorno";
import { expect, test } from "@playwright/test";
import { leerConSupuestos, notasDeSupuestos, restaurarSupuestos, supuestosDe } from "../src/lib/supuestos";
import { versionDe } from "../src/lib/version-motores";

/** Lo que la API dice en las cabeceras queda atado a su propia respuesta (#1608, #1610). */
const respuesta = (cabeceras: Record<string, string>, ms = 0) =>
  new Promise<Response>((r) => setTimeout(() => r(new Response('{"cumple":true}', { headers: cabeceras })), ms));
const leer = async (r: Promise<Response>) => leerConSupuestos<object>(await r);

test("dos respuestas a la vez de despliegues distintos: cada una con su versión", async () => {
  const [a, b, sin, mala] = await Promise.all([
    leer(respuesta({ "X-StructAI-Motores": '{"vias":"A"}' }, 30)), leer(respuesta({ "X-StructAI-Motores": '{"vias":"B"}' })),
    leer(respuesta({})), leer(respuesta({ "X-StructAI-Motores": '{"vias":' })),
  ]);
  expect([a, b, sin, mala].map((d) => versionDe(d, "vias"))).toEqual(["A", "B", null, null]);
  expect(versionDe(a, "aquai")).toBeNull();
});

test("los supuestos sobreviven a guardar y reabrir, y se distingue «ninguno» de «no se sabe»", async () => {
  const s = { campo: "x", nombre: "X", tipo: "supone", texto: "1 m" };
  const casos: [string | null, object][] = [
    [JSON.stringify({ lista: [s], omitidos: 2 }), { lista: [s], omitidos: 2, estado: "recibidos" }],
    ['{"lista":[],"omitidos":0}', { lista: [], omitidos: 0, estado: "recibidos" }],
    [JSON.stringify({ lista: [s, { campo: "y" }] }), { lista: [s], omitidos: 1, estado: "recibidos" }],
    [null, { lista: [], omitidos: 0, estado: "sin_cabecera" }],
    ['{"lista":[', { lista: [], omitidos: 0, estado: "ilegible" }],
    ['{"otra":1}', { lista: [], omitidos: 0, estado: "ilegible" }],
  ];
  for (const [cabecera, esperado] of casos) {
    const datos = await leer(respuesta(cabecera === null ? {} : { "X-StructAI-Supuestos": cabecera }));
    expect(supuestosDe(datos)).toEqual(esperado);
    const reabierto = {};
    restaurarSupuestos(reabierto, JSON.parse(JSON.stringify(notasDeSupuestos(datos))));
    expect(supuestosDe(reabierto)).toEqual(esperado);
  }
  const viejo = {}, viejoConLista = {};
  restaurarSupuestos(viejo, { supuestos: [] });
  restaurarSupuestos(viejoConLista, { supuestos: [s] });
  expect([viejo, viejoConLista].map((d) => supuestosDe(d).estado)).toEqual(["sin_cabecera", "recibidos"]);
});
