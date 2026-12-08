"""Fase 10 · Monta el vídeo final de CryptoSerac (90-120 s) con los clips de las fases 2-9.

    intro (5 s) → timeline de diciembre (6 s) → fases 2…9 → cierre (5 s)   ⇒  demo/final_demo.mp4

Los clips de cada fase duran 12-19,5 s: enteros no caben en 120 s. De cada uno se toma una VENTANA que empieza y
acaba justo cuando cambia un subtítulo (las constantes vienen de la propia escena, así no se desincronizan), con un
fundido de 0,3 s en cada corte.

Además genera:
  - demo/cryptoserac.gif: GIF corto (10 s) para el README;
  - demo/miniatura.png: miniatura 1280x720;
  - demo/infografia.png: las 11 fases en una imagen (README).
Los clips que falten se generan; los ficheros intermedios (demo/tmp/video) se borran al final.
La configuración (el enlace de GitHub para el cierre) está en demo/video.json.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from cryptoserac.fases import cargar, fase
from demo import kit

DEMO = kit.RAIZ / "demo"
TMP = DEMO / "tmp" / "video"
FINAL = DEMO / "final_demo.mp4"
GIF = DEMO / "cryptoserac.gif"
MINIATURA = DEMO / "miniatura.png"
CONFIG = DEMO / "video.json"
FASES_VIDEO = (2, 3, 4, 5, 6, 7, 8, 9)  # las de contenido (v2)
INTRO, TIMELINE, CIERRE = 5.0, 6.0, 5.0
DURACION_MIN, DURACION_MAX = 90.0, 120.0
FUNDIDO = 0.3


def ventanas() -> dict[int, tuple[float, float]]:
    """(inicio, fin) de cada clip dentro del vídeo final. Cada corte cae en el arranque de un subtítulo."""
    from demo.scenes import fase_2, fase_3, fase_4, fase_5, fase_6, fase_7, fase_8, fase_9

    return {
        2: (4.3, fase_2.DURACION),             # desde "Tras log₂ n capas…": NTT ×9 y LWE
        3: (0.0, fase_3.T_C),                  # intercambio + NIST + rechazo implícito (los bytes ya salen en la 9)
        4: (0.0, fase_4.T_ECB),                # RSA, ECC y Shor (ECB y nonce quedan en el clip suelto)
        5: (2.2, fase_5.T_MODOS),              # la fuga, el test t, la clave robada y la versión corregida
        6: (fase_6.T_QDAY, fase_6.DURACION),   # Q-Day, matriz y el cambio de una línea
        7: (0.0, fase_7.DURACION),
        8: (0.0, fase_8.DURACION),
        9: (0.0, fase_9.DURACION),
    }


def duracion_prevista() -> float:
    return INTRO + TIMELINE + CIERRE + sum(f - i for i, f in ventanas().values())


def config() -> dict:
    por_defecto = {"github": None}
    if CONFIG.exists():
        return {**por_defecto, **json.loads(CONFIG.read_text(encoding="utf-8"))}
    CONFIG.write_text(json.dumps(por_defecto, indent=2) + "\n", encoding="utf-8")
    return por_defecto


# ---------------------------------------------------------------------------
# Intro: el serac se agrieta y cae
# ---------------------------------------------------------------------------
def fotograma_intro(t: float) -> Image.Image:
    img = Image.new("RGB", (kit.W, kit.H), b.NOCHE)
    d = ImageDraw.Draw(img)
    grieta = min(1.0, max(0.0, (t - 0.5) / 1.0))
    caida = kit.suavizar((t - 1.6) / 1.2)
    lado = 420
    logo = b.logo_imagen(lado, caida=caida, grieta=grieta)
    img.paste(logo, ((kit.W - lado) // 2, 110), logo)
    a_tit = min(1.0, t / 0.6)
    d.text((kit.W / 2, 600), "CryptoSerac", font=kit.fuente(96, "Bold"),
           fill=b.mezcla(b.NOCHE, b.NIEVE, a_tit), anchor="mm")
    d.text((kit.W / 2, 680), "post-quantum cryptography lab", font=kit.fuente(36),
           fill=b.mezcla(b.NOCHE, b.HIELO, a_tit), anchor="mm")
    a_preg = min(1.0, max(0.0, (t - 2.6) / 0.6))
    d.text((kit.W / 2, 800), "Diciembre 2026: la criptografía tembló.", font=kit.fuente(52, "SemiBold"),
           fill=b.mezcla(b.NOCHE, b.NIEVE, a_preg), anchor="mm")
    a_nota = min(1.0, max(0.0, (t - 3.3) / 0.6))
    d.text((kit.W / 2, 880), "¿Estás preparado?", font=kit.fuente(46, "Bold"),
           fill=b.mezcla(b.NOCHE, b.HIELO, a_nota), anchor="mm")
    return kit.fundido(img, min(1.0, (INTRO - t) / 0.4))


# ---------------------------------------------------------------------------
# Timeline de diciembre (la imagen de la Fase 1, revelada de izquierda a derecha)
# ---------------------------------------------------------------------------
TIMELINE_PNG = kit.RAIZ / "research" / "diagrams" / "timeline_dic2026.png"
_CABECERA = 140                      # px de la imagen original que son el título (se ve desde el principio)


def _timeline_escalada() -> Image.Image:
    im = Image.open(TIMELINE_PNG).convert("RGB")
    ancho = kit.W - 80
    return im.resize((ancho, round(im.height * ancho / im.width)), Image.LANCZOS)


def texto_timeline() -> str:
    from cryptoserac.investigacion.datos import EVENTOS

    n = {e: sum(x.estado == e for x in EVENTOS) for e in ("hecho", "interpretacion", "rumor")}
    return (f"Diciembre de 2026: {n['hecho']} hechos, {n['interpretacion']} interpretaciones y {n['rumor']} rumores. "
            "Nada roto en público; todos aceleran.")


def fotograma_timeline(t: float, im: Image.Image | None = None) -> Image.Image:
    im = im or _timeline_escalada()
    img = Image.new("RGB", (kit.W, kit.H), b.NOCHE)
    escala = im.width / Image.open(TIMELINE_PNG).width
    cab = round(_CABECERA * escala)
    img.paste(im.crop((0, 0, im.width, cab)), (40, 30))
    avance = kit.suavizar(min(1.0, max(0.0, (t - 0.3) / 3.6)))      # las 8 fechas aparecen en ~3,6 s
    x = round(im.width * avance)
    if x > 0:
        img.paste(im.crop((0, cab, x, im.height)), (40, 30 + cab))
    kit.subtitulo(img, texto_timeline(), min(1.0, t / 0.3, (TIMELINE - t) / 0.3))
    return kit.fundido(img, min(1.0, t / 0.3, (TIMELINE - t) / 0.3))


# ---------------------------------------------------------------------------
# Cierre: 3 cifras clave + "Ahora vs Q-Day" + enlace
# ---------------------------------------------------------------------------
def _leer(n: str) -> dict:
    ruta = kit.ASSETS / n
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def resultados() -> list[tuple[str, str]]:
    """Las cifras del proyecto (la sala de demo las enseña todas; el cierre del vídeo, solo 3)."""
    f2, f3, f4, f5, f6, f7 = (_leer(f"fase{i}.json") for i in range(2, 8))
    r = []
    if f2:
        r.append((f"×{f2['mlkem']['aceleracion']:.0f}", "NTT frente a multiplicación ingenua"))
    if f3:
        a = f3["acvp"].get("resumen", {})
        r.append((f"{sum(v['ok'] for v in a.values())}/{sum(v['total'] for v in a.values())}",
                  "vectores oficiales del NIST"))
    if f4:
        mayor = max(f4["rsa"], key=lambda x: x["bits"])
        r.append((f"{mayor['segundos'] / 60:.1f} min".replace(".", ","), f"para romper RSA-{mayor['bits']}"))
    if f5:
        at = next(iter(f5["ataque"].values()))
        r.append((f"{at['aciertos']}/{at['total']}", "coeficientes de la clave robados por tiempo"))
    if f6:
        r.append(("🔓 / 🔒", "Q-Day: clásico descifrado · híbrido a salvo"))
    if f7:
        filas = [f for e in f7["escenarios"] for f in e["filas"]]
        r.append((f"{sum(f['como_esperabamos'] for f in filas)}/{len(filas)}", "propiedades ProVerif como se esperaba"))
    return r


def cifras_clave() -> list[tuple[str, str]]:
    """Las 3 del cierre: lo construyo bien, lo rompo midiendo el tiempo y lo defiendo en mis servidores."""
    f3, f5, f8 = _leer("fase3.json"), _leer("fase5.json"), _leer("fase8.json")
    r = []
    if f3:
        a = f3["acvp"].get("resumen", {})
        r.append((f"{sum(v['ok'] for v in a.values())}/{sum(v['total'] for v in a.values())}",
                  "vectores del NIST: ML-KEM desde cero"))
    if f5:
        at = next(iter(f5["ataque"].values()))
        r.append((f"{at['aciertos']}/{at['total']}", "coeficientes de la clave, solo midiendo el tiempo"))
    if f8:
        rojos = f8["mejora"]["rojos"]
        r.append((f"{rojos[1]} rojos", f"en mis servidores tras endurecer (antes, {rojos[0]})"))
    return r


def fotograma_cierre(t: float, cfg: dict) -> Image.Image:
    from cryptoserac.investigacion.datos import AHORA, QDAY

    img = Image.new("RGB", (kit.W, kit.H), b.NOCHE)
    d = ImageDraw.Draw(img)
    logo = b.logo_imagen(96)
    img.paste(logo, (kit.W // 2 - 300, 34), logo)
    d.text((kit.W // 2 - 185, 82), "CryptoSerac", font=kit.fuente(60, "Bold"), fill=b.NIEVE, anchor="lm")
    col_w, x0 = 580, (kit.W - 3 * 580) / 2
    for k, (num, texto) in enumerate(cifras_clave()):
        a = min(1.0, max(0.0, (t - 0.2 - 0.25 * k) / 0.4))
        x, y = x0 + k * col_w, 170
        kit.caja(d, (x + 14, y, x + col_w - 14, y + 200), fondo=b.ABISMO, borde=b.mezcla(b.NOCHE, b.GRIETA, a))
        d.text((x + col_w / 2, y + 78), num, font=kit.fuente(72, "Bold"), fill=b.mezcla(b.ABISMO, b.NIEVE, a),
               anchor="mm")
        d.text((x + col_w / 2, y + 154), texto, font=kit.fuente(23), fill=b.mezcla(b.ABISMO, b.ESCARCHA, a),
               anchor="mm")
    a2 = min(1.0, max(0.0, (t - 1.2) / 0.5))
    for k, (titulo, lista, color) in enumerate((("Ahora", AHORA[:4], b.OK), ("El día del Q-Day", QDAY[:4], b.AVISO))):
        x = x0 + 14 + k * (1.5 * col_w)
        w = 1.5 * col_w - 28
        kit.caja(d, (x, 420, x + w, 860), fondo=b.ABISMO, borde=b.mezcla(b.NOCHE, color, a2))
        d.text((x + 34, 470), titulo, font=kit.fuente(40, "Bold"), fill=b.mezcla(b.ABISMO, color, a2), anchor="lm")
        for j, item in enumerate(lista):
            d.text((x + 34, 545 + j * 74), f"·  {item}", font=kit.fuente(32), fill=b.mezcla(b.ABISMO, b.NIEVE, a2),
                   anchor="lm")
    pie = "Proyecto educativo · no usar en producción · Don't roll your own crypto"
    pie = f"{cfg['github']}   ·   {pie}" if cfg.get("github") else f"Código, datos y fuentes en el README   ·   {pie}"
    d.text((kit.W / 2, kit.H - 90), pie, font=kit.fuente(30, "Medium"),
           fill=b.mezcla(b.NOCHE, b.HIELO, min(1.0, max(0.0, (t - 1.8) / 0.6))), anchor="mm")
    return kit.fundido(img, min(1.0, t / 0.4, (CIERRE - t) / 0.6))


def _render(ruta: Path, duracion: float, fn) -> Path:
    with kit.Clip(ruta) as clip:
        for n in range(round(duracion * kit.FPS)):
            clip.add(fn(n / kit.FPS))
    return ruta


# ---------------------------------------------------------------------------
# Montaje
# ---------------------------------------------------------------------------
def _ffmpeg() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def asegurar_clips(avisar=print) -> list[Path]:
    rutas = []
    for n in FASES_VIDEO:
        ruta = kit.CLIPS / f"fase_{n}.mp4"
        if not ruta.exists():
            avisar(f"falta el clip de la fase {n}: generándolo…")
            cargar(fase(n).clip)()
        rutas.append(ruta)
    return rutas


def recortar(n: int, origen: Path, destino: Path) -> Path:
    """Saca la ventana del clip n. Fundido solo donde hay corte (en el 0 el clip ya trae el suyo)."""
    a, z = ventanas()[n]
    dur = z - a
    total = kit.duracion_mp4(origen)
    filtros = []
    if a > 0:
        filtros.append(f"fade=t=in:st=0:d={FUNDIDO}")
    if z < total - 0.05:
        filtros.append(f"fade=t=out:st={dur - FUNDIDO:.3f}:d={FUNDIDO}")
    # -ss después de -i: corte exacto al fotograma (más lento, pero los subtítulos quedan en su sitio).
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(origen), "-ss", f"{a:.3f}", "-t", f"{dur:.3f}",
                    *(["-vf", ",".join(filtros)] if filtros else []),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
                    "-an", str(destino)], check=True)
    return destino


def montar(avisar=print) -> dict:
    cfg = config()
    TMP.mkdir(parents=True, exist_ok=True)
    clips = asegurar_clips(avisar)
    avisar("renderizando la intro, la timeline y el cierre…")
    intro = _render(TMP / "intro.mp4", INTRO, fotograma_intro)
    im = _timeline_escalada()
    timeline = _render(TMP / "timeline.mp4", TIMELINE, lambda t: fotograma_timeline(t, im))
    cierre = _render(TMP / "cierre.mp4", CIERRE, lambda t: fotograma_cierre(t, cfg))
    avisar("recortando cada fase a su ventana…")
    trozos = [recortar(n, ruta, TMP / f"fase_{n}.mp4") for n, ruta in zip(FASES_VIDEO, clips, strict=True)]
    piezas = [intro, timeline, *trozos, cierre]
    lista = TMP / "lista.txt"
    lista.write_text("".join(f"file '{p.resolve()}'\n" for p in piezas), encoding="utf-8")
    avisar("uniendo y codificando (H.264, 1920x1080, 30 fps)…")
    # Recodificamos (en vez de copiar) para que las marcas de tiempo queden limpias de punta a punta.
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
                    "-an", "-movflags", "+faststart", str(FINAL)], check=True)
    duracion = kit.duracion_mp4(FINAL)
    duraciones = {p.stem: kit.duracion_mp4(p) for p in piezas}
    avisar("creando el GIF y la miniatura…")
    hacer_gif(duraciones)
    hacer_miniatura()
    from demo import infografia

    # "CryptoSerac en una imagen" para el README, con los datos de esta misma ejecución
    infografia.generar()
    diagrama_montaje()
    fotograma_timeline(4.5).save(kit.ASSETS / "fase10_timeline.png", optimize=True)
    fotograma_cierre(3.5, cfg).save(kit.ASSETS / "fase10_cierre.png", optimize=True)
    shutil.rmtree(TMP)
    if not DURACION_MIN <= duracion <= DURACION_MAX:
        raise RuntimeError(f"el vídeo dura {duracion:.1f} s; debe estar entre {DURACION_MIN:.0f} y {DURACION_MAX:.0f}")
    return {"duracion": duracion, "piezas": duraciones, "mb": FINAL.stat().st_size / 1e6,
            "gif_mb": GIF.stat().st_size / 1e6}


# Lo que sale en el GIF del README (10 s): pieza, segundo DENTRO DEL CLIP ORIGINAL, duración.
TRAMOS_GIF = (("intro", 0.3, 4.0),     # el serac se agrieta y cae + la pregunta
              ("fase_5", 9.0, 3.0),    # la clave revelándose solo con el cronómetro
              ("fase_6", 7.0, 3.0))    # Q-Day: clásico 🔓 frente a híbrido 🔒


def inicio_en_final(duraciones: dict[str, float], pieza: str, t_clip: float) -> float:
    """Segundo del vídeo final en el que se ve el instante t_clip de una pieza (descontando su recorte)."""
    t = 0.0
    for nombre, d in duraciones.items():
        if nombre == pieza:
            recorte = ventanas()[int(nombre.split("_")[1])][0] if nombre.startswith("fase_") else 0.0
            return t + t_clip - recorte
        t += d
    raise KeyError(pieza)


def hacer_gif(duraciones: dict[str, float]) -> Path:
    """10 s para el README, a 12 fps y 720 px de ancho."""
    tramos = [(inicio_en_final(duraciones, p, s), d) for p, s, d in TRAMOS_GIF]
    entradas, filtros = [], []
    for k, (ini, dur) in enumerate(tramos):
        entradas += ["-ss", f"{ini:.2f}", "-t", f"{dur:.2f}", "-i", str(FINAL)]
        filtros.append(f"[{k}:v]fps=12,scale=720:-1:flags=lanczos[v{k}]")
    concat = "".join(f"[v{k}]" for k in range(len(tramos))) + f"concat=n={len(tramos)}:v=1:a=0[v]"
    # Paleta propia de 128 colores: el GIF sale nítido y pesa poco.
    paleta = "[v]split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer"
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", *entradas, "-filter_complex",
                    ";".join([*filtros, concat]) + ";" + paleta, str(GIF)], check=True)
    return GIF


def diagrama_montaje(salida: Path | None = None) -> Path:
    """Cada clip con la ventana que entra en el vídeo final (lo oscuro se queda en el clip suelto)."""
    from demo.scenes import fase_2, fase_3, fase_4, fase_5, fase_6, fase_7, fase_8, fase_9

    salida = salida or kit.ASSETS / "fase10_montaje.png"
    totales = {n: m.DURACION for n, m in zip(FASES_VIDEO, (fase_2, fase_3, fase_4, fase_5, fase_6, fase_7, fase_8,
                                                          fase_9), strict=True)}
    w, h, x0, esc = 1800, 860, 300, 60  # 60 px por segundo
    img = Image.new("RGB", (w, h), b.NOCHE)
    d = ImageDraw.Draw(img)
    total = duracion_prevista()
    d.text((60, 50), f"El vídeo final: {total:.0f} s".replace(".", ","), font=kit.fuente(46, "Bold"), fill=b.NIEVE)
    d.text((62, 112), "de cada clip entra una ventana que empieza y acaba en un subtítulo · lo oscuro, solo en el clip",
           font=kit.fuente(26), fill=b.ESCARCHA)
    filas = [("intro + timeline", 0.0, INTRO + TIMELINE, INTRO + TIMELINE)]
    filas += [(f"Fase {n}", a, z, totales[n]) for n, (a, z) in ventanas().items()]
    filas += [("cierre", 0.0, CIERRE, CIERRE)]
    for k, (nombre, a, z, dur) in enumerate(filas):
        y = 180 + k * 64
        d.text((60, y + 20), nombre, font=kit.fuente(28, "SemiBold"), fill=b.NIEVE, anchor="lm")
        d.rounded_rectangle((x0, y + 4, x0 + dur * esc, y + 36), radius=8, fill=b.ABISMO, outline=b.GRIETA, width=2)
        d.rounded_rectangle((x0 + a * esc, y + 4, x0 + z * esc, y + 36), radius=8, fill=b.HIELO)
        d.text((x0 + dur * esc + 20, y + 20), f"{z - a:.1f} s de {dur:.1f}".replace(".", ","), font=kit.fuente(24),
               fill=b.ESCARCHA, anchor="lm")
    img.save(salida, optimize=True)
    return salida


def hacer_miniatura() -> Path:
    """Miniatura 1280x720 (el tamaño de YouTube/LinkedIn)."""
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), b.NOCHE)
    d = ImageDraw.Draw(img)
    for y in range(20, h, 32):
        for x in range(20, w, 32):
            d.point((x, y), fill=b.mezcla(b.NOCHE, b.GRIETA, 0.6))
    logo = b.logo_imagen(400)
    img.paste(logo, (w - 470, 150), logo)
    d.text((60, 150), "CryptoSerac", font=kit.fuente(92, "Bold"), fill=b.NIEVE)
    d.text((64, 262), "post-quantum cryptography lab", font=kit.fuente(36), fill=b.HIELO)
    for k, linea in enumerate(("ML-KEM (FIPS 203) desde cero", "Ataque de tiempo estilo KyberSlash",
                               "Híbrido X25519 + ML-KEM · ProVerif", "Escáner PQC + CBOM de mis servidores")):
        d.text((66, 350 + 52 * k), f"·  {linea}", font=kit.fuente(32, "Medium"), fill=b.ESCARCHA)
    d.rounded_rectangle((60, 590, 640, 670), radius=40, fill=b.HIELO)
    d.text((350, 630), "Diciembre 2026: ¿preparado?", font=kit.fuente(36, "Bold"), fill=b.NOCHE, anchor="mm")
    img.save(MINIATURA)
    return MINIATURA


def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.table import Table

    consola = Console()
    with consola.status("[#5FB4E0]Montando el vídeo…") as estado:
        r = montar(avisar=lambda m: estado.update(f"[#5FB4E0]{m}"))
    t = Table(title="Vídeo final", title_style="bold #5FB4E0", border_style="#12344F")
    t.add_column("pieza")
    t.add_column("duración", justify="right")
    for nombre, d in r["piezas"].items():
        t.add_row(nombre, f"{d:.1f} s".replace(".", ","))
    t.add_row("[bold]total[/]", f"[bold]{r['duracion']:.1f} s[/]".replace(".", ","))
    consola.print(t)
    mb, gif = f"{r['mb']:.1f}".replace(".", ","), f"{r['gif_mb']:.1f}".replace(".", ",")
    consola.print(f"[green]✓[/] demo/final_demo.mp4 ({mb} MB, entre 90 y 120 s) · demo/cryptoserac.gif ({gif} MB) · "
                  "demo/miniatura.png")
    return 0


if __name__ == "__main__":
    ejecutar()
