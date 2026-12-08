"""Imágenes de la Fase 6: matriz HNDL, el "cambio de una línea" y el coste en bytes de cada perfil.

Las dos primeras son el último fotograma de su parte del clip (misma fuente de verdad: fase6.json).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from cryptoserac import branding as b  # noqa: E402

ORDEN = ("clasico", "A", "B", "C")


def _con_margen(img, margen: int = 40):
    from PIL import Image

    lienzo = Image.new("RGB", (img.width + 2 * margen, img.height + 2 * margen), b.ABISMO)
    lienzo.paste(img, (margen, margen))
    return lienzo


def _miles(v, _=None) -> str:
    return f"{v:,.0f}".replace(",", ".")


def figura_perfiles(d: dict, ruta: Path, tam_px=(1600, 760), dpi=100) -> None:
    """Bytes del handshake por perfil, partidos en: material de los KEM, firma híbrida y resto."""
    b.estilo_mpl()
    fig, ax = plt.subplots(figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
    fig.subplots_adjust(left=0.2, right=0.93, top=0.74, bottom=0.14)
    pids = [p for p in ORDEN if p in d["sesiones"]][::-1]
    firma = d["firma"]["bytes"]["total"]
    partes: dict[str, list[int]] = {"claves y sobres de los KEM": [], "firma híbrida (ECDSA + ML-DSA-65)": [],
                                    "resto (aleatorios, cabeceras)": []}
    for p in pids:
        kem = sum(t["pk"] + t["ct"] for t in d["perfiles"][p]["tamanos"].values())
        total = d["sesiones"][p]["bytes_handshake"]
        partes["claves y sobres de los KEM"].append(kem)
        partes["firma híbrida (ECDSA + ML-DSA-65)"].append(firma)
        partes["resto (aleatorios, cabeceras)"].append(total - kem - firma)
    colores = (b.SERIES[0], b.SERIES[1], b.mezcla(b.ESCARCHA, b.ABISMO, 0.55))
    izq = [0] * len(pids)
    for (nombre, vals), color in zip(partes.items(), colores, strict=True):
        # borde del color del fondo = el hueco de 2 px entre segmentos
        ax.barh(pids, vals, left=izq, color=color, label=nombre, height=0.6, edgecolor=b.ABISMO, linewidth=2)
        izq = [a + v for a, v in zip(izq, vals, strict=True)]
    for y, total in enumerate(izq):
        ax.text(total + 150, y, f"{_miles(total)} B", va="center", fontsize=15, color=b.NIEVE)
    ax.set_yticks(range(len(pids)))
    nombres = [d["perfiles"][p]["nombre"].replace("Solo clásico: ", "") for p in pids]
    ax.set_yticklabels([f"{'clásico' if p == 'clasico' else p} · {n}" for p, n in zip(pids, nombres, strict=True)],
                       fontsize=14)
    ax.xaxis.set_major_formatter(FuncFormatter(_miles))
    ax.set_xlabel("bytes del handshake (ClientHello + ServerHello)")
    ax.set_xlim(0, max(izq) * 1.12)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.02), ncol=3, fontsize=13, frameon=False)
    fig.text(0.02, 0.93, "¿Cuánto pesa cada perfil?", fontsize=24, color=b.NIEVE)
    fig.text(0.02, 0.87, "La firma híbrida es un coste fijo (sobre todo ML-DSA). HQC multiplica el tamaño: "
             "es el precio del plan B.", fontsize=15, color=b.ESCARCHA)
    fig.savefig(ruta, dpi=dpi, facecolor=fig.get_facecolor())
    plt.close(fig)


def imagenes(d: dict, carpeta: Path) -> None:
    from demo.scenes.fase_6 import ORDEN as COLUMNAS
    from demo.scenes.fase_6 import ParteMatriz, ParteUnaLinea

    _con_margen(ParteMatriz(d).dibujar(len(COLUMNAS) * len(d["escenarios"]))).save(carpeta / "fase6_hndl.png",
                                                                                   optimize=True)
    if d.get("una_linea"):
        p = ParteUnaLinea(d)
        _con_margen(p.dibujar(p.DURA - 0.01)).save(carpeta / "fase6_una_linea.png", optimize=True)
    figura_perfiles(d, carpeta / "fase6_perfiles.png")
