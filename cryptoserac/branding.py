"""Identidad visual de CryptoSerac: paleta "glaciar" y logo generado por código.

El logo es un bloque de hielo (un cubo isométrico) con una retícula dibujada en
sus caras y una grieta que lo parte en dos. La mitad derecha se desliza hacia
abajo, como un serac a punto de caer. La retícula no es decorativa: los puntos
son combinaciones enteras de dos vectores base, que es justo la definición de
un *lattice*, la estructura matemática sobre la que se apoya ML-KEM.

Definimos la geometría UNA sola vez (lista de primitivas) y tenemos dos
"pintores": uno que escribe SVG (README, web) y otro que dibuja con Pillow
(vídeo). Así el logo es idéntico en todas partes y no dependemos de librerías
extra para convertir SVG a PNG.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

# ---------------------------------------------------------------------------
# Paleta glaciar (de lo más oscuro a lo más claro) + colores de estado.
# ---------------------------------------------------------------------------
NOCHE = "#07131F"      # fondo general (noche polar)
ABISMO = "#0B1F2E"     # paneles
GRIETA = "#12344F"     # bordes, separadores
PROFUNDO = "#1F6F9F"   # cara oscura del hielo
HIELO = "#5FB4E0"      # acento principal
ESCARCHA = "#A8DDF5"   # texto secundario
NIEVE = "#E8F7FF"      # texto principal

OK = "#4ADE9B"         # verde "todo bien" (claves iguales, tests en verde)
AVISO = "#FFC857"      # ámbar (algo que conviene revisar)
PELIGRO = "#FF6B6B"    # rojo (fuga detectada, ataque con éxito)

PALETA = {
    "noche": NOCHE, "abismo": ABISMO, "grieta": GRIETA, "profundo": PROFUNDO,
    "hielo": HIELO, "escarcha": ESCARCHA, "nieve": NIEVE,
    "ok": OK, "aviso": AVISO, "peligro": PELIGRO,
}

# Colores de SERIE para gráficas (identidad de cada línea/barra), en orden fijo.
# Validados con el validador de paletas (modo oscuro, superficie ABISMO, todos
# los pares): banda de luminosidad, croma, separación para daltonismo
# (ΔE >= 9,9 deutan) y visión normal (ΔE >= 15,2), contraste >= 3:1.
# Nunca se reutilizan los colores de estado (OK/AVISO/PELIGRO) como series.
SERIES = ("#3E9BD3", "#E2733F", "#D9579A")  # glaciar · aurora · magenta
REJILLA = "#1A3448"                          # rejilla: un paso por encima de la superficie


def estilo_mpl(fondo: str = ABISMO) -> None:
    """Aplica el estilo CryptoSerac a matplotlib (fondo oscuro, rejilla discreta).

    Reglas que seguimos: un solo eje Y, líneas de 2-3 px, marcadores >= 8 px con
    anillo del color de fondo, rejilla fina y sólida, y el texto siempre en
    colores de texto (nunca del color de la serie).
    """
    import matplotlib as mpl
    from cycler import cycler
    from matplotlib import font_manager

    fuentes = ["DejaVu Sans"]
    noto = Path("/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf")
    if noto.exists():
        font_manager.fontManager.addfont(str(noto))
        fuentes.insert(0, "Noto Sans")
    mpl.rcParams.update({
        "figure.facecolor": fondo, "axes.facecolor": fondo, "savefig.facecolor": fondo,
        "axes.edgecolor": REJILLA, "axes.labelcolor": ESCARCHA, "axes.titlecolor": NIEVE,
        "xtick.color": ESCARCHA, "ytick.color": ESCARCHA, "text.color": NIEVE,
        "axes.grid": True, "grid.color": REJILLA, "grid.linewidth": 1.0, "grid.linestyle": "-",
        "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "lines.linewidth": 2.5, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
        "lines.markersize": 9, "font.family": "sans-serif", "font.sans-serif": fuentes,
        "font.size": 15, "axes.titlesize": 18, "axes.labelsize": 16, "legend.frameon": False,
        "legend.labelcolor": NIEVE, "axes.prop_cycle": cycler(color=list(SERIES)),
        "axes.unicode_minus": True,
    })


def rgb(hex_color: str) -> tuple[int, int, int]:
    """'#5FB4E0' -> (95, 180, 224)."""
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mezcla(a: str, b: str, t: float) -> str:
    """Mezcla lineal de dos colores (t=0 -> a, t=1 -> b). Útil para sombras."""
    ra, rb = rgb(a), rgb(b)
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(ra, rb, strict=True))


# ---------------------------------------------------------------------------
# Geometría del logo (lienzo de 512 x 512 unidades).
# ---------------------------------------------------------------------------
Punto = tuple[float, float]


@dataclass(frozen=True)
class Prim:
    """Primitiva de dibujo: polígono, polilínea o punto (círculo)."""

    tipo: str                 # "poly" | "line" | "dot"
    pts: tuple[Punto, ...]
    color: str                # relleno (poly/dot) o trazo (line)
    ancho: float = 0.0        # grosor del trazo
    borde: str | None = None  # color del borde del polígono


def _add(p: Punto, q: Punto, k: float = 1.0) -> Punto:
    return (p[0] + k * q[0], p[1] + k * q[1])


# Vértices del cubo isométrico. Los dos ejes "de suelo" forman 30° con la
# horizontal: es la proyección isométrica clásica.
_F0 = (256.0, 420.0)                 # esquina frontal inferior
_EJE_D = (130.0, -75.0)              # hacia la derecha-arriba
_EJE_I = (-130.0, -75.0)             # hacia la izquierda-arriba
_ARRIBA = (0.0, -150.0)

_L0 = _add(_F0, _EJE_I)
_R0 = _add(_F0, _EJE_D)
_F1 = _add(_F0, _ARRIBA)
_L1 = _add(_L0, _ARRIBA)
_R1 = _add(_R0, _ARRIBA)
_K1 = _add(_L1, _EJE_D)              # esquina trasera superior

# Grieta: una línea en zigzag que atraviesa el bloque de arriba abajo.
GRIETA_PTS: tuple[Punto, ...] = (
    (262, 70), (248, 128), (270, 182), (244, 238), (266, 292),
    (247, 348), (268, 400), (255, 470),
)
DESLIZ = (14.0, 26.0)  # cuánto se desplaza la mitad derecha cuando "cae"


def _cara(origen: Punto, a: Punto, b: Punto, color: str, n: int = 4) -> list[Prim]:
    """Una cara del cubo con su retícula: líneas finas + puntos del lattice.

    Los puntos son origen + i·(a/n) + j·(b/n) con i, j enteros: un lattice 2D.
    """
    prims = [Prim("poly", (origen, _add(origen, a), _add(_add(origen, a), b), _add(origen, b)),
                  color, 2.5, mezcla(color, NIEVE, 0.55))]
    linea = mezcla(color, NOCHE, 0.28)
    for i in range(1, n):
        p = _add(origen, a, i / n)
        prims.append(Prim("line", (p, _add(p, b)), linea, 1.6))
        q = _add(origen, b, i / n)
        prims.append(Prim("line", (q, _add(q, a)), linea, 1.6))
    punto = mezcla(color, NOCHE, 0.55) if color != PROFUNDO else mezcla(color, NIEVE, 0.6)
    for i in range(n + 1):
        for j in range(n + 1):
            c = _add(_add(origen, a, i / n), b, j / n)
            prims.append(Prim("dot", (c,), punto, 5.0))
    return prims


@lru_cache(maxsize=1)
def primitivas_cubo() -> tuple[Prim, ...]:
    """Todas las primitivas del bloque de hielo (sin partir)."""
    prims: list[Prim] = []
    prims += _cara(_L0, (_F0[0] - _L0[0], _F0[1] - _L0[1]), _ARRIBA, HIELO)       # izquierda
    prims += _cara(_F0, _EJE_D, _ARRIBA, PROFUNDO)                                 # derecha
    prims += _cara(_L1, _EJE_D, (_F1[0] - _L1[0], _F1[1] - _L1[1]), mezcla(ESCARCHA, NIEVE, 0.35))  # arriba
    # Grietas secundarias: pequeñas ramas que salen de la principal.
    rama = mezcla(NOCHE, PROFUNDO, 0.2)
    prims.append(Prim("line", ((244, 238), (205, 262), (176, 254)), rama, 3.0))
    prims.append(Prim("line", ((266, 292), (312, 300), (334, 322)), rama, 3.0))
    return tuple(prims)


def regiones_corte() -> tuple[tuple[Punto, ...], tuple[Punto, ...]]:
    """Polígonos a izquierda y derecha de la grieta (para recortar el cubo)."""
    # Cada región = la grieta + las esquinas de su lado del lienzo. La derecha
    # la recorremos al revés para que el polígono no se cruce consigo mismo.
    izq = (*GRIETA_PTS, (GRIETA_PTS[-1][0], 512), (0, 512), (0, 0), (GRIETA_PTS[0][0], 0))
    der = (*reversed(GRIETA_PTS), (GRIETA_PTS[0][0], 0), (512, 0), (512, 512),
           (GRIETA_PTS[-1][0], 512))
    return izq, der


def fragmentos(caida: float) -> tuple[Prim, ...]:
    """Trocitos de hielo que se desprenden bajo la grieta (crecen con la caída)."""
    if caida <= 0:
        return ()
    dy = 16 * caida  # se quedan dentro del lienzo de 512 incluso con caida = 1
    return (
        Prim("poly", ((292, 452 + dy), (306, 446 + dy), (300, 462 + dy)), ESCARCHA),
        Prim("poly", ((318, 470 + 1.6 * dy), (328, 466 + 1.6 * dy), (325, 478 + 1.6 * dy)), HIELO),
        Prim("poly", ((276, 476 + 1.3 * dy), (284, 472 + 1.3 * dy), (283, 482 + 1.3 * dy)), HIELO),
    )


# ---------------------------------------------------------------------------
# Pintor SVG
# ---------------------------------------------------------------------------
def _fmt(pts: tuple[Punto, ...]) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def _prim_svg(p: Prim) -> str:
    if p.tipo == "poly":
        borde = f' stroke="{p.borde}" stroke-width="{p.ancho}" stroke-linejoin="round"' if p.borde else ""
        return f'<polygon points="{_fmt(p.pts)}" fill="{p.color}"{borde}/>'
    if p.tipo == "line":
        return (f'<polyline points="{_fmt(p.pts)}" fill="none" stroke="{p.color}" '
                f'stroke-width="{p.ancho}" stroke-linecap="round" stroke-linejoin="round"/>')
    (cx, cy), = p.pts
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{p.ancho}" fill="{p.color}"/>'


def logo_svg(caida: float = 1.0, con_texto: bool = False, fondo: str | None = None) -> str:
    """Devuelve el logo como texto SVG.

    caida: 0 = bloque entero (solo se ve la grieta); 1 = mitad derecha deslizada.
    con_texto: añade "CryptoSerac" y el subtítulo a la derecha (versión horizontal).
    """
    izq, der = regiones_corte()
    dx, dy = DESLIZ[0] * caida, DESLIZ[1] * caida
    cubo = "".join(_prim_svg(p) for p in primitivas_cubo())
    ancho = 1500 if con_texto else 512
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} 512" '
        f'width="{ancho}" height="512" role="img" aria-label="CryptoSerac">',
        "<title>CryptoSerac · post-quantum cryptography lab</title>",
        f'<defs><clipPath id="cs-izq"><polygon points="{_fmt(izq)}"/></clipPath>'
        f'<clipPath id="cs-der"><polygon points="{_fmt(der)}"/></clipPath></defs>',
    ]
    if fondo:
        partes.append(f'<rect width="{ancho}" height="512" rx="48" fill="{fondo}"/>')
    partes.append(f'<g clip-path="url(#cs-izq)">{cubo}</g>')
    partes.append(f'<g transform="translate({dx:.1f},{dy:.1f})"><g clip-path="url(#cs-der)">{cubo}</g></g>')
    if caida <= 0:
        partes.append(_prim_svg(Prim("line", GRIETA_PTS[1:-1], NOCHE, 4.0)))
    partes += [_prim_svg(p) for p in fragmentos(caida)]
    if con_texto:
        fuente = "Inter, 'Noto Sans', 'DejaVu Sans', Arial, sans-serif"
        partes.append(
            f'<text x="560" y="270" font-family="{fuente}" font-size="150" font-weight="700" '
            f'fill="{NIEVE}">Crypto<tspan fill="{HIELO}">Serac</tspan></text>'
            f'<text x="566" y="360" font-family="{fuente}" font-size="56" fill="{ESCARCHA}" '
            f'letter-spacing="3">post-quantum cryptography lab</text>'
        )
    partes.append("</svg>")
    return "\n".join(partes)


# ---------------------------------------------------------------------------
# Pintor Pillow (para el vídeo). Dibujamos a 4x y reducimos: antialiasing gratis.
# ---------------------------------------------------------------------------
def logo_imagen(tam: int = 512, caida: float = 1.0, grieta: float = 1.0):
    """Devuelve el logo como imagen RGBA de tam x tam píxeles.

    grieta: fracción de la grieta dibujada cuando caida == 0 (para animarla).
    """
    from PIL import Image, ImageDraw

    ss = 4
    k = tam * ss / 512

    def esc(pts):
        return [(x * k, y * k) for x, y in pts]

    def pintar(draw, prims):
        for p in prims:
            if p.tipo == "poly":
                draw.polygon(esc(p.pts), fill=p.color,
                             outline=p.borde, width=max(1, round(p.ancho * k)) if p.borde else 0)
            elif p.tipo == "line":
                draw.line(esc(p.pts), fill=p.color, width=max(1, round(p.ancho * k)), joint="curve")
            else:
                (cx, cy), = esc(p.pts)
                r = p.ancho * k
                draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=p.color)

    lienzo = tam * ss
    cubo = Image.new("RGBA", (lienzo, lienzo), (0, 0, 0, 0))
    pintar(ImageDraw.Draw(cubo), primitivas_cubo())

    izq, der = regiones_corte()
    salida = Image.new("RGBA", (lienzo, lienzo), (0, 0, 0, 0))
    for region, (dx, dy) in ((izq, (0.0, 0.0)), (der, (DESLIZ[0] * caida, DESLIZ[1] * caida))):
        mascara = Image.new("L", (lienzo, lienzo), 0)
        ImageDraw.Draw(mascara).polygon(esc(region), fill=255)
        trozo = Image.new("RGBA", (lienzo, lienzo), (0, 0, 0, 0))
        trozo.paste(cubo, (0, 0), mascara)
        salida.alpha_composite(trozo, (round(dx * k), round(dy * k)))

    draw = ImageDraw.Draw(salida)
    if caida <= 0 and grieta > 0:
        tramo = GRIETA_PTS[1:-1]
        n = max(2, round(len(tramo) * grieta))
        draw.line(esc(tramo[:n]), fill=NOCHE, width=round(4 * k), joint="curve")
    pintar(draw, fragmentos(caida))
    return salida.resize((tam, tam), Image.LANCZOS)


def guardar_logos(carpeta: Path) -> list[Path]:
    """Genera logo.svg, logo_horizontal.svg y logo.png en `carpeta`."""
    carpeta.mkdir(parents=True, exist_ok=True)
    rutas = [carpeta / "logo.svg", carpeta / "logo_horizontal.svg", carpeta / "logo.png"]
    rutas[0].write_text(logo_svg(), encoding="utf-8")
    rutas[1].write_text(logo_svg(con_texto=True), encoding="utf-8")
    logo_imagen(512).save(rutas[2])
    return rutas
