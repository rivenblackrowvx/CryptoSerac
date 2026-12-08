"""Gráficas de la Fase 4: tiempo de factorización según el tamaño y el histograma de Shor."""

from __future__ import annotations

import math
from pathlib import Path
from statistics import median

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

from cryptoserac import branding as b  # noqa: E402

SEG_ANO = 365.25 * 24 * 3600


def fmt_tiempo(s: float, _pos=None) -> str:
    """1 ms · 100 ms · 1 s · 1 min · 10 min · 1 h (etiquetas limpias para el eje)."""
    if s < 1:
        return f"{s * 1000:.0f} ms"
    if s < 60:
        return f"{s:.0f} s"
    if s < 3600:
        return f"{s / 60:.0f} min"
    return f"{s / 3600:.0f} h"


def fmt_duracion(s: float) -> str:
    """Duración legible con coma decimal: 0,04 s · 6,2 s · 3,4 min · 1,2 h."""
    if s < 60:
        return f"{s:.2f} s".replace(".", ",") if s < 1 else f"{s:.1f} s".replace(".", ",")
    if s < 3600:
        return f"{s / 60:.1f} min".replace(".", ",")
    return f"{s / 3600:.1f} h".replace(".", ",")


def medianas(resultados: list[dict]) -> dict[int, float]:
    por_bits: dict[int, list[float]] = {}
    for r in resultados:
        por_bits.setdefault(r["bits"], []).append(r["segundos"])
    return {k: median(v) for k, v in sorted(por_bits.items())}


def ajuste(resultados: list[dict], desde_bits: int = 72) -> dict:
    """Recta en escala log: log2(t) = a + pendiente · bits (con las medianas desde 72 bits).

    Por debajo de ~72 bits manda el coste fijo (repartir trabajo entre
    procesos), no el algoritmo, así que esos puntos no entran en el ajuste.
    """
    import numpy as np

    med = {k: v for k, v in medianas(resultados).items() if k >= desde_bits}
    if len(med) < 2:
        return {"pendiente": 0.25, "a": 0.0, "por_8_bits": 4.0, "log10_anos_2048": float("inf"), "puntos": len(med)}
    x = np.array(list(med))
    y = np.log2(np.array(list(med.values())))
    pendiente, a = np.polyfit(x, y, 1)
    log10_seg_2048 = (a + pendiente * 2048) * math.log10(2)
    return {"pendiente": float(pendiente), "a": float(a), "por_8_bits": float(2 ** (8 * pendiente)),
            "log10_anos_2048": log10_seg_2048 - math.log10(SEG_ANO), "puntos": len(med)}


class GraficaRSA:
    """Tiempo para factorizar n (carrera de procesos) según los bits de n. dibujar(p) revela de izquierda a derecha."""

    def __init__(self, resultados: list[dict], tam_px: tuple[int, int] = (1280, 780), dpi: int = 100,
                 procesos: int | None = None, compacta: bool = False) -> None:
        b.estilo_mpl()
        self.res = sorted(resultados, key=lambda r: (r["bits"], r["ensayo"]))
        self.med = medianas(self.res)
        self.fit = ajuste(self.res)
        self.bits = list(self.med)
        self.fig, ax = plt.subplots(figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
        self.ax = ax
        izq = 0.17 if compacta else 0.1  # en estrecho, las etiquetas del eje Y necesitan más sitio
        self.fig.subplots_adjust(left=izq, right=0.95, top=0.84, bottom=0.12)
        ax.set_yscale("log")
        t_min = min(r["segundos"] for r in self.res)
        t_max = max(r["segundos"] for r in self.res)
        marcas = [1e-3, 1e-2, 0.1, 1, 10, 60, 600, 3600, 36000]
        lo = max([m for m in marcas if m <= t_min] or [1e-3])
        hi = min([m for m in marcas if m >= t_max * 1.5] or [36000])
        ax.set_ylim(lo / 1.5, hi * 1.5)
        ax.yaxis.set_major_locator(FixedLocator([m for m in marcas if lo <= m <= hi]))
        ax.yaxis.set_major_formatter(FuncFormatter(fmt_tiempo))
        ax.yaxis.set_minor_locator(NullLocator())
        ax.set_xlim(self.bits[0] - 4, self.bits[-1] + 6)
        ax.xaxis.set_major_locator(FixedLocator(self.bits))
        ax.tick_params(length=0, pad=8)
        ax.grid(axis="x", visible=False)
        ax.set_xlabel("tamaño de la clave RSA (bits de n)")
        quien = f"carrera de {procesos} procesos" if procesos else "carrera de procesos en paralelo"
        titulo = "Romper RSA con Pollard rho" if compacta else "Romper RSA de juguete con Pollard rho"
        self.fig.text(izq, 0.94, titulo, fontsize=22, color=b.NIEVE)
        sub = (f"Tiempo real · {procesos or 'varios'} procesos · eje log" if compacta
               else f"Tiempo real hasta factorizar n · {quien} · eje logarítmico")
        self.fig.text(izq, 0.895, sub, fontsize=15, color=b.ESCARCHA)

        # Tendencia ajustada (se dibuja entera desde el principio: es la "regla" que esperamos)
        f = self.fit
        xs = [self.bits[0] if self.bits[0] >= 64 else 64, self.bits[-1] + 4]
        (self.l_fit,) = ax.plot(xs, [2 ** (f["a"] + f["pendiente"] * x) for x in xs], color=b.SERIES[1],
                                lw=2, ls=(0, (6, 4)), zorder=2,
                                label=f"tendencia: ×{f['por_8_bits']:.1f} cada 8 bits".replace(".", ","))
        anillo = {"markeredgecolor": b.ABISMO, "markeredgewidth": 2.0}
        (self.l_med,) = ax.plot([], [], "-", color=b.SERIES[0], zorder=3, label="medido (mediana)")
        (self.puntos,) = ax.plot([], [], "o", color=b.SERIES[0], zorder=4, ms=9, **anillo)
        ax.legend(loc="upper left", fontsize=15, handlelength=2.2)
        self.etq = ax.text(0, 0, "", color=b.NIEVE, fontsize=16, va="bottom", ha="right")

    def dibujar(self, p: float = 1.0):
        from PIL import Image

        p = max(0.0, min(1.0, p))
        hasta = self.bits[0] + p * (self.bits[-1] - self.bits[0])
        visibles = [r for r in self.res if r["bits"] <= hasta + 1e-9]
        self.puntos.set_data([r["bits"] for r in visibles], [r["segundos"] for r in visibles])
        med = [(k, v) for k, v in self.med.items() if k <= hasta + 1e-9]
        self.l_med.set_data([k for k, _ in med], [v for _, v in med])
        if med:
            k, v = med[-1]
            self.etq.set_position((k - 1.2, v * 1.35))
            self.etq.set_text(fmt_duracion(v))
        self.fig.canvas.draw()
        w, h = self.fig.canvas.get_width_height()
        return Image.frombuffer("RGBA", (w, h), self.fig.canvas.buffer_rgba()).convert("RGB")

    def guardar(self, ruta: Path) -> Path:
        self.dibujar(1.0)
        self.fig.savefig(ruta, dpi=self.fig.dpi)
        return ruta

    def cerrar(self) -> None:
        plt.close(self.fig)


def figura_shor(res: dict, tam_px: tuple[int, int] = (640, 420), dpi: int = 100):
    """Histograma de las medidas del circuito de Shor, con los picos esperados en k·2^n/r."""
    from PIL import Image

    b.estilo_mpl()
    fig, ax = plt.subplots(figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
    fig.subplots_adjust(left=0.12, right=0.97, top=0.82, bottom=0.21)
    total = 2 ** res["n_conteo"]
    xs = sorted(res["cuentas"])
    ax.vlines(xs, 0, [res["cuentas"][x] for x in xs], color=b.SERIES[0], lw=4, zorder=3)
    r = res["r_real"]
    for k in range(r):
        ax.axvline(k * total / r, color=b.mezcla(b.REJILLA, b.ESCARCHA, 0.3), lw=1, zorder=1)
    ax.set_xlim(-total * 0.02, total * 1.02)
    ax.set_ylim(0, max(res["cuentas"].values()) * 1.15)
    ax.set_xticks([round(k * total / r) for k in range(r)])
    ax.tick_params(length=0, pad=6, labelsize=13)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel(f"valor medido (de 0 a {total - 1})", fontsize=14)
    ax.set_ylabel("veces", fontsize=14)
    fig.text(0.12, 0.92, f"N = {res['N']}, a = {res['a']}: picos cada 2^{res['n_conteo']}/{r}",
             fontsize=17, color=b.NIEVE)
    fig.canvas.draw()
    w, h = fig.canvas.get_width_height()
    img = Image.frombuffer("RGBA", (w, h), fig.canvas.buffer_rgba()).convert("RGB")
    plt.close(fig)
    return img


def grafica_ecc(resultados: list[dict], fit: dict, ruta: Path, tam_px: tuple[int, int] = (1280, 780),
                dpi: int = 100) -> Path:
    """ECC de juguete rota con BSGS: tiempo según los bits de la curva + extrapolación a P-256 y P-384."""
    b.estilo_mpl()
    fig, ax = plt.subplots(figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
    fig.subplots_adjust(left=0.1, right=0.95, top=0.84, bottom=0.12)
    ax.set_yscale("log")
    med = fit["medianas"]
    bits = sorted(int(k) for k in med)
    med = {int(k): v for k, v in med.items()}
    t_min = min(r["segundos"] for r in resultados)
    t_max = max(r["segundos"] for r in resultados)
    marcas = [1e-4, 1e-3, 1e-2, 0.1, 1, 10, 60]
    lo = max([m for m in marcas if m <= t_min] or [1e-4])
    hi = min([m for m in marcas if m >= t_max * 1.5] or [60])
    ax.set_ylim(lo / 1.5, hi * 1.5)
    ax.yaxis.set_major_locator(FixedLocator([m for m in marcas if lo <= m <= hi]))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda s, _p=None: "0,1 ms" if s < 1e-3 else fmt_tiempo(s)))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_xlim(bits[0] - 2, bits[-1] + 3)
    ax.xaxis.set_major_locator(FixedLocator(bits))
    ax.tick_params(length=0, pad=8)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("tamaño de la curva (bits de p)")
    # Tendencia teórica √n anclada en el ajuste: ×2 cada 2 bits.
    xs = [bits[0], bits[-1] + 2]
    ax.plot(xs, [fit["c"] * 2 ** (x / 2) for x in xs], color=b.SERIES[1], lw=2, ls=(0, (6, 4)), zorder=2,
            label="tendencia raíz de n: ×2 cada 2 bits")
    anillo = {"markeredgecolor": b.ABISMO, "markeredgewidth": 2.0}
    ax.plot(bits, [med[k] for k in bits], "-", color=b.SERIES[0], zorder=3, label="medido (mediana)")
    ax.plot([r["bits"] for r in resultados], [r["segundos"] for r in resultados], "o", color=b.SERIES[0],
            zorder=4, ms=9, **anillo)
    ax.text(bits[-1] - 0.6, med[bits[-1]] * 1.35, fmt_duracion(med[bits[-1]]), color=b.NIEVE, fontsize=16,
            va="bottom", ha="right")
    ax.legend(loc="upper left", fontsize=15, handlelength=2.2)
    caja = {"facecolor": b.mezcla(b.ABISMO, b.NOCHE, 0.5), "edgecolor": b.GRIETA, "boxstyle": "round,pad=0.6"}
    ax.text(0.97, 0.05,
            "Extrapolando con este Python:\n"
            f"P-256: ~10^{fit['log10_anos_p256']:.0f} años (128 bits de seguridad)\n"
            f"P-384: ~10^{fit['log10_anos_p384']:.0f} años (192 bits de seguridad)\n"
            "Con Shor, ningún tamaño de curva aguanta.",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=15, color=b.NIEVE, bbox=caja, linespacing=1.5)
    fig.text(0.1, 0.94, "Romper ECC de juguete con baby-step giant-step", fontsize=22, color=b.NIEVE)
    fig.text(0.1, 0.895, "Tiempo real hasta sacar la clave privada k de Q = k·P · 1 proceso · eje logarítmico",
             fontsize=15, color=b.ESCARCHA)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=dpi)
    plt.close(fig)
    return ruta
