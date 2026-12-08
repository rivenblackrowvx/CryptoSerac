"""El "pingüino ECB" con una imagen nuestra: por qué AES-ECB no esconde nada.

ECB (Electronic Codebook) cifra cada bloque de 16 bytes por separado y con la
misma clave. Problema: dos bloques iguales dan SIEMPRE el mismo cifrado. En una
imagen con zonas de color liso, los bloques se repiten muchísimo y la forma se
sigue viendo después de cifrar, aunque AES en sí sea perfectamente seguro.
  Intuición: es como traducir un texto palabra por palabra con un
  diccionario secreto. No sabes qué significa "xq7", pero si aparece 40 veces
  en el mismo sitio, intuyes el dibujo.

Los modos correctos (CTR, GCM) mezclan un contador/nonce en cada bloque: el
mismo contenido da cifrados distintos y la imagen se convierte en ruido.

Detección (truco de blue team): contar bloques de 16 bytes repetidos en un
ciphertext. Con un modo bueno, casi nunca se repite ninguno.
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw

from cryptoserac import branding as b

TAM = (480, 480)


def imagen_original(tam: tuple[int, int] = TAM) -> Image.Image:
    """Nuestra imagen 'pingüino': el logo de CryptoSerac sobre fondo liso + texto grande."""
    img = Image.new("RGB", tam, b.NIEVE)
    logo = b.logo_imagen(int(tam[0] * 0.62))
    img.paste(logo, ((tam[0] - logo.width) // 2, int(tam[1] * 0.04)), logo)
    d = ImageDraw.Draw(img)
    try:
        from demo.kit import fuente

        f = fuente(int(tam[0] * 0.13), "Bold")
    except Exception:  # noqa: BLE001 - sin el kit (o sin fuentes) usamos la de Pillow
        from PIL import ImageFont

        f = ImageFont.load_default(int(tam[0] * 0.13))
    d.text((tam[0] / 2, tam[1] * 0.86), "SERAC", font=f, fill=b.NOCHE, anchor="mm")
    return img


def _a_bytes(img: Image.Image) -> bytes:
    # RGBA = 4 bytes por píxel: un bloque de AES (16 bytes) son exactamente 4 píxeles.
    return img.convert("RGBA").tobytes()


def _de_bytes(datos: bytes, tam: tuple[int, int]) -> Image.Image:
    return Image.frombytes("RGBA", tam, datos[: tam[0] * tam[1] * 4]).convert("RGB")


def cifrar_ecb(datos: bytes, clave: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    if len(datos) % 16:
        raise ValueError("ECB necesita un múltiplo de 16 bytes (aquí no usamos padding)")
    enc = Cipher(algorithms.AES(clave), modes.ECB()).encryptor()  # ¡NO hagas esto en real!
    return enc.update(datos) + enc.finalize()


def cifrar_gcm(datos: bytes, clave: bytes, nonce: bytes) -> bytes:
    """AES-GCM (el modo bueno). Devolvemos solo el ciphertext, sin la etiqueta de 16 bytes."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    return AESGCM(clave).encrypt(nonce, datos, None)[:-16]


def bloques_repetidos(datos: bytes) -> float:
    """Fracción de bloques de 16 bytes que son copia de otro anterior (0 = ninguno)."""
    bloques = [datos[i:i + 16] for i in range(0, len(datos) - len(datos) % 16, 16)]
    return 1 - len(set(bloques)) / len(bloques) if bloques else 0.0


def demo(clave: bytes | None = None, nonce: bytes | None = None) -> dict:
    """Original, AES-ECB y AES-GCM de la misma imagen con la misma clave."""
    clave = clave or os.urandom(16)
    nonce = nonce or os.urandom(12)
    original = imagen_original()
    datos = _a_bytes(original)
    ecb = cifrar_ecb(datos, clave)
    gcm = cifrar_gcm(datos, clave, nonce)
    return {
        "original": original, "ecb": _de_bytes(ecb, original.size), "gcm": _de_bytes(gcm, original.size),
        "repetidos_original": bloques_repetidos(datos),
        "repetidos_ecb": bloques_repetidos(ecb), "repetidos_gcm": bloques_repetidos(gcm),
        "bloques": len(datos) // 16,
    }
