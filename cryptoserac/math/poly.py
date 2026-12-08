"""Polinomios en R_q = Z_q[X] / (X^n + 1), con n = 256 en ML-KEM.

Un elemento de R_q es un polinomio de grado < n con coeficientes en Z_q. Lo
guardamos como una lista de n enteros: f = [f0, f1, ..., f255] representa
f0 + f1·X + ... + f255·X^255.

La regla clave del anillo es X^n = -1 ("negacíclico"). Cuando al multiplicar
aparece X^256, lo cambiamos por -1; X^257 pasa a ser -X, etc.
  Intuición: es como el reloj de Z_q pero con las potencias de X, y cada
  vez que "damos la vuelta" el término cambia de signo.
"""

from __future__ import annotations

from collections.abc import Sequence

from cryptoserac.math.zq import Q

N = 256
"""Grado del anillo en ML-KEM."""

Poly = list[int]


def cero(n: int = N) -> Poly:
    return [0] * n


def suma(f: Sequence[int], g: Sequence[int], q: int = Q) -> Poly:
    return [(a + b) % q for a, b in zip(f, g, strict=True)]


def resta(f: Sequence[int], g: Sequence[int], q: int = Q) -> Poly:
    return [(a - b) % q for a, b in zip(f, g, strict=True)]


def monomio(grado: int, coef: int = 1, n: int = N, q: int = Q) -> Poly:
    """coef · X^grado (útil para tests: X^255 · X debe dar -1)."""
    f = cero(n)
    f[grado] = coef % q
    return f


def mul_ingenua(f: Sequence[int], g: Sequence[int], q: int = Q) -> Poly:
    """Multiplicación de "colegio" en Z_q[X]/(X^n + 1). Coste O(n²).

    Multiplicamos cada coeficiente de f por cada uno de g (n·n productos) y
    sumamos el resultado en la posición i + j. Si i + j >= n, usamos X^n = -1:
    el término cae en la posición i + j - n pero restando.
    Con n = 256 son 65.536 multiplicaciones por cada producto de polinomios.
    """
    n = len(f)
    if len(g) != n:
        raise ValueError("los dos polinomios deben tener el mismo número de coeficientes")
    c = [0] * n
    for i in range(n):
        fi = f[i]
        if fi == 0:
            continue
        for j in range(n):
            k = i + j
            if k < n:
                c[k] += fi * g[j]
            else:
                c[k - n] -= fi * g[j]  # X^n = -1
    return [x % q for x in c]


def mul_ingenua_np(f: Sequence[int], g: Sequence[int], q: int = Q) -> Poly:
    """El MISMO algoritmo O(n²), pero vectorizado con NumPy.

    No es un algoritmo distinto: np.convolve hace las n² multiplicaciones del
    colegio, solo que en C. Lo usamos como referencia rápida en los tests para
    poder comparar con miles de polinomios sin esperar minutos.
    Con int64 no hay desbordamiento: n·(q-1)² < 2^63 para los tamaños que usamos.
    """
    import numpy as np

    n = len(f)
    a = np.asarray(f, dtype=np.int64)
    b = np.asarray(g, dtype=np.int64)
    if n * (q - 1) ** 2 >= 2**62:
        raise OverflowError("n·q² demasiado grande para int64")
    c = np.convolve(a, b)                       # longitud 2n-1, sin reducir
    res = c[:n].copy()
    res[: n - 1] -= c[n:]                       # X^n = -1: la parte alta resta
    return [int(x) for x in np.mod(res, q)]
