"""K-PKE: el cifrado de clave pública "interno" de ML-KEM (FIPS 203, Algoritmos 13-15).

K-PKE por sí solo NO es seguro para usarlo directamente: solo aguanta ataques
pasivos (alguien que mira). Si el atacante puede enviar ciphertexts
manipulados y ver cómo reacciona el receptor, podría ir sacando la clave. Por
eso ML-KEM lo envuelve con la transformada Fujisaki-Okamoto (ver mlkem.py).

La idea matemática (Module-LWE), con k polinomios por vector:
  Clave pública:  t = A·s + e        (A pública, s secreto, e ruido pequeño)
  Cifrar m:       u = Aᵀ·y + e1
                  v = tᵀ·y + e2 + m·⌈q/2⌋
  Descifrar:      v − sᵀ·u = m·⌈q/2⌋ + (ruido pequeño)
Intuición: el receptor puede "restar" casi todo gracias a s; solo queda el
mensaje más un poco de ruido. Cada bit del mensaje está codificado como 0 o
como q/2 (la otra punta del reloj), así que, aunque haya algo de ruido, se
distingue fácilmente si estamos más cerca de 0 o de q/2.
"""

from __future__ import annotations

from collections.abc import Sequence

from cryptoserac.math.ntt import multiply_ntts, ntt, ntt_inv
from cryptoserac.math.zq import Q
from cryptoserac.mlkem.auxiliares import (
    PRF,
    G,
    byte_decode,
    byte_encode,
    compress_poly,
    decompress_poly,
    sample_ntt,
    sample_poly_cbd,
)
from cryptoserac.mlkem.params import Parametros

Poly = list[int]


def _suma(f: Sequence[int], g: Sequence[int]) -> Poly:
    return [(a + b) % Q for a, b in zip(f, g, strict=True)]


def _resta(f: Sequence[int], g: Sequence[int]) -> Poly:
    return [(a - b) % Q for a, b in zip(f, g, strict=True)]


def _producto_escalar_ntt(a: Sequence[Poly], b: Sequence[Poly]) -> Poly:
    """Σ a[i] ∘ b[i] en el dominio NTT (el "∘" es MultiplyNTTs)."""
    acc = [0] * 256
    for x, y in zip(a, b, strict=True):
        acc = _suma(acc, multiply_ntts(x, y))
    return acc


def generar_matriz(rho: bytes, k: int) -> list[list[Poly]]:
    """Â[i][j] = SampleNTT(ρ ‖ j ‖ i). Ojo al orden: primero j, luego i (como en el estándar)."""
    return [[sample_ntt(rho + bytes([j, i])) for j in range(k)] for i in range(k)]


def keygen(p: Parametros, d: bytes) -> tuple[bytes, bytes]:
    """Algoritmo 13: K-PKE.KeyGen(d) -> (ek_PKE, dk_PKE)."""
    if len(d) != 32:
        raise ValueError("d debe tener 32 bytes")
    # La versión final de FIPS 203 añade k a la semilla: separa los dominios de
    # 512/768/1024 (la misma d no da claves "parecidas" en juegos distintos).
    rho, sigma = G(d + bytes([p.k]))
    A = generar_matriz(rho, p.k)
    N = 0
    s = []
    for _ in range(p.k):
        s.append(sample_poly_cbd(PRF(p.eta1, sigma, N), p.eta1))
        N += 1
    e = []
    for _ in range(p.k):
        e.append(sample_poly_cbd(PRF(p.eta1, sigma, N), p.eta1))
        N += 1
    s_hat = [ntt(x) for x in s]
    e_hat = [ntt(x) for x in e]
    t_hat = [_suma(_producto_escalar_ntt(A[i], s_hat), e_hat[i]) for i in range(p.k)]
    ek = b"".join(byte_encode(t, 12) for t in t_hat) + rho
    dk = b"".join(byte_encode(x, 12) for x in s_hat)
    return ek, dk


def encrypt(p: Parametros, ek: bytes, m: bytes, r: bytes) -> bytes:
    """Algoritmo 14: K-PKE.Encrypt(ek_PKE, m, r) -> c. Determinista: la aleatoriedad viene de r."""
    if len(m) != 32 or len(r) != 32:
        raise ValueError("m y r deben tener 32 bytes")
    k = p.k
    N = 0
    t_hat = [byte_decode(ek[384 * i:384 * (i + 1)], 12) for i in range(k)]
    rho = ek[384 * k:384 * k + 32]
    A = generar_matriz(rho, k)
    y = []
    for _ in range(k):
        y.append(sample_poly_cbd(PRF(p.eta1, r, N), p.eta1))
        N += 1
    e1 = []
    for _ in range(k):
        e1.append(sample_poly_cbd(PRF(p.eta2, r, N), p.eta2))
        N += 1
    e2 = sample_poly_cbd(PRF(p.eta2, r, N), p.eta2)
    y_hat = [ntt(x) for x in y]
    # u = NTT⁻¹(Âᵀ ∘ ŷ) + e1   (Âᵀ: usamos la columna i de Â)
    u = [_suma(ntt_inv(_producto_escalar_ntt([A[j][i] for j in range(k)], y_hat)), e1[i]) for i in range(k)]
    # μ: cada bit del mensaje pasa a ser 0 o ⌈q/2⌋ = 1665
    mu = decompress_poly(byte_decode(m, 1), 1)
    v = _suma(_suma(ntt_inv(_producto_escalar_ntt(t_hat, y_hat)), e2), mu)
    c1 = b"".join(byte_encode(compress_poly(x, p.du), p.du) for x in u)
    c2 = byte_encode(compress_poly(v, p.dv), p.dv)
    return c1 + c2


def decrypt(p: Parametros, dk: bytes, c: bytes) -> bytes:
    """Algoritmo 15: K-PKE.Decrypt(dk_PKE, c) -> m."""
    k, du, dv = p.k, p.du, p.dv
    c1, c2 = c[:32 * du * k], c[32 * du * k:32 * (du * k + dv)]
    u = [decompress_poly(byte_decode(c1[32 * du * i:32 * du * (i + 1)], du), du) for i in range(k)]
    v = decompress_poly(byte_decode(c2, dv), dv)
    s_hat = [byte_decode(dk[384 * i:384 * (i + 1)], 12) for i in range(k)]
    # w = v − NTT⁻¹(ŝᵀ ∘ NTT(u)) = m·⌈q/2⌋ + ruido
    w = _resta(v, ntt_inv(_producto_escalar_ntt(s_hat, [ntt(x) for x in u])))
    # Compress_1 decide, para cada coeficiente, si está más cerca de 0 o de q/2.
    # ESTE es el punto que atacó KyberSlash: la división de Compress opera sobre
    # w, que depende del secreto s. Lo explotaremos (en C) en la Fase 5.
    return byte_encode(compress_poly(w, 1), 1)
