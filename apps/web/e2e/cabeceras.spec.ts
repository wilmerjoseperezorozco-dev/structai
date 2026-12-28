import { expect, test } from "@playwright/test";

/** Las cabeceras de seguridad de next.config.js llegan en cualquier página. */
for (const ruta of ["/", "/login"]) {
  test(`cabeceras de seguridad en ${ruta}`, async ({ request }) => {
    const h = (await request.get(ruta)).headers();
    expect(h["content-security-policy"]).toContain("frame-ancestors 'none'");
    expect(h["x-frame-options"]).toBe("DENY");
    expect(h["x-content-type-options"]).toBe("nosniff");
    expect(h["referrer-policy"]).toBe("strict-origin-when-cross-origin");
  });
}
