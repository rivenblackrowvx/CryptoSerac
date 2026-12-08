"""Fase 3 · Gráfica de tamaños: lo que viaja por la red con cada algoritmo.

Datos REALES de `demo.tamanos_clasicos()` (RSA y ECC medidos con `cryptography`, ML-KEM de FIPS 203).
Dos series por algoritmo: clave pública (va en un sentido) y ciphertext (vuelve en el otro).
La línea de 1500 B es el MTU típico de Ethernet: si un mensaje cabe, viaja en un solo paquete.
"""

from __future__ import annotations

from pathlib import Path

MTU = 1500


def tamanos(filas: list[dict], ruta: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from cryptoserac import branding as b

    b.estilo_mpl()
    pub_c, cif_c = b.SERIES[0], b.SERIES[1]
    tenue = b.mezcla(b.ESCARCHA, b.ABISMO, 0.35)

    # Orden: clásicos arriba, post-cuánticos abajo (de menor a mayor dentro de cada grupo).
    clasicos = sorted((f for f in filas if not f["cuantico"]), key=lambda f: f["publica"] + f["cifrado"])
    pqc = sorted((f for f in filas if f["cuantico"]), key=lambda f: f["publica"] + f["cifrado"])
    orden = clasicos + pqc
    fig, ax = plt.subplots(figsize=(19, 9.6))
    alto = 0.36
    ys = list(range(len(orden)))[::-1]
    for y, f in zip(ys, orden, strict=True):
        ax.barh(y + alto / 2 + 0.01, f["publica"], alto, color=pub_c, label="clave pública" if y == ys[0] else None)
        ax.barh(y - alto / 2 - 0.01, f["cifrado"], alto, color=cif_c, label="ciphertext" if y == ys[0] else None)
        for dy, v in ((alto / 2 + 0.01, f["publica"]), (-alto / 2 - 0.01, f["cifrado"])):
            ax.text(v + 14, y + dy, f"{v} B", va="center", fontsize=13, color=b.NIEVE)
    ax.set_yticks(ys)
    ax.set_yticklabels([f["nombre"] for f in orden], fontsize=16)
    # Separador entre los dos mundos.
    corte = ys[len(clasicos) - 1] - 0.5
    ax.axhline(corte, color=b.ESCARCHA, lw=1, ls=(0, (2, 4)))
    xmax = max(max(f["publica"], f["cifrado"]) for f in orden) * 1.15
    ax.text(xmax, corte + 0.12, "clásicos: Shor los rompe", ha="right", va="bottom", fontsize=14, color=b.ESCARCHA)
    ax.text(xmax, corte - 0.12, "post-cuánticos (FIPS 203)", ha="right", va="top", fontsize=14, color=b.ESCARCHA)
    ax.axvline(MTU, color=b.ESCARCHA, lw=1.4, ls=(0, (5, 4)))
    ax.text(MTU + 12, ys[0] + 0.45, "MTU Ethernet: 1500 B", fontsize=13, color=b.ESCARCHA, va="center")
    ax.set_xlim(0, xmax)
    ax.set_xlabel("bytes que viajan por la red")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1.0), ncols=2, fontsize=14)
    x25519 = next(f for f in orden if f["nombre"] == "X25519")
    m768 = next(f for f in orden if f["nombre"] == "ML-KEM-768")
    veces = (m768["publica"] + m768["cifrado"]) / (x25519["publica"] + x25519["cifrado"])
    fig.text(0.01, 0.97, "¿Cuánto pesa la seguridad post-cuántica?", fontsize=24, weight="bold", color=b.NIEVE,
             va="top")
    fig.text(0.01, 0.92, f"ML-KEM-768 envía ×{veces:.0f} más bytes que X25519, pero cada mensaje cabe en un "
             "paquete. El precio es ancho de banda, no tiempo.", fontsize=16, color=b.ESCARCHA, va="top")
    fig.text(0.01, 0.015, "RSA: pública = módulo n, ciphertext = n. ECDH: punto sin comprimir (P-256 65 B, "
             "P-384 97 B). ML-KEM: ek y c de FIPS 203, tabla 3.", fontsize=12, color=tenue)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.83, bottom=0.12)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=100)
    plt.close(fig)
    return ruta
