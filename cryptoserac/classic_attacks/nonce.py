"""Reutilizar el nonce en AES-GCM: el error que convierte AES en un "XOR con trampa".

AES-GCM funciona como un cifrado de flujo: genera una secuencia pseudoaleatoria
(keystream) a partir de la clave y el nonce, y la combina con el mensaje con
XOR (⊕):    C = P ⊕ keystream(clave, nonce)

Si usamos el MISMO nonce para dos mensajes, el keystream es el mismo y se anula:
    C1 ⊕ C2 = (P1 ⊕ K) ⊕ (P2 ⊕ K) = P1 ⊕ P2
  Intuición: el atacante, sin saber la clave, obtiene la "mezcla" de los dos
  mensajes en claro. Si conoce (o adivina) uno, saca el otro entero:
    P2 = C1 ⊕ C2 ⊕ P1
Y no solo eso: con dos mensajes bajo el mismo nonce se puede recuperar la
clave de autenticación de GCM y falsificar mensajes (el "forbidden attack" de
Joux). Por eso el nonce ("number used ONCE") jamás debe repetirse con la misma clave.
"""

from __future__ import annotations

import os

# Mensaje "conocido": un formato predecible (cabeceras, plantillas, avisos públicos...).
P1 = b"AVISO: copia de seguridad completada correctamente en el servidor 03"
# Mensaje secreto que el atacante quiere leer.
P2 = b"Clave del servidor de backups: Hielo-Serac-2026!  No la compartas.  "


def xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b, strict=False))


def cifrar(clave: bytes, nonce: bytes, mensaje: bytes) -> bytes:
    """AES-GCM; devolvemos el ciphertext sin la etiqueta (los 16 bytes finales)."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    return AESGCM(clave).encrypt(nonce, mensaje, None)[:-16]


def demo(p1: bytes = P1, p2: bytes = P2, clave: bytes | None = None, nonce: bytes | None = None) -> dict:
    clave = clave or os.urandom(32)
    nonce = nonce or os.urandom(12)
    c1 = cifrar(clave, nonce, p1)
    c2 = cifrar(clave, nonce, p2)          # ← EL ERROR: mismo nonce
    xor_c = xor(c1, c2)
    recuperado = xor(xor_c, p1)            # el atacante solo usa C1, C2 y P1 (conocido)
    # Lo correcto: un nonce nuevo para cada mensaje. Entonces C1 ⊕ C2 es ruido.
    c2_bien = cifrar(clave, os.urandom(12), p2)
    return {
        "p1": p1, "p2": p2, "c1": c1, "c2": c2, "xor_c": xor_c, "xor_p": xor(p1, p2),
        "recuperado": recuperado, "ok": recuperado == p2[: len(recuperado)] and xor_c == xor(p1, p2),
        "xor_con_nonce_nuevo": xor(c1, c2_bien),
    }
