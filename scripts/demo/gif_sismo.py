"""Anima en GIF la respuesta de los tres pórticos de `simulacion_sismo.py` para el README.

Uso:
    python scripts/demo/simulacion_sismo.py _ salida.json COMMIT.txt elcentro_NS.dat
    python scripts/demo/gif_sismo.py salida.json docs/img/sismo_tres_porticos.gif

`elcentro_NS.dat` es el registro El Centro 1940 N-S (tiempo en s, aceleración en g) de vibrationdata.com;
no se versiona en el repositorio.
"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

ANCHO, ALTO, FPS, T_INI, T_FIN, AMP = 960, 520, 15, 0.0, 14.0, 12.0
TINTA, FONDO, CONCRETO, MUTE, AMARILLO = (17, 17, 17), (255, 255, 255), (216, 216, 212), (93, 93, 88), (255, 230, 0)


def fuente(tam):
    for nombre in ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(nombre, tam)
        except OSError:
            continue
    return ImageFont.load_default()


def main(entrada, salida):
    d = json.load(open(entrada, encoding="utf-8"))
    reg = next(r for r in d["registros"] if r["real"])
    h, dt, ag = d["datos"]["h"], d["dt"], reg["ag"]
    f14, f17, f22 = fuente(14), fuente(17), fuente(22)
    base, tira = ALTO - 120, 70
    esc = (base - 70) / (8 * h)
    agmax = max(abs(a) for a in ag)
    cuadros = []
    paso = 1 / FPS
    t = T_INI
    while t <= T_FIN:
        k = min(len(ag) - 1, round(t / dt))
        im = Image.new("RGB", (ANCHO, ALTO), FONDO)
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, base, ANCHO, base + 14], fill=CONCRETO)
        dr.text((24, 18), "El mismo sismo, tres pórticos", font=f22, fill=TINTA)
        dr.text((24, 46), f"El Centro 1940 N-S, registro real · t = {t:5.2f} s · desplazamientos ×{AMP:g}",
                font=f14, fill=MUTE)
        for q, p in enumerate(reg["porticos"]):
            cx = ANCHO / 3 * (q + 0.5)
            U = p["U"][k]
            xs = [cx] + [cx + u * AMP * esc for u in U]
            ys = [base] + [base - (j + 1) * h * esc for j in range(len(U))]
            der = [(U[j] - (U[j - 1] if j else 0.0)) / h for j in range(len(U))]
            dr.rectangle([cx - 44, base, cx + 44, base + 8], fill=TINTA)
            for j in range(1, len(xs)):
                mal = abs(der[j - 1]) > 0.01
                dr.line([(xs[j - 1], ys[j - 1]), (xs[j], ys[j])], fill=(138, 122, 0) if mal else TINTA, width=5 if mal else 3)
            for j in range(1, len(xs)):
                mal = abs(der[j - 1]) > 0.01
                dr.line([(xs[j] - 30, ys[j]), (xs[j] + 30, ys[j])], fill=TINTA, width=2)
                dr.ellipse([xs[j] - 9, ys[j] - 9, xs[j] + 9, ys[j] + 9], fill=AMARILLO if mal else FONDO, outline=TINTA, width=3)
            texto = f"{p['pisos']} pisos · T1 = {p['T'][0]:.2f} s".replace(".", ",")
            w = dr.textlength(texto, font=f17)
            dr.text((cx - w / 2, base + 20), texto, font=f17, fill=TINTA)
        y0 = ALTO - tira / 2 - 6
        n = len(ag)
        pts = [(24 + i / (n - 1) * (ANCHO - 48), y0 - ag[i] / agmax * (tira / 2 - 8)) for i in range(0, n, 3)]
        dr.line(pts, fill=TINTA, width=1)
        xc = 24 + k / (n - 1) * (ANCHO - 48)
        dr.line([(xc, y0 - tira / 2), (xc, y0 + tira / 2)], fill=(138, 122, 0), width=3)
        dr.text((24, ALTO - tira - 4), f"Aceleración del suelo · pico {reg['pga_g']:.3f} g · amarillo: deriva de piso > 1 % (NSR-10 A.6.4.1)".replace(".", ",", 1),
                font=f14, fill=MUTE)
        cuadros.append(im.convert("P", palette=Image.ADAPTIVE, colors=32))
        t += paso
    cuadros[0].save(salida, save_all=True, append_images=cuadros[1:], duration=round(1000 / FPS), loop=0, optimize=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
