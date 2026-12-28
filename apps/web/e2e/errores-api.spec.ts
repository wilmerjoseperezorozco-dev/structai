import { expect, test } from "@playwright/test";
import { mensajeDeError } from "../src/lib/error-api";

/** Las cotas físicas (#1508) se explican en español y con el límite; antes salía el texto en inglés de Pydantic. */
const error = (type: string, campo: string, ctx: Record<string, unknown>) => ({ detail: [{ type, loc: ["body", campo], msg: "Input should be…", ctx }] });

test("un valor fuera de cota dice el campo, el límite y que se revise la unidad", () => {
  expect(mensajeDeError(error("less_than_equal", "fy_mpa", { le: 550 }), 422)).toBe("fy_mpa: debe ser 550 o menos; revisa la unidad");
  expect(mensajeDeError(error("greater_than", "fc_mpa", { gt: 0 }), 422)).toBe("fc_mpa: debe ser mayor que 0");
  expect(mensajeDeError(error("less_than_equal", "fc_mpa", {}), 422)).toBe("fc_mpa: Input should be…"); // sin límite no se inventa
});
