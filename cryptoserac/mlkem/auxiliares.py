"""Funciones auxiliares de ML-KEM (FIPS 203, secciones 4.1 y 4.2; Algoritmos 3 a 8).

Aquí están las piezas "de fontanería": funciones hash, conversión entre bits y
bytes, codificación de polinomios, compresión y los dos muestreadores
(uniforme y binomial centrado). Seguimos los nombres del estándar para que se
pueda leer este código con el PDF de FIPS 203 al lado.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from cryptoserac.math.zq import Q

# ---------------------------------------------------------------------------
# Funciones hash (sección 4.1). Todas son de la familia SHA-3 / Keccak.
# ---------------------------------------------------------------------------


def H(s: bytes) -> bytes:
    """H = SHA3-256: resume la clave pública (se guarda dentro de dk)."""
    return hashlib.sha3_256(s).digest()


def J(s: bytes) -> bytes:
    """J = SHAKE256 con 32 bytes de salida: genera la clave de RECHAZO implícito."""
    return hashlib.shake_256(s).digest(32)


def G(c: bytes) -> tuple[bytes, bytes]:
    """G = SHA3-512 partido en dos mitades de 32 bytes."""
    h = hashlib.sha3_512(c).digest()
    return h[:32], h[32:]


def PRF(eta: int, s: bytes, b: int) -> bytes:
    """PRF_η(s, b) = SHAKE256(s ‖ b) con 64·η bytes: semilla del ruido binomial."""
    return hashlib.shake_256(s + bytes([b])).digest(64 * eta)


class XOF:
    """SHAKE128 con "exprimido" incremental (Absorb una vez, Squeeze muchas).

    hashlib no deja pedir bytes poco a poco, pero SHAKE tiene una propiedad
    que nos salva: pedir más salida NO cambia los primeros bytes (la salida
    larga empieza por la corta). Así que, si nos quedamos sin bytes,
    recalculamos con el doble de longitud y seguimos donde íbamos.
    """

    def __init__(self, entrada: bytes, bloque: int = 504) -> None:
        self._h = hashlib.shake_128(entrada)
        self._buf = self._h.digest(bloque)  # 504 = 3 bloques de 168: casi siempre sobra
        self._pos = 0

    def squeeze(self, n: int) -> bytes:
        while self._pos + n > len(self._buf):
            self._buf = self._h.digest(2 * len(self._buf))
        trozo = self._buf[self._pos:self._pos + n]
        self._pos += n
        return trozo


# ---------------------------------------------------------------------------
# Bits y bytes (Algoritmos 3 y 4). Orden "little-endian" dentro de cada byte:
# el bit 0 del array es el bit menos significativo del primer byte.
# ---------------------------------------------------------------------------


def bits_to_bytes(b: Sequence[int]) -> bytes:
    """Algoritmo 3: BitsToBytes."""
    if len(b) % 8:
        raise ValueError("la longitud en bits debe ser múltiplo de 8")
    salida = bytearray(len(b) // 8)
    for i, bit in enumerate(b):
        salida[i // 8] |= bit << (i % 8)
    return bytes(salida)


def bytes_to_bits(B: bytes) -> list[int]:
    """Algoritmo 4: BytesToBits."""
    return [(byte >> j) & 1 for byte in B for j in range(8)]


# ---------------------------------------------------------------------------
# Codificación de polinomios (Algoritmos 5 y 6)
# ---------------------------------------------------------------------------


def byte_encode(F: Sequence[int], d: int) -> bytes:
    """Algoritmo 5: ByteEncode_d. Cada coeficiente ocupa d bits (d = 12 guarda valores de Z_q).

    Equivale al algoritmo bit a bit del estándar, pero lo hacemos con un
    entero grande: metemos cada coeficiente d bits más a la izquierda y al
    final lo pasamos a bytes en little-endian. Mismo resultado, mucho más rápido.
    """
    if not 1 <= d <= 12:
        raise ValueError("d debe estar entre 1 y 12")
    m = Q if d == 12 else 1 << d
    acumulado = 0
    for i, a in enumerate(F):
        if not 0 <= a < m:
            raise ValueError(f"coeficiente {a} fuera de rango para d = {d}")
        acumulado |= a << (i * d)
    return acumulado.to_bytes(32 * d, "little")


def byte_decode(B: bytes, d: int) -> list[int]:
    """Algoritmo 6: ByteDecode_d. Con d = 12 reduce módulo q (por eso existe la 'comprobación de módulo')."""
    if not 1 <= d <= 12:
        raise ValueError("d debe estar entre 1 y 12")
    if len(B) != 32 * d:
        raise ValueError(f"ByteDecode_{d} espera {32 * d} bytes, recibió {len(B)}")
    m = Q if d == 12 else 1 << d
    entero = int.from_bytes(B, "little")
    mascara = (1 << d) - 1
    return [((entero >> (i * d)) & mascara) % m for i in range(256)]


# ---------------------------------------------------------------------------
# Compresión (sección 4.2.1)
# ---------------------------------------------------------------------------


def compress(x: int, d: int) -> int:
    """Compress_d(x) = ⌈(2^d / q) · x⌋ mod 2^d.

    Intuición: pasamos de la escala 0..3328 a la escala 0..2^d−1, como
    convertir una nota de 0-10 a "suspenso/aprobado" (d = 1). Se pierde
    precisión a propósito: así el ciphertext ocupa menos.

    ⌈y⌋ es redondear al entero más cercano (los .5 hacia arriba). Lo hacemos
    con enteros: ⌈(2^d·x)/q⌋ = ⌊(2^(d+1)·x + q) / (2q)⌋.

    OJO: aquí dividimos entre q un valor que puede ser SECRETO (al descifrar,
    w = v − sᵀu depende de la clave privada). En C, una división cuyo tiempo
    depende del dato es justo la fuga de KyberSlash (Fase 5). En Python no
    hay constant-time posible de todos modos.
    """
    return ((x << (d + 1)) + Q) // (2 * Q) % (1 << d)


def decompress(y: int, d: int) -> int:
    """Decompress_d(y) = ⌈(q / 2^d) · y⌋: vuelta aproximada a la escala de q."""
    return (Q * y + (1 << (d - 1))) >> d


def compress_poly(f: Sequence[int], d: int) -> list[int]:
    return [compress(x, d) for x in f]


def decompress_poly(f: Sequence[int], d: int) -> list[int]:
    return [decompress(y, d) for y in f]


# ---------------------------------------------------------------------------
# Muestreo (Algoritmos 7 y 8)
# ---------------------------------------------------------------------------


def sample_ntt(B: bytes) -> list[int]:
    """Algoritmo 7: SampleNTT. Polinomio UNIFORME en el dominio NTT a partir de 34 bytes.

    Leemos 3 bytes (24 bits) y sacamos dos candidatos de 12 bits. Si el
    candidato es < q lo aceptamos; si no, lo tiramos ("muestreo por rechazo").
    Así cada coeficiente es perfectamente uniforme en 0..q-1.
    """
    if len(B) != 34:
        raise ValueError("SampleNTT espera 34 bytes (ρ ‖ j ‖ i)")
    xof = XOF(B)
    a: list[int] = []
    while len(a) < 256:
        C = xof.squeeze(3)
        d1 = C[0] + 256 * (C[1] % 16)
        d2 = C[1] // 16 + 16 * C[2]
        if d1 < Q:
            a.append(d1)
        if d2 < Q and len(a) < 256:
            a.append(d2)
    return a


def sample_poly_cbd(B: bytes, eta: int) -> list[int]:
    """Algoritmo 8: SamplePolyCBD_η. Ruido pequeño con distribución binomial centrada.

    Para cada coeficiente "lanzamos 2η monedas": x = suma de η bits, y = suma de
    otros η bits, y el coeficiente es x − y. Con η = 2 sale un número entre −2
    y 2, casi siempre 0 o ±1. Es el "pequeño error" de Learning With Errors.
    """
    if len(B) != 64 * eta:
        raise ValueError(f"SamplePolyCBD_{eta} espera {64 * eta} bytes")
    b = bytes_to_bits(B)
    f = []
    for i in range(256):
        x = sum(b[2 * i * eta + j] for j in range(eta))
        y = sum(b[2 * i * eta + eta + j] for j in range(eta))
        f.append((x - y) % Q)
    return f
