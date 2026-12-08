"""Fase 1 · Gráficas con matplotlib (datos de datos.py, estilo de branding.py).

Convención en TODAS las gráficas de la investigación:
  serie 1 (azul glaciar) = mundo CLÁSICO · serie 2 (aurora) = frente a un ordenador CUÁNTICO.
Los colores de estado (verde/ámbar/rojo) solo se usan para el semáforo y siempre con etiqueta.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

from cryptoserac import branding as b
from cryptoserac.investigacion import datos

CLASICO, CUANTICO = b.SERIES[0], b.SERIES[1]
TENUE = b.mezcla(b.ESCARCHA, b.ABISMO, 0.35)


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    b.estilo_mpl()
    return plt


def _guardar(fig, ruta: Path) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=100)
    import matplotlib.pyplot as plt

    plt.close(fig)
    return ruta


def _pie(fig, texto: str) -> None:
    fig.text(0.01, 0.015, texto, fontsize=12, color=TENUE, ha="left", va="bottom")


# ---------------------------------------------------------------------------
# 02 · Bits de seguridad efectivos: antes y después del cuántico
# ---------------------------------------------------------------------------
def bits_seguridad(ruta: Path) -> Path:
    plt = _plt()
    algs = datos.RANKING
    fig, ax = plt.subplots(figsize=(19, 8.4))
    x = range(len(algs))
    ancho = 0.38
    ax.bar([i - ancho / 2 - 0.01 for i in x], [a.bits_clasico for a in algs], ancho, color=CLASICO, label="clásico")
    ax.bar([i + ancho / 2 + 0.01 for i in x], [a.bits_cuantico for a in algs], ancho, color=CUANTICO,
           label="con un ordenador cuántico")
    for i, a in enumerate(algs):
        if a.bits_cuantico == 0:
            # Sin barra no hay nada que ver: lo decimos con texto (Shor deja la seguridad en ~0).
            ax.text(i + ancho / 2, 6, "0\nShor", ha="center", va="bottom", fontsize=12, color=b.NIEVE)
    ax.axhline(128, color=b.ESCARCHA, lw=1.2, ls=(0, (4, 4)))
    ax.text(len(algs) - 0.5, 131, "128 bits: muy seguro hoy", ha="right", va="bottom", fontsize=13, color=b.ESCARCHA)
    ax.set_xticks(list(x), [a.nombre.replace(" (ECDSA/ECDH)", "").replace(" / ", "/\n") for a in algs],
                  fontsize=13, rotation=0)
    ax.set_ylabel("bits de seguridad efectivos")
    ax.set_ylim(0, 270)
    ax.set_title("Bits de seguridad: antes y después del ordenador cuántico", loc="left", pad=18)
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1.0), ncols=2, fontsize=14)
    ax.grid(axis="x", visible=False)
    _pie(fig, "Shor rompe RSA y ECC (~0 bits). Grover divide los bits a la mitad; en la práctica rinde menos, "
              "así que estas cifras cuánticas son pesimistas. PQC: categoría NIST con la misma métrica.")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return _guardar(fig, ruta)


# ---------------------------------------------------------------------------
# 03 · Shor contra la asimétrica y Grover contra la simétrica
# ---------------------------------------------------------------------------
def coste_gnfs_bits(n_bits: int) -> float:
    """log2 del coste del mejor ataque clásico a RSA (criba general del cuerpo de números, GNFS)."""
    ln_n = n_bits * math.log(2)
    ln_coste = (64 / 9) ** (1 / 3) * ln_n ** (1 / 3) * math.log(ln_n) ** (2 / 3)
    return ln_coste / math.log(2)


def coste_shor_bits(n_bits: int) -> float:
    """log2 del número de puertas de Shor, ~n³ (orden de magnitud, sin corrección de errores)."""
    return 3 * math.log2(n_bits)


def shor_grover(ruta: Path) -> Path:
    plt = _plt()
    fig, (izq, der) = plt.subplots(1, 2, figsize=(19, 7.6), gridspec_kw={"width_ratios": [1.25, 1]})
    tam = list(range(512, 4097, 128))
    izq.plot(tam, [coste_gnfs_bits(n) for n in tam], color=CLASICO, label="ordenador clásico (GNFS)")
    izq.plot(tam, [coste_shor_bits(n) for n in tam], color=CUANTICO, label="ordenador cuántico (Shor)")
    for n in (2048, 3072):
        g, s = coste_gnfs_bits(n), coste_shor_bits(n)
        izq.plot([n, n], [s, g], color=b.ESCARCHA, lw=1, ls=(0, (2, 3)))
        izq.text(n + 40, (g + s) / 2, f"RSA-{n}\nde 2^{g:.0f} a 2^{s:.0f}", fontsize=13, color=b.NIEVE, va="center")
    izq.set_xlabel("tamaño de la clave RSA (bits)")
    izq.set_ylabel("coste del ataque (log2 de operaciones)")
    izq.set_title("Shor: de exponencial a polinómico", loc="left")
    izq.legend(loc="upper left", fontsize=13)
    izq.set_ylim(0, 170)

    aes = [("AES-128", 128), ("AES-192", 192), ("AES-256", 256)]
    x = range(len(aes))
    der.bar([i - 0.2 for i in x], [k for _, k in aes], 0.38, color=CLASICO, label="clásico")
    der.bar([i + 0.2 for i in x], [k // 2 for _, k in aes], 0.38, color=CUANTICO, label="con Grover")
    for i, (_, k) in enumerate(aes):
        der.text(i - 0.2, k + 4, str(k), ha="center", fontsize=14, color=b.NIEVE)
        der.text(i + 0.2, k // 2 + 4, str(k // 2), ha="center", fontsize=14, color=b.NIEVE)
    der.set_xticks(list(x), [n for n, _ in aes])
    der.set_ylabel("bits de seguridad")
    der.set_ylim(0, 290)
    der.set_title("Grover: la mitad de bits", loc="left")
    der.legend(loc="upper left", fontsize=13)
    der.grid(axis="x", visible=False)
    _pie(fig, "Orden de magnitud: Shor ~n³ puertas lógicas (sin contar la corrección de errores). "
              "Moraleja: la asimétrica se cambia; la simétrica basta con doblar la clave (AES-256).")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return _guardar(fig, ruta)


# ---------------------------------------------------------------------------
# 03 · Teorema de Mosca
# ---------------------------------------------------------------------------
def mosca(ruta: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(19, 7.4))
    ejemplos = datos.EJEMPLOS_MOSCA
    ys = list(range(len(ejemplos)))[::-1]
    for y, (_nombre, x_, y_) in zip(ys, ejemplos, strict=True):
        ax.barh(y, x_, 0.56, color=CLASICO, label="X: años que el dato debe seguir secreto" if y == ys[0] else None)
        ax.barh(y, y_, 0.56, left=x_ + 0.15, color=CUANTICO,
                label="Y: años que tardo en migrar" if y == ys[0] else None)
        total = x_ + y_
        tarde = [2026 + z for z in datos.Z_ESCENARIOS if datos.mosca(x_, y_, z)[1]]
        nota = f"X + Y = {total:g} años · tarde si el Q-Day llega en {tarde[-1]} o antes" if tarde else \
            f"X + Y = {total:g} años · a tiempo en todos los escenarios"
        ax.text(total + 0.8, y, nota, va="center", fontsize=13, color=b.NIEVE, zorder=5,
                bbox={"facecolor": b.ABISMO, "edgecolor": "none", "pad": 2})
    for z in datos.Z_ESCENARIOS:
        ax.axvline(z, color=b.ESCARCHA, lw=1.4, ls=(0, (4, 4)))
        ax.text(z, len(ejemplos) - 0.35, f"Q-Day\n{2026 + z}", ha="center", va="bottom", fontsize=12,
                color=b.ESCARCHA, bbox={"facecolor": b.ABISMO, "edgecolor": "none", "pad": 2})
    ax.set_yticks(ys, [e[0] for e in ejemplos], fontsize=15)
    ax.set_xlabel("años desde hoy (diciembre de 2026)")
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.6, len(ejemplos) + 0.3)
    ax.set_title("Teorema de Mosca: si X + Y > Z, ya voy tarde", loc="left", pad=40)
    ax.legend(loc="upper right", fontsize=13)
    ax.grid(axis="y", visible=False)
    _pie(fig, "Z (años hasta el Q-Day) no lo sabe nadie: tres escenarios. El GAO habla de un ordenador "
              "cuántico capaz 'tan pronto como en los 2030'. Valores de X e Y ilustrativos.")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return _guardar(fig, ruta)


# ---------------------------------------------------------------------------
# 01 · Una imagen por familia: el "problema difícil"
# ---------------------------------------------------------------------------
def _lienzo_familia(plt, f: datos.Familia):
    fig, ax = plt.subplots(figsize=(9, 5.6))
    ax.set_axis_off()
    fig.text(0.04, 0.93, f.nombre, fontsize=26, fontweight="bold", color=b.NIEVE, va="top")
    fig.text(0.04, 0.84, f.problema, fontsize=17, color=b.HIELO, va="top")
    fig.text(0.04, 0.06, f"{f.cristiano} · cuántico: {f.cuantico}", fontsize=13, color=b.ESCARCHA)
    return fig, ax


def _puntos_curva(a: int, bb: int, p: int) -> list[tuple[int, int]]:
    return [(x, y) for x in range(p) for y in range(p) if (y * y - (x ** 3 + a * x + bb)) % p == 0]


def _suma(P, Q, a: int, p: int):
    """Suma de puntos en una curva elíptica módulo p (None = punto del infinito)."""
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        m = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        m = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (m * m - x1 - x2) % p
    return x3, (m * (x1 - x3) - y1) % p


def familia(clave: str, ruta: Path) -> Path:
    plt = _plt()
    f = next(f for f in datos.FAMILIAS if f.clave == clave)
    fig, ax = _lienzo_familia(plt, f)
    sub = fig.add_axes((0.06, 0.14, 0.88, 0.62))
    sub.set_axis_off()

    if clave == "factorizacion":
        sub.set_xlim(0, 10)
        sub.set_ylim(0, 6)
        sub.text(0.2, 4.4, "61 × 53", fontsize=34, color=b.NIEVE, va="center")
        sub.annotate("", (6.4, 4.4), (3.4, 4.4), arrowprops={"arrowstyle": "-|>", "color": CLASICO, "lw": 3})
        sub.text(4.9, 4.95, "fácil", ha="center", fontsize=16, color=CLASICO)
        sub.text(6.7, 4.4, "3233", fontsize=34, color=b.NIEVE, va="center")
        sub.text(0.2, 1.6, "¿ ? × ?", fontsize=34, color=b.NIEVE, va="center")
        sub.annotate("", (3.4, 1.6), (6.4, 1.6), arrowprops={"arrowstyle": "-|>", "color": CUANTICO, "lw": 3})
        sub.text(4.9, 2.15, "muy difícil (2048 bits)", ha="center", fontsize=16, color=CUANTICO)
        sub.text(6.7, 1.6, "3233", fontsize=34, color=b.NIEVE, va="center")
    elif clave == "logdiscreto":
        p, a, bb = 97, 2, 3
        pts = _puntos_curva(a, bb, p)
        sub.set_axis_on()
        sub.scatter([x for x, _ in pts], [y for _, y in pts], s=14, color=TENUE)
        # Elegimos un punto P cuyos 8 primeros múltiplos existan (orden > 8): si no, el camino se corta.
        for P in pts[3:]:
            Q, camino = P, [P]
            for _ in range(7):
                Q = _suma(Q, P, a, p)
                if Q is None:
                    break
                camino.append(Q)
            if len(camino) == 8:
                break
        for k, (u, v) in enumerate(camino, 1):
            sub.scatter([u], [v], s=70, color=CLASICO if k < len(camino) else CUANTICO, zorder=3,
                        edgecolors=b.ABISMO, linewidths=2)
            sub.text(u + 1.5, v + 1.5, f"{k}P" if k > 1 else "P", fontsize=12, color=b.NIEVE)
        for (u1, v1), (u2, v2) in zip(camino, camino[1:], strict=False):
            sub.annotate("", (u2, v2), (u1, v1), arrowprops={"arrowstyle": "-|>", "color": CLASICO, "lw": 1.2,
                                                             "alpha": 0.7})
        sub.set_xticks([])
        sub.set_yticks([])
        sub.set_position((0.06, 0.24, 0.88, 0.5))
        sub.text(0.5, -0.04, f"y² = x³ + 2x + 3 (mod {p}): P, 2P, 3P… saltan sin ningún patrón", fontsize=13,
                 color=b.ESCARCHA, ha="center", va="top", transform=sub.transAxes)
    elif clave == "lwe":
        b1, b2 = (3.0, 1.0), (1.0, 2.2)
        pts = [(i * b1[0] + j * b2[0], i * b1[1] + j * b2[1]) for i in range(-3, 5) for j in range(-3, 5)]
        pts = [q for q in pts if 0 <= q[0] <= 14 and 0 <= q[1] <= 9]
        sub.scatter([q[0] for q in pts], [q[1] for q in pts], s=40, color=CLASICO)
        secreto = (7.0, 4.4)
        ruido = (7.55, 4.85)
        sub.scatter([ruido[0]], [ruido[1]], s=120, color=CUANTICO, zorder=3, edgecolors=b.ABISMO, linewidths=2)
        sub.add_patch(plt.Circle(secreto, 0.95, fill=False, color=b.ESCARCHA, ls=(0, (3, 3))))
        caja = {"facecolor": b.ABISMO, "edgecolor": "none", "pad": 3}
        sub.text(ruido[0] + 0.4, ruido[1] + 0.35, "b = A·s + e  (lo que veo)", fontsize=14, color=b.NIEVE, bbox=caja)
        sub.text(secreto[0], secreto[1] - 1.45, "¿cuál es el punto de la retícula?", fontsize=13,
                 color=b.ESCARCHA, ha="center", bbox=caja)
        sub.set_xlim(-0.5, 15)
        sub.set_ylim(-0.5, 9.5)
        sub.set_aspect("equal")
    elif clave == "codigos":
        palabra = [int(c) for c in "1011001110001011010011100101"]
        errores = {4, 13, 21}
        for fila, (titulo, bits) in enumerate((("enviado", palabra),
                                               ("recibido", [v ^ (i in errores) for i, v in enumerate(palabra)]))):
            y = 1.6 - fila * 1.2
            sub.text(-0.3, y + 0.4, titulo, ha="right", va="center", fontsize=14, color=b.ESCARCHA)
            for i, v in enumerate(bits):
                err = fila == 1 and i in errores
                sub.add_patch(plt.Rectangle((i, y), 0.9, 0.8, color=b.PELIGRO if err else (CLASICO if v else
                                                                                         b.GRIETA)))
                sub.text(i + 0.45, y + 0.4, str(v), ha="center", va="center", fontsize=12, color=b.NIEVE)
        sub.text(len(palabra) / 2, -0.45, "3 bits con error (rojo): sin la estructura secreta, corregirlos es "
                 "un problema NP-difícil", ha="center", fontsize=13, color=b.ESCARCHA)
        sub.set_xlim(-3.2, len(palabra) + 0.2)
        sub.set_ylim(-0.8, 2.7)
    elif clave == "hash":
        h1 = hashlib.sha256(b"serac").digest()
        h2 = hashlib.sha256(b"Serac").digest()
        bits1 = [(h1[i // 8] >> (7 - i % 8)) & 1 for i in range(256)]
        bits2 = [(h2[i // 8] >> (7 - i % 8)) & 1 for i in range(256)]
        distintos = sum(x != y for x, y in zip(bits1, bits2, strict=True))
        for i in range(256):
            r, c = divmod(i, 32)
            sub.add_patch(plt.Rectangle((c, 7 - r), 0.86, 0.86, color=CUANTICO if bits1[i] != bits2[i] else b.GRIETA))
        sub.text(16, -1.3, f"SHA-256(\"serac\") vs SHA-256(\"Serac\"): cambian {distintos} de 256 bits "
                 f"({distintos / 2.56:.0f} %)", ha="center", fontsize=13, color=b.NIEVE)
        sub.set_xlim(-0.2, 32.2)
        sub.set_ylim(-2.0, 8.2)
        sub.set_aspect("equal")
    elif clave == "isogenias":
        n = 12
        nodos = [(math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n)) for k in range(n)]
        aristas = {(k, (k + 1) % n) for k in range(n)} | {(k, (k + 5) % n) for k in range(0, n, 2)}
        for u, v in aristas:
            sub.plot([nodos[u][0], nodos[v][0]], [nodos[u][1], nodos[v][1]], color=b.GRIETA, lw=1.5)
        camino = [0, 5, 6, 11, 4]
        for u, v in zip(camino, camino[1:], strict=False):
            sub.plot([nodos[u][0], nodos[v][0]], [nodos[u][1], nodos[v][1]], color=CLASICO, lw=3)
        sub.scatter([q[0] for q in nodos], [q[1] for q in nodos], s=90, color=b.ESCARCHA, zorder=3)
        sub.text(1.35, 0.15, "cada punto = una curva\ncada línea = una isogenia\nsecreto = el camino",
                 fontsize=13, color=b.NIEVE, va="center")
        sub.text(1.35, -0.6, "SIKE: roto en 2022\ncon un PC normal", fontsize=14, color=b.PELIGRO, va="center",
                 fontweight="bold")
        sub.set_xlim(-1.3, 2.9)
        sub.set_ylim(-1.2, 1.2)
        sub.set_aspect("equal")
    return _guardar(fig, ruta)


# ---------------------------------------------------------------------------
# sources.md · de dónde sale lo que cuento
# ---------------------------------------------------------------------------
def fuentes(ruta: Path) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(14, 5.2))
    cats = list(datos.FIABILIDAD)
    leidas = [sum(1 for f in datos.FUENTES.values() if f.fiabilidad == c and f.leida) for c in cats]
    vistas = [sum(1 for f in datos.FUENTES.values() if f.fiabilidad == c and not f.leida) for c in cats]
    ys = list(range(len(cats)))[::-1]
    ax.barh(ys, leidas, 0.56, color=CLASICO, label="leída entera")
    ax.barh(ys, vistas, 0.56, left=[v + 0.06 if v else 0 for v in leidas], color=CUANTICO,
            label="solo buscador / no accesible")
    for y, l_, v in zip(ys, leidas, vistas, strict=True):
        ax.text(l_ + v + 0.3, y, str(l_ + v), va="center", fontsize=15, color=b.NIEVE)
    ax.set_yticks(ys, cats, fontsize=15)
    ax.set_xlabel("número de fuentes")
    ax.set_title(f"{len(datos.FUENTES)} fuentes, consultadas el 7/12/2026", loc="left")
    ax.legend(loc="lower right", fontsize=13)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    return _guardar(fig, ruta)
