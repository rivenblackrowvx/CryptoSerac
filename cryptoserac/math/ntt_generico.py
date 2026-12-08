"""NTT negacíclica COMPLETA para cualquier n potencia de 2 (no es la de ML-KEM).

¿Para qué la queremos si ML-KEM solo usa n = 256?
  1. Para el benchmark: ver cómo crece el coste con n (16, 32, ..., 2048)
     necesitamos poder cambiar n. ML-KEM tiene n fijo.
  2. Para la animación del vídeo: una NTT de 16 puntos módulo 97 cabe en
     pantalla y enseña números reales pasando por las mariposas.

Requisito matemático: q primo con q ≡ 1 (mod 2n). Así existe ψ, una raíz
primitiva 2n-ésima de la unidad (ψ^n ≡ -1), que es lo que necesita una NTT
negacíclica completa. Por ejemplo q = 12289 = 3·2^12 + 1 vale hasta n = 2048.

La estructura es la misma que la de FIPS 203 (Cooley-Tukey hacia delante y
Gentleman-Sande hacia atrás, con la tabla de raíces en orden bit-reverse); la
diferencia es que aquí bajamos hasta len = 1 (log2 n capas).
"""

from __future__ import annotations

from collections.abc import Sequence


def _bitrev(i: int, bits: int) -> int:
    return int(f"{i:0{bits}b}"[::-1], 2) if bits else 0


def _es_primo(q: int) -> bool:
    if q < 2:
        return False
    d = 2
    while d * d <= q:
        if q % d == 0:
            return False
        d += 1
    return True


class NTTNegaciclica:
    """NTT completa sobre Z_q[X]/(X^n + 1)."""

    def __init__(self, n: int, q: int) -> None:
        if n < 2 or n & (n - 1):
            raise ValueError("n debe ser potencia de 2 (>= 2)")
        if not _es_primo(q) or (q - 1) % (2 * n):
            raise ValueError(f"q = {q} debe ser primo y cumplir q ≡ 1 (mod 2n = {2 * n})")
        self.n, self.q = n, q
        self.bits = n.bit_length() - 1
        # Buscamos ψ: elevamos candidatos a (q-1)/(2n). Si el resultado r cumple
        # r^n ≡ -1, su orden es exactamente 2n (porque 2n es potencia de 2).
        self.psi = next(r for x in range(2, q)
                        if pow(r := pow(x, (q - 1) // (2 * n), q), n, q) == q - 1)
        self.raices = [pow(self.psi, _bitrev(i, self.bits), q) for i in range(n)]
        self.n_inv = pow(n, -1, q)

    def ntt(self, f: Sequence[int]) -> list[int]:
        return self.ntt_por_capas(f)[-1]

    def ntt_por_capas(self, f: Sequence[int]) -> list[list[int]]:
        """Devuelve el estado tras cada capa: [entrada, capa 1, ..., capa log2 n]."""
        n, q = self.n, self.q
        a = [x % q for x in f]
        estados = [list(a)]
        k, length = 1, n // 2
        while length >= 1:
            for start in range(0, n, 2 * length):
                z = self.raices[k]
                k += 1
                for j in range(start, start + length):
                    t = (z * a[j + length]) % q
                    a[j + length] = (a[j] - t) % q
                    a[j] = (a[j] + t) % q
            estados.append(list(a))
            length //= 2
        return estados

    def intt(self, a_hat: Sequence[int]) -> list[int]:
        n, q = self.n, self.q
        a = list(a_hat)
        k, length = n - 1, 1
        while length < n:
            for start in range(0, n, 2 * length):
                z = self.raices[k]
                k -= 1
                for j in range(start, start + length):
                    t = a[j]
                    a[j] = (t + a[j + length]) % q
                    a[j + length] = (z * (a[j + length] - t)) % q
            length *= 2
        return [(x * self.n_inv) % q for x in a]

    def mul(self, f: Sequence[int], g: Sequence[int]) -> list[int]:
        """f · g con la NTT completa: transformada, producto punto a punto e inversa."""
        fh, gh = self.ntt(f), self.ntt(g)
        return self.intt([(x * y) % self.q for x, y in zip(fh, gh, strict=True)])

    def mariposas(self) -> list[tuple[int, int, int, int]]:
        """(capa, j, j + len, raíz) de cada mariposa, en el orden en que se ejecutan."""
        res, k, length, capa = [], 1, self.n // 2, 0
        while length >= 1:
            for start in range(0, self.n, 2 * length):
                for j in range(start, start + length):
                    res.append((capa, j, j + length, self.raices[k]))
                k += 1
            length //= 2
            capa += 1
        return res
