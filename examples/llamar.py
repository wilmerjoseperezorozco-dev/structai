"""
Llama a la API de StructAI con un ejemplo y compara la respuesta con la esperada.

    export STRUCTAI_TOKEN="<tu token de sesión de Supabase>"
    export STRUCTAI_API="https://ilofixetp2wmovcv7lo45v7ww40hqpvy.lambda-url.us-east-2.on.aws"   # opcional
    python examples/llamar.py examples/redes-hazen-williams

El token es el de tu sesión en la web (no lo pegues en el código ni lo
commitees). Solo usa la biblioteca estándar de Python.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comparar import comparar, leer  # noqa: E402

API = os.environ.get("STRUCTAI_API", "https://ilofixetp2wmovcv7lo45v7ww40hqpvy.lambda-url.us-east-2.on.aws").rstrip("/")


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    token = os.environ.get("STRUCTAI_TOKEN")
    if not token:
        print("Falta STRUCTAI_TOKEN: los endpoints de cálculo exigen la sesión de Supabase.")
        return 2
    entrada, esperado = leer(Path(sys.argv[1]))
    pedido = urllib.request.Request(
        API + entrada["endpoint"], data=json.dumps(entrada["cuerpo"]).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(pedido, timeout=60) as r:
            respuesta = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
        return 1
    print(json.dumps(respuesta, ensure_ascii=False, indent=2))
    fallos = comparar(respuesta, esperado)
    print("\nFuente:", esperado["fuente"])
    if fallos:
        print("NO CUADRA:\n  " + "\n  ".join(fallos))
        return 1
    print(f"Cuadra: {len(esperado['valores'])} valores dentro de la tolerancia.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
