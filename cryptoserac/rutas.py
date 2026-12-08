"""Rutas comunes del proyecto.

Los resultados reales de cada fase se guardan en demo/assets/ (los usa el vídeo
y el dashboard). Los tests redirigen esa carpeta con la variable de entorno
CRYPTOSERAC_ASSETS para no pisar los datos buenos con los de una ejecución
rápida de prueba.
"""

from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def assets() -> Path:
    """Carpeta donde cada fase guarda sus datos para el vídeo (se crea si no existe)."""
    ruta = Path(os.environ.get("CRYPTOSERAC_ASSETS", RAIZ / "demo" / "assets"))
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta
