from __future__ import annotations

import shutil
from pathlib import Path


def eliminar_ruta(path: str | Path) -> None:
    """Borra un archivo o carpeta de forma best-effort (no lanza si falla)."""
    ruta = Path(path)
    try:
        if ruta.is_dir():
            shutil.rmtree(ruta, ignore_errors=True)
        elif ruta.exists() or ruta.is_symlink():
            ruta.unlink(missing_ok=True)
    except Exception:
        # Limpieza best-effort: no debe romper la respuesta.
        pass


def eliminar_rutas(*paths: str | Path) -> None:
    """Borra varias rutas de forma best-effort."""
    for path in paths:
        eliminar_ruta(path)
