#!/usr/bin/env python3
"""Control de almacenamiento de CryptoSerac.

Regla del proyecto: TODO (código, .venv, datos, vídeos y herramientas) debe
caber en 20 GB. Este script mide y falla (código de salida 1) si pasamos de
18 GB, para tener 2 GB de margen antes del límite duro.

Decisiones:
- Medimos el tamaño "aparente" de cada fichero (st_size). Es lo que ocuparía
  al copiarlo a otro disco, y no depende de si el sistema de ficheros
  comprime (btrfs en Fedora comprime con zstd y engañaría a la medida).
- No seguimos enlaces simbólicos (podrían apuntar fuera del proyecto o crear
  ciclos) y contamos cada inodo una sola vez (los hardlinks no duplican).
- Herramientas instaladas fuera de la carpeta (p. ej. un switch de opam para
  ProVerif) se añaden con --extra o en scripts/storage_extra_paths.txt.

Uso:
    python scripts/check_storage.py            # informe + código de salida
    python scripts/check_storage.py --limite-gb 18 --extra ~/.opam
"""

from __future__ import annotations

import argparse
import os
import stat
import sys
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LIMITE_DURO_GB = 20.0
LIMITE_GB = 18.0               # fallamos aquí: 2 GB de margen
FICHERO_GRANDE = 500 * 1024**2  # avisamos de cualquier fichero > 500 MB
EXTRAS_TXT = RAIZ / "scripts" / "storage_extra_paths.txt"
GB = 1024**3


@dataclass
class Medida:
    """Resultado de medir una carpeta."""

    bytes: int = 0
    ficheros: int = 0
    grandes: list[tuple[int, Path]] = field(default_factory=list)


def medir(ruta: Path, vistos: set[tuple[int, int]] | None = None, top: int = 5,
          excluir: set[Path] | None = None) -> Medida:
    """Suma el tamaño de todo lo que cuelga de `ruta` sin seguir symlinks.

    `vistos` guarda (dispositivo, inodo) para no contar dos veces un hardlink;
    se comparte entre llamadas para que .venv y el resto no se solapen.
    `excluir` son carpetas ya medidas aparte: ni entramos en ellas (ahorra
    recorrer otra vez los miles de ficheros del .venv).
    """
    vistos = set() if vistos is None else vistos
    excluir = excluir or set()
    m = Medida()
    pila = [ruta]
    while pila:
        actual = pila.pop()
        try:
            st = actual.lstat()
        except OSError:
            continue  # fichero borrado mientras medíamos, sin permisos, etc.
        if stat.S_ISLNK(st.st_mode):
            continue
        if stat.S_ISDIR(st.st_mode):
            if actual in excluir:
                continue
            try:
                with os.scandir(actual) as it:
                    pila.extend(Path(e.path) for e in it)
            except OSError:
                pass
            continue
        clave = (st.st_dev, st.st_ino)
        if clave in vistos:
            continue
        vistos.add(clave)
        m.bytes += st.st_size
        m.ficheros += 1
        m.grandes.append((st.st_size, actual))
        # Nos quedamos solo con los `top` más grandes para no gastar memoria.
        if len(m.grandes) > 4 * top:
            m.grandes = sorted(m.grandes, reverse=True)[:top]
    m.grandes = sorted(m.grandes, reverse=True)[:top]
    return m


def rutas_extra(cli: list[str]) -> list[Path]:
    """Rutas fuera del repo que también cuentan (herramientas del proyecto)."""
    lineas = []
    if EXTRAS_TXT.exists():
        lineas = [ln.strip() for ln in EXTRAS_TXT.read_text(encoding="utf-8").splitlines()]
        lineas = [ln for ln in lineas if ln and not ln.startswith("#")]
    rutas = [Path(os.path.expanduser(p)) for p in [*lineas, *cli]]
    return [p for p in rutas if p.exists()]


def fmt_gb(n_bytes: float) -> str:
    """Formato español: coma decimal y la unidad que mejor se lea."""
    for unidad, factor in (("GB", GB), ("MB", 1024**2), ("KB", 1024)):
        if n_bytes >= factor or unidad == "KB":
            return f"{n_bytes / factor:.1f} {unidad}".replace(".", ",")
    return f"{n_bytes} B"  # pragma: no cover


def informe(raiz: Path = RAIZ, extras: list[Path] | None = None) -> dict:
    """Mide el proyecto por partes y devuelve un diccionario con el desglose."""
    vistos: set[tuple[int, int]] = set()
    partes: dict[str, Medida] = {}
    # Primero las carpetas pesadas conocidas, luego el resto del repo.
    aparte = {raiz / n for n in (".venv", "demo", ".git") if (raiz / n).exists()}
    for carpeta in sorted(aparte):
        partes[carpeta.name] = medir(carpeta, vistos)
    partes["resto del repo"] = medir(raiz, vistos, excluir=aparte)
    for p in extras or []:
        # Mostramos "~" en vez de la ruta de casa: no filtramos el usuario.
        partes["extra: " + str(p).replace(str(Path.home()), "~")] = medir(p, vistos)
    total = sum(m.bytes for m in partes.values())
    grandes = sorted((g for m in partes.values() for g in m.grandes), reverse=True)[:5]
    return {"total": total, "partes": partes, "grandes": grandes}


def lineas_texto(datos: dict, limite_gb: float = LIMITE_GB) -> list[str]:
    """Informe en texto plano (lo usamos también en el clip de la Fase 0)."""
    total = datos["total"]
    pct = 100 * total / (limite_gb * GB)
    lleno = min(10, round(pct / 10))
    barra = "█" * max(lleno, 1 if total else 0) + "░" * (10 - max(lleno, 1 if total else 0))
    ok = total <= limite_gb * GB
    lineas = [f"{'✓' if ok else '✗'} Almacenamiento {fmt_gb(total)} de {limite_gb:.0f} GB "
              f"[{barra}] {pct:.0f} %"]
    for nombre, m in datos["partes"].items():
        lineas.append(f"    {nombre:<16} {fmt_gb(m.bytes):>9}  ({m.ficheros} ficheros)")
    for tam, ruta in datos["grandes"]:
        if tam > FICHERO_GRANDE:
            lineas.append(f"⚠ Fichero grande: {ruta.name} ({fmt_gb(tam)})")
    return lineas


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Comprueba que CryptoSerac cabe en 20 GB.")
    ap.add_argument("--limite-gb", type=float, default=LIMITE_GB,
                    help="límite a partir del cual fallamos (por defecto 18 GB)")
    ap.add_argument("--raiz", type=Path, default=RAIZ, help=argparse.SUPPRESS)
    ap.add_argument("--extra", action="append", default=[],
                    help="ruta adicional que cuenta para el límite (repetible)")
    args = ap.parse_args(argv)

    datos = informe(args.raiz, rutas_extra(args.extra))
    for ln in lineas_texto(datos, args.limite_gb):
        print(ln)
    if datos["total"] > args.limite_gb * GB:
        print(f"✗ Nos pasamos de {args.limite_gb:.0f} GB (límite duro: {LIMITE_DURO_GB:.0f} GB). "
              "Borra datos temporales o clips viejos.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
