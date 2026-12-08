"""Fase 4 · ECC de juguete: logaritmo discreto con baby-step giant-step (BSGS).

Por qué: en diciembre de 2026 el debate es P-256 frente a P-384. Para entender qué significa "tamaño de la
curva", rompo curvas pequeñas de verdad y mido cómo crece el coste.

  Q = k·P  (k es la clave privada).  BSGS escribe k = i·m + j con m ≈ √n:
    baby steps:  guardo j·P para j < m           (m puntos en memoria)
    giant steps: miro si Q − i·(m·P) está guardado (como mucho m restas)
  → coste ~√n en tiempo y en memoria. Cada 2 bits más de curva → ×2 de trabajo.

Intuición: una curva de b bits da ~b/2 bits de seguridad clásica. P-256 → 128 bits; P-384 → 192 bits.
(El mejor ataque clásico real, Pollard rho para curvas, también es √n, pero sin la memoria.)
Ninguno de los dos resiste a Shor: con un ordenador cuántico, el logaritmo discreto también cae.

⚠️ Juguete: curvas aleatorias y sin comprobar que el orden sea primo; solo sirven para medir el coste.
"""

from __future__ import annotations

import math
import random
import statistics
import time
from dataclasses import dataclass

Punto = tuple[int, int] | None  # None = punto del infinito (el "cero" del grupo)


@dataclass(frozen=True)
class Curva:
    """y² = x³ + a·x + b (mod p), con p primo y p ≡ 3 (mod 4) para sacar raíces cuadradas fácil."""

    p: int
    a: int
    b: int

    def esta(self, P: Punto) -> bool:
        if P is None:
            return True
        x, y = P
        return (y * y - (x * x * x + self.a * x + self.b)) % self.p == 0

    def suma(self, P: Punto, Q: Punto) -> Punto:
        if P is None:
            return Q
        if Q is None:
            return P
        p = self.p
        (x1, y1), (x2, y2) = P, Q
        if x1 == x2 and (y1 + y2) % p == 0:
            return None  # P + (−P) = infinito
        if P == Q:
            lam = (3 * x1 * x1 + self.a) * pow(2 * y1, -1, p) % p  # tangente
        else:
            lam = (y2 - y1) * pow(x2 - x1, -1, p) % p  # recta que pasa por P y Q
        x3 = (lam * lam - x1 - x2) % p
        return (x3, (lam * (x1 - x3) - y1) % p)

    def negar(self, P: Punto) -> Punto:
        return None if P is None else (P[0], (-P[1]) % self.p)

    def mul(self, k: int, P: Punto) -> Punto:
        """k·P con doblar-y-sumar: log2(k) pasos (lo fácil). Deshacerlo es lo difícil."""
        R, Q = None, P
        while k:
            if k & 1:
                R = self.suma(R, Q)
            Q = self.suma(Q, Q)
            k >>= 1
        return R


def _es_primo(n: int) -> bool:
    if n < 2:
        return False
    for q in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % q == 0:
            return n == q
    d, s = n - 1, 0
    while d % 2 == 0:
        d, s = d // 2, s + 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):  # determinista para n < 3·10^24
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def curva_aleatoria(bits: int, rnd: random.Random) -> tuple[Curva, Punto]:
    """Curva de `bits` bits y un punto P sobre ella."""
    while True:
        p = rnd.getrandbits(bits) | (1 << (bits - 1)) | 3  # bit alto a 1 y p ≡ 3 (mod 4)
        if _es_primo(p):
            break
    while True:
        a, b = rnd.randrange(p), rnd.randrange(p)
        if (4 * a ** 3 + 27 * b ** 2) % p == 0:
            continue  # curva singular: no es un grupo
        for _ in range(100):
            x = rnd.randrange(p)
            rhs = (x ** 3 + a * x + b) % p
            y = pow(rhs, (p + 1) // 4, p)
            if y * y % p == rhs:
                return Curva(p, a, b), (x, y)


def bsgs(curva: Curva, P: Punto, Q: Punto, cota: int) -> int | None:
    """Encuentra k < cota con k·P = Q en ~√cota pasos. None si no existe."""
    m = math.isqrt(cota) + 1
    # Baby steps: tabla x → j (guardo solo la x: la y se comprueba al final).
    tabla: dict[int | None, int] = {}
    R: Punto = None
    for j in range(m):
        clave = None if R is None else R[0]
        tabla.setdefault(clave, j)
        R = curva.suma(R, P)
    # Giant steps: Q, Q − mP, Q − 2mP, …
    menos_mP = curva.negar(curva.mul(m, P))
    G = Q
    for i in range(m):
        clave = None if G is None else G[0]
        if clave in tabla:
            for k in (i * m + tabla[clave], i * m - tabla[clave]):  # misma x: ±j·P
                if 0 <= k < cota and curva.mul(k, P) == Q:
                    return k
        G = curva.suma(G, menos_mP)
    return None


def romper(bits: int, semilla: int) -> dict:
    """Genero una curva de `bits` bits, una clave privada al azar y la recupero con BSGS."""
    rnd = random.Random(semilla)
    curva, P = curva_aleatoria(bits, rnd)
    k = rnd.randrange(1, curva.p)
    Q = curva.mul(k, P)
    cota = curva.p + 1 + 2 * math.isqrt(curva.p) + 2  # Hasse: el orden del grupo no pasa de aquí
    t0 = time.perf_counter()
    k2 = bsgs(curva, P, Q, cota)
    seg = time.perf_counter() - t0
    # k2 puede ser k o k + múltiplo del orden de P: es una clave EQUIVALENTE (firma y descifra igual).
    return {"bits": bits, "p": curva.p, "k": k, "k_encontrada": k2, "segundos": seg,
            "pasos": 2 * (math.isqrt(cota) + 1), "ok": k2 is not None and curva.mul(k2, P) == Q}


TAMANOS_NORMAL = (16, 20, 24, 28, 32, 36, 40)  # 40 bits: ~1 millón de puntos en memoria
TAMANOS_RAPIDO = (16, 20, 24)


def experimento(tamanos=TAMANOS_NORMAL, ensayos: int = 3) -> list[dict]:
    return [romper(bits, semilla=1000 * bits + e) for bits in tamanos for e in range(ensayos)]


def ajuste(resultados: list[dict]) -> dict:
    """t(bits) = c · 2^(bits/2): estimo c con los tamaños mayores (los pequeños los domina el coste fijo)."""
    por_bits: dict[int, list[float]] = {}
    for r in resultados:
        por_bits.setdefault(r["bits"], []).append(r["segundos"])
    medianas = {b_: statistics.median(v) for b_, v in sorted(por_bits.items())}
    grandes = [b_ for b_ in medianas if b_ >= max(medianas) - 8] or list(medianas)
    c = statistics.median(medianas[b_] / 2 ** (b_ / 2) for b_ in grandes)
    ano = 365.25 * 24 * 3600

    def log10_anos(bits: int) -> float:
        return math.log10(c) + bits / 2 * math.log10(2) - math.log10(ano)

    return {"medianas": medianas, "c": c, "log10_anos_p256": log10_anos(256), "log10_anos_p384": log10_anos(384),
            "por_2_bits": 2.0}
