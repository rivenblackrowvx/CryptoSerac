"""Sala de demo: todo el proyecto en el navegador, servido en local (`python run.py --servir`).

Construye en demo/tmp/sala/ (ignorado por git, se borra al parar el servidor):

    /                  portada: vídeo final, resultados y las fases (clip + concepto + analogía)
    /recorrido.html    la salida REAL de `python run.py --demo` (se ejecuta al arrancar), con sus colores
    /dashboard/        el dashboard estático de la Fase 9 (web/)
    /docs/*.html       la documentación en Markdown pasada a HTML

Solo escucha en 127.0.0.1: no exponemos el servidor a la red (igual que en la Fase 9).
El servidor admite peticiones Range para que los vídeos se puedan adelantar y atrasar.
"""

from __future__ import annotations

import html
import http.server
import io
import os
import re
import shutil
import subprocess
import sys
import time
from functools import partial
from pathlib import Path

from cryptoserac import branding as b
from cryptoserac import guion
from cryptoserac.fases import FASES
from cryptoserac.rutas import RAIZ

SALA = RAIZ / "demo" / "tmp" / "sala"
DOCS = ["conceptos", *(f"fase_{f.numero}" for f in FASES if (RAIZ / "docs" / f"fase_{f.numero}.md").exists()),
        "linkedin"]

# Las fases 0 y 10 no están en el recorrido guiado (no son "conceptos"), pero en la sala también se explican.
EXTRA = {
    0: guion.Parada(
        0, "¿Dónde y cómo vamos a medir?",
        "Antes de tocar criptografía preparamos el laboratorio: una máquina física ([bold]bare metal[/]), no una "
        "VM, porque en la Fase 5 cronometramos instrucciones sueltas. Revisamos la CPU (núcleos P y E, turbo, "
        "governor), fijamos un presupuesto de 20 GB y montamos CI con tests y lint.",
        "antes de cronometrar a un atleta, comprobamos que el cronómetro y la pista son fiables.", (),
        "Medir tiempos exige una máquina real y conocer tu CPU."),
    10: guion.Parada(
        10, "¿Está listo para publicarse?",
        "El vídeo final se genera [bold]entero con Python[/] con los datos reales de cada fase. "
        "Antes de subir nada a GitHub, una [bold]revisión automática[/]: tests, lint, almacenamiento, búsqueda "
        "de claves y tokens, datos personales, licencia, documentación y vídeos. Y el [bold]modo demo[/] guiado "
        "para explicarlo todo en directo.",
        "pasar el detector de metales antes de subir al avión, no cuando ya ha despegado.", (),
        "Revisar antes de publicar se automatiza: una lista que se puede repetir vale más que acordarse."),
}


# ---------------------------------------------------------------------------
# Estilo común
# ---------------------------------------------------------------------------
CSS = f"""
:root{{--noche:{b.NOCHE};--abismo:{b.ABISMO};--grieta:{b.GRIETA};--hielo:{b.HIELO};--escarcha:{b.ESCARCHA};
--nieve:{b.NIEVE};--ok:{b.OK};--mal:{b.PELIGRO};--aviso:{b.AVISO};--radio:18px}}
*{{box-sizing:border-box}}html{{scroll-behavior:smooth;scroll-padding-top:84px}}
body{{margin:0;background:var(--noche);color:var(--nieve);font:17px/1.65 "Noto Sans",Inter,system-ui,sans-serif;
background-image:radial-gradient(1200px 600px at 80% -10%,#12344f66,transparent),
radial-gradient(900px 500px at -10% 30%,#0b2a4055,transparent)}}
a{{color:var(--hielo)}}code,pre,kbd{{font-family:"JetBrains Mono","Noto Sans Mono",monospace}}
.barra{{position:sticky;top:0;z-index:10;display:flex;align-items:center;gap:28px;padding:12px 36px;
background:#07131fcc;backdrop-filter:blur(10px);border-bottom:1px solid var(--grieta)}}
.barra .marca svg{{height:44px;width:auto;display:block}}
.barra nav{{display:flex;gap:22px;flex-wrap:wrap;margin-left:auto}}
.barra nav a{{color:var(--escarcha);text-decoration:none;font-weight:600;font-size:15px}}
.barra nav a:hover,.barra nav a.activo{{color:var(--nieve)}}
.envoltorio{{max-width:1240px;margin:0 auto;padding:0 36px}}
.hero{{padding:64px 0 28px;text-align:center}}
.hero .sello{{display:inline-block;color:var(--hielo);border:1px solid var(--grieta);border-radius:99px;
padding:4px 14px;font-size:14px;letter-spacing:.08em;text-transform:uppercase}}
.hero h1{{font-size:clamp(44px,6vw,76px);line-height:1.05;margin:18px 0 6px;letter-spacing:-.02em}}
.hero h1 span{{color:var(--hielo)}}
.hero .lema{{font-size:20px;color:var(--escarcha);margin:0 0 22px}}
.metafora{{max-width:820px;margin:0 auto;font-size:19px;color:var(--nieve)}}
.metafora b{{color:var(--hielo)}}
.botones{{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin:28px 0 8px}}
.boton{{display:inline-flex;align-items:center;gap:8px;padding:11px 20px;border-radius:12px;font-weight:700;
text-decoration:none;border:1px solid var(--grieta);background:var(--abismo);color:var(--nieve);font-size:16px}}
.boton.principal{{background:var(--hielo);color:var(--noche);border-color:var(--hielo)}}
.boton:hover{{border-color:var(--hielo)}}
.pantalla{{margin:30px auto 0;max-width:1120px;border-radius:var(--radio);overflow:hidden;
border:1px solid var(--grieta);box-shadow:0 30px 80px #000a,0 0 0 6px #0b1f2e}}
.pantalla video{{display:block;width:100%;height:auto;background:#000}}
.pie-video{{color:var(--escarcha);font-size:14px;margin-top:10px;text-align:center}}
.aviso{{max-width:900px;margin:26px auto 0;background:#1a1420;border:1px solid var(--mal);border-radius:12px;
padding:10px 16px;text-align:center}}
h2.seccion{{font-size:34px;margin:80px 0 6px;letter-spacing:-.01em}}
p.entradilla{{color:var(--escarcha);margin:0 0 26px;max-width:860px}}
.cifras{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}}
.cifra{{background:var(--abismo);border:1px solid var(--grieta);border-radius:16px;padding:18px 18px 16px}}
.cifra b{{display:block;font-size:34px;line-height:1.1;color:var(--nieve)}}
.cifra span{{display:block;color:var(--escarcha);font-size:14px;margin-top:6px}}
.fase{{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:30px;align-items:center;
background:var(--abismo);border:1px solid var(--grieta);border-radius:var(--radio);padding:22px;margin:22px 0}}
.fase video{{width:100%;border-radius:12px;border:1px solid var(--grieta);display:block;background:#000}}
.fase .num{{color:var(--hielo);font-weight:700;font-size:14px;letter-spacing:.08em;text-transform:uppercase}}
.fase h3{{margin:4px 0 10px;font-size:26px;line-height:1.2}}
.fase .pregunta{{color:var(--hielo);font-weight:700;margin:0 0 10px;font-size:18px}}
.fase p{{margin:0 0 12px}}
.cristiano{{background:var(--noche);border-left:4px solid var(--hielo);border-radius:10px;padding:10px 14px;
margin:0 0 12px}}
.llevar{{color:var(--nieve);font-weight:600}}
.enlaces{{display:flex;gap:16px;flex-wrap:wrap;font-size:15px;margin-top:6px}}
.estrella{{border-color:var(--aviso)}}
.terminal-cta{{display:grid;grid-template-columns:1fr auto;gap:24px;align-items:center;
background:linear-gradient(135deg,#0b1f2e,#0e2a40);border:1px solid var(--grieta);border-radius:var(--radio);
padding:28px 32px;margin-top:30px}}
.terminal-cta pre{{margin:10px 0 0;background:#050e17;border:1px solid var(--grieta);border-radius:10px;
padding:12px 16px;color:var(--escarcha);font-size:15px;overflow:auto}}
footer{{text-align:center;color:var(--escarcha);padding:60px 20px 40px;font-size:14px}}
/* documentación */
.docs{{display:grid;grid-template-columns:240px minmax(0,1fr);gap:40px;padding:36px 0 60px}}
.docs aside{{position:sticky;top:90px;align-self:start;display:flex;flex-direction:column;gap:2px}}
.docs aside a{{color:var(--escarcha);text-decoration:none;padding:6px 12px;border-radius:8px;font-size:15px}}
.docs aside a.activo,.docs aside a:hover{{background:var(--abismo);color:var(--nieve)}}
.md{{background:var(--abismo);border:1px solid var(--grieta);border-radius:var(--radio);padding:34px 44px;
min-width:0}}
.md h1{{font-size:36px;line-height:1.2;margin-top:0}}.md h2{{margin-top:38px;padding-top:12px;
border-top:1px solid var(--grieta)}}.md h3{{color:var(--escarcha)}}
.md table{{border-collapse:collapse;width:100%;margin:14px 0;font-size:15px;display:block;overflow-x:auto}}
.md th,.md td{{border-bottom:1px solid var(--grieta);padding:7px 10px;text-align:left;vertical-align:top}}
.md th{{color:var(--escarcha)}}
.md code{{background:#050e17;border:1px solid var(--grieta);border-radius:6px;padding:1px 6px;font-size:.88em}}
.md pre{{background:#050e17;border:1px solid var(--grieta);border-radius:12px;padding:14px 18px;overflow:auto}}
.md pre code{{background:none;border:0;padding:0;font-size:14px}}
.md blockquote{{margin:16px 0;padding:8px 18px;border-left:4px solid var(--hielo);background:var(--noche);
border-radius:10px;color:var(--escarcha)}}
.md img{{max-width:100%;border-radius:12px;border:1px solid var(--grieta);background:#fff}}
.nota-mermaid{{font-size:13px;color:var(--escarcha);margin:14px 0 -6px}}
@media (max-width:900px){{.fase,.terminal-cta,.docs{{grid-template-columns:1fr}}.docs aside{{position:static}}
.barra{{padding:10px 16px}}.envoltorio{{padding:0 16px}}.md{{padding:22px}}}}
"""

JS_CLIPS = """
// Los clips de cada fase se reproducen solos (sin sonido) cuando entran en pantalla y se paran al salir.
const obs = new IntersectionObserver(es => es.forEach(e => {
  const v = e.target; if (e.isIntersecting) { v.play().catch(() => {}); } else { v.pause(); }
}), {threshold: 0.55});
document.querySelectorAll('video.auto').forEach(v => obs.observe(v));
"""


def _barra(activo: str, prefijo: str = "") -> str:
    enlaces = [("Vídeo", "index.html#video"), ("Fases", "index.html#fases"), ("Recorrido", "recorrido.html"),
               ("Dashboard", "dashboard/index.html"), ("Conceptos", "docs/conceptos.html")]
    nav = "".join(f"<a href='{prefijo}{href}'{' class=activo' if nombre == activo else ''}>{nombre}</a>"
                  for nombre, href in enlaces)
    return (f"<header class='barra'><a class='marca' href='{prefijo}index.html'>{b.logo_svg(con_texto=True)}</a>"
            f"<nav>{nav}</nav></header>")


def _pagina(titulo: str, cuerpo: str, activo: str, prefijo: str = "", extra_js: str = "") -> str:
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(titulo)}</title><link rel="icon" href="{prefijo}assets/logo.svg">
<link rel="stylesheet" href="{prefijo}sala.css"></head><body>
{_barra(activo, prefijo)}{cuerpo}
<footer>CryptoSerac · post-quantum cryptography lab · Proyecto educativo. No usar esta implementación en producción.
<i>Don't roll your own crypto.</i> · Licencia MIT</footer>
{f"<script>{extra_js}</script>" if extra_js else ""}</body></html>"""


# ---------------------------------------------------------------------------
# Portada
# ---------------------------------------------------------------------------
def _poster(n: int, ffmpeg: str) -> str:
    """Un fotograma representativo de cada clip (a mitad), para que no se vea negro antes de reproducir."""
    clip = RAIZ / "demo" / "clips" / f"fase_{n}.mp4"
    destino = SALA / "posters" / f"fase_{n}.jpg"
    destino.parent.mkdir(exist_ok=True)
    subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-ss", "7", "-i", str(clip), "-frames:v", "1",
                    "-vf", "scale=1280:-2", "-q:v", "3", str(destino)], check=True)
    return f"posters/{destino.name}"


def portada() -> str:
    import imageio_ffmpeg

    from demo.build_video import duracion_prevista, resultados

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    segundos = round(duracion_prevista())  # sale del montaje: no se queda viejo si cambian las ventanas
    cifras = "".join(f"<div class='cifra'><b>{html.escape(v)}</b><span>{html.escape(t)}</span></div>"
                     for v, t in resultados())
    tarjetas = []
    for f in FASES:
        p = guion.parada(f.numero) or EXTRA.get(f.numero)
        if p is None:  # fase aún pendiente en la v2
            continue
        clip = RAIZ / "demo" / "clips" / f"fase_{f.numero}.mp4"
        video = (f"<video class='auto' src='demo/clips/{clip.name}' poster='{_poster(f.numero, ffmpeg)}' muted "
                 "loop playsinline controls preload='none'></video>") if clip.exists() else \
            "<video src='demo/final_demo.mp4' poster='demo/miniatura.png' controls preload='none'></video>"
        enlaces = [f"<a href='docs/fase_{f.numero}.html'>📄 Documentación de la fase</a>"]
        if guion.parada(f.numero):
            enlaces.append(f"<a href='dashboard/index.html#f{f.numero}'>📊 Sus datos en el dashboard</a>")
        if f.ejecutar:
            enlaces.append(f"<code>python run.py --fase {f.numero}</code>")
        tarjetas.append(f"""
<article class="fase{' estrella' if f.numero == 5 else ''}" id="fase-{f.numero}">
  {video}
  <div>
    <div class="num">Fase {f.numero}{' · ⭐ fase estrella' if f.numero == 5 else ''}</div>
    <h3>{html.escape(f.nombre)}</h3>
    <p class="pregunta">{guion.a_html(p.pregunta)}</p>
    <p>{guion.a_html(p.concepto)}</p>
    <div class="cristiano"><b>Analogía:</b> {guion.a_html(p.en_cristiano)}</div>
    <p class="llevar">💡 {guion.a_html(p.conclusion)}</p>
    <div class="enlaces">{''.join(enlaces)}</div>
  </div>
</article>""")

    cuerpo = f"""
<main class="envoltorio">
<section class="hero">
  <span class="sello">post-quantum cryptography lab</span>
  <h1>Crypto<span>Serac</span></h1>
  <p class="lema">ML-KEM desde cero · ataque de tiempo estilo KyberSlash · híbrido X25519 + ML-KEM · ProVerif ·
  inventario CBOM</p>
  <p class="metafora">Un <b>serac</b> es un bloque de hielo de un glaciar que parece sólido durante años y se derrumba
  de golpe, sin avisar. Eso le pasará a <b>RSA</b> y a <b>ECC</b> el día que llegue un ordenador cuántico capaz:
  el <b>Q-Day</b>.</p>
  <div class="botones">
    <a class="boton principal" href="#video">▶ Ver el vídeo ({segundos} s)</a>
    <a class="boton" href="recorrido.html">⌨ Recorrido en terminal</a>
    <a class="boton" href="dashboard/index.html">📊 Dashboard</a>
    <a class="boton" href="docs/conceptos.html">🧭 Guía de conceptos</a>
  </div>
</section>

<section id="video">
  <div class="pantalla"><video src="demo/final_demo.mp4" poster="demo/miniatura.png" controls preload="metadata"
  playsinline></video></div>
  <p class="pie-video">Vídeo generado entero con Python a partir de los datos reales de cada fase ·
  1920×1080 · H.264 · subtítulos en español</p>
  <div class="aviso">⚠ <b>Proyecto educativo.</b> No usar esta implementación en producción.
  <i>Don't roll your own crypto.</i> Todos los ataques se ejecutan solo contra nuestro propio código, en local.</div>
</section>

<h2 class="seccion">Resultados medidos</h2>
<p class="entradilla">No son cifras de un artículo: salen de ejecutar el laboratorio en esta máquina (un portátil
Intel Core 7 150U, bare metal).</p>
<div class="cifras">{cifras}</div>

<h2 class="seccion" id="fases">Las {len(FASES)} fases</h2>
<p class="entradilla">Cada fase responde a una pregunta. El clip se reproduce solo al llegar a él; debajo de la
explicación tienes la documentación completa y sus datos en el dashboard.</p>
{''.join(tarjetas)}

<div class="terminal-cta">
  <div><h3 style="margin:0">¿Prefieres verlo funcionar de verdad?</h3>
  <p style="margin:6px 0 0;color:var(--escarcha)">El modo demo explica cada concepto y ejecuta las fases 2-9 en tu
  máquina en unos 30 segundos. Aquí tienes la salida real de la última ejecución.</p>
  <pre>python run.py --demo           # recorrido guiado
python run.py --demo --pausa   # parando entre pasos, para presentarlo</pre></div>
  <a class="boton principal" href="recorrido.html">Ver la salida real ›</a>
</div>
</main>"""
    return _pagina("CryptoSerac · post-quantum cryptography lab", cuerpo, "Vídeo", extra_js=JS_CLIPS)


# ---------------------------------------------------------------------------
# Recorrido en terminal (salida real con colores)
# ---------------------------------------------------------------------------
def emular_terminal(ansi: str) -> str:
    """Deja solo el último fotograma de cada barra de progreso o indicador "Midiendo…".

    Sin terminal de verdad, rich dibuja cada fotograma de una barra en una línea nueva, entre "ocultar cursor"
    (ESC[?25l) y "mostrar cursor" (ESC[?25h). En la página saldrían decenas de líneas repetidas; así queda lo que
    verías al final en una terminal real. Los indicadores temporales (spinner ⠋⠙⠹…) desaparecen, como allí.
    """
    texto = ansi.replace("\n\x1b[1A\x1b[2K", "")    # "bajar, subir y borrar" no deja nada

    def ultimo_fotograma(m: re.Match) -> str:
        fotogramas = [f.replace("\x1b[2K", "") for f in m.group(1).split("\n")]
        fotogramas = [f for f in fotogramas if re.sub(r"\x1b\[[0-9;]*m", "", f).strip()]
        if not fotogramas:
            return ""
        visible = re.sub(r"\x1b\[[0-9;]*m", "", fotogramas[-1]).lstrip()
        return "" if "\u2800" <= visible[0] <= "\u28ff" else fotogramas[-1] + "\n"

    texto = re.sub(r"\x1b\[\?25l(.*?)\x1b\[\?25h", ultimo_fotograma, texto, flags=re.S)
    texto = re.sub(r"\x1b\[\d*A|\x1b\[2K|\x1b\[\?25[lh]", "", texto)
    return re.sub(r"\n(?:[ \t]*\n){2,}", "\n\n", texto)


def recorrido(avisar=print) -> str:
    from rich.ansi import AnsiDecoder
    from rich.console import Console
    from rich.terminal_theme import TerminalTheme

    avisar("Ejecutando el recorrido guiado (python run.py --demo) para grabar su salida real…")
    t0 = time.perf_counter()
    env = {**os.environ, "FORCE_COLOR": "1", "COLUMNS": "118", "TERM": "xterm-256color"}
    salida = subprocess.run([sys.executable, "run.py", "--demo"], cwd=RAIZ, env=env, capture_output=True,
                            text=True, timeout=900).stdout
    segundos = time.perf_counter() - t0
    consola = Console(record=True, width=118, file=io.StringIO(), force_terminal=True, color_system="truecolor")
    for linea in AnsiDecoder().decode(emular_terminal(salida)):
        consola.print(linea)
    tema = TerminalTheme(
        (5, 14, 23), (232, 247, 255),
        [(11, 31, 46), (255, 107, 107), (74, 222, 155), (255, 200, 87), (62, 155, 211), (217, 87, 154),
         (95, 180, 224), (232, 247, 255)],
        [(60, 90, 110), (255, 140, 140), (120, 240, 185), (255, 220, 140), (110, 190, 240), (235, 130, 185),
         (168, 221, 245), (255, 255, 255)])
    cuerpo = f"""
<main class="envoltorio">
<section class="hero" style="padding-bottom:10px">
  <span class="sello">salida real · {time.strftime('%d/%m/%Y %H:%M')} · {segundos:.0f} s</span>
  <h1 style="font-size:48px">Recorrido guiado en terminal</h1>
  <p class="metafora">Esto es exactamente lo que imprime <code>python run.py --demo</code>: para cada fase, la
  pregunta, el concepto y la analogía; después la fase ejecutándose de verdad (en modo rápido) y la idea que hay
  que llevarse.</p>
</section>
<div class="pantalla" style="max-width:1180px;box-shadow:0 20px 60px #0009">
<pre style="margin:0;padding:22px 26px;background:@@BG@@;color:@@FG@@;font-size:13.5px;
line-height:1.45;overflow-x:auto"><code style="font-family:inherit">@@CODE@@</code></pre></div>
</main>"""
    plantilla = _pagina("Recorrido guiado · CryptoSerac", "<style>@@CSS@@</style>" + cuerpo, "Recorrido")
    # Rich rellena la plantilla con str.format: escapamos nuestras llaves y ponemos sus huecos.
    plantilla = (plantilla.replace("{", "{{").replace("}", "}}").replace("@@CSS@@", "{stylesheet}")
                 .replace("@@BG@@", "{background}").replace("@@FG@@", "{foreground}").replace("@@CODE@@", "{code}"))
    return consola.export_html(theme=tema, code_format=plantilla, inline_styles=False)


# ---------------------------------------------------------------------------
# Documentación
# ---------------------------------------------------------------------------
def documento(nombre: str) -> str:
    from markdown_it import MarkdownIt

    md = MarkdownIt("commonmark", {"html": False, "typographer": False}).enable("table").enable("strikethrough")
    texto = (RAIZ / "docs" / f"{nombre}.md").read_text(encoding="utf-8")
    cuerpo = md.render(texto)
    cuerpo = re.sub(r'href="([\w-]+)\.md(#[^"]*)?"', r'href="\1.html\2"', cuerpo)   # enlaces entre docs
    cuerpo = cuerpo.replace('<pre><code class="language-mermaid">',
                            '<p class="nota-mermaid">Diagrama Mermaid (en GitHub se ve dibujado):</p>'
                            '<pre><code class="language-mermaid">')
    titulos = {"conceptos": "🧭 Guía de conceptos", "linkedin": "Posts de LinkedIn"}
    menu = "".join(
        f"<a href='{d}.html'{' class=activo' if d == nombre else ''}>"
        f"{titulos.get(d) or ('Fase ' + d.split('_')[1] + ' · ' + FASES[int(d.split('_')[1])].nombre)}</a>"
        for d in DOCS)
    pagina = f"<main class='envoltorio docs'><aside>{menu}</aside><article class='md'>{cuerpo}</article></main>"
    return _pagina(f"{nombre} · CryptoSerac", pagina, "Conceptos" if nombre == "conceptos" else "", prefijo="../")


# ---------------------------------------------------------------------------
# Construcción y servidor
# ---------------------------------------------------------------------------
def construir(avisar=print, con_recorrido: bool = True) -> Path:
    if SALA.exists():
        shutil.rmtree(SALA)
    (SALA / "docs").mkdir(parents=True)
    # Enlaces simbólicos: servimos los vídeos y el dashboard sin copiarlos (pesan ~30 MB).
    (SALA / "demo").symlink_to(RAIZ / "demo", target_is_directory=True)
    (SALA / "dashboard").symlink_to(RAIZ / "web", target_is_directory=True)
    (SALA / "assets").symlink_to(RAIZ / "assets", target_is_directory=True)
    (SALA / "sala.css").write_text(CSS, encoding="utf-8")
    avisar("Construyendo la portada (fotogramas de cada clip)…")
    (SALA / "index.html").write_text(portada(), encoding="utf-8")
    for d in DOCS:
        (SALA / "docs" / f"{d}.html").write_text(documento(d), encoding="utf-8")
    if con_recorrido:
        (SALA / "recorrido.html").write_text(recorrido(avisar), encoding="utf-8")
    return SALA


class _Manejador(http.server.SimpleHTTPRequestHandler):
    """Servidor de ficheros con soporte de Range (los navegadores lo usan para adelantar los vídeos)."""

    _rango: tuple[int, int] | None = None

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def send_head(self):
        self._rango = None
        ruta = self.translate_path(self.path)
        cabecera = self.headers.get("Range")
        if not cabecera or not os.path.isfile(ruta):
            return super().send_head()
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", cabecera.strip())
        tam = os.path.getsize(ruta)
        if not m or (m.group(1) == "" and m.group(2) == ""):
            return super().send_head()
        if m.group(1) == "":                     # "bytes=-N": los últimos N bytes
            inicio, fin = max(0, tam - int(m.group(2))), tam - 1
        else:
            inicio = int(m.group(1))
            fin = min(int(m.group(2)), tam - 1) if m.group(2) else tam - 1
        if inicio >= tam or inicio > fin:
            self.send_error(416, "Rango no válido")
            return None
        f = open(ruta, "rb")  # lo cierra SimpleHTTPRequestHandler
        f.seek(inicio)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(ruta))
        self.send_header("Content-Range", f"bytes {inicio}-{fin}/{tam}")
        self.send_header("Content-Length", str(fin - inicio + 1))
        self.end_headers()
        self._rango = (inicio, fin)
        return f

    def copyfile(self, origen, destino):
        if self._rango is None:
            return super().copyfile(origen, destino)
        quedan = self._rango[1] - self._rango[0] + 1
        try:
            while quedan > 0:
                trozo = origen.read(min(256 * 1024, quedan))
                if not trozo:
                    break
                destino.write(trozo)
                quedan -= len(trozo)
        except (BrokenPipeError, ConnectionResetError):
            pass  # el navegador corta la descarga al saltar a otro punto del vídeo: es normal

    def log_message(self, *args):  # silencio: no llenamos la terminal con cada petición
        pass


def servir(puerto: int = 8765, con_recorrido: bool = True) -> int:
    from rich.console import Console

    consola = Console()
    construir(lambda m: consola.print(f"[dim]{m}[/]"), con_recorrido)
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", puerto), partial(_Manejador, directory=str(SALA)))
    consola.print(f"[bold #5FB4E0]❄ Sala de demo lista:[/] http://127.0.0.1:{puerto}/  "
                  "[dim](solo en esta máquina · Ctrl+C para parar)[/]", highlight=False)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        shutil.rmtree(SALA, ignore_errors=True)
        consola.print("[dim]Servidor parado y carpeta temporal borrada.[/]")
    return 0
