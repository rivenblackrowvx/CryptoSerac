"""Juegos de parámetros de ML-KEM (FIPS 203, tabla 2).

  k   : tamaño de la matriz/vectores de polinomios (2, 3 o 4). Es el "módulo"
        de Module-LWE y lo que más sube la seguridad (y el tamaño).
  η1  : anchura del ruido del secreto s y del error e (binomial centrada).
  η2  : anchura del ruido usado al cifrar (e1, e2).
  du, dv: bits con los que se comprimen u y v en el ciphertext. Menos bits =
        ciphertext más pequeño pero más "ruido de redondeo".

Categorías de seguridad del NIST: 1 ≈ romper AES-128, 3 ≈ AES-192, 5 ≈ AES-256.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Parametros:
    nombre: str
    k: int
    eta1: int
    eta2: int
    du: int
    dv: int
    categoria: int

    # Tamaños en bytes (FIPS 203, tabla 3). Los calculamos para no copiarlos a mano.
    @property
    def ek_bytes(self) -> int:
        return 384 * self.k + 32

    @property
    def dk_bytes(self) -> int:
        return 768 * self.k + 96

    @property
    def c_bytes(self) -> int:
        return 32 * (self.du * self.k + self.dv)


ML_KEM_512 = Parametros("ML-KEM-512", k=2, eta1=3, eta2=2, du=10, dv=4, categoria=1)
ML_KEM_768 = Parametros("ML-KEM-768", k=3, eta1=2, eta2=2, du=10, dv=4, categoria=3)
ML_KEM_1024 = Parametros("ML-KEM-1024", k=4, eta1=2, eta2=2, du=11, dv=5, categoria=5)

PARAMETROS = {p.nombre: p for p in (ML_KEM_512, ML_KEM_768, ML_KEM_1024)}
