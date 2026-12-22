"""
Auto-discovery de proyectos en el árbol de carpetas.
Escanea la carpeta maestra y registra qué proyectos existen,
cuándo fueron modificados por última vez, y sus tipos.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Iterator

VARIABLE_RAICES = "BIM_PROJECT_ROOTS"


def scan_roots() -> list[Path]:
    """Carpetas a escanear, en orden y sin repetir (#1350).

    Salen de BIM_PROJECT_ROOTS (varias rutas separadas por «;» en Windows o «:» en Linux y macOS). Sin la variable, solo
    ~/.claude/projects. Se lee en cada llamada: el .env se carga después de importar este módulo.
    """
    configuradas = [r.strip() for r in os.environ.get(VARIABLE_RAICES, "").split(os.pathsep) if r.strip()]
    rutas = [Path(r).expanduser() for r in configuradas] or [Path.home() / ".claude" / "projects"]
    return list({str(r.resolve()): r for r in rutas}.values())


def missing_roots(roots: list[Path] | None = None) -> list[Path]:
    """Raíces que no se pueden recorrer: no existen o no son una carpeta."""
    return [r for r in (scan_roots() if roots is None else roots) if not r.is_dir()]

PROJECT_MARKERS = {
    "node":    {"package.json", "pnpm-workspace.yaml"},
    "python":  {"pyproject.toml", "requirements.txt", "setup.py"},
    "jupyter": {".ipynb"},
    "n8n":     {".json"},
    "ifc":     {".ifc"},
}

IGNORED_DIRS = {
    "node_modules", ".next", "__pycache__", ".git",
    "dist", "build", ".turbo", "venv", ".venv", ".cache",
}


@dataclass
class ProjectInfo:
    name: str
    path: str
    type: str          # node | python | jupyter | mixed | unknown
    last_modified: str  # ISO date
    file_count: int
    size_mb: float


def discover_projects(roots: list[Path] | None = None) -> list[ProjectInfo]:
    """Escanea raíces y retorna lista de proyectos detectados."""
    targets = scan_roots() if roots is None else roots
    found: list[ProjectInfo] = []
    seen: set[str] = set()

    for root in targets:
        if not root.is_dir():
            continue                    # missing_roots() las informa
        for entry in root.iterdir():
            if not entry.is_dir() or entry.name in IGNORED_DIRS:
                continue
            if str(entry) in seen:
                continue
            seen.add(str(entry))
            info = _analyze_dir(entry)
            if info:
                found.append(info)

    return sorted(found, key=lambda p: p.last_modified, reverse=True)


def _analyze_dir(path: Path) -> ProjectInfo | None:
    files = list(path.rglob("*"))
    if not files:
        return None

    # Detectar tipo
    all_names: set[str] = set()
    all_extensions: set[str] = set()
    total_size = 0
    latest_mtime = 0.0

    for f in files:
        if f.is_file():
            all_names.add(f.name)
            all_extensions.add(f.suffix.lower())
            try:
                stat = f.stat()
                total_size += stat.st_size
                if stat.st_mtime > latest_mtime:
                    latest_mtime = stat.st_mtime
            except Exception:
                pass

    proj_type = _infer_type(all_names, all_extensions)
    last_mod = datetime.fromtimestamp(latest_mtime).strftime("%Y-%m-%d") if latest_mtime else ""

    return ProjectInfo(
        name=path.name,
        path=str(path),
        type=proj_type,
        last_modified=last_mod,
        file_count=sum(1 for f in files if f.is_file()),
        size_mb=round(total_size / 1_048_576, 2),
    )


def _infer_type(names: set[str], extensions: set[str]) -> str:
    types: list[str] = []
    if names & {"package.json", "pnpm-workspace.yaml", "turbo.json"}:
        types.append("node")
    if names & {"pyproject.toml", "requirements.txt", "setup.py"}:
        types.append("python")
    if ".ipynb" in extensions:
        types.append("jupyter")
    if ".ifc" in extensions:
        types.append("ifc")
    if ".json" in extensions and not types:
        types.append("data")
    return "+".join(types) if types else "mixed"


def save_project_registry(output: Path) -> None:
    """Guarda un JSON con todos los proyectos descubiertos."""
    projects = discover_projects()
    output.write_text(
        json.dumps([asdict(p) for p in projects], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
