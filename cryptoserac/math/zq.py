"""Aritmética en Z_q: los números "de reloj" con los que trabaja ML-KEM.

Z_q son los enteros 0, 1, ..., q-1 donde, al pasarnos de q, volvemos a empezar,
igual que en un reloj de 12 horas (las 11 + 3 horas son las 2). En ML-KEM el
"reloj" tiene q = 3329 posiciones.

¿Por qué 3329? Porque es primo (así todo número distinto de 0 tiene inverso) y
porque 3329 - 1 = 3328 = 2^8 · 13 es divisible por 256. Eso garantiza que
existen las raíces de la unidad que necesita la NTT (ver ntt.py).
"""

from __future__ import annotations

Q = 3329
"""Módulo de ML-KEM (FIPS 203, sección 2.4)."""


def red(a: int) -> int:
    """Reduce a la representación canónica {0, ..., q-1}.

    En Python `%` con divisor positivo ya devuelve siempre un valor en [0, q),
    también para números negativos (-1 % 3329 == 3328), justo lo que queremos.
    """
    return a % Q


def suma(a: int, b: int) -> int:
    return (a + b) % Q


def resta(a: int, b: int) -> int:
    return (a - b) % Q


def mul(a: int, b: int) -> int:
    return (a * b) % Q


def inverso(a: int) -> int:
    """Inverso multiplicativo: el x tal que a·x ≡ 1 (mod q).

    Por el pequeño teorema de Fermat, a^(q-1) ≡ 1, así que a^(q-2) es el
    inverso. Solo existe si a no es múltiplo de q.
    """
    if a % Q == 0:
        raise ZeroDivisionError("0 no tiene inverso en Z_q")
    return pow(a, Q - 2, Q)


def centrado(a: int) -> int:
    """Representante centrado en {-(q-1)/2, ..., (q-1)/2}.

    ML-KEM trata los coeficientes "pequeños" (el ruido) como números cerca de 0,
    tanto positivos como negativos: 3328 es en realidad -1. Esta vista es la que
    importa para saber si un error es grande o pequeño.
    """
    a %= Q
    return a - Q if a > Q // 2 else a


# ---------------------------------------------------------------------------
# Reducción de Barrett: calcular a mod q SIN dividir.
#
# Dividir es de las operaciones más lentas de una CPU y, peor aún, en muchas
# CPUs su duración depende del valor de los operandos. Si esos operandos son
# secretos, el tiempo filtra información: es exactamente la idea de KyberSlash
# (Fase 5). Barrett sustituye la división por una multiplicación y un
# desplazamiento de bits, que tardan siempre lo mismo.
#
# Idea: a // q ≈ (a · M) >> K, con M = floor(2^K / q) precalculado.
#   Intuición: en vez de dividir entre q, multiplicamos por "1/q" escrito
#   como un entero grande (M) y luego dividimos entre 2^K, que para la CPU es
#   solo mover bits a la derecha.
# ---------------------------------------------------------------------------
BARRETT_K = 24
BARRETT_M = (1 << BARRETT_K) // Q  # = 5039
BARRETT_MAX = Q * Q                # vale para cualquier producto de dos valores ya reducidos


def barrett(a: int) -> int:
    """a mod q para 0 <= a < q^2, con multiplicación + desplazamiento.

    La estimación t puede quedarse corta en 1, así que hace falta como mucho una
    resta final de q. Aquí la escribimos sin `if` (r -= q · [r >= q]) para que
    se vea la idea "sin ramas"; ojo: en Python esto NO es constant-time (el
    intérprete y los enteros de tamaño variable lo impiden). La versión de
    verdad, en C, llega en la Fase 5.
    """
    if not 0 <= a < BARRETT_MAX:
        raise ValueError(f"barrett() espera 0 <= a < q² ({BARRETT_MAX}), recibió {a}")
    t = (a * BARRETT_M) >> BARRETT_K   # ≈ a // q (puede quedarse corto en 1)
    r = a - t * Q                      # ≈ a % q, en [0, 2q)
    return r - Q * (r >= Q)            # corrección final sin rama explícita
