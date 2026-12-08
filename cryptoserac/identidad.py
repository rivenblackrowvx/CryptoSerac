"""Identidad visual en assets/: logo, banner y paleta, generados con código.

Igual que el logo (branding.py), cada pieza se describe UNA vez como una lista
de elementos y la pintan dos "pintores": SVG (README y web, se ve nítido a
cualquier tamaño) y Pillow (PNG para LinkedIn o para quien no renderice SVG).

El fondo del banner es una retícula (lattice) con un poco de ruido en cada
punto: es la idea de LWE dibujada. Sin el ruido, encontrar la estructura es
fácil; con ruido, es el problema difícil en el que se apoya ML-KEM.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

from cryptoserac import branding as b
from cryptoserac.rutas import RAIZ

ASSETS_ID = RAIZ / "assets"
FUENTE_SVG = "Inter, 'Noto Sans', 'DejaVu Sans', Arial, sans-serif"

# Para qué usamos cada color (la paleta tiene que explicarse sola).
USOS = {
    "noche": "fondo", "abismo": "paneles", "grieta": "bordes", "profundo": "hielo en sombra",
    "hielo": "acento", "escarcha": "texto secundario", "nieve": "texto",
    "ok": "seguro", "aviso": "vigilar", "peligro": "roto / vulnerable",
}
ETIQUETAS_BANNER = ("ML-KEM desde cero", "KyberSlash", "Híbrido + crypto-agility", "ProVerif", "CBOM")


@dataclass(frozen=True)
class El:
    """Elemento de dibujo independiente del formato de salida."""

    tipo: str                    # "rect" | "dot" | "text" | "logo"
    x: float
    y: float
    w: float = 0.0               # rect: ancho · logo: lado · dot: radio
    h: float = 0.0
    color: str = b.NIEVE
    alfa: float = 1.0
    texto: str = ""
    tam: int = 0                 # tamaño de letra
    negrita: bool = False
    borde: str | None = None
    radio: float = 0.0
    ancla: str = "start"         # "start" | "middle"
    partes: tuple[tuple[str, str], ...] = ()  # texto multicolor: ((trozo, color), ...)


def _ancho_texto(texto: str, tam: int, negrita: bool = False) -> float:
    """Ancho aproximado con la misma fuente que usamos en el PNG (sirve para colocar etiquetas)."""
    from demo import kit

    return kit.fuente(tam, "Bold" if negrita else "Regular").getlength(texto)


# ---------------------------------------------------------------------------
# Banner (1600 x 400)
# ---------------------------------------------------------------------------
BANNER = (1600, 400)


def banner_elementos(semilla: int = 3329) -> list[El]:
    W, H = BANNER
    els = [El("rect", 0, 0, W, H, b.NOCHE, radio=28)]
    # Retícula con ruido (LWE): base sesgada + desplazamiento aleatorio pequeño.
    azar = random.Random(semilla)
    b1, b2 = (58.0, 14.0), (20.0, 52.0)
    for i in range(-12, 34):
        for j in range(-2, 10):
            x = i * b1[0] + j * b2[0] + azar.uniform(-4.5, 4.5)
            y = i * b1[1] + j * b2[1] - 180 + azar.uniform(-4.5, 4.5)
            if 560 <= x <= W - 20 and 20 <= y <= H - 20:
                alfa = min(1.0, (x - 560) / 900) * 0.55
                els.append(El("dot", x, y, 3.2, color=b.HIELO, alfa=round(alfa, 3)))
    els.append(El("logo", 44, 40, 320))
    els.append(El("text", 400, 200, texto="CryptoSerac", tam=112, negrita=True,
                  partes=(("Crypto", b.NIEVE), ("Serac", b.HIELO))))
    els.append(El("text", 406, 258, texto="post-quantum cryptography lab", tam=40, color=b.ESCARCHA))
    x = 406.0
    for et in ETIQUETAS_BANNER:
        ancho = _ancho_texto(et, 22) + 32
        els.append(El("rect", x, 296, ancho, 44, b.ABISMO, borde=b.GRIETA, radio=22))
        els.append(El("text", x + ancho / 2, 326, texto=et, tam=22, color=b.ESCARCHA, ancla="middle"))
        x += ancho + 12
    return els


# ---------------------------------------------------------------------------
# Paleta (1600 x 730)
# ---------------------------------------------------------------------------
PALETA_TAM = (1600, 730)


def paleta_elementos() -> list[El]:
    W, H = PALETA_TAM
    els = [El("rect", 0, 0, W, H, b.NOCHE, radio=28),
           El("logo", 56, 30, 72),
           El("text", 148, 80, texto="Paleta glaciar · CryptoSerac", tam=40, negrita=True, color=b.NIEVE)]

    def fila(titulo: str, colores: list[tuple[str, str, str]], x0: float, y0: float, ancho: float) -> None:
        els.append(El("text", x0, y0, texto=titulo, tam=24, negrita=True, color=b.HIELO))
        paso = ancho / len(colores)
        for k, (nombre, hexa, uso) in enumerate(colores):
            x = x0 + k * paso
            els.append(El("rect", x, y0 + 20, paso - 18, 120, hexa, borde=b.GRIETA, radio=16))
            els.append(El("text", x, y0 + 172, texto=nombre, tam=22, negrita=True, color=b.NIEVE))
            els.append(El("text", x, y0 + 200, texto=hexa, tam=19, color=b.ESCARCHA))
            els.append(El("text", x, y0 + 226, texto=uso, tam=18, color=b.mezcla(b.ESCARCHA, b.NOCHE, 0.3)))

    glaciar = [(n, b.PALETA[n], USOS[n]) for n in ("noche", "abismo", "grieta", "profundo", "hielo", "escarcha",
                                                    "nieve")]
    fila("Glaciar · identidad", glaciar, 56, 150, W - 112)
    estado = [(n, b.PALETA[n], USOS[n]) for n in ("ok", "aviso", "peligro")]
    fila("Semáforo · estado", estado, 56, 450, (W - 112) / 2 - 20)
    series = [(f"serie {i + 1}", c, ("glaciar", "aurora", "magenta")[i]) for i, c in enumerate(b.SERIES)]
    fila("Series de gráficas (aptas para daltonismo)", series, W / 2 + 20, 450, (W - 112) / 2 - 20)
    return els


# ---------------------------------------------------------------------------
# Pintores
# ---------------------------------------------------------------------------
def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def a_svg(els: list[El], tam: tuple[int, int], titulo: str) -> str:
    W, H = tam
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'role="img" aria-label="{_esc(titulo)}">', f"<title>{_esc(titulo)}</title>"]
    for e in els:
        if e.tipo == "rect":
            borde = f' stroke="{e.borde}" stroke-width="2"' if e.borde else ""
            out.append(f'<rect x="{e.x:.1f}" y="{e.y:.1f}" width="{e.w:.1f}" height="{e.h:.1f}" rx="{e.radio}" '
                       f'fill="{e.color}"{borde}/>')
        elif e.tipo == "dot":
            out.append(f'<circle cx="{e.x:.1f}" cy="{e.y:.1f}" r="{e.w}" fill="{e.color}" '
                       f'fill-opacity="{e.alfa}"/>')
        elif e.tipo == "logo":
            # Incrustamos el logo (sin su <svg> exterior) escalado a e.w de lado.
            interior = b.logo_svg().split("\n", 2)[2].rsplit("</svg>", 1)[0]
            interior = interior.replace("cs-izq", "cs-izq-i").replace("cs-der", "cs-der-i")
            out.append(f'<g transform="translate({e.x},{e.y}) scale({e.w / 512:.4f})">{interior}</g>')
        elif e.tipo == "text":
            peso = ' font-weight="700"' if e.negrita else ""
            ancla = ' text-anchor="middle"' if e.ancla == "middle" else ""
            cuerpo = ("".join(f'<tspan fill="{c}">{_esc(t)}</tspan>' for t, c in e.partes) if e.partes
                      else _esc(e.texto))
            out.append(f'<text x="{e.x:.1f}" y="{e.y:.1f}" font-family="{FUENTE_SVG}" font-size="{e.tam}"'
                       f'{peso}{ancla} fill="{e.color}">{cuerpo}</text>')
    out.append("</svg>")
    return "\n".join(out)


def a_png(els: list[El], tam: tuple[int, int]):
    """Mismo dibujo con Pillow. Los textos SVG usan la línea base; Pillow también (anchor 'ls')."""
    from PIL import Image, ImageDraw

    from demo import kit

    W, H = tam
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))   # puntos con transparencia
    d, dc = ImageDraw.Draw(img), ImageDraw.Draw(capa)
    for e in els:
        if e.tipo == "rect":
            d.rounded_rectangle((e.x, e.y, e.x + e.w, e.y + e.h), radius=e.radio, fill=e.color,
                                outline=e.borde, width=2 if e.borde else 0)
        elif e.tipo == "dot":
            dc.ellipse((e.x - e.w, e.y - e.w, e.x + e.w, e.y + e.w), fill=(*b.rgb(e.color), round(255 * e.alfa)))
        elif e.tipo == "logo":
            img.alpha_composite(capa)
            capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            dc = ImageDraw.Draw(capa)
            logo = b.logo_imagen(round(e.w))
            img.alpha_composite(logo, (round(e.x), round(e.y)))
        elif e.tipo == "text":
            f = kit.fuente(e.tam, "Bold" if e.negrita else "Regular")
            ancla = "ms" if e.ancla == "middle" else "ls"
            if e.partes:
                x = e.x
                for t, c in e.partes:
                    d.text((x, e.y), t, font=f, fill=c, anchor="ls")
                    x += d.textlength(t, font=f)
            else:
                d.text((e.x, e.y), e.texto, font=f, fill=e.color, anchor=ancla)
    img.alpha_composite(capa)
    return img


# ---------------------------------------------------------------------------
# Guardar todo en assets/
# ---------------------------------------------------------------------------
def guardar(carpeta: Path = ASSETS_ID) -> list[Path]:
    """Genera la identidad completa: logos, banner y paleta (SVG + PNG) y paleta.json."""
    carpeta.mkdir(parents=True, exist_ok=True)
    rutas = b.guardar_logos(carpeta)
    piezas = (("banner", banner_elementos(), BANNER, "CryptoSerac · post-quantum cryptography lab"),
              ("paleta", paleta_elementos(), PALETA_TAM, "Paleta glaciar de CryptoSerac"))
    for nombre, els, tam, titulo in piezas:
        svg = carpeta / f"{nombre}.svg"
        svg.write_text(a_svg(els, tam, titulo), encoding="utf-8")
        png = carpeta / f"{nombre}.png"
        a_png(els, tam).save(png, optimize=True)
        rutas += [svg, png]
    pal = carpeta / "paleta.json"
    pal.write_text(json.dumps({"colores": {n: {"hex": h, "uso": USOS[n]} for n, h in b.PALETA.items()},
                               "series": list(b.SERIES), "rejilla": b.REJILLA}, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    return [*rutas, pal]


if __name__ == "__main__":
    for r in guardar():
        print(r.relative_to(RAIZ))
