"""Kit de vídeo de CryptoSerac: la plantilla común de todas las escenas.

Cada clip de fase sigue el mismo esquema (ver la especificación del vídeo):

    ┌──────────────────────────── barra superior ─────────────────────────────┐
    │ [logo] Fase X · Nombre                       PROYECTO ▮▮▮▯▯▯▯▯▯▯        │
    ├──────────────────────────────────────────────┬──────────────────────────┤
    │                                              │ 🖥 Sistemas               │
    │   panel izquierdo (70 %): lo que pasa        │ 🧠 Técnicas               │
    │   de verdad (gráfica, animación, terminal)   │ ⚙ Ingeniería             │
    │                                [⏩ x50]       │                          │
    ├──────────────────────────────────────────────┴──────────────────────────┤
    │                  subtítulo de una línea en lenguaje sencillo            │
    └─────────────────────────────────────────────────────────────────────────┘

Todo se dibuja con Pillow y se codifica a H.264 con imageio-ffmpeg. Nada de
editores de vídeo: el vídeo es reproducible ejecutando código.
"""

from __future__ import annotations

import textwrap
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from cryptoserac import branding as b
from cryptoserac.rutas import RAIZ, assets

# ---------------------------------------------------------------------------
# Constantes de la plantilla
# ---------------------------------------------------------------------------
W, H = 1920, 1080
FPS = 30
TOP_H = 100
SUB_H = 116
MARGEN = 32
IZQ = (MARGEN, TOP_H + 24, 1312, H - SUB_H - 20)   # x0, y0, x1, y1 (≈70 %)
DER = (1344, TOP_H + 24, W - MARGEN, H - SUB_H - 20)  # ≈30 %
N_FASES = 11  # fases 0..10

ASSETS = assets()  # respeta CRYPTOSERAC_ASSETS (los tests lo redirigen)
CLIPS = RAIZ / "demo" / "clips"
PROMPT = "lab:~/cryptoserac$ "  # prompt genérico: no mostramos usuario ni host reales


# ---------------------------------------------------------------------------
# Fuentes (con alternativas: si faltan las del sistema, usamos las DejaVu que
# trae matplotlib dentro del .venv, así el kit funciona en cualquier máquina)
# ---------------------------------------------------------------------------
_SANS = ["/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf",
         "/usr/share/fonts/noto/NotoSans-Regular.ttf",
         "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"]
_MONO = {"Regular": ["/usr/share/fonts/jetbrains-mono-fonts/JetBrainsMono-Regular.otf",
                     "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf"],
         "Bold": ["/usr/share/fonts/jetbrains-mono-fonts/JetBrainsMono-Bold.otf",
                  "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"]}
_EMOJI = ["/usr/share/fonts/google-noto-emoji-fonts/NotoEmoji-Regular.ttf",
          "/usr/share/fonts/truetype/noto/NotoEmoji-Regular.ttf"]


def _primera(rutas: Iterable[str]) -> str | None:
    return next((r for r in rutas if Path(r).exists()), None)


def _dejavu(nombre: str) -> str:
    import matplotlib

    return str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / nombre)


def _vigilar_glifos() -> None:
    """Envuelve ImageDraw.text para avisar de glifos que faltan en CUALQUIER texto sans.

    Lo activamos una vez al importar el kit. No cambia lo que se dibuja: solo
    avisa por consola (una vez por texto) si saldría un cuadradito.
    """
    original = ImageDraw.ImageDraw.text
    if getattr(original, "_cryptoserac", False):
        return

    def text(self, xy, texto, *args, **kwargs):
        f = kwargs.get("font")
        ruta = getattr(f, "path", "")
        if isinstance(texto, str) and ruta:
            if "JetBrainsMono" in str(ruta):
                _avisar_glifos(texto, "texto mono", mono_=True)
            elif "NotoSans" in str(ruta) and "Mono" not in str(ruta):
                _avisar_glifos(texto, "texto")
        return original(self, xy, texto, *args, **kwargs)

    text._cryptoserac = True
    ImageDraw.ImageDraw.text = text


@lru_cache(maxsize=64)
def fuente(tam: int, peso: str = "Regular") -> ImageFont.FreeTypeFont:
    """Fuente sans (Noto Sans variable). peso: Regular | Medium | SemiBold | Bold."""
    ruta = _primera(_SANS)
    if ruta:
        f = ImageFont.truetype(ruta, tam)
        try:
            f.set_variation_by_name(peso)
        except (OSError, ValueError):
            pass  # fuente no variable: nos quedamos con su peso
        return f
    return ImageFont.truetype(_dejavu("DejaVuSans-Bold.ttf" if peso in ("Bold", "SemiBold") else "DejaVuSans.ttf"), tam)


@lru_cache(maxsize=32)
def mono(tam: int, peso: str = "Regular") -> ImageFont.FreeTypeFont:
    ruta = _primera(_MONO.get(peso, _MONO["Regular"]))
    if ruta:
        return ImageFont.truetype(ruta, tam)
    return ImageFont.truetype(_dejavu("DejaVuSansMono-Bold.ttf" if peso == "Bold" else "DejaVuSansMono.ttf"), tam)


@lru_cache(maxsize=16)
def _emoji_font(tam: int) -> ImageFont.FreeTypeFont | None:
    ruta = _primera(_EMOJI)
    return ImageFont.truetype(ruta, tam) if ruta else None


@lru_cache(maxsize=8)
def _cmap(ruta: str) -> frozenset[int]:
    from fontTools.ttLib import TTFont

    return frozenset(TTFont(ruta, fontNumber=0).getBestCmap())


def glifos_que_faltan(texto: str, mono_: bool = False) -> set[str]:
    """Caracteres de `texto` que la fuente no sabe dibujar (saldrían como un cuadradito)."""
    ruta = _primera(_MONO["Regular"]) if mono_ else _primera(_SANS)
    if not ruta:
        return set()
    cmap = _cmap(ruta)
    return {c for c in texto if not c.isspace() and ord(c) not in cmap}


_YA_AVISADOS: set[str] = set()


def _avisar_glifos(texto: str, donde: str, mono_: bool = False) -> None:
    if texto in _YA_AVISADOS:
        return
    _YA_AVISADOS.add(texto)
    faltan = glifos_que_faltan(texto, mono_)
    if faltan:
        print(f"[kit] aviso: la fuente no tiene {sorted(faltan)} ({donde}: {texto[:50]!r})")


def emoji(draw: ImageDraw.ImageDraw, xy: tuple[float, float], car: str, tam: int,
          color: str = b.HIELO) -> float:
    """Dibuja un emoji monocromo teñido con la paleta. Devuelve el ancho usado.

    Usamos Noto Emoji (monocromo) a propósito: teñido en azul hielo encaja
    con la identidad visual mejor que los emojis a color.
    """
    f = _emoji_font(tam)
    if f is None:
        return 0.0
    draw.text(xy, car, font=f, fill=color)
    return draw.textlength(car, font=f)


# ---------------------------------------------------------------------------
# Utilidades de dibujo
# ---------------------------------------------------------------------------
def caja(draw: ImageDraw.ImageDraw, rect: Sequence[float], fondo: str = b.ABISMO,
         borde: str | None = b.GRIETA, radio: int = 18, ancho: int = 2) -> None:
    draw.rounded_rectangle(rect, radius=radio, fill=fondo, outline=borde, width=ancho if borde else 0)


def envolver(texto: str, f: ImageFont.FreeTypeFont, ancho_max: float) -> list[str]:
    """Parte un texto en líneas que quepan en `ancho_max` píxeles."""
    palabras, lineas, actual = texto.split(), [], ""
    for p in palabras:
        prueba = f"{actual} {p}".strip()
        if f.getlength(prueba) <= ancho_max or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    return lineas


def ajustar(texto: str, ancho_max: float, tam: int, tam_min: int, peso: str = "Regular") -> ImageFont.FreeTypeFont:
    """Elige el mayor tamaño de letra (entre tam y tam_min) en el que cabe el texto."""
    for t in range(tam, tam_min - 1, -1):
        if fuente(t, peso).getlength(texto) <= ancho_max:
            return fuente(t, peso)
    return fuente(tam_min, peso)


def fig_a_imagen(fig, tam: tuple[int, int]) -> Image.Image:
    """Convierte una figura de matplotlib en imagen Pillow del tamaño pedido."""
    dpi = 100
    fig.set_size_inches(tam[0] / dpi, tam[1] / dpi)
    fig.set_dpi(dpi)
    fig.canvas.draw()
    img = Image.frombuffer("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba()).convert("RGB")
    return img if img.size == tam else img.resize(tam, Image.LANCZOS)


def suavizar(t: float) -> float:
    """Curva ease-in-out: las animaciones arrancan y frenan suave."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------
# Información de la escena y el "marco" estático
# ---------------------------------------------------------------------------
@dataclass
class Escena:
    """Lo que la plantilla necesita saber de cada fase."""

    fase: int
    nombre: str
    sistemas: list[str]
    tecnicas: list[str]
    ingenieria: list[str]


@lru_cache(maxsize=8)
def _fondo() -> Image.Image:
    """Fondo noche polar con una retícula de puntos muy tenue (guiño al lattice)."""
    img = Image.new("RGB", (W, H), b.NOCHE)
    d = ImageDraw.Draw(img)
    punto = b.mezcla(b.NOCHE, b.GRIETA, 0.55)
    for y in range(20, H, 40):
        for x in range(20, W, 40):
            d.point([(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)], fill=punto)
    return img


def marco(esc: Escena) -> Image.Image:
    """Dibuja todo lo que NO cambia durante la escena (se calcula una vez)."""
    img = _fondo().copy()
    d = ImageDraw.Draw(img)

    # Barra superior
    d.rectangle((0, 0, W, TOP_H), fill=b.ABISMO)
    d.line((0, TOP_H, W, TOP_H), fill=b.GRIETA, width=2)
    logo = b.logo_imagen(76)
    img.paste(logo, (22, 10), logo)
    d.text((112, TOP_H // 2), f"Fase {esc.fase}", font=fuente(40, "Bold"), fill=b.HIELO, anchor="lm")
    x = 112 + d.textlength(f"Fase {esc.fase}", font=fuente(40, "Bold"))
    d.text((x + 14, TOP_H // 2), f"·  {esc.nombre}", font=fuente(40, "SemiBold"), fill=b.NIEVE, anchor="lm")

    # Barra de progreso del proyecto: un segmento por fase (0..9)
    seg, hueco = 40, 7
    x0 = W - MARGEN - N_FASES * seg - (N_FASES - 1) * hueco
    d.text((x0, 30), "PROGRESO DEL PROYECTO", font=fuente(17, "SemiBold"), fill=b.ESCARCHA, anchor="ls")
    d.text((W - MARGEN, 30), f"fase {esc.fase} de {N_FASES - 1}", font=fuente(17), fill=b.ESCARCHA, anchor="rs")
    for i in range(N_FASES):
        xs = x0 + i * (seg + hueco)
        color = b.HIELO if i < esc.fase else (b.NIEVE if i == esc.fase else b.GRIETA)
        d.rounded_rectangle((xs, 48, xs + seg, 62), radius=4, fill=color)
        d.text((xs + seg / 2, 82), str(i), font=fuente(15, "SemiBold" if i == esc.fase else "Regular"),
               fill=b.NIEVE if i == esc.fase else b.mezcla(b.ESCARCHA, b.ABISMO, 0.4), anchor="mm")

    # Paneles
    caja(d, IZQ)
    caja(d, DER)
    _panel_derecho(d, esc)

    # Banda del subtítulo
    d.rectangle((0, H - SUB_H, W, H), fill=b.mezcla(b.NOCHE, b.ABISMO, 0.5))
    d.line((0, H - SUB_H, W, H - SUB_H), fill=b.GRIETA, width=2)
    return img


def _panel_derecho(d: ImageDraw.ImageDraw, esc: Escena) -> None:
    """Los tres bloques: Sistemas, Técnicas, Ingeniería."""
    x0, y0, x1, y1 = DER
    pad = 28
    ancho = x1 - x0 - 2 * pad - 18
    bloques = (("🖥", "Sistemas", esc.sistemas), ("🧠", "Técnicas", esc.tecnicas),
               ("⚙", "Ingeniería", esc.ingenieria))
    f_item = fuente(23)
    alto_linea = 32
    y = y0 + pad
    for n, (icono, titulo, items) in enumerate(bloques):
        if n:
            y += 14
            d.line((x0 + pad, y, x1 - pad, y), fill=b.GRIETA, width=2)
            y += 22
        emoji(d, (x0 + pad, y - 2), icono, 30, b.HIELO)
        d.text((x0 + pad + 46, y + 16), titulo, font=fuente(29, "Bold"), fill=b.NIEVE, anchor="lm")
        y += 52
        for item in items:
            _avisar_glifos(item, "panel derecho")
            lineas = envolver(item, f_item, ancho)
            d.text((x0 + pad + 4, y + 16), "•", font=f_item, fill=b.HIELO, anchor="lm")
            for ln in lineas:
                d.text((x0 + pad + 24, y + 16), ln, font=f_item, fill=b.ESCARCHA, anchor="lm")
                y += alto_linea
            y += 4
    if y > y1:  # aviso para quien diseñe la escena: el texto no cabe
        print(f"[kit] aviso: el panel derecho de la fase {esc.fase} se desborda ({y} > {y1})")


# ---------------------------------------------------------------------------
# Elementos dinámicos
# ---------------------------------------------------------------------------
def subtitulo(img: Image.Image, texto: str, alfa: float = 1.0) -> None:
    """Subtítulo quemado, centrado, de una línea (se encoge si no cabe)."""
    if not texto or alfa <= 0:
        return
    _avisar_glifos(texto, "subtítulo")
    d = ImageDraw.Draw(img)
    f = ajustar(texto, W - 2 * MARGEN - 40, 38, 26, "Medium")
    color = b.mezcla(b.mezcla(b.NOCHE, b.ABISMO, 0.5), b.NIEVE, alfa)
    d.text((W / 2, H - SUB_H / 2), texto, font=f, fill=color, anchor="mm")


def insignia(img: Image.Image, factor: str, detalle: str = "", texto: str = "acelerado",
             icono: str = "⏩") -> None:
    """Insignia '⏩ x50 acelerado' arriba a la derecha del panel izquierdo.

    Si una parte va MÁS LENTA que en la realidad (algo que tarda 0,7 s y lo
    enseñamos en 3 s), lo decimos igual de claro: icono="🐢", texto="cámara lenta".
    """
    d = ImageDraw.Draw(img)
    f = fuente(26, "Bold")
    texto = f"{factor} {texto}"
    ancho = 58 + d.textlength(texto, font=f) + 22
    x1, y0 = IZQ[2] - 20, IZQ[1] + 20
    x0 = x1 - ancho
    d.rounded_rectangle((x0, y0, x1, y0 + 48), radius=24, fill=b.HIELO)
    emoji(d, (x0 + 18, y0 + 9), icono, 28, b.NOCHE)
    d.text((x0 + 58, y0 + 24), texto, font=f, fill=b.NOCHE, anchor="lm")
    if detalle:
        d.text((x1 - 6, y0 + 66), detalle, font=fuente(20, "Medium"), fill=b.ESCARCHA, anchor="ra")


def fundido(img: Image.Image, alfa: float) -> Image.Image:
    """Mezcla con el fondo (alfa=0 -> negro polar, alfa=1 -> imagen)."""
    if alfa >= 1:
        return img
    return Image.blend(Image.new("RGB", img.size, b.NOCHE), img, max(0.0, alfa))


# ---------------------------------------------------------------------------
# Terminal "falsa" (pero con logs reales)
# ---------------------------------------------------------------------------
Segmentos = list[tuple[str, str]]  # [(texto, color), ...]


def colorear_log(linea: str) -> Segmentos:
    """Colores por convención de nuestros scripts: ✓ verde, ⚠ ámbar, ✗ rojo."""
    if linea.startswith(PROMPT):
        return [(PROMPT, b.HIELO), (linea[len(PROMPT):], b.NIEVE)]
    iconos = {"✓": b.OK, "⚠": b.AVISO, "✗": b.PELIGRO, "·": b.HIELO}
    if linea[:1] in iconos:
        return [(linea[:1], iconos[linea[0]]), (linea[1:], b.NIEVE)]
    if linea.lstrip().startswith("→"):
        return [(linea, b.mezcla(b.ESCARCHA, b.ABISMO, 0.3))]
    return [(linea, b.ESCARCHA)]


def colorear_arbol(linea: str) -> Segmentos:
    """Árbol de carpetas: ramas tenues, carpetas en azul hielo, ficheros en blanco."""
    i = 0
    while i < len(linea) and linea[i] in "│├└─ ":
        i += 1
    rama, nombre = linea[:i], linea[i:]
    nota = ""
    if "  #" in nombre:
        nombre, nota = nombre.split("  #", 1)
        nota = "  # " + nota.strip()
    color = b.HIELO if nombre.rstrip().endswith("/") else b.NIEVE
    return [(rama, b.mezcla(b.GRIETA, b.ESCARCHA, 0.35)), (nombre, color),
            (nota, b.mezcla(b.ESCARCHA, b.ABISMO, 0.35))]


@dataclass
class Terminal:
    """Ventana de terminal dibujada a mano."""

    ancho: int
    alto: int
    titulo: str = "terminal · cryptoserac"
    tam: int = 20
    interlineado: int = 28
    colorear: Callable[[str], Segmentos] = colorear_log
    sangria_continuacion: int = 6

    def __post_init__(self) -> None:
        self.f = mono(self.tam)
        self.cw = self.f.getlength("M")
        self.cols = int((self.ancho - 40) // self.cw)
        self.filas = int((self.alto - 56 - 20) // self.interlineado)

    def _partir(self, linea: str) -> list[str]:
        """Ajuste de línea como una terminal real, con sangría para leer mejor."""
        if len(linea) <= self.cols:
            return [linea]
        base = len(linea) - len(linea.lstrip())
        return textwrap.wrap(linea, self.cols, subsequent_indent=" " * (base + self.sangria_continuacion),
                             drop_whitespace=False, break_on_hyphens=False) or [linea]

    def dibujar(self, lineas: Sequence[str], cursor: bool = True) -> Image.Image:
        img = Image.new("RGB", (self.ancho, self.alto), b.ABISMO)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, self.ancho - 1, self.alto - 1), radius=14, fill="#050E17",
                            outline=b.GRIETA, width=2)
        d.rounded_rectangle((0, 0, self.ancho - 1, 44), radius=14, fill=b.ABISMO, outline=b.GRIETA, width=2)
        d.rectangle((2, 30, self.ancho - 3, 44), fill=b.ABISMO)
        d.line((0, 44, self.ancho, 44), fill=b.GRIETA, width=2)
        for i, c in enumerate((b.PELIGRO, b.AVISO, b.OK)):
            d.ellipse((18 + i * 24, 15, 32 + i * 24, 29), fill=b.mezcla(c, b.ABISMO, 0.25))
        d.text((self.ancho / 2, 23), self.titulo, font=fuente(19, "Medium"), fill=b.ESCARCHA, anchor="mm")

        # Coloreamos cada línea lógica, la partimos en líneas visuales (ajuste de
        # línea) y nos quedamos con las últimas que caben: eso es el "scroll".
        coloreadas: list[Segmentos] = []
        for ln in lineas:
            segs = self.colorear(ln)
            trozos = self._partir(ln)
            coloreadas.extend(_repartir(segs, trozos))
        coloreadas = coloreadas[-self.filas:]

        y = 56
        x0 = 20
        ultima_x = x0
        for segs in coloreadas:
            x = x0
            for texto, color in segs:
                if texto:
                    d.text((x, y), texto, font=self.f, fill=color)
                    x += self.f.getlength(texto)
            ultima_x = x
            y += self.interlineado
        if cursor:
            yc = y - self.interlineado if coloreadas else 56
            d.rectangle((ultima_x + 2, yc + 3, ultima_x + 2 + self.cw * 0.6, yc + self.tam + 3), fill=b.HIELO)
        return img


def _repartir(segs: Segmentos, trozos: list[str]) -> list[Segmentos]:
    """Asigna los colores de una línea a sus trozos tras el ajuste de línea."""
    # Construimos un mapa carácter -> color de la línea original.
    colores: list[str] = []
    for texto, color in segs:
        colores.extend([color] * len(texto))
    resultado, pos = [], 0
    texto_total = "".join(t for t, _ in segs)
    for trozo in trozos:
        contenido = trozo.lstrip(" ")
        sangria = trozo[: len(trozo) - len(contenido)]
        inicio = texto_total.find(contenido, pos) if contenido else pos
        inicio = pos if inicio < 0 else inicio
        fila: Segmentos = [(sangria, b.ESCARCHA)] if sangria else []
        for k, car in enumerate(contenido):
            color = colores[inicio + k] if inicio + k < len(colores) else b.ESCARCHA
            if fila and fila[-1][1] == color:
                fila[-1] = (fila[-1][0] + car, color)
            else:
                fila.append((car, color))
        resultado.append(fila)
        pos = inicio + len(contenido)
    return resultado


@dataclass
class Guion:
    """Guion temporal de una terminal: comandos que se teclean y salida que aparece.

    Ejemplo:
        g = Guion()
        g.comando("python run.py --fase 0")
        g.salida(lineas, cada=0.12)
        lineas_visibles, tecleando = g.estado(t)
    """

    eventos: list[tuple[float, float, str, str]] = field(default_factory=list)  # (inicio, fin, tipo, texto)
    t: float = 0.0

    def comando(self, texto: str, duracion: float = 0.9, pausa: float = 0.25) -> Guion:
        self.eventos.append((self.t, self.t + duracion, "cmd", PROMPT + texto))
        self.t += duracion + pausa
        return self

    def salida(self, lineas: Sequence[str], cada: float = 0.1) -> Guion:
        for ln in lineas:
            self.eventos.append((self.t, self.t, "out", ln))
            self.t += cada
        return self

    def pausa(self, segundos: float) -> Guion:
        self.t += segundos
        return self

    def estado(self, t: float) -> tuple[list[str], bool]:
        """Líneas visibles en el instante t y si estamos tecleando."""
        visibles: list[str] = []
        tecleando = False
        for inicio, fin, tipo, texto in self.eventos:
            if t < inicio:
                break
            if tipo == "cmd" and t < fin:
                n = len(PROMPT) + int((len(texto) - len(PROMPT)) * (t - inicio) / (fin - inicio))
                visibles.append(texto[:n])
                tecleando = True
                break
            visibles.append(texto)
        return visibles, tecleando


# ---------------------------------------------------------------------------
# Escritura del clip
# ---------------------------------------------------------------------------
class Clip:
    """Escribe fotogramas a un MP4 H.264 1920x1080 a 30 fps.

    Uso:
        with Clip(ruta) as clip:
            clip.add(imagen)          # un fotograma
            clip.add(imagen, n=30)    # el mismo fotograma durante 1 s
    """

    def __init__(self, ruta: Path, fps: int = FPS) -> None:
        self.ruta = Path(ruta)
        self.fps = fps
        self.n = 0
        self._gen = None
        self._ultimo: tuple[object, bytes] | None = None

    def __enter__(self) -> Clip:
        import imageio_ffmpeg

        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self._gen = imageio_ffmpeg.write_frames(
            str(self.ruta), (W, H), fps=self.fps, codec="libx264", quality=None,
            macro_block_size=8,  # 1080 es múltiplo de 8: así no reescala a 1088
            pix_fmt_out="yuv420p", ffmpeg_log_level="error",
            output_params=["-preset", "veryfast", "-crf", "20", "-movflags", "+faststart"],
        )
        self._gen.send(None)
        return self

    def add(self, img: Image.Image, n: int = 1) -> None:
        datos = img.convert("RGB").tobytes()
        for _ in range(n):
            self._gen.send(datos)
        self.n += n

    def add_cache(self, clave: object, dibujar: Callable[[], Image.Image]) -> None:
        """Como add(), pero si el estado (clave) no cambia reutiliza el último fotograma."""
        if self._ultimo is None or self._ultimo[0] != clave:
            self._ultimo = (clave, dibujar().convert("RGB").tobytes())
        self._gen.send(self._ultimo[1])
        self.n += 1

    @property
    def segundos(self) -> float:
        return self.n / self.fps

    def __exit__(self, *exc) -> None:
        self._gen.close()


def duracion_mp4(ruta: Path) -> float:
    """Duración real de un MP4 (leyéndolo con el ffmpeg de imageio-ffmpeg)."""
    import imageio_ffmpeg

    n_frames, segundos = imageio_ffmpeg.count_frames_and_secs(str(ruta))
    return segundos


_vigilar_glifos()
