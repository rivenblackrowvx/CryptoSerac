"""Regla de estilo de la v2: "imagen > texto".

Cada .md nuevo (apuntes de research/, docs de fases hechas en v2) tiene como
mucho ~150 palabras de TEXTO y al menos una imagen o diagrama. Lo comprobamos
con código (y con un test) en vez de fiarnos de la memoria.

Qué NO cuenta como texto: bloques de código y Mermaid, código en línea
(`python run.py`), rutas de imágenes y enlaces, comentarios HTML y etiquetas.
Lo que se lee en una tabla SÍ cuenta: también es texto.
"""

from __future__ import annotations

import re
from pathlib import Path

LIMITE_PALABRAS = 150

_BLOQUE = re.compile(r"^(```|~~~)(\w*).*?^\1\s*$", re.S | re.M)
_COMENTARIO = re.compile(r"<!--.*?-->", re.S)
_IMAGEN_MD = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_IMAGEN_HTML = re.compile(r"<img\b[^>]*>", re.I)
_ENLACE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_ETIQUETA = re.compile(r"<[^>]+>")
_CODIGO = re.compile(r"`[^`\n]*`")
_PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][\wÁÉÍÓÚÜÑáéíóúüñ'’-]*")


def palabras(md: str) -> int:
    """Palabras de texto "de verdad" en un markdown."""
    t = _BLOQUE.sub(" ", md)
    t = _COMENTARIO.sub(" ", t)
    t = _IMAGEN_MD.sub(" ", t)
    t = _IMAGEN_HTML.sub(" ", t)
    t = _ENLACE.sub(r"\1", t)       # del enlace nos quedamos con el texto, no con la URL
    t = _ETIQUETA.sub(" ", t)
    t = _CODIGO.sub(" ", t)
    return len(_PALABRA.findall(t))


def imagenes(md: str) -> int:
    """Imágenes (markdown o <img>) + diagramas Mermaid."""
    mermaid = sum(1 for m in _BLOQUE.finditer(md) if m.group(2).lower() == "mermaid")
    return len(_IMAGEN_MD.findall(md)) + len(_IMAGEN_HTML.findall(md)) + mermaid


def problemas(ruta: Path, limite: int = LIMITE_PALABRAS) -> list[str]:
    """Lista de incumplimientos de un fichero (vacía si cumple)."""
    md = ruta.read_text(encoding="utf-8")
    fallos = []
    n = palabras(md)
    if n > limite:
        fallos.append(f"{ruta.name}: {n} palabras (máx. {limite})")
    if imagenes(md) < 1:
        fallos.append(f"{ruta.name}: sin imagen ni diagrama")
    # Las imágenes locales tienen que existir (un enlace roto en GitHub queda fatal).
    for destino in re.findall(r"!\[[^\]]*\]\(([^)\s]+)", md) + re.findall(r'<img\b[^>]*src="([^"]+)"', md):
        if not destino.startswith(("http://", "https://")) and not (ruta.parent / destino).exists():
            fallos.append(f"{ruta.name}: no existe la imagen {destino}")
    return fallos
