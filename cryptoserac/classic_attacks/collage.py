"""Fase 4 · Collage "4 formas de romper criptografía mal usada".

Las cuatro son ERRORES DE USO, no roturas del algoritmo: clave pequeña, curva pequeña, modo ECB y
nonce repetido. (Shor es otra cosa: rompe RSA y ECC bien usados; va aparte, en su propia imagen.)
Cada viñeta es una imagen REAL de la fase (demo/assets/fase4_*.png), no un dibujo hecho a mano.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b

W, H = 2400, 1500
CABECERA = 150
HUECO = 30


def _encajar(img: Image.Image, ancho: int, alto: int) -> Image.Image:
    k = min(ancho / img.width, alto / img.height)
    return img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)


def triptico_ecb(carpeta: Path) -> Image.Image:
    """original | AES-ECB | AES-GCM, con su etiqueta debajo."""
    from demo import kit

    imgs = [Image.open(carpeta / f"fase4_ecb_{n}.png").convert("RGB") for n in ("original", "ecb", "gcm")]
    lado, hueco, alto_txt = imgs[0].width, 24, 60
    lienzo = Image.new("RGB", (3 * lado + 2 * hueco, lado + alto_txt), b.ABISMO)
    d = ImageDraw.Draw(lienzo)
    for i, (img, et) in enumerate(zip(imgs, ("original", "AES-ECB: se ve", "AES-GCM: ruido"), strict=True)):
        x = i * (lado + hueco)
        lienzo.paste(img, (x, 0))
        d.text((x + lado / 2, lado + 34), et, font=kit.fuente(30, "SemiBold"), fill=b.NIEVE, anchor="mm")
    return lienzo


def construir(carpeta: Path, nonce: Image.Image, ruta: Path) -> Path:
    """`nonce` es el último fotograma de la parte del nonce del clip (mismo dibujo, sin duplicar código)."""
    from demo import kit

    vinetas = (
        ("1", "Clave demasiado pequeña", "RSA de 128 bits: Pollard rho la factoriza en minutos",
         Image.open(carpeta / "fase4_rsa.png").convert("RGB")),
        ("2", "Curva demasiado pequeña", "ECC de 40 bits: baby-step giant-step en segundos",
         Image.open(carpeta / "fase4_ecc.png").convert("RGB")),
        ("3", "Modo de cifrado inseguro", "AES-ECB: bloque igual, cifrado igual, y la imagen se ve",
         triptico_ecb(carpeta)),
        ("4", "Nonce repetido", "AES-GCM con el mismo nonce: leo el mensaje sin la clave", nonce),
    )
    lienzo = Image.new("RGB", (W, H), b.NOCHE)
    d = ImageDraw.Draw(lienzo)
    logo = b.logo_imagen(84)
    lienzo.paste(logo, (50, 34), logo)
    d.text((156, 78), "4 formas de romper criptografía mal usada", font=kit.fuente(48, "Bold"), fill=b.NIEVE,
           anchor="ls")
    d.text((156, 120), "ninguna rompe el algoritmo: rompen cómo se usa · todo medido en este laboratorio",
           font=kit.fuente(26), fill=b.ESCARCHA, anchor="ls")
    cw = (W - 3 * HUECO) // 2
    ch = (H - CABECERA - 3 * HUECO) // 2
    for k, (num, titulo, leccion, img) in enumerate(vinetas):
        x = HUECO + (k % 2) * (cw + HUECO)
        y = CABECERA + HUECO + (k // 2) * (ch + HUECO)
        kit.caja(d, (x, y, x + cw, y + ch), fondo=b.ABISMO, borde=b.GRIETA)
        d.ellipse((x + 24, y + 22, x + 76, y + 74), fill=b.SERIES[1])
        d.text((x + 50, y + 48), num, font=kit.fuente(30, "Bold"), fill=b.NOCHE, anchor="mm")
        d.text((x + 96, y + 48), titulo, font=kit.fuente(34, "Bold"), fill=b.NIEVE, anchor="lm")
        d.text((x + 30, y + ch - 30), leccion, font=kit.fuente(24), fill=b.ESCARCHA, anchor="ls")
        hueco_img = _encajar(img, cw - 60, ch - 160)
        lienzo.paste(hueco_img, (x + (cw - hueco_img.width) // 2, y + 92 + (ch - 160 - hueco_img.height) // 2))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lienzo.save(ruta, optimize=True)
    return ruta
