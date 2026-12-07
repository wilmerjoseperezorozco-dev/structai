"""#559 lote 2b: cuántos diseños de viga cambian entre dos versiones de motor-concreto (antes y después de los arreglos).

uso: python impacto_vigas_559.py <raiz_motor_concreto_antes> <raiz_motor_concreto_despues> [n]
Compara (1) viga.verificar en cargas aleatorias y (2) diseno_viga.disenar en demandas aleatorias, con semilla fija.
"""
import importlib, json, math, random, sys


def cargar(raiz):
    for k in [k for k in sys.modules if k == "src" or k.startswith("src.")]:
        del sys.modules[k]
    sys.path.insert(0, raiz)
    v = importlib.import_module("src.viga"); dv = importlib.import_module("src.diseno_viga")
    sys.path.pop(0)
    return v, dv


def muestras(n):
    rnd = random.Random(559)
    for _ in range(n):
        yield dict(b=rnd.choice([250, 300, 350, 400]), h=rnd.choice([300, 400, 500, 600]), nb=rnd.randint(2, 6),
                   dia=rnd.choice(["4", "5", "6"]), s=rnd.choice([75, 100, 150, 200]), fc=rnd.choice([21, 28, 35]),
                   fy=rnd.choice([420, 420, 420, 550]), D=rnd.uniform(5, 40), L=rnd.choice([0.0, 1.0, rnd.uniform(2, 25)]),
                   luz=rnd.uniform(3, 8), nivel=rnd.choice(["DMI", "DMO", "DES"]), mneg=rnd.uniform(20, 300),
                   V=rnd.uniform(20, 300), wg=rnd.uniform(5, 50))


def correr(v, dv, n):
    ver, dis = [], []
    for x in muestras(n):
        try:
            r = v.verificar(v.Seccion(x["b"], x["h"], x["nb"], x["dia"], "3", x["s"]), v.Materiales(x["fc"], x["fy"]),
                            v.Cargas(x["D"], x["L"], x["luz"]))
            ver.append(r.cumple)
        except ValueError:
            ver.append(None)
        dem = dv.DemandaViga(x["luz"], x["mneg"], 0.4 * x["mneg"], 0.6 * x["mneg"], x["V"], 0.5 * x["V"], x["wg"], 0.6 * x["V"])
        ds = dv.disenar(x["b"], x["h"], dem, x["nivel"], v.Materiales(x["fc"], 420), columna_c1=500, columna_c2=500)
        dis.append(sorted((d.dia, d.n_sup, d.n_inf, d.estribo_dia, d.s_conf, d.s_centro) for d in ds))
    return ver, dis


if __name__ == "__main__":
    a, b = sys.argv[1], sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 5000
    va, da = correr(*cargar(a), n); vb, db = correr(*cargar(b), n)
    out = {
        "n": n,
        "verificar_cumple_a_no_cumple": sum(1 for x, y in zip(va, vb) if x and y is False),
        "verificar_no_cumple_a_cumple": sum(1 for x, y in zip(va, vb) if x is False and y),
        "disenar_cambia_conjunto": sum(1 for x, y in zip(da, db) if x != y),
        "disenar_factible_a_vacio": sum(1 for x, y in zip(da, db) if x and not y),
        "disenar_armados_retirados": sum(len(set(x) - set(y)) for x, y in zip(da, db)),
        "disenar_armados_nuevos": sum(len(set(y) - set(x)) for x, y in zip(da, db)),
    }
    print(json.dumps(out, indent=1))
