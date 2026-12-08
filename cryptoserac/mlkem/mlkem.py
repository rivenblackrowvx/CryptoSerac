"""ML-KEM: el mecanismo de encapsulación de claves de FIPS 203 (Algoritmos 16-21).

Un KEM no "cifra mensajes": sirve para que dos partes acaben compartiendo una
clave secreta de 32 bytes (K) que luego usarán con un cifrado simétrico (AES).

    Alice:  (ek, dk) = KeyGen()           # ek pública, dk secreta
    Bob:    (K, c)   = Encaps(ek)         # K: secreto compartido; c: "sobre cerrado"
    Alice:  K        = Decaps(dk, c)      # abre el sobre y obtiene la misma K

La transformada Fujisaki-Okamoto (FO) convierte K-PKE (seguro solo ante
espías pasivos) en un KEM seguro ante atacantes ACTIVOS (IND-CCA2):
  1. Bob no elige r al azar: lo deriva del mensaje, (K, r) = G(m ‖ H(ek)).
  2. Alice, tras descifrar m', VUELVE A CIFRAR con el r' derivado y comprueba
     que obtiene exactamente el mismo c. Si alguien ha tocado el ciphertext,
     no coincidirá.
  3. Si no coincide, Alice no da ningún error: devuelve una clave
     pseudoaleatoria K̄ = J(z ‖ c) (RECHAZO IMPLÍCITO). Desde fuera, una
     clave mala y una buena son indistinguibles, así que el atacante no
     aprende nada de cómo reacciona Alice.
"""

from __future__ import annotations

import hmac
import secrets

from cryptoserac.mlkem import kpke
from cryptoserac.mlkem.auxiliares import G, H, J, byte_decode, byte_encode
from cryptoserac.mlkem.params import ML_KEM_512, ML_KEM_768, ML_KEM_1024, PARAMETROS, Parametros


class EntradaInvalida(ValueError):
    """Una clave o un ciphertext no pasa las comprobaciones de entrada de FIPS 203 (sección 7)."""


class MLKEM:
    def __init__(self, p: Parametros) -> None:
        self.p = p

    def __repr__(self) -> str:
        return f"MLKEM({self.p.nombre})"

    # ------------------------------------------------------------------
    # Comprobaciones de entrada (sección 7.2 y 7.3)
    # ------------------------------------------------------------------
    def ek_valida(self, ek: bytes) -> bool:
        """Tipo (longitud) + módulo: los coeficientes codificados deben ser < q.

        ByteDecode_12 reduce módulo q, así que si alguien mete 4000 en un hueco
        de 12 bits, al decodificar y recodificar ya no sale lo mismo.
        """
        if len(ek) != self.p.ek_bytes:
            return False
        k = self.p.k
        t = ek[:384 * k]
        recod = b"".join(byte_encode(byte_decode(t[384 * i:384 * (i + 1)], 12), 12) for i in range(k))
        return recod == t

    def dk_valida(self, dk: bytes) -> bool:
        """Tipo (longitud) + hash: H(ek) guardado dentro de dk debe cuadrar con el ek guardado."""
        if len(dk) != self.p.dk_bytes:
            return False
        k = self.p.k
        return H(dk[384 * k:768 * k + 32]) == dk[768 * k + 32:768 * k + 64]

    def c_valido(self, c: bytes) -> bool:
        return len(c) == self.p.c_bytes

    # ------------------------------------------------------------------
    # Versiones internas: deterministas (la aleatoriedad entra como argumento).
    # Son las que se prueban con los vectores del NIST.
    # ------------------------------------------------------------------
    def keygen_internal(self, d: bytes, z: bytes) -> tuple[bytes, bytes]:
        """Algoritmo 16: dk = dk_PKE ‖ ek ‖ H(ek) ‖ z."""
        if len(z) != 32:
            raise ValueError("z debe tener 32 bytes")
        ek, dk_pke = kpke.keygen(self.p, d)
        dk = dk_pke + ek + H(ek) + z
        return ek, dk

    def encaps_internal(self, ek: bytes, m: bytes) -> tuple[bytes, bytes]:
        """Algoritmo 17: (K, r) = G(m ‖ H(ek)); c = K-PKE.Encrypt(ek, m, r)."""
        K, r = G(m + H(ek))
        c = kpke.encrypt(self.p, ek, m, r)
        return K, c

    def decaps_internal(self, dk: bytes, c: bytes) -> bytes:
        """Algoritmo 18: descifra, vuelve a cifrar y compara (FO + rechazo implícito)."""
        return self.decaps_detalle(dk, c)[0]

    def decaps_detalle(self, dk: bytes, c: bytes) -> tuple[bytes, bool]:
        """Como decaps_internal, pero dice además si el ciphertext se aceptó.

        El bool es SOLO para la demo y los tests: un receptor real nunca debe
        revelar si hubo rechazo (esa es la gracia del rechazo implícito).
        """
        k = self.p.k
        dk_pke = dk[:384 * k]
        ek_pke = dk[384 * k:768 * k + 32]
        h = dk[768 * k + 32:768 * k + 64]
        z = dk[768 * k + 64:768 * k + 96]
        m_prima = kpke.decrypt(self.p, dk_pke, c)
        K_prima, r_prima = G(m_prima + h)
        K_barra = J(z + c)                       # clave de rechazo implícito
        c_prima = kpke.encrypt(self.p, ek_pke, m_prima, r_prima)
        # compare_digest compara sin salir antes al primer byte distinto (en C,
        # constant-time). En Python el resto del código no lo es, pero es la
        # costumbre correcta y no cuesta nada.
        aceptado = hmac.compare_digest(c, c_prima)
        return (K_prima if aceptado else K_barra), aceptado

    # ------------------------------------------------------------------
    # API pública (Algoritmos 19-21): genera aleatoriedad y comprueba entradas.
    # ------------------------------------------------------------------
    def keygen(self) -> tuple[bytes, bytes]:
        """Algoritmo 19. Usamos `secrets` (el generador criptográfico del sistema operativo)."""
        return self.keygen_internal(secrets.token_bytes(32), secrets.token_bytes(32))

    def encaps(self, ek: bytes) -> tuple[bytes, bytes]:
        """Algoritmo 20. Devuelve (K, c)."""
        if not self.ek_valida(ek):
            raise EntradaInvalida(f"{self.p.nombre}: clave de encapsulación no válida (longitud o módulo)")
        return self.encaps_internal(ek, secrets.token_bytes(32))

    def decaps(self, dk: bytes, c: bytes) -> bytes:
        """Algoritmo 21. Con un c de longitud correcta NUNCA falla: o K buena o K̄ de rechazo."""
        if not self.c_valido(c):
            raise EntradaInvalida(f"{self.p.nombre}: el ciphertext debe tener {self.p.c_bytes} bytes")
        if not self.dk_valida(dk):
            raise EntradaInvalida(f"{self.p.nombre}: clave de desencapsulación no válida (longitud o hash)")
        return self.decaps_internal(dk, c)


KEM_512 = MLKEM(ML_KEM_512)
KEM_768 = MLKEM(ML_KEM_768)
KEM_1024 = MLKEM(ML_KEM_1024)
KEMS = {p: MLKEM(params) for p, params in PARAMETROS.items()}


def kem(nombre: str) -> MLKEM:
    """kem("ML-KEM-768") -> el objeto MLKEM correspondiente."""
    try:
        return KEMS[nombre]
    except KeyError:
        raise ValueError(f"juego de parámetros desconocido: {nombre} (usa {', '.join(KEMS)})") from None
