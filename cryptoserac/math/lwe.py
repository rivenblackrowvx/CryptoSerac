"""Fase 2 · LWE explicado con una imagen (y con números reales).

Dos ideas, las dos CALCULADAS, no dibujadas a mano:

1. LWE de juguete (q = 97, 3 incógnitas): b = A·s + e.
   - Sin ruido (e = 0) → Gauss recupera el secreto s al instante.
   - Con un ruido de ±2 → Gauss devuelve basura: el error se multiplica por A⁻¹ y se reparte por todo Z_q.
2. Retícula en 2D: la MISMA retícula con dos bases.
   - Base buena (vectores cortos y casi perpendiculares) → redondear (Babai) da el punto más cercano.
   - Base mala (larga y casi paralela) → el mismo redondeo se va lejísimos.
   Intuición: encontrar el punto de la retícula más cercano a "lo que veo" es fácil con una buena base y
   muy difícil sin ella, sobre todo en cientos de dimensiones (ML-KEM-768 trabaja en 768).

⚠️ Simplificación honesta: en ML-KEM el "trampilla" es el secreto s, no una base buena (eso es GGH). La parte
de la retícula enseña por qué el problema del punto más cercano es difícil, no cómo descifra ML-KEM.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

Q_JUGUETE = 97
SECRETO = (3, 1, 4)   # los primeros dígitos de π, como en la animación de las mariposas

# Retícula 2D: base buena G y base mala M = U·G con U unimodular (det = 1) → generan los MISMOS puntos.
BASE_BUENA = ((4, 1), (1, 3))
UNIMODULAR = ((3, 2), (4, 3))
OBJETIVO = (9.8, 4.4)   # "lo que veo": un punto de la retícula + ruido


# ---------------------------------------------------------------------------
# 1) LWE de juguete
# ---------------------------------------------------------------------------
def resolver_mod(A: list[list[int]], b: list[int], q: int = Q_JUGUETE) -> list[int] | None:
    """Gauss-Jordan módulo q (q primo). Devuelve x con A·x = b, o None si A no es invertible."""
    n = len(A)
    M = [list(fila) + [bi] for fila, bi in zip(A, b, strict=True)]
    for col in range(n):
        piv = next((f for f in range(col, n) if M[f][col] % q), None)
        if piv is None:
            return None
        M[col], M[piv] = M[piv], M[col]
        inv = pow(M[col][col], -1, q)
        M[col] = [v * inv % q for v in M[col]]
        for f in range(n):
            if f != col and M[f][col]:
                k = M[f][col]
                M[f] = [(vf - k * vc) % q for vf, vc in zip(M[f], M[col], strict=True)]
    return [M[f][n] for f in range(n)]


@dataclass(frozen=True)
class LWEJuguete:
    A: list[list[int]]
    s: tuple[int, ...]
    e: list[int]
    b_sin_ruido: list[int]
    b: list[int]
    gauss_sin_ruido: list[int]
    gauss_con_ruido: list[int]


def lwe_juguete(semilla: int = 7, q: int = Q_JUGUETE) -> LWEJuguete:
    rng = random.Random(semilla)
    n = len(SECRETO)
    while True:  # A tiene que ser invertible para que Gauss tenga sentido
        A = [[rng.randrange(q) for _ in range(n)] for _ in range(n)]
        if resolver_mod(A, [0] * n, q) is not None:
            break
    e = [rng.choice((-2, -1, 1, 2)) for _ in range(n)]  # ruido pequeño y nunca nulo (si no, no se ve el efecto)
    exacto = [sum(a * s for a, s in zip(fila, SECRETO, strict=True)) % q for fila in A]
    b = [(v + ei) % q for v, ei in zip(exacto, e, strict=True)]
    return LWEJuguete(A, SECRETO, e, exacto, b, resolver_mod(A, exacto, q), resolver_mod(A, b, q))


# ---------------------------------------------------------------------------
# 2) Retícula 2D y redondeo de Babai
# ---------------------------------------------------------------------------
def base_mala() -> tuple[tuple[int, int], tuple[int, int]]:
    (u11, u12), (u21, u22) = UNIMODULAR
    (g11, g12), (g21, g22) = BASE_BUENA
    return ((u11 * g11 + u12 * g21, u11 * g12 + u12 * g22), (u21 * g11 + u22 * g21, u21 * g12 + u22 * g22))


def babai(t: tuple[float, float], base) -> tuple[int, int]:
    """Redondeo de Babai: expreso t en la base, redondeo las coordenadas y vuelvo al plano."""
    (a, c), (bb, d) = base           # filas = vectores de la base: t = x·v1 + y·v2
    det = a * d - bb * c
    x = (t[0] * d - t[1] * bb) / det
    y = (t[1] * a - t[0] * c) / det
    x, y = round(x), round(y)
    return (x * a + y * bb, x * c + y * d)


def mas_cercano(t: tuple[float, float], radio: int = 12) -> tuple[int, int]:
    """Fuerza bruta (solo posible en 2D): el punto de la retícula más cercano de verdad."""
    (a, c), (bb, d) = BASE_BUENA
    puntos = ((i * a + j * bb, i * c + j * d) for i in range(-radio, radio) for j in range(-radio, radio))
    return min(puntos, key=lambda p: (p[0] - t[0]) ** 2 + (p[1] - t[1]) ** 2)


def puntos_reticula(xmax: float, ymax: float, radio: int = 15) -> list[tuple[int, int]]:
    (a, c), (bb, d) = BASE_BUENA
    pts = {(i * a + j * bb, i * c + j * d) for i in range(-radio, radio) for j in range(-radio, radio)}
    return sorted(p for p in pts if -0.5 <= p[0] <= xmax and -0.5 <= p[1] <= ymax)


# ---------------------------------------------------------------------------
# Imagen
# ---------------------------------------------------------------------------
def imagen(ruta: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from cryptoserac import branding as b

    b.estilo_mpl()
    azul, naranja, rosa = b.SERIES
    tenue = b.mezcla(b.ESCARCHA, b.ABISMO, 0.35)
    caja = {"facecolor": b.ABISMO, "edgecolor": "none", "pad": 3}

    fig = plt.figure(figsize=(19, 10.4))
    fig.text(0.02, 0.955, "LWE explicado con una imagen", fontsize=30, weight="bold", color=b.NIEVE)
    fig.text(0.02, 0.915, "b = A·s + e: el ruido e convierte un sistema fácil en un problema de retículos",
             fontsize=18, color=b.ESCARCHA)

    xmax, ymax = 20, 14
    pts = puntos_reticula(xmax, ymax)
    mala = base_mala()
    buena_ok, mala_mal = babai(OBJETIVO, BASE_BUENA), babai(OBJETIVO, mala)
    real = mas_cercano(OBJETIVO)

    paneles = (("1 · Base buena", BASE_BUENA, "vectores cortos y casi perpendiculares"),
               ("2 · Base mala (misma retícula)", mala, "vectores largos y casi paralelos"),
               ("3 · ¿Qué punto hay debajo del ruido?", None, ""))
    for k, (titulo, base, sub) in enumerate(paneles):
        ax = fig.add_axes((0.03 + k * 0.33, 0.36, 0.29, 0.48))
        ax.set_xlim(-1.8, xmax + 0.5)
        ax.set_ylim(-1.8, ymax)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(titulo, fontsize=19, loc="left", color=b.NIEVE)
        ax.scatter(*zip(*pts, strict=True), s=70, color=azul, zorder=2, edgecolors=b.ABISMO, linewidths=1.5)
        if base is not None:
            for v in base:
                ax.annotate("", v, (0, 0), arrowprops={"arrowstyle": "-|>", "color": naranja, "lw": 3,
                                                        "mutation_scale": 22}, zorder=3)
            ax.text(0.02, 0.02, sub, transform=ax.transAxes, fontsize=14, color=b.ESCARCHA, bbox=caja)
        else:
            t = OBJETIVO
            ax.add_patch(plt.Circle(t, 1.3, fill=False, ls=(0, (3, 3)), color=b.ESCARCHA, lw=1.5))
            ax.scatter([t[0]], [t[1]], s=120, color=naranja, zorder=4, edgecolors=b.ABISMO, linewidths=2)
            ax.text(t[0] - 0.6, t[1] - 1.9, "lo que veo: b", fontsize=14, color=b.NIEVE, ha="right", bbox=caja)
            ax.annotate("", buena_ok, t, arrowprops={"arrowstyle": "-|>", "color": azul, "lw": 2.5})
            ax.text(buena_ok[0] - 0.4, buena_ok[1] + 0.9, f"con la base buena: {buena_ok}\n(el más cercano)",
                    fontsize=13, color=b.NIEVE, ha="center", bbox=caja)
            ax.annotate("", mala_mal, t, arrowprops={"arrowstyle": "-|>", "color": rosa, "lw": 2.5,
                                                      "ls": (0, (4, 3))})
            ax.scatter([mala_mal[0]], [mala_mal[1]], s=150, facecolors="none", edgecolors=rosa, linewidths=2.5,
                       zorder=4)
            ax.text(mala_mal[0] - 0.8, mala_mal[1] + 1.0, f"con la base mala: {mala_mal}\n(lejísimos)",
                    fontsize=13, color=b.NIEVE, ha="right", bbox=caja)
    assert buena_ok == real != mala_mal  # la imagen solo tiene sentido si el ejemplo se cumple

    # Panel de números: LWE de juguete resuelto con Gauss.
    j = lwe_juguete()
    ax = fig.add_axes((0.03, 0.04, 0.94, 0.25))
    ax.set_axis_off()
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, color=b.mezcla(b.ABISMO, b.NOCHE, 0.4)))
    fila = lambda v: "(" + ", ".join(f"{x:>2}" for x in v) + ")"  # noqa: E731
    ax.text(0.015, 0.83, f"En números (q = {Q_JUGUETE}, 3 incógnitas)", fontsize=18, weight="bold",
            color=b.NIEVE, transform=ax.transAxes)
    ax.text(0.015, 0.6, f"secreto s = {fila(j.s)}      ruido e = {fila(j.e)}", fontsize=16,
            color=b.ESCARCHA, transform=ax.transAxes, family="monospace")
    ax.text(0.015, 0.36, f"Gauss con b = A·s       →  s = {fila(j.gauss_sin_ruido)}   RECUPERADO", fontsize=16,
            color=b.NIEVE, transform=ax.transAxes, family="monospace")
    ax.text(0.015, 0.14, f"Gauss con b = A·s + e   →  s = {fila(j.gauss_con_ruido)}   BASURA", fontsize=16,
            color=b.NIEVE, transform=ax.transAxes, family="monospace")
    ax.text(0.62, 0.27, "un error de ±2 se multiplica por A⁻¹\ny se reparte por todo Z_q: el secreto se pierde",
            fontsize=15, color=b.ESCARCHA, transform=ax.transAxes, va="center")
    fig.text(0.02, 0.01, "Simplificación: en ML-KEM la trampilla es el secreto s, no una base buena (eso es GGH). "
             "Aquí solo enseño por qué el punto más cercano es difícil. ML-KEM-768 trabaja en 768 dimensiones.",
             fontsize=12, color=tenue)

    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=100)
    plt.close(fig)
    return ruta
