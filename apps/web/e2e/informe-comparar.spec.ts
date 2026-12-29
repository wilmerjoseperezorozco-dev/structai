import { expect, test } from "@playwright/test";
import { hoy } from "../src/lib/bitacora";
import { comparar } from "../src/lib/informe";

test("dos valores distintos nunca se leen iguales, por cercanos que sean (#933)", () => {
  for (const d of [1e-3, 1e-5, 1e-7, 1e-10]) {
    const r = comparar(200 + d, 200, "maximo", "kPa");
    expect(r.valor.replace(" kPa", "")).not.toBe(r.limite.replace("≤ ", "").replace(" kPa", ""));
  }
  expect(comparar(200, 200, "maximo", "kPa").valor).toBe("200 kPa");
});

test("la fecha de la bitácora es la de Colombia (#933)", () => {
  expect(hoy()).toBe(new Date(Date.now() - 5 * 3600e3).toISOString().slice(0, 10));
});
