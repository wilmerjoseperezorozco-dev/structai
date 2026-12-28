"""Tres pórticos (3, 5 y 8 pisos) bajo el mismo acelerograma sintético compatible con el espectro NSR-10 de
Barranquilla (Aa = Av = 0,10; suelo D: Fa = 1,6, Fv = 2,4; I = 1,0). Rigidez lateral del motor-analisis
condensada a un gdl por piso (diafragma rígido), modos, Newmark de aceleración media y Rayleigh 5 %."""
import json, math, sys
import numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages" / "motor-analisis"))
from src.portico import Elemento, Nodo, Portico

g = 9.80665
Aa = Av = 0.10; Fa, Fv, I = 1.6, 2.4, 1.0
T0, TC, TL = 0.1 * Av * Fv / (Aa * Fa), 0.48 * Av * Fv / (Aa * Fa), 2.4 * Fv
def sa_nsr(T):
    T = np.asarray(T, float)
    return np.where(T < T0, 2.5 * Aa * Fa * I * (0.4 + 0.6 * T / T0), np.where(T <= TC, 2.5 * Aa * Fa * I,
                    np.where(T <= TL, 1.2 * Av * Fv * I / np.maximum(T, 1e-9), 1.2 * Av * Fv * TL * I / T**2)))

dt, dur = 0.01, 24.0
t = np.arange(0, dur, dt); nt = t.size
env = np.where(t < 2, (t / 2)**2, np.where(t < 10, 1.0, np.exp(-0.35 * (t - 10))))
Ts = np.geomspace(0.05, 4.0, 70)
def espectro_gen(ag, n, z=0.05):
    global nt
    viejo = nt; nt = n
    try:
        return espectro(ag, z)
    finally:
        nt = viejo
def espectro(ag, z=0.05):
    w = 2 * np.pi / Ts; k = w**2; c = 2 * z * w
    a1 = 4 / dt**2 + 2 * c / dt; kk = k + a1
    u = np.zeros_like(Ts); v = np.zeros_like(Ts); a = -ag[0] - c * v - k * u; umax = np.zeros_like(Ts)
    for i in range(1, nt):
        p = -ag[i] + (4 / dt**2) * u + (4 / dt) * v + a + c * ((2 / dt) * u + v)
        un = p / kk; vn = 2 * (un - u) / dt - v; an = 4 * (un - u) / dt**2 - 4 * v / dt - a
        u, v, a = un, vn, an; umax = np.maximum(umax, np.abs(u))
    return umax * k                                  # pseudo-aceleración, m/s²
def corregir(ag):
    vel = np.cumsum(ag) * dt; dis = np.cumsum(vel) * dt
    c = np.polyfit(t, dis, 3); dfit = np.polyval(c, t)
    return ag - np.gradient(np.gradient(dfit, dt), dt)
rng = np.random.default_rng(1264)
ag = rng.standard_normal(nt) * env
objetivo = sa_nsr(Ts) * g
f = np.fft.rfftfreq(nt, dt)
for it in range(20):
    ag = corregir(ag)
    r = objetivo / espectro(ag)
    F = np.fft.rfft(ag)
    fac = np.interp(f, (1 / Ts)[::-1], r[::-1], left=r[-1], right=r[0])
    F *= fac; F[f > 30] = 0
    ag = np.fft.irfft(F, nt) * env
ag = corregir(ag)
sa_rec = espectro(ag); ratio = sa_rec / objetivo
banda = (Ts >= 0.1) & (Ts <= 3.0)
print("ajuste 0,1–3 s: min %.2f max %.2f  PGA %.3f g" % (ratio[banda].min(), ratio[banda].max(), np.abs(ag).max() / g))

E = 4700 * math.sqrt(28) * 1e3
col = dict(E=E, A=0.16, I=0.70 * 0.4**4 / 12); vig = dict(E=E, A=0.135, I=0.35 * 0.3 * 0.45**3 / 12)
vanos, Lv, h, wD = 3, 6.0, 3.0, 25.0
def portico(pisos, ag, t, nt):
    nodos = [(i * Lv, j * h) for j in range(pisos + 1) for i in range(vanos + 1)]
    idn = lambda i, j: j * (vanos + 1) + i
    els = [Elemento(idn(i, j), idn(i, j + 1), **col) for j in range(pisos) for i in range(vanos + 1)]
    els += [Elemento(idn(i, j), idn(i + 1, j), **vig) for j in range(1, pisos + 1) for i in range(vanos)]
    m = Portico([Nodo(*n) for n in nodos], els, {idn(i, 0): (True, True, True) for i in range(vanos + 1)})
    K, lib = m._K, list(m._libres)
    # diafragma rígido: los ux de cada piso se atan a un maestro por piso; el resto se condensa
    cols = []; mapa = {}
    for d in lib:
        nodo, k = divmod(d, 3); piso = nodo // (vanos + 1)
        if k == 0:
            mapa[d] = piso - 1
        else:
            mapa[d] = pisos + len(cols); cols.append(d)
    Tm = np.zeros((len(lib), pisos + len(cols)))
    for r_, d in enumerate(lib): Tm[r_, mapa[d]] = 1.0
    Kr = Tm.T @ K[np.ix_(lib, lib)] @ Tm
    a, b = slice(0, pisos), slice(pisos, None)
    KL = Kr[a, a] - Kr[a, b] @ np.linalg.solve(Kr[b, b], Kr[b, a])
    KL = (KL + KL.T) / 2
    W = wD * vanos * Lv                       # kN por piso
    M = np.full(pisos, W / g)                 # t
    w2, phi = np.linalg.eigh(np.linalg.solve(np.diag(np.sqrt(M)), np.linalg.solve(np.diag(np.sqrt(M)), KL).T).T)
    phi = np.linalg.solve(np.diag(np.sqrt(M)), phi)
    wn = np.sqrt(w2); Tn = 2 * np.pi / wn
    phi = phi / phi[-1]
    gam = (phi.T @ M) / np.einsum("ij,i,ij->j", phi, M, phi)
    mef = gam**2 * np.einsum("ij,i,ij->j", phi, M, phi) / M.sum()
    w1, w2_ = wn[0], wn[1]; z = 0.05
    a0, a1 = 2 * z * w1 * w2_ / (w1 + w2_), 2 * z / (w1 + w2_)
    C = a0 * np.diag(M) + a1 * KL
    Mm = np.diag(M); u = np.zeros(pisos); v = np.zeros(pisos)
    acc = np.linalg.solve(Mm, -M * ag[0]); Ke = KL + 4 / dt**2 * Mm + 2 / dt * C
    U = np.zeros((nt, pisos)); Vb = np.zeros(nt)
    for i in range(1, nt):
        p = -M * ag[i] + Mm @ (4 / dt**2 * u + 4 / dt * v + acc) + C @ (2 / dt * u + v)
        un = np.linalg.solve(Ke, p); vn = 2 * (un - u) / dt - v; an = 4 * (un - u) / dt**2 - 4 * v / dt - acc
        u, v, acc = un, vn, an; U[i] = u; Vb[i] = (KL @ u).sum()
    drift = np.diff(np.hstack([np.zeros((nt, 1)), U]), axis=1) / h
    hn = pisos * h; Ta = 0.047 * hn**0.9
    return dict(pisos=pisos, T=Tn[:3].tolist(), phi=[phi[:, k].tolist() for k in range(min(3, pisos))],
                mef=mef[:3].tolist(), W=W, Ta_nsr=Ta, sa_T1_g=float(np.interp(Tn[0], Ts, sa_rec) / g),
                sa_nsr_T1_g=float(sa_nsr(Tn[0])), U=U[::2].round(4).tolist(),
                deriva_max=np.abs(drift).max(axis=0).tolist(), techo_max=float(np.abs(U[:, -1]).max()),
                vb_max=float(np.abs(Vb).max()), vb_W=float(np.abs(Vb).max() / (W * pisos)),
                t_deriva_max=float(t[np.abs(drift).max(axis=1).argmax()]))
sint = dict(nombre="Sintético compatible con NSR-10 (Barranquilla, suelo D)", ag=ag, t=t, nt=nt, real=False)
crudo = np.loadtxt(sys.argv[4])
tc = np.arange(0, 30.0, dt); agc = np.interp(tc, crudo[:, 0], crudo[:, 1]) * g
elc = dict(nombre="El Centro 1940, componente N-S (registro real, sin escalar)", ag=agc, t=tc, nt=tc.size, real=True)
registros = []
for R in (elc, sint):
    t, nt = R["t"], R["nt"]
    sa_r = espectro_gen(R["ag"], nt)
    res = [portico(p, R["ag"], t, nt) for p in (3, 5, 8)]
    for r_ in res:
        r_["sa_T1_g"] = float(np.interp(r_["T"][0], Ts, sa_r) / g)
    print(R["nombre"], "PGA %.3f g" % (np.abs(R["ag"]).max() / g))
    for r_ in res:
        print(" ", r_["pisos"], "pisos T1 %.3f s (Ta NSR %.3f)  techo %.1f mm  deriva max %.2f %%  Vb/W %.3f  Sa(T1) %.3f g vs NSR %.3f g" %
              (r_["T"][0], r_["Ta_nsr"], r_["techo_max"] * 1e3, max(r_["deriva_max"]) * 100, r_["vb_W"], r_["sa_T1_g"], r_["sa_nsr_T1_g"]))
    registros.append(dict(nombre=R["nombre"], real=R["real"], ag=(R["ag"][::2] / g).round(4).tolist(),
                          pga_g=float(np.abs(R["ag"]).max() / g), sa=(sa_r / g).round(4).tolist(), porticos=res))
out = dict(dt=dt * 2, registros=registros, T=Ts.round(4).tolist(), nsr_sa=(objetivo / g).round(4).tolist(),
           ajuste=[float(ratio[banda].min()), float(ratio[banda].max())],
           nsr=dict(Aa=Aa, Av=Av, Fa=Fa, Fv=Fv, I=I, T0=T0, TC=TC, TL=TL),
           datos=dict(vanos=vanos, Lv=Lv, h=h, wD=wD, E=E), commit=open(sys.argv[3]).read().strip(), semilla=1264)
json.dump(out, open(sys.argv[2], "w"), separators=(",", ":"))
sys.exit()
for r_ in res:
    print(r_["pisos"], "pisos T1 %.3f s (Ta NSR %.3f)  techo %.1f mm  deriva max %.2f %%  Vb/W %.3f  Sa(T1) reg %.3f g vs NSR %.3f g" %
          (r_["T"][0], r_["Ta_nsr"], r_["techo_max"] * 1e3, max(r_["deriva_max"]) * 100, r_["vb_W"], r_["sa_T1_g"], r_["sa_nsr_T1_g"]))
out = dict(dt=dt * 2, ag=(ag[::2] / g).round(4).tolist(), espectro=dict(T=Ts.round(4).tolist(), registro=(sa_rec / g).round(4).tolist(),
           nsr=(objetivo / g).round(4).tolist()), ajuste=[float(ratio[banda].min()), float(ratio[banda].max())],
           pga_g=float(np.abs(ag).max() / g), porticos=res, nsr=dict(Aa=Aa, Av=Av, Fa=Fa, Fv=Fv, I=I, T0=T0, TC=TC, TL=TL),
           datos=dict(vanos=vanos, Lv=Lv, h=h, wD=wD, E=E), commit=open(sys.argv[3]).read().strip(), semilla=1264)
json.dump(out, open(sys.argv[2], "w"), separators=(",", ":"))
