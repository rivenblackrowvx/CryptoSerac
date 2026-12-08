"""Gráficas de la Fase 5: curva del test t, histogramas de tiempos y "huella" de la división.

Cada serie es una combinación (núcleo, versión) y tiene SIEMPRE el mismo color
(el color sigue a la entidad, no al orden), de la paleta validada de branding.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from cryptoserac import branding as b  # noqa: E402
from cryptoserac.sidechannel.tvla import UMBRAL  # noqa: E402

# Las tres series principales del relato:
E_DIV, E_FIJA, P_DIV = "núcleo E · div", "núcleo E · corregida", "núcleo P · div"
COLOR = {E_DIV: b.SERIES[1], E_FIJA: b.SERIES[0], P_DIV: b.SERIES[2]}


def _a_imagen(fig):
    from PIL import Image

    fig.canvas.draw()
    w, h = fig.canvas.get_width_height()
    return Image.frombuffer("RGBA", (w, h), fig.canvas.buffer_rgba()).convert("RGB")


def _miles(v, _=None) -> str:
    return f"{v:,.0f}".replace(",", ".")


class GraficaT:
    """|t| de Welch según el número de medidas (ejes log). dibujar(p) revela las curvas."""

    def __init__(self, curvas: dict[str, dict], tam_px=(1280, 780), dpi=100, titulo=True) -> None:
        b.estilo_mpl()
        self.curvas = curvas
        self.fig, self.ax = plt.subplots(figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
        ax = self.ax
        self.fig.subplots_adjust(left=0.12, right=0.86, top=0.84 if titulo else 0.95, bottom=0.13)
        n_max = max(r["curva_n"][-1] for r in curvas.values())
        t_max = max(max(np.abs(r["curva_t"]).max() for r in curvas.values()), 10)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(150, n_max * 1.1)
        ax.set_ylim(0.05, t_max * 3)
        ax.axhline(UMBRAL, color=b.mezcla(b.REJILLA, b.NIEVE, 0.55), lw=1.5, ls=(0, (6, 4)), zorder=1)
        ax.text(170, UMBRAL * 1.25, "umbral |t| = 4,5", color=b.ESCARCHA, fontsize=14)
        ax.set_xlabel("número de medidas")
        ax.set_ylabel("|t| de Welch")
        ax.tick_params(length=0, pad=6)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(_miles))
        if titulo:
            self.fig.text(0.12, 0.94, "¿Hay fuga? Test t de Welch: entrada fija vs aleatoria", fontsize=21,
                          color=b.NIEVE)
            self.fig.text(0.12, 0.895, "Por encima de 4,5 hay fuga. Con fuga real, |t| crece como la raíz de n",
                          fontsize=15, color=b.ESCARCHA)
        anillo = {"markeredgecolor": b.ABISMO, "markeredgewidth": 2.0}
        self.lineas, self.puntas, self.etqs = {}, {}, {}
        for nombre in curvas:
            color = COLOR.get(nombre, b.SERIES[0])
            (self.lineas[nombre],) = ax.plot([], [], color=color, lw=2.5, label=nombre, zorder=3)
            (self.puntas[nombre],) = ax.plot([], [], "o", color=color, ms=9, zorder=4, **anillo)
            self.etqs[nombre] = ax.text(0, 0, "", color=b.NIEVE, fontsize=14, va="center")
        ax.legend(loc="upper left", fontsize=14, handlelength=1.6)

    def dibujar(self, p: float = 1.0):
        p = max(0.0, min(1.0, p))
        for nombre, r in self.curvas.items():
            ns, ts = np.asarray(r["curva_n"]), np.maximum(np.abs(np.asarray(r["curva_t"])), 0.06)
            hasta = ns[0] * (ns[-1] / ns[0]) ** p
            k = max(1, int(np.searchsorted(ns, hasta, side="right")))
            self.lineas[nombre].set_data(ns[:k], ts[:k])
            self.puntas[nombre].set_data([ns[k - 1]], [ts[k - 1]])
            self.etqs[nombre].set_position((ns[k - 1] * 1.15, ts[k - 1]))
            self.etqs[nombre].set_text(f"{ts[k - 1]:.1f}".replace(".", ","))
        return _a_imagen(self.fig)

    def guardar(self, ruta):
        self.dibujar(1.0)
        self.fig.savefig(ruta, dpi=self.fig.dpi)

    def cerrar(self):
        plt.close(self.fig)


def figura_histogramas(tvlas: dict[str, dict], tam_px=(1280, 520), dpi=100, titulo=True):
    """Un panel por serie: distribución de tiempos de la clase fija y de la aleatoria."""
    b.estilo_mpl()
    fig, axes = plt.subplots(1, len(tvlas), figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
    axes = np.atleast_1d(axes)
    fig.subplots_adjust(left=0.03, right=0.98, top=0.8 if titulo else 0.88, bottom=0.17, wspace=0.12)
    for ax, (nombre, r) in zip(axes, tvlas.items(), strict=True):
        c = np.asarray(r["ciclos"], dtype=float)
        fija = np.asarray(r["es_fija"], dtype=bool)
        ok = c <= r["tope"]
        lo, hi = np.percentile(c[ok], [0.5, 98.5])  # sin la cola larga, que aplasta el histograma
        bins = np.linspace(lo, hi, 50)
        for mask, color, etq in ((fija, b.ESCARCHA, "fija"), (~fija, COLOR.get(nombre, b.SERIES[0]), "aleatoria")):
            ax.hist(c[ok & mask], bins=bins, histtype="step", lw=2.2, color=color, label=etq, density=True)
        ax.set_yticks([])
        ax.set_title(f"{nombre}   |t| = {abs(r['t']):.1f}".replace(".", ","), fontsize=15, color=b.NIEVE, loc="left")
        ax.set_xlabel("ticks del TSC por llamada", fontsize=12)
        ax.tick_params(length=0, labelsize=11)
        ax.legend(fontsize=11, loc="upper right")
    if titulo:
        fig.text(0.03, 0.92, "Tiempos de la víctima: entrada fija frente a entradas aleatorias", fontsize=19,
                 color=b.NIEVE)
    img = _a_imagen(fig)
    plt.close(fig)
    return img


def figura_huella(huellas: dict[str, tuple[list[int], list[float]]], tam_px=(1280, 560), dpi=100, titulo=True):
    """La 'huella' de la división: ticks según el número de bits del dividendo (oráculo reducido)."""
    b.estilo_mpl()
    fig, ax = plt.subplots(figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
    fig.subplots_adjust(left=0.08, right=0.8, top=0.82 if titulo else 0.93, bottom=0.15)
    anillo = {"markeredgecolor": b.ABISMO, "markeredgewidth": 2.0}
    finales = []
    for nombre, (bits, ticks) in huellas.items():
        color = COLOR.get(nombre, b.SERIES[0])
        rel = np.asarray(ticks) - ticks[0]
        ax.plot(bits, rel, "-o", color=color, lw=2.5, ms=8, label=nombre, drawstyle="steps-mid", **anillo)
        finales.append([float(rel[-1]), nombre, bits[-1]])
    # Etiquetas directas al final de cada línea, separadas si coinciden (dos líneas planas en 0).
    rango = max(1.0, max(f[0] for f in finales) - min(f[0] for f in finales))
    finales.sort()
    for k in range(1, len(finales)):
        finales[k][0] = max(finales[k][0], finales[k - 1][0] + 0.09 * rango)
    for y, nombre, x in finales:
        ax.text(x + 0.4, y, nombre, color=b.NIEVE, fontsize=13, va="center")
    ax.set_xlabel("bits del dividendo  (w·2¹⁰ + q/2)")
    ax.set_ylabel("ticks de más respecto a w = 0")
    ax.set_xticks(range(min(min(h[0]) for h in huellas.values()), max(max(h[0]) for h in huellas.values()) + 1))
    ax.tick_params(length=0)
    if titulo:
        fig.text(0.08, 0.92, "La huella de la división: Compress_10 de UN coeficiente", fontsize=19,
                 color=b.NIEVE)
    img = _a_imagen(fig)
    plt.close(fig)
    return img


def figura_modos(t_medicion: dict[str, float], t_normal: dict[str, float], tam_px=(1280, 640), dpi=100):
    """|t| de cada objetivo con la CPU preparada (modo medición) y tal cual (powersave + turbo).

    Pregunta: ¿hace falta tocar el sistema para ver ESTA fuga? Dos tonos del mismo azul (el modo no es una
    entidad nueva: es la misma medida en dos condiciones) y el umbral de TVLA como referencia.
    """
    b.estilo_mpl()
    fig, ax = plt.subplots(figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
    fig.subplots_adjust(left=0.27, right=0.95, top=0.8, bottom=0.13)
    nombres = [n for n in t_medicion if n in t_normal]
    ys = np.arange(len(nombres))[::-1]
    alto = 0.38
    oscuro, claro = b.SERIES[0], b.mezcla(b.SERIES[0], b.ABISMO, 0.45)
    MIN = 0.12  # en escala log, |t| ≈ 0 no se vería: lo dibujamos en el mínimo y lo etiquetamos "< 0,1"
    ax.barh(ys + alto / 2 + 0.01, [max(MIN, abs(t_medicion[n])) for n in nombres], alto, color=oscuro,
            label="CPU preparada (performance, sin turbo)")
    ax.barh(ys - alto / 2 - 0.01, [max(MIN, abs(t_normal[n])) for n in nombres], alto, color=claro,
            label="CPU tal cual (powersave, turbo)")
    for y, n in zip(ys, nombres, strict=True):
        for dy, v in ((alto / 2 + 0.01, abs(t_medicion[n])), (-alto / 2 - 0.01, abs(t_normal[n]))):
            etiqueta = "< 0,1" if v < 0.1 else f"{v:.1f}".replace(".", ",")
            ax.text(max(MIN, v) * 1.15, y + dy, etiqueta, va="center", fontsize=12, color=b.NIEVE)
    ax.set_xscale("log")
    ax.set_xlim(0.1, 2000)
    ax.axvline(UMBRAL, color=b.ESCARCHA, lw=1.4, ls=(0, (5, 4)))
    ax.text(UMBRAL * 1.1, ys[0] + 0.62, f"umbral |t| = {UMBRAL:g}".replace(".", ","), fontsize=13,
            color=b.ESCARCHA)
    ax.set_yticks(ys)
    ax.set_yticklabels(nombres, fontsize=14)
    ax.set_xlabel("|t| de Welch (eje logarítmico) · más a la derecha = más fuga")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", fontsize=13)
    fig.text(0.02, 0.94, "¿Hace falta preparar la CPU para ver la fuga?", fontsize=22, color=b.NIEVE)
    fig.text(0.02, 0.885, "La fuga del núcleo E se ve igual (|t| > 300). La mínima del núcleo P (menos de 1 ciclo) "
             "solo aparece con la CPU preparada.", fontsize=15, color=b.ESCARCHA)
    img = _a_imagen(fig)
    plt.close(fig)
    return img
