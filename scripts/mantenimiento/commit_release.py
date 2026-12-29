"""Compuerta del release (#1396): el commit del tag debe estar en master y tener el CI de ese mismo commit en verde.

Uso: python scripts/mantenimiento/commit_release.py vX.Y.Z dueño/repo      (necesita `gh` con sesión y el historial completo)
Falla cerrado: sin ejecución de CI, con una fallida, cancelada o en curso, o si la consulta no responde, sale con 1.
"""
from __future__ import annotations

import json
import subprocess
import sys
from typing import List


def problemas(sha: str, en_master: bool, ejecuciones: List[dict]) -> List[str]:
    """`ejecuciones`: las del workflow CI, con head_sha, event, head_branch, run_number, status y conclusion."""
    p = [] if en_master else [f"el commit {sha[:8]} no está en master"]
    propias = [e for e in ejecuciones if e.get("head_sha") == sha and e.get("event") == "push" and e.get("head_branch") == "master"]
    if not propias:
        return p + [f"no hay ejecución del CI en master para {sha[:8]}"]
    ultima = max(propias, key=lambda e: e["run_number"])
    if ultima.get("status") != "completed":
        p.append(f"el CI de {sha[:8]} aún no termina ({ultima.get('status')})")
    elif ultima.get("conclusion") != "success":
        p.append(f"el CI de {sha[:8]} terminó en «{ultima.get('conclusion')}»")
    return p


def _salida(*cmd: str) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True, encoding="utf-8").stdout


def main(tag: str, repo: str) -> int:
    try:
        sha = _salida("git", "rev-parse", f"{tag}^{{commit}}").strip()
        r = subprocess.run(["git", "merge-base", "--is-ancestor", sha, "origin/master"], capture_output=True, text=True)
        if r.returncode not in (0, 1):
            raise RuntimeError(r.stderr.strip())
        datos = json.loads(_salida("gh", "api", f"repos/{repo}/actions/workflows/ci.yml/runs?head_sha={sha}&per_page=100"))
        fallos = problemas(sha, r.returncode == 0, datos["workflow_runs"])
    except (subprocess.CalledProcessError, OSError, RuntimeError, ValueError, KeyError) as e:
        fallos = [f"no se pudo comprobar el commit del tag: {getattr(e, 'stderr', None) or e}"]
    for f in fallos:
        print("X " + f, file=sys.stderr)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
