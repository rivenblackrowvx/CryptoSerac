"""Fase 10 · "CryptoSerac en una imagen": las 11 fases como iconos conectados (para el README).

Las fases van en serpiente (0 → 5 arriba, 6 → 10 abajo, de derecha a izquierda) para que el recorrido se lea
como un camino. Cada nodo lleva UN dato, sacado de los JSON reales de demo/assets/ (si falta, se queda sin dato).
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from demo import kit

SALIDA = kit.RAIZ / "demo" / "infografia.png"
W, H = 2300, 1000
MARGEN_IZQ, MARGEN_DER = 200, 300  # a la derecha cabe el codo que baja de fila


def _leer(n: int) -> dict:
    ruta = kit.ASSETS / f"fase{n}.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def _es(x: float, dec: int = 1) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def nodos() -> list[tuple[int, str, str, str]]:
    """(fase, icono, nombre, dato). El dato es lo que demuestra la fase, en una línea."""
    f2, f3, f4, f5, f7, f8 = _leer(2), _leer(3), _leer(4), _leer(5), _leer(7), _leer(8)
    dato = {}
    if f2:
        dato[2] = f"NTT ×{f2['mlkem']['aceleracion']:.0f} más rápida"
    if f3:
        a = f3["acvp"].get("resumen", {})
        dato[3] = f"{sum(v['ok'] for v in a.values())}/{sum(v['total'] for v in a.values())} vectores NIST"
    if f4:
        mayor = max(f4["rsa"], key=lambda x: x["bits"])
        dato[4] = f"RSA-{mayor['bits']} en {_es(mayor['segundos'] / 60)} min"
    if f5:
        at = next(iter(f5["ataque"].values()))
        dato[5] = f"clave {at['aciertos']}/{at['total']} por tiempo"
    if f7:
        filas = [f for e in f7["escenarios"] for f in e["filas"]]
        dato[7] = f"{sum(f['como_esperabamos'] for f in filas)}/{len(filas)} propiedades"
    if f8:
        r = f8["mejora"]["rojos"]
        dato[8] = f"rojos: de {r[0]} a {r[1]}"
    return [
        (0, "🖥", "Entorno", "bare metal · < 20 GB"),
        (1, "🔎", "Investigación", "hecho · interpretación · rumor"),
        (2, "🧮", "Matemáticas", dato.get(2, "Z_q · NTT · LWE")),
        (3, "🔐", "ML-KEM", dato.get(3, "FIPS 203 desde cero")),
        (4, "🔨", "Por qué migrar", dato.get(4, "RSA · Shor · ECB")),
        (5, "⏱", "Canal lateral", dato.get(5, "estilo KyberSlash")),
        (6, "🤝", "Híbrido + Q-Day", "clásico 🔓 · híbrido 🔒"),
        (7, "📐", "ProVerif", dato.get(7, "verificación formal")),
        (8, "🛡", "Inventario CBOM", dato.get(8, "mis servidores")),
        (9, "📊", "Benchmarks", "C vs C: cuesta bytes"),
        (10, "🎬", "Vídeo + cierre", "revisión antes de publicar"),
    ]


def posiciones() -> dict[int, tuple[float, float]]:
    """Centro de cada nodo: fila de arriba 0-5 (izq → der), fila de abajo 6-10 (der → izq)."""
    paso = (W - MARGEN_IZQ - MARGEN_DER) / 5
    pos = {n: (MARGEN_IZQ + n * paso, 360) for n in range(6)}
    paso_abajo = (W - MARGEN_IZQ - MARGEN_DER) / 4  # 5 nodos abajo ocupan el mismo ancho que los 6 de arriba
    pos.update({n: (MARGEN_IZQ + (10 - n) * paso_abajo, 740) for n in range(6, 11)})
    return pos


def _flecha(d: ImageDraw.ImageDraw, a: tuple[float, float], z: tuple[float, float], r: float) -> None:
    """Flecha de borde a borde de dos círculos de radio r."""
    (x0, y0), (x1, y1) = a, z
    dist = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    ux, uy = (x1 - x0) / dist, (y1 - y0) / dist
    p0, p1 = (x0 + ux * (r + 10), y0 + uy * (r + 10)), (x1 - ux * (r + 14), y1 - uy * (r + 14))
    d.line((p0, p1), fill=b.GRIETA, width=6)
    # punta: triángulo perpendicular a la dirección
    px, py = -uy, ux
    d.polygon([(p1[0] + ux * 10, p1[1] + uy * 10), (p1[0] - ux * 14 + px * 13, p1[1] - uy * 14 + py * 13),
               (p1[0] - ux * 14 - px * 13, p1[1] - uy * 14 - py * 13)], fill=b.GRIETA)


def dibujar() -> Image.Image:
    img = Image.new("RGB", (W, H), b.NOCHE)
    d = ImageDraw.Draw(img)
    logo = b.logo_imagen(90)
    img.paste(logo, (70, 40), logo)
    d.text((180, 62), "CryptoSerac en una imagen", font=kit.fuente(56, "Bold"), fill=b.NIEVE)
    d.text((182, 132), "11 fases · de las matemáticas a mis servidores · cada dato medido en mi máquina",
           font=kit.fuente(30), fill=b.ESCARCHA)
    pos, r = posiciones(), 78
    for n in range(10):
        if n == 5:  # el salto de fila: codo por la derecha para no tapar los textos
            (x5, y5), (_, y6) = pos[5], pos[6]
            borde = x5 + r + 100
            d.line(((x5 + r + 10, y5), (borde, y5), (borde, y6)), fill=b.GRIETA, width=6, joint="curve")
            _flecha(d, (borde + r, y6), pos[6], r)
        else:
            _flecha(d, pos[n], pos[n + 1], r)
    for n, icono, nombre, dato in nodos():
        x, y = pos[n]
        destacada = n in (5, 6, 8)  # las tres que más enseñan (ataque, Q-Day, defensa)
        d.ellipse((x - r, y - r, x + r, y + r), fill=b.ABISMO, outline=b.HIELO if destacada else b.GRIETA, width=5)
        ancho = d.textlength(icono, font=kit._emoji_font(64)) if kit._emoji_font(64) else 0
        kit.emoji(d, (x - ancho / 2, y - 40), icono, 64, b.HIELO)
        d.text((x, y - r - 26), f"Fase {n}", font=kit.fuente(26, "SemiBold"), fill=b.ESCARCHA, anchor="mm")
        d.text((x, y + r + 34), nombre, font=kit.fuente(32, "Bold"), fill=b.NIEVE, anchor="mm")
        if "🔓" not in dato:
            d.text((x, y + r + 76), dato, font=kit.fuente(25), fill=b.ESCARCHA, anchor="mm")
        else:  # "clásico 🔓 · híbrido 🔒": los candados, con la fuente de emoji y su color de semáforo
            f = kit.fuente(25)
            t1, t2 = "clásico ", " · híbrido "
            em = kit._emoji_font(26)
            total = d.textlength(t1, font=f) + d.textlength(t2, font=f) + 2 * (d.textlength("🔓", font=em) if em else 0)
            cx = x - total / 2
            yy = y + r + 76
            d.text((cx, yy), t1, font=f, fill=b.ESCARCHA, anchor="lm")
            cx += d.textlength(t1, font=f)
            cx += kit.emoji(d, (cx, yy - 16), "🔓", 26, b.PELIGRO)
            d.text((cx, yy), t2, font=f, fill=b.ESCARCHA, anchor="lm")
            cx += d.textlength(t2, font=f)
            kit.emoji(d, (cx, yy - 16), "🔒", 26, b.OK)
    return img


def generar(salida: Path | None = None) -> Path:
    salida = salida or SALIDA
    dibujar().save(salida, optimize=True)
    return salida


if __name__ == "__main__":
    print(generar())
