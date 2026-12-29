"""Saca el adaptador de Lambda de la imagen que ya corre en producción, sin bajarla entera.

Respaldo de infra/aws/desplegar.sh: public.ecr.aws limita las descargas anónimas por IP y las máquinas de GitHub la
comparten; el 2026-12-23 rechazó dos despliegues seguidos. Se leen las capas del repositorio privado de menor a mayor
hasta encontrar el archivo, y solo se acepta si su sha256 es el del binario oficial de la versión fijada en
Dockerfile.lambda. Uso: python adaptador_desde_ecr.py CARPETA (con AWS, REGION, FUNCION y REPO_ECR en el entorno).
"""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.request

VERSION = "0.9.1"
SHA256 = "f4c9748d551878ddd4e612457bb23b869e0a47a53d14e66ed6cab1fd1f797699"
RUTA = "opt/extensions/lambda-adapter"
MAX_CAPA = 60_000_000  # el adaptador pesa unos 3,6 MB; no hace falta mirar las capas grandes


def aws(*args: str) -> str:
    orden = [os.environ.get("AWS", "aws"), *args, "--region", os.environ["REGION"], "--output", "json"]
    return subprocess.run(orden, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def bajar(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def extraer(capa: bytes) -> bytes | None:
    """El adaptador dentro de una capa, o None si no está en ella."""
    with tarfile.open(fileobj=io.BytesIO(capa)) as tar:
        for m in tar:
            if m.isfile() and m.name.lstrip("./") == RUTA:
                return tar.extractfile(m).read()
    return None


def capas() -> list[dict]:
    """Capas de la imagen que corre en producción, de menor a mayor."""
    repo = os.environ["REPO_ECR"]
    uri = json.loads(aws("lambda", "get-function", "--function-name", os.environ["FUNCION"], "--query", "Code.ImageUri"))
    ident = f"imageDigest={uri.split('@')[1]}" if "@" in uri else f"imageTag={uri.rsplit(':', 1)[1]}"
    imagen = json.loads(aws("ecr", "batch-get-image", "--repository-name", repo, "--image-ids", ident))["images"][0]
    return sorted(json.loads(imagen["imageManifest"])["layers"], key=lambda c: c["size"])


def bajar_capa(digest: str) -> bytes:
    orden = ("ecr", "get-download-url-for-layer", "--repository-name", os.environ["REPO_ECR"], "--layer-digest", digest)
    return bajar(json.loads(aws(*orden))["downloadUrl"])


def buscar() -> bytes:
    for c in capas():
        if c["size"] > MAX_CAPA:
            break
        binario = extraer(bajar_capa(c["digest"]))
        if binario is not None:
            return binario
    raise SystemExit("X La imagen de producción no contiene el adaptador de Lambda.")


def main(carpeta: str) -> None:
    dockerfile = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "api", "Dockerfile.lambda")
    with open(dockerfile, encoding="utf-8") as f:
        fijada = re.search(r"aws-lambda-adapter:(\S+)", f.read()).group(1)
    if fijada != VERSION:
        raise SystemExit(f"X Dockerfile.lambda pide el adaptador {fijada} y el respaldo solo conoce {VERSION}.")
    binario = buscar()
    if hashlib.sha256(binario).hexdigest() != SHA256:
        raise SystemExit("X El adaptador de la imagen de producción no es el oficial: no se usa.")
    destino = os.path.join(carpeta, "lambda-adapter")
    with open(destino, "wb") as f:
        f.write(binario)
    os.chmod(destino, 0o755)
    print(f"  adaptador {VERSION} tomado de la imagen de producción (sha256 {SHA256[:12]})")


if __name__ == "__main__":
    main(sys.argv[1])
