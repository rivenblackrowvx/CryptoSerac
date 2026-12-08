"""Mini benchmark: multiplicación ingenua O(n²) frente a NTT O(n·log n).

Medimos dos cosas:
  1. Crecimiento con n (16 ... 2048) usando la NTT genérica con q = 12289,
     para ver las dos curvas separarse.
  2. El caso real de ML-KEM (n = 256, q = 3329) con la NTT de FIPS 203.

Además del tiempo, contamos MULTIPLICACIONES: es una medida que no depende de
la máquina ni del intérprete, y es la que explica las curvas.

Ojo: esto es Python puro. Los números absolutos son lentos (una
implementación en C/AVX2 hace una NTT en microsegundos); lo que importa aquí es
la FORMA de las curvas y la proporción entre ellas.
"""

from __future__ import annotations

import gc
import random
import time
from collections.abc import Callable
from functools import partial

from cryptoserac.math import ntt as mlkem_ntt
from cryptoserac.math.ntt_generico import NTTNegaciclica
from cryptoserac.math.poly import mul_ingenua
from cryptoserac.math.zq import Q

Q_GENERICO = 12289  # = 3·2^12 + 1: primo y ≡ 1 (mod 2n) para todo n <= 2048
TAMANOS = (16, 32, 64, 128, 256, 512, 1024, 2048)


def cronometrar(fn: Callable[[], object], presupuesto_s: float = 0.3, min_reps: int = 3,
                max_reps: int = 200) -> float:
    """Mediana del tiempo (en segundos) de varias ejecuciones de fn().

    Repetimos hasta gastar `presupuesto_s` (o max_reps) y nos quedamos con la
    MEDIANA, que no se deja arrastrar por una ejecución lenta puntual (una
    interrupción del sistema, el recolector de basura...). Desactivamos el
    recolector de basura mientras medimos, igual que hace `timeit`.
    """
    tiempos: list[float] = []
    gc_activo = gc.isenabled()
    gc.disable()
    try:
        inicio = time.perf_counter()
        while len(tiempos) < min_reps or (time.perf_counter() - inicio < presupuesto_s
                                           and len(tiempos) < max_reps):
            t0 = time.perf_counter()
            fn()
            tiempos.append(time.perf_counter() - t0)
    finally:
        if gc_activo:
            gc.enable()
    tiempos.sort()
    return tiempos[len(tiempos) // 2]


def multiplicaciones_ingenua(n: int) -> int:
    return n * n


def multiplicaciones_ntt(n: int) -> int:
    """NTT completa: 3 transformadas de (n/2)·log2(n) mariposas + n productos + n escalados."""
    log_n = n.bit_length() - 1
    return 3 * (n // 2) * log_n + n + n


# ML-KEM: 3 transformadas de 896 mariposas + 128 multiplicaciones base de 5
# productos cada una + 256 escalados por 128^-1 al final de la inversa.
MULTS_MLKEM_NTT = 3 * 896 + 128 * 5 + 256   # = 3584
MULTS_MLKEM_INGENUA = 256 * 256             # = 65536


def crecimiento(tamanos=TAMANOS, presupuesto_s: float = 0.3, semilla: int = 1) -> list[dict]:
    rnd = random.Random(semilla)
    filas = []
    for n in tamanos:
        t = NTTNegaciclica(n, Q_GENERICO)
        f = [rnd.randrange(Q_GENERICO) for _ in range(n)]
        g = [rnd.randrange(Q_GENERICO) for _ in range(n)]
        filas.append({
            "n": n,
            "t_ingenua_ms": 1e3 * cronometrar(partial(mul_ingenua, f, g, Q_GENERICO), presupuesto_s),
            "t_ntt_ms": 1e3 * cronometrar(partial(t.mul, f, g), presupuesto_s),
            "mults_ingenua": multiplicaciones_ingenua(n),
            "mults_ntt": multiplicaciones_ntt(n),
        })
    return filas


def caso_mlkem(presupuesto_s: float = 0.5, semilla: int = 2) -> dict:
    rnd = random.Random(semilla)
    f = [rnd.randrange(Q) for _ in range(256)]
    g = [rnd.randrange(Q) for _ in range(256)]
    fh, gh = mlkem_ntt.ntt(f), mlkem_ntt.ntt(g)
    t_ing = cronometrar(lambda: mul_ingenua(f, g), presupuesto_s)
    t_mul = cronometrar(lambda: mlkem_ntt.mul_ntt(f, g), presupuesto_s)
    return {
        "n": 256, "q": Q,
        "t_ingenua_ms": 1e3 * t_ing,
        "t_mul_ntt_ms": 1e3 * t_mul,
        "t_ntt_ms": 1e3 * cronometrar(lambda: mlkem_ntt.ntt(f), presupuesto_s),
        "t_ntt_inv_ms": 1e3 * cronometrar(lambda: mlkem_ntt.ntt_inv(fh), presupuesto_s),
        "t_multiply_ntts_ms": 1e3 * cronometrar(lambda: mlkem_ntt.multiply_ntts(fh, gh), presupuesto_s),
        "mults_ingenua": MULTS_MLKEM_INGENUA,
        "mults_ntt": MULTS_MLKEM_NTT,
        "aceleracion": t_ing / t_mul,
    }
