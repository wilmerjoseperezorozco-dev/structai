"""Escribe packages/structai/formulas_nsr10.json con las fórmulas de la NSR-10 (#1544, #1550).

formulas_pdf.py las lee de la geometría del PDF; todas se compararon con el recorte de la página oficial. Las que el programa
no resuelve bien se quitan (QUITAR y formulas_descartadas.json) y se escriben a mano mirando la página (A_MANO;
en el Título F, formulas_correcciones_f.json, que guarda lo leído y lo corregido). Si la página trae una errata evidente, la fórmula lo dice.

Uso: python formulas_revisadas.py salida_de_formulas_pdf.json"""
import json
import re
import sys
from pathlib import Path

DESTINO = Path(__file__).resolve().parents[3] / "packages" / "structai" / "formulas_nsr10.json"
DESCARTADAS = json.loads(Path(__file__).with_name("formulas_descartadas.json").read_text(encoding="utf-8"))["descartadas"]
CORRECCIONES = json.loads(Path(__file__).with_name("formulas_correcciones_f.json").read_text(encoding="utf-8"))["correcciones"]
_DEFINICION_R = re.compile(r"^R?'?·?\(?(?:E = F[sSp]/R|R = φa·φp·φr·R0)")          # se repite en 20 artículos; solo sirve en A.3.3.3
QUITAR = {
    "C.10.10.6.1": ("0.2E",),                 # la página imprime «El» por «E» en Ec·Ig
    "C.12.2.3": ("(cb + Ktr/db)",),           # impresa en línea sin paréntesis; la ecuación completa ya la trae bien
    "C.13.6.4.2": ("(x/y)",), "C.14.8.3": ("1 − ",), "C.18.6.2.1": ("Ppx = Ppj·e",), "C-A.3.3.1": ("∑",), "C-D.5.2.2": ("Nb = 3.9",),
    "C-G.4.6": ("k=", "k ="), "F.2.10.8": ("Pp = ",),         # imprime «AI» por A1
}
A_MANO = {
    "A.4.2.1": ["T = 2π·√(Σ(mi·δi²)/Σ(fi·δi)) (A.4.2-1)"],
    "A.4.2.2": ["Ct = 0.0062/√Cw con α = 1.00 (alternativa para muros estructurales de concreto o mampostería)"],
    "A.5.4.2": ["M̄j = Σ(m = 1 a p) M̄mj ≥ 0.90·M"],
    "A.5.4.3": ["Vmj = Sam·g·M̄mj"],
    "A.6.2.4": ["δtot,j = |δcm,j| + |δt,j| + |δpd,j|"],
    "A.6.3.1.2": ["Δmáx del piso i = √(Σ(j = 1 a 2)(δtot,j del piso i − δtot,j del piso i−1)²)"],
    "A.12.3.1": ["Sad = 1.5·Ad·S̄/T (A.12.3-1)"], 
    "A.12.3.3": ["TCd = 0.5·S̄ (A.12.3-3)"],
    "A.12.3.4": ["TLd = 2.4·S̄ (A.12.3-5)", "Sad = 1.5·Ad·S̄·TLd/T² (A.12.3-6)"],
    "B.4.5.2": ["r = 1.0 para i = n hasta n − 4; r = 1.0 + 0.10·(i − n + 4) para i = n − 5 hasta n − 8 (la página imprime «in + 4»); "
                "r = 0.5 para i = n − 9 en adelante"],
    "B.6.5.8.1": ["Q = √(1/(1 + 0.62·((B + h)/Lz̄)^0.63)) (B.6.5-4)", "Lz̄ = ℓ·(z̄/10)^ε̄"],
    "B.6.5.8.2": ["gR = √(2·ln(3600·n1)) + 0.577/√(2·ln(3600·n1))", "R = √((1/β)·Rn·Rh·RB·(0.53 + 0.47·RL))",
                  "Rn = 7.47·N1/(1 + 10.3·N1)^(5/3)", "Rℓ = 1/η − (1/(2·η²))·(1 − e^(−2·η))",
                  "η = 4.6·n1·h/V̄z̄ para Rh; η = 4.6·n1·E·B/V̄z̄ para RB; η = 15.4·n1·L/V̄z̄ para RL", "V̄z̄ = b̄·(z̄/10)^ᾱ·V"],
    "D.3.7.5": ["Rm = (2h/(75 + 3h))·f'cu + (50·kp/(75 + 3h))·f'cp ≤ 0.8·f'cu (D.3.7-1)", "f'm = 0.75·Rm (D.3.7-2)"],
    "D.10.7.6.1": ["ΔPui = |Mu·Aci·(xi − x̄)/Ict|", "x̄ = Σ(Aci·xi)/Act", "Ict = Σ Aci·(xi − x̄)²"],
    "D.5.8.4.2": ["Vm = 0.30·Amv·√f'm + 0.25·Pu si Mu/(Vu·d) ≤ 0.25",
                  "Vm = [0.33 − 0.13·Mu/(Vu·d)]·Amv·√f'm + 0.25·Pu si 0.25 < Mu/(Vu·d) < 1.00",
                  "Vm = 0.20·Amv·√f'm + 0.25·Pu si Mu/(Vu·d) ≥ 1.00"],
    "D.5.8.4.4": ["Vn máx = 0.50·Amv·√f'm si Mu/(Vu·d) ≤ 0.25", "[0.56 − 0.23·Mu/(Vu·d)]·Amv·√f'm si 0.25 < Mu/(Vu·d) < 1.00",
                  "0.33·Amv·√f'm si Mu/(Vu·d) ≥ 1.00"],
    "E.3.6.4": ["Lmín = Mo·Ap/t"], "E.3.6.6": ["|(Σ(Lmi·b)/ΣLmi − B/2)/B| ≤ 0.15 (E.3.6-2)"], "E.7.8.2": ["|(Σ(Lmi·b)/ΣLmi − B/2)/B| ≤ 0.15"],
    "G.2.2.3.7": ["N = P·Q/(P·sen^n α + Q·cos^n α)"], "G.3.3.2.2": ["Cℓ = (3000/ℓ)^b, con ℓ en mm (G.3.3-1)"],
    "G.3.3.4.3": ["CL = (1 + FbE/F*b)/1.9 − √(((1 + FbE/F*b)/1.9)² − (FbE/F*b)/0.95)", "F*b = Fb·Cd·Cm·Ct·CF·Ci·Cr"],
    "G.3.5.2": ["F'θ = F*c·F'p/(F*c·sen²θ + F'p·cos²θ)"],
    "G.4.3.5": ["Cp = (1 + FCE/F*c)/(2C) − √(((1 + FCE/F*c)/(2C))² − (FCE/F*c)/C)"], "G.4.3.6": ["F'c = Cp·F*c"],
    "G.4.3.9.4": ["Cp = Kf·(1 + FCE/F'c)/(2C) − √(((1 + FCE/F'c)/(2C))² − (FCE/F'c)/C) (tal como está impresa)"],
    "G.4.3.9.4.2": ["Fv,efi = Kf·Qi·Vd/(l1·d1) (G.4.3-15)"], "G.4.5": ["Δdc = P·ℓu/(An·E'0.5)"], "G.4.6.2": ["Cd = (340/D)^(1/9) (G.4.6.2-5)"],
    "G.5.1": ["ft/F't + fb/F*b ≤ 1.0", "(fb − ft)/F**b ≤ 1.0", "ft/F't + fb1/F*b1 + fb2/F*b2 ≤ 1.0", "(fb1 − ft)/F**b1 ≤ 1.0",
              "(fb2 − ft)/F**b2 ≤ 1.0"],
    "G.6.12": ["W' = W·CD·Cm·Ct·Cf"], "G.6.13.13": ["P' = P·CD·Cm·Ct·CpL·Cg"],
    "G.12.8.9.3": ["Δ = (5/384)·(ω·l⁴/(E·I))·K"], "G.12.8.9.6": ["l/De ≤ 15"], "G.12.8.10.10": ["I = Σ(Ai·di²) + ΣIi"],
    "G.12.8.12.2": ["fp = 3·R·De/(2·t²·l) ≤ F'p (G.12.8-11)"], "G.12.9.2.2": ["λ = le/r"], "G.12.9.2.5": ["I = Σ(Ai·di²) + ΣIi"],
    "G.12.11.3.8": ["N = P·Q/(P·sen²α + Q·cos²α)"], "G.12.12.4.10": ["Fi0.05 = F̄i·(1 − 1.645·COVi)"],
    "H.2.4.1": ["τf = c' + σ'·tan φ'"], "H.4.7.2": ["τL = (2/3)·τF", "α = 0.2 + 0.8·exp[0.35 − (2·Su/PA)] ≤ 1.0"],
    "H.5.1.2.2": ["PV + Σq < Su·Nc/FSBM"], "H.6.4.3.2": ["Kh = (1 − sen φ')·RSC^(sen φ')"], "H.6.4.3.3": ["Kh = (1 − sen φ')·RSC^(sen φ')·(1 + sen β)"],
    "H.9.3.5": ["δw = Σ α·cw·Hi·log(σv/σt)"],
    "J.3.5.4.3": ["R0 = 14.74·(W/P)^0.7 + 0.552·(e^1.6/kc^0.2)·[1 + 6.085×10⁻⁵·((Ta/dc)·Cc·e·(L + e))^0.8] (J.3.5-3, tal como está impresa)"],
    "K.4.2.5.2": ["Fg = Wo − D", "D = 0.0256·tg", "D = 0.0256·tg·sen θ"], "K.4.2.5.6": ["Fg = 2·Fu + D", "Fg = 8·Fc/A + D", "Fg = Fa + D"],
    "K.4.2.8.6.1": ["Dlibre = 2·c1·(1 + (hp·c2)/(bp·c1))"],
    "B.6.5.11.1.1": ["Ri = 1.0, o bien Ri = 0.5·(1 + 1/√(1 + Vi/(11000·Aog))) ≤ 1.0 (B.6.5-14)"],
    "C.10.10.6.1": ["EI = (0.2·Ec·Ig + Es·Ise)/(1 + βdns)"],
    "C.11.4.6.3": ["Av,mín = 0.062·√f'c·bw·s/fyt ≥ 0.35·bw·s/fyt (C.11-13)"],
    "C.13.6.4.2": ["C = Σ(1 − 0.63·x/y)·(x³·y/3) (C.13-6)"],
    "C.14.8.3": ["Mu = Mua/(1 − 5·Pu·ℓc²/(0.75·48·Ec·Icr)) (C.14-6)"],
    "C.18.6.2.1": ["Ppx = Ppj·e^(−(K·ℓpx + μp·αpx)) (C.18-1)"],
    "C-A.3.3.1": ["Σ(Asi/(bs·si))·sen αi ≥ 0.003"],
    "C-D.5.2.2": ["Nb = 3.9·λ·√f'c·hef^(5/3) (C-D-8)"],
    "C-G.4.6": ["k = √((n·ρ)² + 2·n·ρ) − n·ρ", "k = √(n²·(ρ + ρ')² + 2·n·(ρ + ρ'·d'/d)) − n·(ρ + ρ')"],
    "F.4.2.1.1.2": ["wf = (0.061·t·d·E/fav)^(1/2)·(100·cf/d)^(1/4) (F.4.2.1-1)"],      # con √ y ⁴√ juntas el modelo ponía ⁴√ en las dos
    # F.2: las que formulas_pdf.py no arma o arma mal, miradas en la página
    "C-D.5.2.4": ["ψec,N = 1/(1 + 2e'N/(3hef)) (C-D-9)"],
    "F.2.3.2.2.2": ["Ni = 0.002Yi (F.2.3.2-1)"], "F.2.3.2.3": ["τb = 1.0 cuando Pu/Py ≤ 0.5 (F.2.3.2-2a)"],
    "F.2.5.7.1": ["Qs = 0.69E/(Fy·(b/t)²) si b/t ≥ 1.03·√(E/Fy), perfiles laminados (F.2.5.7-6)", "Qs = 0.90E·kc/(Fy·(b/t)²) si b/t > 1.17·√(E·kc/Fy), miembros armados (F.2.5.7-9)",
                  "Qs = 0.53E/(Fy·(b/t)²) si b/t > 0.91·√(E/Fy), ángulos sencillos (F.2.5.7-12)", "Qs = 0.69E/(Fy·(d/t)²) si d/t > 1.03·√(E/Fy), almas en T (F.2.5.7-15)"],
    "F.2.7.2.2": ["Ist ≥ b·tw³·j (F.2.7.2-7)"],
    "F.2.9.2.2.2": ["Pno = Pp, secciones compactas (F.2.9.2-9a)", "Pno = Pp − ((Pp − Py)/(λr − λp)²)·(λ − λp)², secciones no compactas (F.2.9.2-9c)",
                    "Fcr = 0.72Fy/[(D/t)·(Fy/Es)]^0.2, secciones circulares rellenas (F.2.9.2-11)"],
    "F.2.9.8.3.3": ["(Qrt/(φt·Qnt))^(5/3) + (Qrv/(φv·Qnv))^(5/3) ≤ 1.0 (F.2.9.8-6)"],
    "F.2.10.2.4": ["Rnx = ΣFnwix·Awei; Rny = ΣFnwiy·Awei (F.2.10.2-6)"],
    "F.2.10.8": ["Pp = 0.85f'c·A1 (F.2.10.8-1)", "Pp = 0.85f'c·A1·√(A2/A1) ≤ 1.7f'c·A1 (F.2.10.8-2)"],
    "F.2.11.3.2": ["Mn·sen θ = Fy·t²·Db·[3.0/(1 − 0.81·β)]·Qf (F.2.11.3-3)", "Pu/(φPn) + Mu-ip/(φMn-ip) + Mu-op/(φMn-op) ≤ 1.0 (F.2.11.3-5)"],
    "F.2.11.3.3": ["Pu/(φPn) + Mu-ip/(φMn-ip) + Mu-op/(φMn-op) ≤ 1.0 (F.2.11.3-14)"],
    "F.2.16.1": ["Cp + 0.9Cs ≤ 0.25 (F.2.16.1-1)", "Id ≥ 3940·S⁴ (F.2.16.1-2)"],
    "F.2.18.2.4.3.2.3": ["Fcr(T) = (Cb·π²·E(T)/(Lb/rts)²)·√(1 + 0.078·(Jc/(Sx·ho))·(Lb/rts)²) (F.2.18.2-4)"],
    "F.2.20.2.2": ["Pbr = 0.01Pu (F.2.20.2-3)"], "F.2.20.3.2.1": ["βTb = βT/(1 − βT/βsec) (F.2.20.3-6)"],
    "F.2.21.3.2": ["Ni = 2.1·(Δ/L)·Yil ≥ 0.0042·Yil (F.2.21.3-2)"],
    "F.2.22.2.1": ["Pe1 = π²·EI*/(K1·L)² (F.2.22.2-4)"],
}


def pulir(t: str) -> str:
    """«Mcr = ((fr·Ig)/yt)» se lee mejor «Mcr = (fr·Ig)/yt»; y la inercia impresa como ele después de una cifra."""
    t = re.sub(r"(?<=\d)lg\b", "Ig", t).replace("·ó·", " ó ")
    t = re.sub(r"(?<=\d)\. (?=\d)", ".", t)
    t = re.sub(r"\b(sen²?|cos²?|sin|tan|arco|log(?:10)?)·(?!\()", r"\1 ", t).replace("log10·(", "log10(").replace("log·(", "log(")
    t = re.sub(r"Δ·(?=P)", "Δ", t).replace("300·mm", "300 mm").replace("Rigidez·", "Rigidez ").replace("dcirt", "dcrit").replace("IPnet", "I·Pnet")
    t = re.sub(r"·ITL\b", "·I·TL", re.sub(r"·IT(?=[²·]|$)", "·I·T", re.sub(r"·TI$", "·T·I", t)))                       # espectros de A.2.6
    t = t.replace("sen^1.5·θ", "sen^1.5 θ").replace("·f·(pi)", "·f(pi)").replace("tDb²", "t·Db²").replace("Mn·(T)", "Mn(T)").replace("D /t≤50", "D/t ≤ 50")
    m = re.match(r"(.*?= )\((.*)\)$", t)
    if m:
        prof = 0
        for c in m.group(2):
            prof += (c == "(") - (c == ")")
            if prof < 0:
                return t
        return m.group(1) + m.group(2)
    return t


def revisar(leidas: dict[str, list[dict]]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for num, fs in leidas.items():
        malas, fuera = QUITAR.get(num, ()), DESCARTADAS.get(num, ())
        fs = [f for f in fs if f["texto"] not in fuera and (num == "A.3.3.3" or not _DEFINICION_R.match(f["texto"]))]
        cor = CORRECCIONES.get(num, {})
        fs = [f for f in fs if cor.get(f["texto"], "") is not None]
        buenas = [cor.get(f["texto"]) or pulir(f["texto"]) for f in fs if not f["texto"].startswith(malas) and not any(f"= ({m}" in f["texto"] for m in malas)
                  and not (num == "C.10.10.6.1" and "0.2E" in f["texto"])]
        if buenas:
            out[num] = list(dict.fromkeys(buenas))
    for num, fs in A_MANO.items():
        out[num] = out.get(num, []) + fs
    return dict(sorted(out.items()))


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        d = revisar(json.load(f))
    with open(DESTINO, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=0)
        f.write("\n")
    print(len(d), "artículos,", sum(map(len, d.values())), "fórmulas")
