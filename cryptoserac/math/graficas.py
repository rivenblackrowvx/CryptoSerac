"""Gráfica del benchmark de la Fase 2 (estática para la doc y animada para el vídeo).

Forma elegida: dos líneas (ingenua vs NTT) sobre n en escala logarítmica en
ambos ejes. Con escala lineal, todos los n pequeños quedarían aplastados contra
el cero; en log-log la separación entre n² y n·log n se ve de punta a punta.
Un solo eje Y, leyenda + etiquetas directas en el extremo de cada línea.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # sin ventana: solo renderizamos a imagen
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

from cryptoserac import branding as b  # noqa: E402

COLOR_NTT, COLOR_INGENUA = b.SERIES[0], b.SERIES[1]


def fmt_ms(v: float, _pos=None) -> str:
    """Etiquetas limpias en español: 0,01 ms · 1 ms · 1.000 ms."""
    if v >= 1000:
        return f"{v / 1000:.0f} s"
    if v >= 1:
        return f"{v:.0f} ms"
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " ms"


def fmt_valor(v: float) -> str:
    if v >= 100:
        return f"{v:.0f} ms"
    if v >= 1:
        return f"{v:.1f} ms".replace(".", ",")
    return f"{v:.2f} ms".replace(".", ",")


class GraficaCrecimiento:
    """Figura reutilizable: dibujar(p) enseña las curvas hasta la fracción p del eje X."""

    def __init__(self, filas: list[dict], tam_px: tuple[int, int] = (1280, 780), dpi: int = 100) -> None:
        b.estilo_mpl()
        self.filas = filas
        self.ns = [f["n"] for f in filas]
        self.ing = [f["t_ingenua_ms"] for f in filas]
        self.ntt = [f["t_ntt_ms"] for f in filas]
        self.x = [math.log2(n) for n in self.ns]

        self.fig, ax = plt.subplots(figsize=(tam_px[0] / dpi, tam_px[1] / dpi), dpi=dpi)
        self.ax = ax
        self.fig.subplots_adjust(left=0.1, right=0.86, top=0.84, bottom=0.12)
        ax.set_yscale("log")
        ymin = 10 ** math.floor(math.log10(min(self.ntt)))
        ymax = 10 ** math.ceil(math.log10(max(self.ing)))
        ax.set_ylim(ymin, ymax)
        ax.set_xlim(self.x[0] - 0.3, self.x[-1] + 0.3)
        ax.xaxis.set_major_locator(FixedLocator(self.x))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{2 ** round(v)}"))
        ax.yaxis.set_major_locator(FixedLocator([10.0 ** k for k in range(int(math.log10(ymin)),
                                                                            int(math.log10(ymax)) + 1)]))
        ax.yaxis.set_major_formatter(FuncFormatter(fmt_ms))
        ax.yaxis.set_minor_locator(NullLocator())
        ax.tick_params(length=0, pad=8)
        ax.set_xlabel("n (coeficientes del polinomio)")
        ax.grid(axis="x", visible=False)
        self.fig.text(0.1, 0.94, "Multiplicar dos polinomios: tiempo según n", fontsize=22, color=b.NIEVE)
        self.fig.text(0.1, 0.895, "Python puro · mediana de varias ejecuciones · ejes logarítmicos",
                      fontsize=15, color=b.ESCARCHA)

        # Línea vertical en n = 256: el tamaño de ML-KEM.
        if 256 in self.ns:
            x256 = math.log2(256)
            ax.axvline(x256, color=b.mezcla(b.REJILLA, b.ESCARCHA, 0.35), lw=1.2, zorder=1)
            ax.text(x256 + 0.06, ymax / 1.6, "ML-KEM\n(n = 256)", color=b.ESCARCHA, fontsize=14, va="top")

        anillo = {"markeredgecolor": b.ABISMO, "markeredgewidth": 2.0}
        (self.l_ing,) = ax.plot([], [], "-o", color=COLOR_INGENUA, label="Ingenua · O(n²)", zorder=3, **anillo)
        (self.l_ntt,) = ax.plot([], [], "-o", color=COLOR_NTT, label="NTT · O(n·log n)", zorder=3, **anillo)
        ax.legend(loc="upper left", fontsize=15, handlelength=1.6)
        self.etq_ing = ax.text(0, 0, "", color=b.NIEVE, fontsize=15, va="center")
        self.etq_ntt = ax.text(0, 0, "", color=b.NIEVE, fontsize=15, va="center")
        self.etq_256 = ax.text(0, 0, "", color=b.NIEVE, fontsize=20, ha="left", va="center")
        self.corchete_256 = ax.plot([], [], color=b.ESCARCHA, lw=1.2)[0]

    def _hasta(self, ys: list[float], p: float) -> tuple[list[float], list[float]]:
        """Puntos visibles hasta la fracción p, con el último interpolado (en log-log)."""
        xf = self.x[0] + p * (self.x[-1] - self.x[0])
        xs, vs = [], []
        for i, (x, y) in enumerate(zip(self.x, ys, strict=True)):
            if x <= xf + 1e-9:
                xs.append(x)
                vs.append(y)
            else:
                x0, y0 = self.x[i - 1], ys[i - 1]
                t = (xf - x0) / (x - x0)
                xs.append(xf)
                vs.append(10 ** (math.log10(y0) + t * (math.log10(y) - math.log10(y0))))
                break
        return xs, vs

    def dibujar(self, p: float = 1.0):
        """Renderiza la figura enseñando las curvas hasta p ∈ [0, 1]. Devuelve imagen Pillow."""
        from PIL import Image

        p = max(0.0, min(1.0, p))
        for linea, ys, etq in ((self.l_ing, self.ing, self.etq_ing), (self.l_ntt, self.ntt, self.etq_ntt)):
            xs, vs = self._hasta(ys, p)
            linea.set_data(xs, vs)
            # Marcadores solo en los n medidos; el extremo interpolado va sin punto.
            linea.set_markevery([i for i, x in enumerate(xs) if any(abs(x - m) < 1e-9 for m in self.x)])
            etq.set_position((xs[-1] + 0.12, vs[-1]))
            etq.set_text(fmt_valor(vs[-1]))

        # Al pasar por n = 256, anotamos cuántas veces más rápida es la NTT.
        # Esperamos a que las curvas pasen de n = 512 para que no choque con las etiquetas de la punta.
        if 256 in self.ns and p >= (math.log2(256) + 1.2 - self.x[0]) / (self.x[-1] - self.x[0]):
            i = self.ns.index(256)
            x = math.log2(256) + 0.12  # a la derecha de la línea de ML-KEM, entre las dos curvas
            self.corchete_256.set_data([x, x], [self.ntt[i] * 1.2, self.ing[i] / 1.2])
            self.etq_256.set_position((x + 0.08, math.sqrt(self.ntt[i] * self.ing[i])))
            self.etq_256.set_text(f"×{self.ing[i] / self.ntt[i]:.0f}")  # corto: no lo cruza ninguna curva
        else:
            self.corchete_256.set_data([], [])
            self.etq_256.set_text("")

        self.fig.canvas.draw()
        w, h = self.fig.canvas.get_width_height()
        return Image.frombuffer("RGBA", (w, h), self.fig.canvas.buffer_rgba()).convert("RGB")

    def guardar(self, ruta: Path) -> Path:
        self.dibujar(1.0)
        self.fig.savefig(ruta, dpi=self.fig.dpi)
        return ruta

    def cerrar(self) -> None:
        plt.close(self.fig)
