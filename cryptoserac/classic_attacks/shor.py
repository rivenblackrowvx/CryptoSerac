"""Algoritmo de Shor "de juguete" con Qiskit: factorizar 15 y 21 en un simulador.

La idea de Shor, de forma intuitiva:
  1. Elegimos un número a (por ejemplo 2) y miramos la secuencia a¹, a², a³...
     módulo N. Esa secuencia se repite con un periodo r (para N = 21 y a = 2:
     2, 4, 8, 16, 11, 1, 2, 4... -> r = 6).
  2. Si conocemos r, la factorización sale casi gratis:
        N divide a a^r − 1 = (a^(r/2) − 1)(a^(r/2) + 1)
     así que gcd(a^(r/2) ± 1, N) suele darnos los factores (2^3 = 8 -> gcd(7, 21) = 7, gcd(9, 21) = 3).
  3. Encontrar r es lo difícil para un ordenador clásico (es tan duro como
     factorizar). Un ordenador cuántico lo hace con la "estimación de fase":
     pone muchos exponentes en superposición, calcula a^x mod N "a la vez" y
     la transformada cuántica de Fourier (QFT) hace que, al medir, salgan
     sobre todo valores cercanos a múltiplos de 2^n / r.
  4. Con fracciones continuas pasamos de "medí 171 de 512" a "171/512 ≈ 1/3 -> r = 6".

TRAMPA HONESTA: la puerta "multiplicar por a mod N" la construimos como una
matriz de permutación calculada en clásico (igual que la mayoría de demos). Un
ataque real necesita circuitos aritméticos reversibles con miles de qúbits
lógicos corregidos de errores. Aquí solo enseñamos el MECANISMO.
"""

from __future__ import annotations

import time
from fractions import Fraction
from math import gcd

import numpy as np


def orden(a: int, N: int) -> int:
    """El periodo r: el menor r > 0 con a^r ≡ 1 (mod N). (Clásico, solo para comprobar.)"""
    if gcd(a, N) != 1:
        raise ValueError("a y N deben ser coprimos")
    r, x = 1, a % N
    while x != 1:
        x = x * a % N
        r += 1
    return r


def puerta_multiplicar(a: int, N: int, n_qubits: int):
    """U|y⟩ = |a·y mod N⟩ para y < N (y deja igual el resto): una permutación."""
    from qiskit.circuit.library import UnitaryGate

    dim = 2**n_qubits
    M = np.zeros((dim, dim))
    for y in range(dim):
        M[(a * y) % N if y < N else y, y] = 1
    return UnitaryGate(M, label=f"×{a} mod {N}")


def circuito(N: int, a: int, n_conteo: int):
    """Estimación de fase para el operador 'multiplicar por a mod N'.

    Registro de conteo (n_conteo qúbits) en superposición con Hadamard; registro
    de trabajo empezando en |1⟩; el qúbit j controla la multiplicación por
    a^(2^j); QFT inversa sobre el conteo y medida.
    """
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import QFTGate

    n_trab = N.bit_length()
    qc = QuantumCircuit(n_conteo + n_trab, n_conteo, name=f"Shor N={N}")
    qc.h(range(n_conteo))
    qc.x(n_conteo)  # registro de trabajo = |1⟩
    trabajo = list(range(n_conteo, n_conteo + n_trab))
    for j in range(n_conteo):
        qc.append(puerta_multiplicar(pow(a, 2**j, N), N, n_trab).control(1), [j, *trabajo])
    qc.append(QFTGate(n_conteo).inverse(), range(n_conteo))
    qc.measure(range(n_conteo), range(n_conteo))
    return qc


def periodo_desde_medida(medida: int, n_conteo: int, N: int, a: int) -> int | None:
    """Fracciones continuas: medida / 2^n ≈ s / r. Probamos r y sus múltiplos pequeños.

    Si s y r tienen factores comunes (por ejemplo 2/6 = 1/3), la fracción nos
    da un divisor de r; por eso probamos también 2r, 3r...
    """
    if medida == 0:
        return None
    fr = Fraction(medida, 2**n_conteo).limit_denominator(N)
    for k in range(1, 5):
        r = fr.denominator * k
        if pow(a, r, N) == 1:
            return r
    return None


def factores_desde_periodo(a: int, r: int, N: int) -> tuple[int, int] | None:
    """gcd(a^(r/2) ± 1, N). Falla si r es impar o si a^(r/2) ≡ −1 (mod N)."""
    if r % 2:
        return None
    x = pow(a, r // 2, N)
    if x == N - 1:
        return None
    p, q = gcd(x - 1, N), gcd(x + 1, N)
    if 1 < p < N:
        return min(p, N // p), max(p, N // p)
    if 1 < q < N:
        return min(q, N // q), max(q, N // q)
    return None


def ejecutar(N: int, a: int, n_conteo: int | None = None, shots: int = 2048, semilla: int = 1) -> dict:
    """Construye el circuito, lo simula con Aer y hace el post-proceso clásico."""
    from qiskit import transpile
    from qiskit_aer import AerSimulator

    if gcd(a, N) != 1:  # ¡suerte! a ya comparte un factor con N
        g = gcd(a, N)
        return {"N": N, "a": a, "factores": (g, N // g), "atajo": True}
    n_conteo = n_conteo or 2 * N.bit_length() - 1
    qc = circuito(N, a, n_conteo)
    sim = AerSimulator(seed_simulator=semilla)
    t0 = time.perf_counter()
    compilado = transpile(qc, sim)
    cuentas_bits = sim.run(compilado, shots=shots).result().get_counts()
    segundos = time.perf_counter() - t0
    cuentas = {int(bits, 2): c for bits, c in cuentas_bits.items()}

    # Post-proceso: probamos las medidas de más a menos frecuentes.
    r = factores = None
    medida_util = None
    for medida, _ in sorted(cuentas.items(), key=lambda kv: -kv[1]):
        r_cand = periodo_desde_medida(medida, n_conteo, N, a)
        if r_cand and (f := factores_desde_periodo(a, r_cand, N)):
            r, factores, medida_util = r_cand, f, medida
            break
    return {
        "N": N, "a": a, "n_conteo": n_conteo, "n_trabajo": N.bit_length(), "qubits": qc.num_qubits,
        "shots": shots, "segundos": segundos, "cuentas": cuentas, "r": r, "r_real": orden(a, N),
        "factores": factores, "medida_util": medida_util,
        "multiplicadores": [pow(a, 2**j, N) for j in range(n_conteo)], "atajo": False,
    }
