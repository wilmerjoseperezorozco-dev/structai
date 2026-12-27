"""Hace las preguntas al chat completo y guarda cada respuesta. Se puede cortar y reanudar: solo repite las que falten.

    python correr.py preguntas.json respuestas.jsonl ARCHIVO_ENV_CON_GROQ_API_KEY"""
import json
import os
import sys
import time
from pathlib import Path

from dotenv import dotenv_values

R = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(R / "packages/structai"), str(R / "packages/contrato-motor")]
clave = dotenv_values(sys.argv[3])
os.environ["GROQ_API_KEY"] = clave.get("GROQ_API_KEY") or clave.get("GROQ_API_KEY_EVAL") or ""
assert os.environ["GROQ_API_KEY"], "el archivo no trae la clave"
import rag_multi_norma as rmn  # noqa: E402

rmn._buscar_en_cache = lambda *a, **k: None
rmn._guardar_en_cache = lambda *a, **k: None
PAUSA_S = 62            # límite gratuito de tokens por minuto
salida = Path(sys.argv[2])
hechas = {json.loads(x)["id"] for x in salida.read_text(encoding="utf-8").splitlines()} if salida.exists() else set()
fallas = 0
for p in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")):
    if p["id"] in hechas:
        continue
    t = time.time()
    try:
        d = rmn.ask_delegado(p["pregunta"])
    except Exception as e:                      # sin cuota: no se anota como respuesta, se reanuda después
        fallas += 1
        print(p["id"], "ERROR", type(e).__name__, flush=True)
        if fallas >= 3:
            sys.exit("tres fallas seguidas: se detiene para reanudar más tarde")
        time.sleep(PAUSA_S)
        continue
    fallas = 0
    fila = {"id": p["id"], "articulo": p["articulo"], "segundos": round(time.time() - t, 1), "dominio": d["dominio"],
            "metodo": d["metodo_enrutamiento"], "fuentes": [[f["norma"], f["seccion"]] for f in d["fuentes"]], "respuesta": d["respuesta"]}
    with salida.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")
    print(p["id"], "ok", flush=True)
    time.sleep(max(0, PAUSA_S - (time.time() - t)))
