"""NTT de ML-KEM, siguiendo FIPS 203 al pie de la letra (Algoritmos 9 a 12).

La NTT (Number-Theoretic Transform) es la "transformada de Fourier" de los
números enteros módulo q. Sirve para lo mismo: convertir una multiplicación de
polinomios (cara, O(n²)) en casi una multiplicación coeficiente a coeficiente
(barata, O(n)), pagando la transformada, que cuesta O(n·log n).

  Intuición: en vez de multiplicar dos polinomios término a término,
  los "evaluamos" en puntos especiales (las raíces de la unidad), multiplicamos
  esos valores uno a uno y deshacemos la transformación.

Detalle importante de ML-KEM: con q = 3329 existen raíces 256-ésimas de la
unidad (ζ = 17) pero NO raíces 512-ésimas. Por eso la NTT de ML-KEM es
"incompleta": hace 7 capas (no 8) y deja 128 polinomios de grado 1 en vez de
256 números sueltos. La multiplicación final se hace por parejas
(BaseCaseMultiply). Así se describe en la sección 4.3 de FIPS 203.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence

from cryptoserac.math.zq import Q

ZETA = 17
"""Raíz primitiva 256-ésima de la unidad módulo q: 17^128 ≡ -1 y 17^256 ≡ 1."""

N_INV_128 = 3303
"""128^-1 mod q: el factor de escala del final de la NTT inversa (FIPS 203, Alg. 10)."""


def bitrev7(i: int) -> int:
    """Invierte los 7 bits de i: 1 = 0000001 -> 1000000 = 64.

    La NTT rápida procesa los datos en un orden "barajado" (bit-reverse). En vez
    de reordenar los coeficientes, FIPS 203 reordena la tabla de raíces.
    """
    return int(f"{i:07b}"[::-1], 2)


# Tablas precalculadas (FIPS 203, Apéndice A). Calcularlas una vez al importar
# ahorra cientos de exponenciaciones modulares en cada transformada.
ZETAS: tuple[int, ...] = tuple(pow(ZETA, bitrev7(i), Q) for i in range(128))
"""ζ^BitRev7(i) mod q, para i = 0..127 (las usa la NTT y su inversa)."""

GAMMAS: tuple[int, ...] = tuple(pow(ZETA, 2 * bitrev7(i) + 1, Q) for i in range(128))
"""ζ^(2·BitRev7(i)+1) mod q: las raíces de cada X² - γ de la multiplicación base."""


def ntt(f: Sequence[int]) -> list[int]:
    """Algoritmo 9 (NTT): f ∈ R_q -> f̂ ∈ T_q.

    7 capas × 128 mariposas = 896 mariposas, cada una con 1 multiplicación.
    """
    if len(f) != 256:
        raise ValueError("ML-KEM usa polinomios de 256 coeficientes")
    f_hat = list(f)
    i = 1
    length = 128
    while length >= 2:
        for start in range(0, 256, 2 * length):
            zeta = ZETAS[i]
            i += 1
            for j in range(start, start + length):
                # Mariposa de Cooley-Tukey: (a, b) -> (a + ζb, a - ζb)
                t = (zeta * f_hat[j + length]) % Q
                f_hat[j + length] = (f_hat[j] - t) % Q
                f_hat[j] = (f_hat[j] + t) % Q
        length //= 2
    return f_hat


def ntt_inv(f_hat: Sequence[int]) -> list[int]:
    """Algoritmo 10 (NTT^-1): deshace la NTT recorriendo las capas al revés."""
    if len(f_hat) != 256:
        raise ValueError("ML-KEM usa polinomios de 256 coeficientes")
    f = list(f_hat)
    i = 127
    length = 2
    while length <= 128:
        for start in range(0, 256, 2 * length):
            zeta = ZETAS[i]
            i -= 1
            for j in range(start, start + length):
                # Mariposa de Gentleman-Sande: la inversa de la de arriba (sin el /2)
                t = f[j]
                f[j] = (t + f[j + length]) % Q
                f[j + length] = (zeta * (f[j + length] - t)) % Q
        length *= 2
    # Cada capa "duplica" el valor; al final dividimos entre 2^7 = 128.
    return [(x * N_INV_128) % Q for x in f]


def base_case_multiply(a0: int, a1: int, b0: int, b1: int, gamma: int) -> tuple[int, int]:
    """Algoritmo 12: (a0 + a1·X)(b0 + b1·X) módulo (X² - γ).

    Como X² = γ, el término a1·b1·X² se convierte en a1·b1·γ.
    """
    c0 = (a0 * b0 + a1 * b1 * gamma) % Q
    c1 = (a0 * b1 + a1 * b0) % Q
    return c0, c1


def multiply_ntts(f_hat: Sequence[int], g_hat: Sequence[int]) -> list[int]:
    """Algoritmo 11: producto en el dominio NTT (128 multiplicaciones base)."""
    h = [0] * 256
    for i in range(128):
        h[2 * i], h[2 * i + 1] = base_case_multiply(
            f_hat[2 * i], f_hat[2 * i + 1], g_hat[2 * i], g_hat[2 * i + 1], GAMMAS[i])
    return h


def mul_ntt(f: Sequence[int], g: Sequence[int]) -> list[int]:
    """f · g en R_q usando la NTT: NTT^-1(NTT(f) ∘ NTT(g)). Coste O(n·log n)."""
    return ntt_inv(multiply_ntts(ntt(f), ntt(g)))


def mariposas() -> Iterator[tuple[int, int, int, int]]:
    """Recorre la estructura de la NTT: (capa, j, j + len, índice de ζ).

    No calcula nada; describe qué pares se combinan en cada capa. Cada capa
    tiene 128 mariposas (256 coeficientes, 2 por mariposa) y hay 7 capas: 896
    en total. Lo usamos en los tests y en la documentación.
    """
    i = 1
    length = 128
    capa = 0
    while length >= 2:
        for start in range(0, 256, 2 * length):
            for j in range(start, start + length):
                yield capa, j, j + length, i
            i += 1
        length //= 2
        capa += 1
