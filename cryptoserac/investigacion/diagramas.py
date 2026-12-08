"""Fase 1 · Diagramas "de pizarra" con Pillow: mapa, ranking, timeline, roadmap…

Cada función devuelve una imagen y acepta `n` = cuántos elementos enseñar.
Así el clip de vídeo REUTILIZA el mismo dibujo y lo va construyendo paso a
paso (el mindmap creciendo, el ranking fila a fila, la timeline día a día).

Las fuentes de texto (Noto Sans) no tienen emojis: los ✅🟡❌ se dibujan como
etiquetas de color con su palabra (HECHO / INTERPRETACIÓN / RUMOR), que además
se leen sin depender del color.
"""

from __future__ import annotations

import re
from datetime import date

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from cryptoserac.investigacion import datos

_EMOJI = re.compile("[☀-➿\U0001f300-\U0001faff️]")
COLOR_NIVEL = {"ok": b.OK, "aviso": b.AVISO, "roto": b.PELIGRO, "info": b.HIELO}
COLOR_SEMAFORO = {"verde": b.OK, "ambar": b.AVISO, "rojo": b.PELIGRO}
COLOR_ESTADO = {"hecho": b.OK, "interpretacion": b.AVISO, "rumor": b.PELIGRO}
ETIQUETA_ESTADO = {"hecho": "HECHO", "interpretacion": "INTERPRETACIÓN", "rumor": "RUMOR"}
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def _kit():
    from demo import kit

    return kit


def sin_emoji(texto: str) -> str:
    return _EMOJI.sub("", texto).strip()


def _f(tam: int, peso: str = "Regular"):
    return _kit().fuente(tam, peso)


def _lienzo(ancho: int, alto: int, fondo: str = b.NOCHE) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (ancho, alto), fondo)
    return img, ImageDraw.Draw(img)


def _cabecera(img: Image.Image, d: ImageDraw.ImageDraw, titulo: str, sub: str = "", x: int = 50, y: int = 36) -> None:
    logo = b.logo_imagen(72)
    img.paste(logo, (x, y), logo)
    d.text((x + 92, y + 40), titulo, font=_f(40, "Bold"), fill=b.NIEVE, anchor="ls")
    if sub:
        d.text((x + 92, y + 74), sub, font=_f(22), fill=b.ESCARCHA, anchor="ls")


def _envolver(texto: str, tam: int, ancho: float, peso: str = "Regular") -> list[str]:
    return _kit().envolver(texto, _f(tam, peso), ancho)


def _pastilla(d: ImageDraw.ImageDraw, x: float, y: float, texto: str, color: str, tam: int = 18,
              relleno: bool = True) -> float:
    """Etiqueta redondeada; devuelve su ancho."""
    f = _f(tam, "Bold")
    ancho = d.textlength(texto, font=f) + 24
    alto = tam + 14
    if relleno:
        d.rounded_rectangle((x, y, x + ancho, y + alto), radius=alto // 2, fill=color)
        d.text((x + 12, y + alto / 2), texto, font=f, fill=b.NOCHE, anchor="lm")
    else:
        d.rounded_rectangle((x, y, x + ancho, y + alto), radius=alto // 2, outline=color, width=2)
        d.text((x + 12, y + alto / 2), texto, font=f, fill=color, anchor="lm")
    return ancho


def _bezier(d: ImageDraw.ImageDraw, p0, p3, color: str, ancho: int = 3) -> None:
    """Curva suave (cúbica) entre dos puntos, horizontal en los extremos (estilo mindmap)."""
    (x0, y0), (x3, y3) = p0, p3
    mx = (x0 + x3) / 2
    p1, p2 = (mx, y0), (mx, y3)
    pts = []
    for i in range(41):
        t = i / 40
        u = 1 - t
        pts.append((u ** 3 * x0 + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * x3,
                    u ** 3 * y0 + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * y3))
    d.line(pts, fill=color, width=ancho, joint="curve")


def _leyenda(d: ImageDraw.ImageDraw, x: float, y: float, items: list[tuple[str, str]], tam: int = 20) -> None:
    for texto, color in items:
        d.ellipse((x, y - 8, x + 16, y + 8), fill=color)
        d.text((x + 24, y), texto, font=_f(tam), fill=b.ESCARCHA, anchor="lm")
        x += d.textlength(texto, font=_f(tam)) + 60


# ---------------------------------------------------------------------------
# 01 · Mapa de la criptografía (mindmap a dos lados)
# ---------------------------------------------------------------------------
IZQUIERDA = ("Clásica histórica", "Simétrica", "Asimétrica")
DERECHA = ("Hash", "MAC / AEAD", "Post-cuántica", "Cuántica")
MAPA_TAM = (2400, 1350)


def elementos_mapa() -> int:
    return 1 + len(datos.MAPA) + sum(len(h) for h in datos.MAPA.values())


def mapa(n: int | None = None) -> Image.Image:
    """Mindmap: raíz en el centro, ramas a los lados y hojas en columna con su color de estado."""
    W, H = MAPA_TAM
    img, d = _lienzo(W, H)
    total = elementos_mapa()
    n = total if n is None else n
    cx, cy = W // 2, H // 2 + 20
    visibles = 0

    def toca() -> bool:
        nonlocal visibles
        visibles += 1
        return visibles <= n

    # Raíz
    if toca():
        d.ellipse((cx - 170, cy - 74, cx + 170, cy + 74), fill=b.PROFUNDO, outline=b.HIELO, width=4)
        d.text((cx, cy), "Criptografía", font=_f(40, "Bold"), fill=b.NIEVE, anchor="mm")
    for lado, ramas in ((-1, IZQUIERDA), (1, DERECHA)):
        filas = sum(len(datos.MAPA[r]) for r in ramas) + len(ramas) - 1
        paso = min(74, (H - 220) / max(1, filas))
        y = cy - paso * (filas - 1) / 2
        for rama in ramas:
            hojas = datos.MAPA[rama]
            y_rama = y + paso * (len(hojas) - 1) / 2
            xr = cx + lado * 520
            if toca():
                _bezier(d, (cx + lado * 170, cy), (xr - lado * 150, y_rama), b.HIELO, 5)
                d.rounded_rectangle((xr - 150, y_rama - 34, xr + 150, y_rama + 34), radius=34, fill=b.ABISMO,
                                    outline=b.HIELO, width=3)
                d.text((xr, y_rama), rama, font=_f(28, "Bold"), fill=b.NIEVE, anchor="mm")
            for k, (hoja, nivel) in enumerate(hojas):
                yh = y + k * paso
                xh = cx + lado * 840
                if toca():
                    color = COLOR_NIVEL[nivel]
                    _bezier(d, (xr + lado * 150, y_rama), (xh, yh), b.mezcla(b.HIELO, b.NOCHE, 0.4), 2)
                    f = _f(25, "SemiBold")
                    ancho = d.textlength(hoja, font=f) + 46
                    x0 = xh if lado > 0 else xh - ancho
                    d.rounded_rectangle((x0, yh - 25, x0 + ancho, yh + 25), radius=25, fill=b.ABISMO, outline=color,
                                        width=2)
                    d.ellipse((x0 + 14, yh - 7, x0 + 28, yh + 7), fill=color)
                    d.text((x0 + 36, yh), hoja, font=f, fill=b.NIEVE, anchor="lm")
            y += paso * (len(hojas) + 1)
    d.text((50, 60), "Mapa de la criptografía", font=_f(40, "Bold"), fill=b.NIEVE, anchor="ls")
    _leyenda(d, 54, 100, [("seguro hoy", b.OK), ("vigilar / cae con Shor", b.AVISO), ("roto", b.PELIGRO),
                          ("otra cosa", b.HIELO)])
    return img


# ---------------------------------------------------------------------------
# 02 · Ranking semáforo
# ---------------------------------------------------------------------------
COLUMNAS = (("Algoritmo", 300), ("Tipo", 170), ("Clásica", 140), ("Cuántica", 250), ("Estado dic 2026", 330),
            ("Recomendación", 560))


def ranking(n: int | None = None) -> Image.Image:
    filas = datos.RANKING if n is None else datos.RANKING[:n]
    W = 100 + sum(a for _, a in COLUMNAS)
    alto_fila = 62
    H = 250 + alto_fila * len(datos.RANKING) + 90
    img, d = _lienzo(W, H)
    _cabecera(img, d, "Ranking de seguridad", "¿cuál aguanta? · estado a 7 de diciembre de 2026")
    y = 190
    x = 50
    d.rounded_rectangle((40, y - 10, W - 40, y + 46), radius=12, fill=b.ABISMO)
    for titulo, ancho in COLUMNAS:
        d.text((x + 50 if titulo == "Algoritmo" else x, y + 18), titulo, font=_f(22, "Bold"), fill=b.HIELO,
               anchor="lm")
        x += ancho
    y += 60
    for i, a in enumerate(filas):
        if i % 2:
            d.rectangle((40, y, W - 40, y + alto_fila), fill=b.mezcla(b.ABISMO, b.NOCHE, 0.5))
        yc = y + alto_fila / 2
        color = COLOR_SEMAFORO[a.semaforo]
        d.ellipse((58, yc - 13, 84, yc + 13), fill=color)
        cuant = "0 · Shor" if a.bits_cuantico == 0 else (
            f"{a.bits_cuantico} · Grover" if a.ataque_cuantico == "Grover" else f"{a.bits_cuantico} · sin atajo")
        celdas = (a.nombre, a.tipo, f"{a.bits_clasico} bits", cuant, sin_emoji(a.estado), a.recomendacion)
        x = 50
        for (titulo, ancho), texto in zip(COLUMNAS, celdas, strict=True):
            peso = "Bold" if titulo == "Algoritmo" else "Regular"
            col = b.PELIGRO if titulo == "Cuántica" and a.bits_cuantico == 0 else (
                b.NIEVE if titulo in ("Algoritmo", "Recomendación") else b.ESCARCHA)
            d.text((x + 50 if titulo == "Algoritmo" else x, yc), texto, font=_f(22, peso), fill=col, anchor="lm")
            x += ancho
        y += alto_fila
    _leyenda(d, 54, H - 50, [("seguro", b.OK), ("vigilar / puente", b.AVISO), ("sustituir ya", b.PELIGRO)])
    d.text((W - 50, H - 50), "bits cuánticos con Grover sin límites prácticos (pesimista)", font=_f(19),
           fill=b.mezcla(b.ESCARCHA, b.NOCHE, 0.3), anchor="rm")
    return img


# ---------------------------------------------------------------------------
# 04 · Timeline de diciembre de 2026
# ---------------------------------------------------------------------------
def _fecha(f: date) -> str:
    return f"{f.day} {MESES[f.month - 1]}"


def timeline(n: int | None = None) -> Image.Image:
    eventos = datos.EVENTOS
    n = len(eventos) if n is None else n
    dias = sorted({e.fecha for e in eventos})
    W, H = 2600, 1250
    img, d = _lienzo(W, H)
    _cabecera(img, d, "Diciembre de 2026: la criptografía tembló",
              "separo hecho, interpretación y rumor · cada punto con su fuente en sources.md")
    x0, x1 = 60, W - 60
    col = (x1 - x0) / len(dias)
    y_eje = 230
    d.line((x0, y_eje, x1, y_eje), fill=b.GRIETA, width=4)
    mostrados = 0
    for k, dia in enumerate(dias):
        xc = x0 + col * k
        delDia = [e for e in eventos if e.fecha == dia]
        if mostrados >= n:
            break
        d.ellipse((xc + col / 2 - 12, y_eje - 12, xc + col / 2 + 12, y_eje + 12), fill=b.HIELO)
        d.text((xc + col / 2, y_eje - 30), _fecha(dia), font=_f(28, "Bold"), fill=b.NIEVE, anchor="ms")
        y = y_eje + 40
        for e in delDia:
            if mostrados >= n:
                break
            mostrados += 1
            color = COLOR_ESTADO[e.estado]
            lineas = _envolver(e.corto, 21, col - 54, "SemiBold")
            alto = 62 + 28 * len(lineas)
            d.rounded_rectangle((xc + 10, y, xc + col - 10, y + alto), radius=14, fill=b.ABISMO,
                                outline=b.mezcla(color, b.ABISMO, 0.4), width=2)
            d.rectangle((xc + 10, y + 14, xc + 16, y + alto - 14), fill=color)
            _pastilla(d, xc + 28, y + 12, ETIQUETA_ESTADO[e.estado], color, 15)
            for j, ln in enumerate(lineas):
                d.text((xc + 28, y + 64 + 28 * j), ln, font=_f(21, "SemiBold"), fill=b.NIEVE, anchor="ls")
            y += alto + 14
    _leyenda(d, 64, H - 46, [("HECHO: fuente primaria o varias fuentes", b.OK),
                             ("INTERPRETACIÓN: lectura de un experto", b.AVISO),
                             ("RUMOR: sin evidencia", b.PELIGRO)])
    return img


# ---------------------------------------------------------------------------
# 04 · Qué está afectado y qué no
# ---------------------------------------------------------------------------
def afectado() -> Image.Image:
    W, H = 2200, 560
    img, d = _lienzo(W, H)
    _cabecera(img, d, "¿Qué está afectado y qué no?", "a 7 de diciembre de 2026 · ningún algoritmo roto en público")
    colores = (b.HIELO, b.AVISO, b.OK, b.OK)
    ancho = (W - 100 - 3 * 30) / 4
    for k, ((grupo, algs, expl, fuentes), color) in enumerate(zip(datos.AFECTADO, colores, strict=True)):
        x = 50 + k * (ancho + 30)
        d.rounded_rectangle((x, 180, x + ancho, H - 60), radius=22, fill=b.ABISMO, outline=color, width=3)
        _pastilla(d, x + 26, 204, grupo.upper(), color, 18)
        y = 300
        for ln in _envolver(algs, 34, ancho - 52, "Bold"):
            d.text((x + 26, y), ln, font=_f(34, "Bold"), fill=b.NIEVE, anchor="ls")
            y += 46
        y += 20
        for ln in _envolver(expl, 24, ancho - 52):
            d.text((x + 26, y), ln, font=_f(24), fill=b.ESCARCHA, anchor="ls")
            y += 34
        orgs = sorted({datos.FUENTES[f].org.split(" (")[0] for f in fuentes})
        d.text((x + 26, H - 90), "fuente: " + ", ".join(orgs), font=_f(18), fill=b.mezcla(b.ESCARCHA, b.ABISMO, 0.3),
               anchor="ls")
    return img


# ---------------------------------------------------------------------------
# 03 · HNDL: grabo hoy, descifro el Q-Day
# ---------------------------------------------------------------------------
def hndl() -> Image.Image:
    W, H = 2200, 650
    img, d = _lienzo(W, H)
    _cabecera(img, d, "Harvest Now, Decrypt Later", "el atacante no necesita el ordenador cuántico HOY")
    x0, x1, y = 120, W - 120, 420
    años = (2026, 2045)

    def xa(año: float) -> float:
        return x0 + (año - años[0]) / (años[1] - años[0]) * (x1 - x0)

    d.rectangle((xa(2030), y - 150, xa(2040), y + 150), fill=b.mezcla(b.PELIGRO, b.NOCHE, 0.85))
    d.text((xa(2035), y - 160), "Q-Day: ¿en los 2030?", font=_f(26, "Bold"), fill=b.PELIGRO, anchor="ms")
    d.line((x0, y, x1, y), fill=b.GRIETA, width=6)
    for a in range(años[0], años[1] + 1):
        alto = 16 if a % 5 == 0 else 8
        d.line((xa(a), y - alto, xa(a), y + alto), fill=b.ESCARCHA, width=2)
        if a % 5 == 1 or a == años[0]:
            d.text((xa(a), y + 46), str(a), font=_f(22), fill=b.ESCARCHA, anchor="ms")
    # 1) grabo
    d.ellipse((xa(2026) - 22, y - 22, xa(2026) + 22, y + 22), fill=b.SERIES[0])
    d.text((xa(2026), y - 110), "1 · grabo el tráfico", font=_f(26, "Bold"), fill=b.NIEVE, anchor="ls")
    d.text((xa(2026), y - 76), "cifrado (no lo leo)", font=_f(22), fill=b.ESCARCHA, anchor="ls")
    # vida del dato
    d.rounded_rectangle((xa(2026), y + 80, xa(2041), y + 112), radius=16, fill=b.SERIES[0])
    d.text((xa(2026) + 16, y + 140), "el dato sigue siendo valioso 15 años (historial médico, secretos…)",
           font=_f(22), fill=b.NIEVE, anchor="ls")
    # 2) descifro
    d.ellipse((xa(2034) - 22, y - 22, xa(2034) + 22, y + 22), fill=b.SERIES[1])
    d.text((xa(2034) + 34, y - 110), "2 · descifro con Shor", font=_f(26, "Bold"), fill=b.NIEVE, anchor="ls")
    d.text((xa(2034) + 34, y - 76), "solo lo clásico (RSA/ECC)", font=_f(22), fill=b.ESCARCHA, anchor="ls")
    _pastilla(d, xa(2041) + 20, y + 72, "CLÁSICO: LEÍDO", b.PELIGRO, 20)
    _pastilla(d, xa(2041) + 20, y + 120, "HÍBRIDO: A SALVO", b.OK, 20)
    return img


# ---------------------------------------------------------------------------
# 05 · Roadmap: ahora vs Q-Day + checklist imprimible
# ---------------------------------------------------------------------------
def roadmap() -> Image.Image:
    W, H = 2200, 900
    img, d = _lienzo(W, H)
    _cabecera(img, d, "Qué hago ahora y qué haré el Q-Day", "roadmap de un blue team · diciembre de 2026")
    cols = (("AHORA · 2026-2027", datos.AHORA, b.SERIES[0]), ("CUANDO LLEGUE EL Q-DAY", datos.QDAY, b.SERIES[1]))
    ancho = (W - 100 - 140) / 2
    for k, (titulo, items, color) in enumerate(cols):
        x = 50 + k * (ancho + 140)
        d.rounded_rectangle((x, 180, x + ancho, H - 50), radius=24, fill=b.ABISMO, outline=color, width=3)
        d.text((x + 34, 236), titulo, font=_f(32, "Bold"), fill=b.NIEVE, anchor="ls")
        y = 290
        for i, item in enumerate(items, 1):
            d.ellipse((x + 34, y, x + 78, y + 44), fill=color)
            d.text((x + 56, y + 22), str(i), font=_f(22, "Bold"), fill=b.NOCHE, anchor="mm")
            d.text((x + 98, y + 22), item, font=_f(27), fill=b.NIEVE, anchor="lm")
            y += 70
    xm = 50 + ancho + 70
    d.line((xm - 44, H / 2 + 40, xm + 30, H / 2 + 40), fill=b.HIELO, width=6)
    d.polygon([(xm + 44, H / 2 + 40), (xm + 22, H / 2 + 24), (xm + 22, H / 2 + 56)], fill=b.HIELO)
    return img


def checklist() -> Image.Image:
    """Versión IMPRIMIBLE: fondo blanco, tinta oscura y casillas para marcar a boli (A4 a 150 ppp)."""
    W, H = 1240, 1754
    img, d = _lienzo(W, H, "#FFFFFF")
    tinta, suave = "#0B1F2E", "#4A6378"
    logo = b.logo_imagen(90)
    img.paste(logo, (80, 70), logo)
    d.text((190, 118), "Checklist blue team", font=_f(46, "Bold"), fill=tinta, anchor="ls")
    d.text((190, 156), "migración post-cuántica · versión 7/12/2026", font=_f(24), fill=suave, anchor="ls")
    y = 240
    grupo_anterior = None
    for grupo, item in datos.CHECKLIST:
        if grupo != grupo_anterior:
            y += 18
            d.text((80, y + 20), grupo.upper(), font=_f(22, "Bold"), fill=b.PROFUNDO, anchor="ls")
            y += 40
            grupo_anterior = grupo
        d.rounded_rectangle((90, y, 124, y + 34), radius=6, outline=tinta, width=3)
        lineas = _envolver(item, 27, W - 250)
        for j, ln in enumerate(lineas):
            d.text((150, y + 26 + j * 36), ln, font=_f(27), fill=tinta, anchor="ls")
        y += 36 * len(lineas) + 26
    d.line((80, H - 110, W - 80, H - 110), fill="#C9D6E0", width=2)
    d.text((80, H - 70), "CryptoSerac · research/05_roadmap_ahora_vs_qday.md · proyecto educativo", font=_f(20),
           fill=suave, anchor="ls")
    return img


# ---------------------------------------------------------------------------
# 06 · El dilema de publicar (o no) los hallazgos
# ---------------------------------------------------------------------------
def dilema() -> Image.Image:
    W, H = 1800, 1000
    img, d = _lienzo(W, H)
    _cabecera(img, d, "El dilema: ¿publicar los hallazgos?", "OpenAI y Anthropic eligieron NO publicar los métodos")
    filas = ("PUBLICAR", "NO PUBLICAR")
    cols = ("para los DEFENSORES", "para los ATACANTES")
    celdas = (("saben qué parchear y qué priorizar", b.OK), ("tienen la receta del ataque", b.PELIGRO),
              ("migran a ciegas (lo que pasa hoy)", b.AVISO), ("otro laboratorio o Estado puede descubrirlo igual",
                                                               b.AVISO))
    x0, y0, cw, ch = 380, 260, 680, 300
    for j, c in enumerate(cols):
        d.text((x0 + j * (cw + 20) + cw / 2, y0 - 24), c, font=_f(28, "Bold"), fill=b.HIELO, anchor="ms")
    for i, f in enumerate(filas):
        d.text((x0 - 30, y0 + i * (ch + 20) + ch / 2), f, font=_f(30, "Bold"), fill=b.NIEVE, anchor="rm")
        for j in range(2):
            texto, color = celdas[i * 2 + j]
            x, y = x0 + j * (cw + 20), y0 + i * (ch + 20)
            d.rounded_rectangle((x, y, x + cw, y + ch), radius=22, fill=b.ABISMO, outline=color, width=3)
            for k, ln in enumerate(_envolver(texto, 32, cw - 80, "SemiBold")):
                d.text((x + cw / 2, y + ch / 2 - 20 + k * 44), ln, font=_f(32, "SemiBold"), fill=b.NIEVE,
                       anchor="mm")
    return img
