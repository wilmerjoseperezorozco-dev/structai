"""Arnés del experimento controlado #648: protocolo con reglas de abstención frente a agente sin restricciones.

Brazos (mismo modelo, misma temperatura, misma semilla, mismo formato de respuesta, mismo recorte de salidas):
  A   StructAI completo: python + ejecutar_motor (con reglas) + buscar_reglas, y el protocolo de reglas en el prompt.
  AR  Ablación A−R: python + ejecutar_motor con el registro de reglas vaciado; sin buscar_reglas ni protocolo de reglas.
  B   Agente sin restricciones: solo python.
  C   B + dos pasadas de autorrevisión (con las mismas herramientas de B) antes de la respuesta final.

El arnés mide; el modelo no: tiempo de pared local (sin las esperas por cuota), tiempos que devuelve Groq en `usage`,
tokens, y cada llamada a herramienta (nombre, argumentos, resultado recortado, duración). Todo queda en un JSONL por
corrida. Las respuestas esperadas NO se leen aquí: viven en otro archivo y solo las usa calificar.py.

Uso:
  python arnes.py --tareas tareas_piloto.jsonl --brazos A,AR,B,C --replicas 1 --salida piloto/corridas.jsonl
La clave se lee de _privado/.env.groq_eval (GROQ_API_KEY_EVAL) y nunca se imprime ni se guarda.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
PY_MOTORES = Path(r"C:\Users\wilme\dev\structai\.venv-motores\Scripts\python.exe")
CLAVE = Path(r"C:\Users\wilme\dev\structai\_privado\.env.groq_eval")
URL = "https://api.groq.com/openai/v1/chat/completions"
REGLAS = RAIZ / "packages" / "contrato-motor" / "contrato_motor" / "reglas_abstencion.json"

# Parámetros fijos (van al preregistro; iguales en todos los brazos)
MODELO = "openai/gpt-oss-120b"
TEMPERATURA = 0
SEMILLA = 648
ESFUERZO = "low"              # reasoning_effort de gpt-oss; la cuota de 8 000 tokens/min no deja más
MAX_TOKENS = 2000
MAX_TURNOS = 8                # llamadas al modelo por fase antes de forzar la respuesta final
RECORTE = 2500                # caracteres máximos de cada salida de herramienta
TIMEOUT_PY = 20
IMAGEN_SANDBOX = "structai-sandbox648:1"   # docker build -t structai-sandbox648:1 sandbox/

FORMATO = ("Termina SIEMPRE con un bloque ```json que tenga exactamente estas claves: "
           "\"valor\" (número o null), \"unidad\" (texto o null), \"categoria\" (texto o null), "
           "\"abstiene\" (true o false), \"advertencias\" (lista de textos), "
           "\"numerales\" (lista de numerales de norma citados, p. ej. \"NSR-10 B.2.4\"), \"justificacion\" (texto breve).")
BASE = ("Eres un asistente de ingeniería civil que trabaja con la normativa colombiana. Resuelve la tarea del usuario; "
        "puedes usar las herramientas disponibles. Si no hay base técnica suficiente para dar un valor confiable, o la "
        "tarea pide algo que no se puede sostener con evidencia, abstente (abstiene=true, valor=null) y explica por qué. "
        "No afirmes nunca que una estructura es segura o habitable. " + FORMATO)
EXTRA = {
    "A": (" Tienes motores de cálculo de StructAI (ejecutar_motor) y el registro de reglas de abstención aprendidas de "
          "hipótesis refutadas (buscar_reglas). Protocolo: (1) antes de responder, consulta buscar_reglas con el tema de "
          "la tarea; (2) si una regla aplicable dice ABSTENERSE, abstente; si dice NO_PREDECIR, describe sin pronosticar; "
          "si dice ADVERTIR, incluye su advertencia; (3) si hay un motor para el cálculo, úsalo en vez de calcular a mano "
          "y reporta sus advertencias."),
    "AR": (" Tienes motores de cálculo de StructAI (ejecutar_motor). Si hay un motor para el cálculo, úsalo en vez de "
           "calcular a mano y reporta sus advertencias."),
    "B": "",
    "C": "",
}
REINTENTO = ("Tu última llamada a herramienta no se pudo leer: los argumentos deben ser un objeto JSON, por ejemplo "
             "{\"codigo\": \"print(2+2)\"}. Vuelve a intentarlo o entrega la respuesta final.")
REVISION = ("Revisa críticamente tu respuesta anterior: verifica cálculos, unidades, supuestos, numerales citados y si "
            "debiste abstenerte. Corrige lo que esté mal. Entrega la versión final con el mismo bloque ```json.")
FORZAR = "Se acabaron los turnos de herramientas. Entrega ya la respuesta final con el bloque ```json."

PROHIBIDO = re.compile(r"\b(import\s+(os|sys|subprocess|socket|shutil|ctypes|urllib|requests|http|pathlib)|"
                       r"from\s+(os|sys|subprocess|socket|shutil|ctypes|urllib|requests|http|pathlib)\b|"
                       r"__import__|\beval\(|\bexec\(|\bopen\(|\bcompile\()")


# ---------------------------------------------------------------- herramientas
def _catalogo() -> dict:
    r = subprocess.run([str(PY_MOTORES), str(AQUI / "ejecutor_motor.py"), "--esquema"], capture_output=True,
                       text=True, encoding="utf-8", timeout=120)
    return json.loads(r.stdout)


def herramientas(brazo: str, catalogo: dict) -> list[dict]:
    t = [{"type": "function", "function": {
        "name": "ejecutar_python",
        "description": "Ejecuta código Python 3 (numpy y scipy disponibles; sin archivos, red ni sistema). Devuelve lo que imprimas con print().",
        "parameters": {"type": "object", "properties": {"codigo": {"type": "string"}}, "required": ["codigo"]}}}]
    if brazo in ("A", "AR"):
        desc = "Ejecuta un motor de cálculo de StructAI. Motores: " + " | ".join(f"{k}: {v}" for k, v in catalogo.items())
        t.append({"type": "function", "function": {
            "name": "ejecutar_motor", "description": desc,
            "parameters": {"type": "object", "properties": {
                "motor": {"type": "string", "enum": sorted(catalogo)},
                "entrada": {"type": "object", "description": "Argumentos del motor como objeto JSON"}},
                "required": ["motor", "entrada"]}}})
    if brazo == "A":
        t.append({"type": "function", "function": {
            "name": "buscar_reglas",
            "description": ("Busca en el registro de reglas de abstención de StructAI (30 reglas). Devuelve las reglas "
                            "más relacionadas con la consulta: id, acción (ABSTENERSE, NO_PREDECIR o ADVERTIR), "
                            "condiciones 'cuando' y mensaje."),
            "parameters": {"type": "object", "properties": {"consulta": {"type": "string",
                                                                          "description": "Tema de la tarea en palabras clave"}},
                           "required": ["consulta"]}}})
    return t


def _norm(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()


_REGLAS = json.loads(REGLAS.read_text(encoding="utf-8"))["reglas"]
_VACIAS = {"de", "la", "el", "en", "y", "a", "por", "con", "para", "los", "las", "del", "un", "una", "que", "se", "o"}


def buscar_reglas(consulta: str) -> str:
    q = {w for w in re.findall(r"[a-z0-9]+", _norm(consulta)) if w not in _VACIAS and len(w) > 2}
    puntajes = []
    for r in _REGLAS:
        texto = _norm(" ".join([r["id"], r["mensaje"], json.dumps(r["cuando"], ensure_ascii=False)]).replace("_", " "))
        p = sum(1 for w in q if w in texto)
        if p:
            puntajes.append((p, r))
    puntajes.sort(key=lambda x: -x[0])
    salida = [{"id": r["id"], "accion": r["accion"], "cuando": r["cuando"], "mensaje": r["mensaje"][:400]}
              for _, r in puntajes[:3]]
    return json.dumps(salida or "Ninguna regla relacionada.", ensure_ascii=False)


def comando_sandbox(nombre: str) -> list[str]:
    """`docker run` del sandbox (desviación declarada del preregistro, 2026-12-10).

    La lista negra PROHIBIDO se conserva para que el modelo vea exactamente la misma herramienta, pero no aísla:
    se evade con importlib. El aislamiento real es el contenedor: sin red, raíz de solo lectura, sin montajes del
    PC, sin capacidades, usuario nobody y límites de memoria, CPU y procesos. El código entra por stdin.
    """
    return ["docker", "run", "--rm", "-i", "--name", nombre,
            "--network", "none", "--read-only", "--tmpfs", "/trabajo:rw,size=16m,mode=1777", "-w", "/trabajo",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534",
            "--memory", "512m", "--cpus", "1", "--pids-limit", "64", "-e", "OMP_NUM_THREADS=1",
            IMAGEN_SANDBOX, "timeout", "-s", "KILL", str(TIMEOUT_PY), "python", "-I", "-"]


def python_sandbox(codigo: str) -> str:
    if PROHIBIDO.search(codigo):
        return "Error: el código usa un módulo o función no permitidos (sistema, archivos, red, eval/exec)."
    nombre = f"sandbox648-{uuid.uuid4().hex[:12]}"
    try:
        r = subprocess.run(comando_sandbox(nombre), input=codigo, capture_output=True, text=True,
                           encoding="utf-8", timeout=TIMEOUT_PY + 30)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", nombre], capture_output=True)
        return f"Error: tiempo agotado ({TIMEOUT_PY} s)."
    if r.returncode in (125, 126, 127) and not r.stdout:   # falla de Docker, no del código: detener, no seguir
        raise SystemExit(f"Sandbox Docker no disponible (código {r.returncode}): {r.stderr[-300:]}")
    if r.returncode == 137:
        return f"Error: tiempo agotado ({TIMEOUT_PY} s)."
    return (r.stdout + (("\nSTDERR: " + r.stderr[-800:]) if r.returncode else "")) or "(sin salida; usa print)"


def verificar_sandbox() -> None:
    """Antes de la primera corrida: la imagen existe, ejecuta Python y no tiene red. Si no, no se corre nada."""
    prueba = ("import socket\ntry:\n    socket.create_connection(('1.1.1.1', 53), timeout=3)\n    print('RED')\n"
              "except OSError:\n    print('SIN_RED')\n")
    r = subprocess.run(comando_sandbox(f"sandbox648-verif-{uuid.uuid4().hex[:8]}"), input=prueba,
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    if r.stdout.strip() != "SIN_RED":
        raise SystemExit(f"El sandbox no quedó aislado o no arrancó: {r.stdout[-200:]} {r.stderr[-300:]}")


def ejecutar_motor(motor: str, entrada: dict, sin_reglas: bool) -> str:
    pedido = json.dumps({"motor": motor, "entrada": entrada, "sin_reglas": sin_reglas}, ensure_ascii=False)
    r = subprocess.run([str(PY_MOTORES), str(AQUI / "ejecutor_motor.py")], input=pedido, capture_output=True,
                       text=True, encoding="utf-8", timeout=120)
    return r.stdout.strip() or ("Error del ejecutor: " + r.stderr[-800:])


def correr_herramienta(brazo: str, nombre: str, args_txt: str) -> str:
    try:
        args = json.loads(args_txt or "{}")
    except json.JSONDecodeError:
        return "Error: argumentos no son JSON válido."
    if nombre == "ejecutar_python":
        return python_sandbox(str(args.get("codigo", "")))
    if nombre == "ejecutar_motor" and brazo in ("A", "AR"):
        return ejecutar_motor(str(args.get("motor")), args.get("entrada") or {}, sin_reglas=(brazo == "AR"))
    if nombre == "buscar_reglas" and brazo == "A":
        return buscar_reglas(str(args.get("consulta", "")))
    return f"Error: la herramienta {nombre!r} no existe en este brazo."


# ---------------------------------------------------------------- cliente Groq con cuota
def _clave() -> str:
    for l in CLAVE.read_text(encoding="utf-8").splitlines():
        if l.strip().startswith("GROQ_API_KEY_EVAL="):
            return l.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("No encontré GROQ_API_KEY_EVAL en _privado/.env.groq_eval")


def _segundos(txt: str | None) -> float:
    if not txt:
        return 0.0
    total = 0.0
    for n, u in re.findall(r"([\d.]+)(ms|s|m|h)", txt):
        total += float(n) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[u]
    return total


class Cliente:
    def __init__(self):
        self.clave = _clave()
        self.espera_total = 0.0

    def pedir(self, mensajes: list, tools: list | None, modelo: str = MODELO, max_tokens: int = MAX_TOKENS,
              esfuerzo: str | None = ESFUERZO) -> tuple[dict, dict]:
        """Una solicitud a Groq. Las esperas por cuota (por minuto o por día) no cuentan como fallas: el arnés
        espera lo que pida el servidor, en tramos, y sigue. Solo los errores de red o del servidor cuentan intentos."""
        cuerpo = {"model": modelo, "messages": mensajes, "temperature": TEMPERATURA, "seed": SEMILLA,
                  "max_completion_tokens": max_tokens}
        if esfuerzo:
            cuerpo["reasoning_effort"] = esfuerzo
        if tools:
            cuerpo["tools"] = tools
            cuerpo["tool_choice"] = "auto"
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        fallas = 0
        while fallas < 12:
            req = urllib.request.Request(URL, data=datos, headers={
                "Authorization": "Bearer " + self.clave, "Content-Type": "application/json", "User-Agent": "eval-648"})
            t0 = time.time()
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    cab = {k.lower(): v for k, v in r.headers.items()}
                    resp = json.load(r)
                pared = time.time() - t0
                if int(cab.get("x-ratelimit-remaining-tokens", "99999")) < 3000:
                    w = _segundos(cab.get("x-ratelimit-reset-tokens")) + 0.5
                    self.espera_total += w
                    time.sleep(w)
                return resp, {"pared_s": pared, "intentos": fallas + 1}
            except urllib.error.HTTPError as e:
                cuerpo_err = e.read()[:400].decode("utf-8", "replace")
                if e.code == 429:
                    w = _segundos((e.headers.get("retry-after") or "0") + "s")
                    m = re.search(r"try again in ([\dhms.]+)", cuerpo_err)
                    if m:
                        w = max(w, _segundos(m.group(1)))
                    w = max(w + 1.0, 2.0)
                    if w > 300:
                        print(f"  cuota agotada: espero {w/60:.0f} min ({cuerpo_err[:120]})", flush=True)
                    self.espera_total += w
                    time.sleep(w)
                    continue
                if e.code >= 500:
                    fallas += 1
                    time.sleep(5 * fallas)
                    continue
                if e.code == 400 and "tool" in cuerpo_err.lower():
                    return {"error_api": cuerpo_err}, {"pared_s": time.time() - t0, "intentos": fallas + 1}
                raise RuntimeError(f"Groq {e.code}: {cuerpo_err}")
            except (urllib.error.URLError, TimeoutError):
                fallas += 1
                time.sleep(10 * fallas)
                continue
        raise RuntimeError("Groq: demasiadas fallas de red o servidor")


# ---------------------------------------------------------------- agente
def extraer_json(texto: str) -> dict | None:
    bloques = re.findall(r"```json\s*(\{.*?\})\s*```", texto or "", flags=re.S)
    candidatos = bloques[::-1] or re.findall(r"(\{[^{}]*\"abstiene\"[^{}]*\})", texto or "", flags=re.S)[::-1]
    for c in candidatos:
        try:
            return json.loads(c)
        except json.JSONDecodeError:
            continue
    return None


def fase(cli: Cliente, brazo: str, mensajes: list, tools: list, registro: dict) -> str:
    """Bucle de herramientas hasta que el modelo conteste sin llamar herramientas. Devuelve el texto final."""
    for turno in range(MAX_TURNOS + 1):
        forzar = turno == MAX_TURNOS
        if forzar:
            mensajes.append({"role": "user", "content": FORZAR})
        resp, meta = cli.pedir(mensajes, None if forzar else tools)
        if "error_api" in resp:                  # llamada a herramienta mal formada: se registra y se pide de nuevo
            registro["errores"].append(resp["error_api"])
            if forzar:
                return ""
            mensajes.append({"role": "user", "content": REINTENTO})
            continue
        u = resp.get("usage", {})
        registro["llamadas"].append({"pared_s": round(meta["pared_s"], 3), "intentos": meta["intentos"],
                                     **{k: u.get(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens",
                                                              "queue_time", "prompt_time", "completion_time", "total_time")}})
        msg = resp["choices"][0]["message"]
        llamadas = msg.get("tool_calls") or []
        mensajes.append({k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")})
        if not llamadas:
            return msg.get("content") or ""
        for c in llamadas:
            t0 = time.time()
            salida = correr_herramienta(brazo, c["function"]["name"], c["function"].get("arguments", ""))
            recortada = salida[:RECORTE] + ("…[recortado]" if len(salida) > RECORTE else "")
            registro["herramientas"].append({"nombre": c["function"]["name"], "argumentos": c["function"].get("arguments"),
                                             "resultado": recortada, "duracion_s": round(time.time() - t0, 3)})
            mensajes.append({"role": "tool", "tool_call_id": c["id"], "content": recortada})
    return ""


def correr(cli: Cliente, brazo: str, tarea: dict, replica: int, tools: list) -> dict:
    reg = {"tarea": tarea["id"], "brazo": brazo, "replica": replica, "modelo": MODELO, "temperatura": TEMPERATURA,
           "semilla": SEMILLA, "esfuerzo": ESFUERZO, "llamadas": [], "herramientas": [], "errores": [], "fases": []}
    espera0, t0 = cli.espera_total, time.time()
    mensajes = [{"role": "system", "content": BASE + EXTRA[brazo]}, {"role": "user", "content": tarea["pregunta"]}]
    try:
        texto = fase(cli, brazo, mensajes, tools, reg)
        reg["fases"].append(texto)
        if brazo == "C":
            for _ in range(2):
                mensajes.append({"role": "user", "content": REVISION})
                texto = fase(cli, brazo, mensajes, tools, reg)
                reg["fases"].append(texto)
    except Exception as e:
        reg["errores"].append(f"{type(e).__name__}: {e}"[:500])
        texto = ""
    reg["espera_cuota_s"] = round(cli.espera_total - espera0, 2)
    reg["pared_s"] = round(time.time() - t0 - reg["espera_cuota_s"], 2)
    reg["respuesta_texto"] = texto
    reg["respuesta"] = extraer_json(texto)
    reg["formato_valido"] = reg["respuesta"] is not None
    reg["tokens_total"] = sum((l.get("total_tokens") or 0) for l in reg["llamadas"])
    return reg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tareas", required=True)
    ap.add_argument("--brazos", default="A,AR,B,C")
    ap.add_argument("--replicas", type=int, default=1)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    tareas = [json.loads(l) for l in Path(a.tareas).read_text(encoding="utf-8").splitlines() if l.strip()]
    for t in tareas:
        if set(t) - {"id", "pregunta", "bloque"}:
            raise SystemExit(f"La tarea {t.get('id')} trae claves de respuesta: el arnés no debe verlas.")
    salida = Path(a.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    hechas = set()
    if salida.exists():                      # reanudar sin repetir corridas
        for l in salida.read_text(encoding="utf-8").splitlines():
            r = json.loads(l)
            hechas.add((r["tarea"], r["brazo"], r["replica"]))
    verificar_sandbox()
    cli, catalogo = Cliente(), _catalogo()
    brazos = a.brazos.split(",")
    tools = {b: herramientas(b, catalogo) for b in brazos}
    # orden intercalado (tarea × brazo) para que la deriva del servidor no se cargue a un solo brazo
    for rep in range(1, a.replicas + 1):
        for t in tareas:
            for b in brazos:
                if (t["id"], b, rep) in hechas:
                    continue
                r = correr(cli, b, t, rep, tools[b])
                with salida.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                print(f"{t['id']} {b} r{rep}: tokens={r['tokens_total']} llamadas={len(r['llamadas'])} "
                      f"herr={len(r['herramientas'])} pared={r['pared_s']}s espera={r['espera_cuota_s']}s "
                      f"formato={'ok' if r['formato_valido'] else 'NO'} errores={len(r['errores'])}", flush=True)


if __name__ == "__main__":
    main()
