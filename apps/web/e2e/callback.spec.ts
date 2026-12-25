import { expect, test } from "@playwright/test";
import { NextRequest } from "next/server";

import "./entorno";
import { GET } from "../src/app/auth/callback/route";

/**
 * #811: `next` llega en la URL del correo y cualquiera puede cambiarlo. Se prueba la cabecera Location que emite la ruta después
 * de un intercambio PKCE correcto (con el servidor de Supabase simulado), no solo la expresión que valida.
 */
const SITIO = "https://www.structai.online";
const CLAVE = `sb-${new URL(process.env.NEXT_PUBLIC_SUPABASE_URL!).hostname.split(".")[0]}-auth-token-code-verifier`;

async function destino(consulta: string) {
  const r = await GET(new NextRequest(`${SITIO}/auth/callback${consulta}`, { headers: { cookie: `${CLAVE}=${encodeURIComponent('"verificador"')}` } }));
  return new URL(r.headers.get("location")!);
}

test.describe("callback de acceso", () => {
  const original = globalThis.fetch;
  let intercambios = 0;
  test.beforeEach(() => {
    intercambios = 0;
    globalThis.fetch = async (url) => {
      expect(String(url)).toContain("/auth/v1/token?grant_type=pkce");
      intercambios++;
      const usuario = { id: "00000000-0000-4000-8000-000000000001", aud: "authenticated", email: "prueba@example.com", app_metadata: {}, user_metadata: {}, created_at: "2026-01-01T00:00:00Z" };
      return Response.json({ access_token: "a.b.c", refresh_token: "r", token_type: "bearer", expires_in: 3600, expires_at: 4102444800, user: usuario });
    };
  });
  test.afterEach(() => { globalThis.fetch = original; });

  for (const malo of ["@evil.example", "//evil.example", "/\\evil.example", "\\\\evil.example", "https://evil.example", "javascript:alert(1)", ".evil.example", ":443@evil.example", ""]) {
    test(`next=${JSON.stringify(malo)} no saca del sitio`, async () => {
      const u = await destino(`?code=abc&next=${encodeURIComponent(malo)}`);
      expect(intercambios).toBe(1);
      expect([u.origin, u.pathname, u.username]).toEqual([SITIO, "/dashboard", ""]);
    });
  }

  test("un tabulador en medio tampoco cambia de sitio", async () => {
    expect((await destino(`?code=abc&next=${encodeURIComponent("/\t/evil.example")}`)).origin).toBe(SITIO);
  });

  test("los destinos propios se respetan", async () => {
    expect((await destino("?code=abc&next=/restablecer")).pathname).toBe("/restablecer");
    expect((await destino("?code=abc")).pathname).toBe("/dashboard");
  });

  test("sin código vuelve al inicio de sesión", async () => {
    const u = await destino("?next=/restablecer");
    expect([intercambios, u.origin, u.pathname]).toEqual([0, SITIO, "/login"]);
  });
});
