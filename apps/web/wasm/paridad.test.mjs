// La calculadora en C++ (public/wasm/viga.wasm) da lo mismo que el motor Python de vigas en todos los casos de
// wasm/paridad_viga.json, y el .wasm publicado se compiló desde la versión actual de wasm/viga.cpp. Corre con
// `npm run test:wasm` y en el CI de la web. La otra mitad, que la tabla sigue saliendo del motor Python, la comprueba
// packages/motor-concreto/tests/test_paridad_viga_wasm.py.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const aqui = (ruta) => fileURLToPath(new URL(ruta, import.meta.url));
const tabla = JSON.parse(readFileSync(aqui("./paridad_viga.json"), "utf8"));

async function cargar() {
  const { instance } = await WebAssembly.instantiate(readFileSync(aqui("../public/wasm/viga.wasm")));
  const { memory, verificar_viga, salida } = instance.exports;
  return (entrada) => {
    assert.equal(verificar_viga(...entrada), 1, `entrada rechazada: ${entrada}`);
    return new Float64Array(memory.buffer, salida(), 6 + 3 * 9);
  };
}

function cerca(a, b, que) {
  if (b === null) return assert.equal(a, Infinity, `${que}: se esperaba ∞`);
  assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), `${que}: wasm ${a} ≠ python ${b}`);
}

test("el .wasm publicado se compiló desde la versión actual de viga.cpp", () => {
  const fuente = readFileSync(aqui("./viga.cpp"), "utf8").replace(/\r/g, "");
  const hash = createHash("sha256").update(fuente).digest("hex");
  const compilado = readFileSync(aqui("../public/wasm/viga.wasm.fuente.sha256"), "utf8").trim();
  assert.equal(hash, compilado, "viga.cpp cambió sin recompilar: corre wasm/compilar.sh");
});

test("el WebAssembly da lo mismo que el motor Python en toda la tabla", async () => {
  const calcular = await cargar();
  assert.ok(tabla.casos.length >= 77, `la tabla tiene ${tabla.casos.length} casos`);
  tabla.casos.forEach((caso, i) => {
    const r = calcular(caso.entrada);
    cerca(r[0], caso.wu, `caso ${i} wu`);
    cerca(r[1], caso.Mu, `caso ${i} Mu`);
    cerca(r[2], caso.Vu, `caso ${i} Vu`);
    assert.equal(r[4] === 1, caso.cumple, `caso ${i} cumple`);
    caso.verificaciones.forEach((v, k) => {
      const [dem, cap, cumple] = [r[6 + 3 * k], r[6 + 3 * k + 1], r[6 + 3 * k + 2]];
      if (v === null) return assert.equal(cumple, -1, `caso ${i}, ${tabla.orden[k]}: no debía aplicar`);
      cerca(dem, v[0], `caso ${i}, ${tabla.orden[k]} demanda`);
      cerca(cap, v[1], `caso ${i}, ${tabla.orden[k]} capacidad`);
      assert.equal(cumple === 1, v[2], `caso ${i}, ${tabla.orden[k]} cumple`);
    });
  });
});

test("rechaza las mismas entradas inválidas que el motor", async () => {
  const { instance } = await WebAssembly.instantiate(readFileSync(aqui("../public/wasm/viga.wasm")));
  const f = instance.exports.verificar_viga;
  const base = [300, 500, 4, 5, 3, 200, 2, 40, 21, 420, 420, 10, 5, 6];
  assert.equal(f(...base), 1);
  for (const [i, valor] of [[0, 0], [1, -1], [2, 0], [3, 12], [4, 2], [5, 0], [6, 0], [7, -5], [8, 0], [11, -1], [13, 0], [1, 50]])
    assert.equal(f(...base.map((x, j) => (j === i ? valor : x))), 0, `debía rechazar entrada[${i}] = ${valor}`);
});
