"""Registro central de hipótesis de StructAI (Ingeniería Verificable: RVI + DVT).

Fuente única: docs/hipotesis/registro_hipotesis.json (se edita a mano).
Genera:
  - docs/hipotesis/REGISTRO_HIPOTESIS.md                       (tabla legible por destino)
  - packages/contrato-motor/contrato_motor/reglas_abstencion.json (reglas que usan los motores y el chat)

Uso:
    python scripts/inventario/registro_hipotesis.py              # regenera
    python scripts/inventario/registro_hipotesis.py --verificar  # CI: esquema, fuentes, cobertura y archivos al día

La verificación de cobertura exige que todo informe de resultados versionado (RESULTADO*.md y los experimentos)
esté citado por al menos una hipótesis o declarado en `fuentes_sin_hipotesis`. Así no se pierde ninguna.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
REGISTRO = RAIZ / "docs" / "hipotesis" / "registro_hipotesis.json"
SALIDA_MD = RAIZ / "docs" / "hipotesis" / "REGISTRO_HIPOTESIS.md"
SALIDA_REGLAS = RAIZ / "packages" / "contrato-motor" / "contrato_motor" / "reglas_abstencion.json"

CICLOS = {"RVI", "DVT"}
VEREDICTOS = {"CONFIRMADA", "NO_CONFIRMADA", "EN_CONTRA", "NO_CONCLUYENTE", "DESCRIPTIVA", "EXPLORATORIA", "VALIDACION",
              "NO_EVALUABLE"}
DESTINOS = {
    "MOTOR": "Ya es parte de un motor",
    "CANDIDATA_MOTOR": "Candidata a graduarse como motor",
    "ABSTENCION": "Enseña a StructAI a decir que no (regla de abstención)",
    "LIMITE": "Límite documentado de un método o motor",
    "INFORMATIVA": "Resultado informativo (no cambia el comportamiento)",
    "ABIERTA": "Abierta: falta evaluarla",
}
ACCIONES = {
    "ABSTENERSE": "No da el resultado; dice qué falta",
    "NO_PREDECIR": "Describe, pero no pronostica",
    "ADVERTIR": "Da el resultado con la advertencia",
}
PATRON_INFORME = re.compile(r"(^|/)(RESULTADOS?_[^/]*|EXPERIMENTO_[^/]*|LINEA_BASE_[^/]*|REOPTIMIZACION_[^/]*)\.md$")

# Un veredicto que concluye algo se publica con el resultado que lo sustenta (#1374).
VEREDICTOS_CON_EFECTO = {"CONFIRMADA", "NO_CONFIRMADA", "EN_CONTRA"}
MOTIVO_MIN = 20

def cargar() -> dict:
    return json.loads(REGISTRO.read_text(encoding="utf-8"))


def archivos_versionados() -> list[str]:
    try:
        salida = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True).stdout
        return [l for l in salida.splitlines() if l]
    except (OSError, subprocess.CalledProcessError):
        return [p.relative_to(RAIZ).as_posix() for p in RAIZ.rglob("*.md") if "node_modules" not in p.parts]


def validar(reg: dict) -> list[str]:
    err: list[str] = []
    ids = Counter(h["id"] for h in reg["hipotesis"])
    err += [f"id repetido: {i}" for i, n in ids.items() if n > 1]
    for h in reg["hipotesis"]:
        i = h["id"]
        if h["ciclo"] not in CICLOS:
            err.append(f"{i}: ciclo {h['ciclo']!r} no válido")
        if h["veredicto"] not in VEREDICTOS:
            err.append(f"{i}: veredicto {h['veredicto']!r} no válido")
        if h["destino"] not in DESTINOS:
            err.append(f"{i}: destino {h['destino']!r} no válido")
        if not h["fuentes"]:
            err.append(f"{i}: sin fuentes")
        if h["veredicto"] in VEREDICTOS_CON_EFECTO and not str(h.get("efecto") or "").strip():
            err.append(f"{i}: veredicto {h['veredicto']} sin 'efecto' (el resultado que lo sustenta)")
        for f in h["fuentes"]:
            if not (RAIZ / f).exists():
                err.append(f"{i}: la fuente {f} no existe")
        if h.get("motor") and not (RAIZ / h["motor"]).exists():
            err.append(f"{i}: el motor {h['motor']} no existe")
        eps = h.get("endpoints")
        if eps is not None and not (isinstance(eps, list) and all(isinstance(e, str) and " /" in e for e in eps)):
            err.append(f"{i}: 'endpoints' debe ser una lista como ['POST /ruta'] (la existencia la verifica integridad.py)")
        if h["destino"] == "MOTOR" and not h.get("motor"):
            err.append(f"{i}: destino MOTOR sin ruta de motor")
        if h["destino"] == "MOTOR" and h["veredicto"] not in ("CONFIRMADA", "VALIDACION"):          # #933
            err.append(f"{i}: destino MOTOR con veredicto {h['veredicto']}: a un motor solo llega lo confirmado o validado")
        if h["destino"] == "ABSTENCION" and not h.get("regla"):
            err.append(f"{i}: destino ABSTENCION sin regla")
        r = h.get("regla")
        if r:
            if r["accion"] not in ACCIONES:
                err.append(f"{i}: acción {r['accion']!r} no válida")
            if not r["cuando"] or not all(isinstance(v, list) and v for v in r["cuando"].values()):
                err.append(f"{i}: 'cuando' debe mapear cada clave a una lista no vacía")
            if len(r["mensaje"]) < 40:
                err.append(f"{i}: mensaje de abstención demasiado corto")
    con_hipotesis = {f for h in reg["hipotesis"] for f in h["fuentes"]}
    versionados = archivos_versionados()
    excluidas = reg.get("fuentes_sin_hipotesis", {})
    for f, motivo in excluidas.items():        # #1373: una exclusión también se justifica
        if f not in versionados:
            err.append(f"fuentes_sin_hipotesis: {f} no existe o no está versionado")
        elif not PATRON_INFORME.search(f):
            err.append(f"fuentes_sin_hipotesis: {f} no es un informe sujeto a esta guarda")
        if not isinstance(motivo, str) or len(motivo.strip()) < MOTIVO_MIN:
            err.append(f"fuentes_sin_hipotesis: {f} necesita un motivo de al menos {MOTIVO_MIN} caracteres")
        if f in con_hipotesis:
            err.append(f"fuentes_sin_hipotesis: {f} ya es fuente de una hipótesis")
    citadas = con_hipotesis | set(excluidas)
    for f in versionados:
        if PATRON_INFORME.search(f) and "node_modules" not in f and f not in citadas:
            err.append(f"informe sin registrar: {f} (agregue la hipótesis o decláralo en fuentes_sin_hipotesis)")
    return err


def reglas(reg: dict) -> str:
    salida = []
    for h in reg["hipotesis"]:
        r = h.get("regla")
        if not r:
            continue
        salida.append({"id": "AB-" + h["id"], "hipotesis": h["id"], "accion": r["accion"], "cuando": r["cuando"],
                       "mensaje": r["mensaje"], "veredicto": h["veredicto"], "evidencia": h["efecto"],
                       "fuente": h["fuentes"][0], "issue": h.get("issue")})
    return json.dumps({"version": reg["version"], "generado_desde": "docs/hipotesis/registro_hipotesis.json",
                       "reglas": salida}, ensure_ascii=False, indent=1) + "\n"


def _celda(t) -> str:
    return str(t if t not in (None, "") else "—").replace("|", "\\|").replace("\n", " ")


def markdown(reg: dict) -> str:
    hs = reg["hipotesis"]
    lineas = [
        "# Registro central de hipótesis (RVI + DVT)",
        "",
        "<!-- generado por scripts/inventario/registro_hipotesis.py desde docs/hipotesis/registro_hipotesis.json; no editar a mano -->",
        "",
        "Cada hipótesis preregistrada de StructAI, con su veredicto y su destino. Las confirmadas pueden graduarse como "
        "motor ([protocolo](PROTOCOLO_GRADUACION.md)); varias de las que fallaron se convierten en reglas de abstención para que "
        "StructAI sepa decir que no. El CI falla si aparece un informe de resultados sin registrar.",
        "",
        f"**{len(hs)} hipótesis** · " + " · ".join(f"{c}: {n}" for c, n in sorted(Counter(h['ciclo'] for h in hs).items())) +
        " · reglas de abstención: " + str(sum(1 for h in hs if h.get("regla"))),
        "",
        "| Veredicto | n |",
        "|---|---:|",
    ]
    lineas += [f"| {v} | {n} |" for v, n in sorted(Counter(h["veredicto"] for h in hs).items())]
    for destino, titulo in DESTINOS.items():
        grupo = [h for h in hs if h["destino"] == destino]
        if not grupo:
            continue
        lineas += ["", f"## {titulo} ({len(grupo)})", "",
                   "| Id | Ciclo | Hipótesis | Veredicto | Efecto | Issue | Motor o regla | Fuente |",
                   "|---|---|---|---|---|---|---|---|"]
        for h in sorted(grupo, key=lambda x: (x["ciclo"], x["dominio"], x["id"])):
            destino_txt = h.get("motor") or ""
            if h.get("regla"):
                destino_txt = (destino_txt + " · " if destino_txt else "") + h["regla"]["accion"]
            issue = f"#{h['issue']}" if h.get("issue") else ""
            fuente = h["fuentes"][0]
            lineas.append(f"| `{h['id']}` | {h['ciclo']} | {_celda(h['titulo'])} | {h['veredicto']} | {_celda(h['efecto'])} | "
                          f"{_celda(issue)} | {_celda(destino_txt)} | [{Path(fuente).name}](../../{fuente}) |")
    lineas += ["", "## Reglas de abstención", "",
               "Se publican en `packages/contrato-motor/contrato_motor/reglas_abstencion.json` y se consultan con "
               "`contrato_motor.abstencion.reglas_aplicables(contexto)`.", "",
               "| Regla | Acción | Cuándo | Mensaje |", "|---|---|---|---|"]
    for h in hs:
        r = h.get("regla")
        if r:
            cuando = "; ".join(f"{k} ∈ {{{', '.join(map(str, v))}}}" for k, v in r["cuando"].items())
            lineas.append(f"| `AB-{h['id']}` | {r['accion']} | {_celda(cuando)} | {_celda(r['mensaje'])} |")
    if reg.get("fuentes_sin_hipotesis"):
        lineas += ["", "## Informes sin hipótesis propia", "", "| Archivo | Motivo |", "|---|---|"]
        lineas += [f"| {f} | {_celda(m)} |" for f, m in reg["fuentes_sin_hipotesis"].items()]
    if reg.get("fuentes_sin_hipotesis"):
        lineas += ["", "## Informes sin hipótesis", "", "| Informe | Motivo |", "|---|---|"]
        lineas += [f"| {_celda(f)} | {_celda(m)} |" for f, m in sorted(reg["fuentes_sin_hipotesis"].items())]
    return "\n".join(lineas) + "\n"


def main() -> int:
    reg = cargar()
    err = validar(reg)
    objetivos = {SALIDA_MD: markdown(reg), SALIDA_REGLAS: reglas(reg)}
    if "--verificar" in sys.argv:
        for ruta, contenido in objetivos.items():
            if not ruta.exists() or ruta.read_text(encoding="utf-8") != contenido:
                err.append(f"{ruta.relative_to(RAIZ)} está desactualizado: ejecute scripts/inventario/registro_hipotesis.py")
        for e in err:
            print("ERROR:", e)
        print("Registro de hipótesis:", "OK" if not err else f"{len(err)} errores")
        return 1 if err else 0
    for e in err:
        print("ERROR:", e)
    for ruta, contenido in objetivos.items():
        ruta.write_text(contenido, encoding="utf-8", newline="\n")
    print(f"{len(reg['hipotesis'])} hipótesis; escritos {SALIDA_MD.relative_to(RAIZ)} y {SALIDA_REGLAS.relative_to(RAIZ)}")
    return 1 if err else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
