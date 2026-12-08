"""Las piezas intercambiables del protocolo: KEMs (clásicos y post-cuánticos) y la firma híbrida.

Crypto-agility, intuición: el protocolo no sabe qué algoritmo usa. Pide un KEM por su NOMBRE y todos
se manejan igual:

    keygen()        → (pk, sk)
    encaps(pk)      → (ss, ct)     el servidor saca un secreto y un "sobre" para el cliente
    decaps(sk, ct)  → ss           el cliente abre el sobre con su clave privada

Para X25519 y P-384 (Diffie-Hellman) el "sobre" es la clave pública efímera del servidor: es lo mismo que
hace TLS 1.3 con su key_share, solo que visto como KEM.

Firma híbrida: ECDSA P-384 + ML-DSA-65 (dilithium-py). Se exigen LAS DOS. Un atacante con Shor podría
falsificar la ECDSA, pero no la ML-DSA → la firma conjunta sigue sin poder falsificarse.

HQC (perfil C) viene de liboqs, que es C y hay que compilar (scripts/instalar_liboqs.py). Si no está,
el perfil C se marca como no disponible en vez de romper nada.
"""

from __future__ import annotations

import ctypes.util
import importlib.util
import logging
import os
import struct
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey

from cryptoserac.mlkem import KEM_768, KEM_1024


class ErrorPrimitiva(Exception):
    """Entrada no válida (clave mal formada, longitud equivocada...) o firma que no cuadra."""


# ---------------------------------------------------------------------------
# Campos con longitud: 4 bytes de tamaño + contenido. Así ningún campo "se come" al siguiente.
# ---------------------------------------------------------------------------
def campos(*partes: bytes) -> bytes:
    return b"".join(struct.pack(">I", len(p)) + p for p in partes)


def leer_campos(datos: bytes, n: int) -> list[bytes]:
    """Exactamente n campos y nada más (sobra o falta un byte → error)."""
    salida, i = [], 0
    for _ in range(n):
        if i + 4 > len(datos):
            raise ErrorPrimitiva("faltan campos")
        (lon,) = struct.unpack(">I", datos[i:i + 4])
        if i + 4 + lon > len(datos):
            raise ErrorPrimitiva("campo cortado")
        salida.append(datos[i + 4:i + 4 + lon])
        i += 4 + lon
    if i != len(datos):
        raise ErrorPrimitiva("sobran bytes")
    return salida


def leer_todos(datos: bytes) -> list[bytes]:
    """Todos los campos, sin saber cuántos hay (para comprobar la firma ANTES de interpretar nada)."""
    salida, i = [], 0
    while i < len(datos):
        if i + 4 > len(datos):
            raise ErrorPrimitiva("campo cortado")
        (lon,) = struct.unpack(">I", datos[i:i + 4])
        if i + 4 + lon > len(datos):
            raise ErrorPrimitiva("campo cortado")
        salida.append(datos[i + 4:i + 4 + lon])
        i += 4 + lon
    return salida


# ---------------------------------------------------------------------------
# KEMs
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class KEM:
    nombre: str
    familia: str            # "curvas elípticas" | "retículos" | "códigos"
    origen: str             # quién lo implementa (para el panel y el README)
    _keygen: Callable[[], tuple[bytes, bytes]] = field(repr=False)
    _encaps: Callable[[bytes], tuple[bytes, bytes]] = field(repr=False)
    _decaps: Callable[[bytes, bytes], bytes] = field(repr=False)

    @property
    def clasico(self) -> bool:
        return self.familia == "curvas elípticas"

    def keygen(self) -> tuple[bytes, bytes]:
        return self._keygen()

    def encaps(self, pk: bytes) -> tuple[bytes, bytes]:
        try:
            return self._encaps(pk)
        except (ValueError, TypeError) as e:     # clave pública fuera de la curva, longitud mala...
            raise ErrorPrimitiva(f"{self.nombre}: clave pública no válida ({e})") from e

    def decaps(self, sk: bytes, ct: bytes) -> bytes:
        try:
            return self._decaps(sk, ct)
        except (ValueError, TypeError) as e:
            raise ErrorPrimitiva(f"{self.nombre}: ciphertext no válido ({e})") from e

    @property
    def tamanos(self) -> dict[str, int]:
        return _tamanos(self.nombre)


@cache
def _tamanos(nombre: str) -> dict[str, int]:
    """Tamaños reales medidos con una ejecución (pk, ct, ss): no los copiamos de una tabla."""
    k = kem(nombre)
    pk, sk = k.keygen()
    ss, ct = k.encaps(pk)
    return {"pk": len(pk), "ct": len(ct), "ss": len(ss)}


# --- X25519 ---------------------------------------------------------------------------------------------
def _x25519_keygen() -> tuple[bytes, bytes]:
    sk = X25519PrivateKey.generate()
    return sk.public_key().public_bytes_raw(), sk.private_bytes_raw()


def _x25519_encaps(pk: bytes) -> tuple[bytes, bytes]:
    e = X25519PrivateKey.generate()                                  # efímera del servidor
    return e.exchange(X25519PublicKey.from_public_bytes(pk)), e.public_key().public_bytes_raw()


def _x25519_decaps(sk: bytes, ct: bytes) -> bytes:
    return X25519PrivateKey.from_private_bytes(sk).exchange(X25519PublicKey.from_public_bytes(ct))


# --- P-384 (ECDH) ---------------------------------------------------------------------------------------
_P384 = ec.SECP384R1()


def _punto(pub: ec.EllipticCurvePublicKey) -> bytes:
    return pub.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def _p384_keygen() -> tuple[bytes, bytes]:
    sk = ec.generate_private_key(_P384)
    return _punto(sk.public_key()), sk.private_numbers().private_value.to_bytes(48, "big")


def _p384_encaps(pk: bytes) -> tuple[bytes, bytes]:
    # from_encoded_point comprueba que el punto está en la curva (si no, ValueError): evita ataques de
    # "punto inválido", que con ECDH filtrarían la clave privada poco a poco.
    pub = ec.EllipticCurvePublicKey.from_encoded_point(_P384, pk)
    e = ec.generate_private_key(_P384)
    return e.exchange(ec.ECDH(), pub), _punto(e.public_key())


def _p384_decaps(sk: bytes, ct: bytes) -> bytes:
    priv = ec.derive_private_key(int.from_bytes(sk, "big"), _P384)
    return priv.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(_P384, ct))


# --- ML-KEM (nuestra implementación de la Fase 3) --------------------------------------------------------
def _mlkem(k) -> tuple[Callable, Callable, Callable]:
    def encaps(pk: bytes) -> tuple[bytes, bytes]:
        if not k.ek_valida(pk):                                      # comprobación de FIPS 203 (7.2)
            raise ValueError("ek no pasa la comprobación de módulo")
        return k.encaps(pk)
    return k.keygen, encaps, k.decaps


# --- HQC (liboqs) ---------------------------------------------------------------------------------------
NOMBRES_OQS = {"HQC-128": ("HQC-128", "HQC-1"), "HQC-192": ("HQC-192", "HQC-3"), "HQC-256": ("HQC-256", "HQC-5")}


def _ruta_liboqs() -> Path | None:
    """¿Hay liboqs compilada? Lo miramos ANTES de importar oqs: si no la encuentra, liboqs-python intenta
    descargarla y compilarla sola, y eso no queremos que pase a escondidas en un test."""
    base = Path(os.environ.get("OQS_INSTALL_PATH", Path.home() / "_oqs"))
    for sub in ("lib", "lib64"):
        for f in sorted((base / sub).glob("liboqs.so*")):
            return f
    sistema = ctypes.util.find_library("oqs")
    return Path(sistema) if sistema else None


@cache
def _oqs():
    if importlib.util.find_spec("oqs") is None or _ruta_liboqs() is None:
        return None
    # oqs fija su logger a INFO al importarse y escribe "faulthandler is disabled" en stdout: un filtro
    # puesto antes sobrevive a ese setLevel y deja pasar solo avisos de verdad.
    logging.getLogger("oqs.oqs").addFilter(lambda r: r.levelno >= logging.WARNING)
    import oqs

    return oqs


def _nombre_oqs(nombre: str) -> str | None:
    oqs = _oqs()
    if oqs is None:
        return None
    activos = set(oqs.get_enabled_kem_mechanisms())
    return next((n for n in NOMBRES_OQS.get(nombre, ()) if n in activos), None)


def _hqc(nombre: str) -> tuple[Callable, Callable, Callable]:
    def keygen() -> tuple[bytes, bytes]:
        with _oqs().KeyEncapsulation(_nombre_oqs(nombre)) as k:
            pk = k.generate_keypair()
            return bytes(pk), bytes(k.export_secret_key())

    def encaps(pk: bytes) -> tuple[bytes, bytes]:
        with _oqs().KeyEncapsulation(_nombre_oqs(nombre)) as k:
            if len(pk) != k.details["length_public_key"]:
                raise ValueError("longitud de la clave pública")
            ct, ss = k.encap_secret(pk)
            return bytes(ss), bytes(ct)

    def decaps(sk: bytes, ct: bytes) -> bytes:
        with _oqs().KeyEncapsulation(_nombre_oqs(nombre), sk) as k:
            if len(ct) != k.details["length_ciphertext"]:
                raise ValueError("longitud del ciphertext")
            return bytes(k.decap_secret(ct))

    return keygen, encaps, decaps


def disponible(nombre: str) -> bool:
    if nombre.startswith("HQC"):
        return _nombre_oqs(nombre) is not None
    return nombre in _FABRICAS


_FABRICAS: dict[str, tuple[str, str, Callable[[], tuple[Callable, Callable, Callable]]]] = {
    "X25519": ("curvas elípticas", "cryptography (OpenSSL)", lambda: (_x25519_keygen, _x25519_encaps, _x25519_decaps)),
    "P-384": ("curvas elípticas", "cryptography (OpenSSL)", lambda: (_p384_keygen, _p384_encaps, _p384_decaps)),
    "ML-KEM-768": ("retículos", "nuestro ML-KEM (Fase 3)", lambda: _mlkem(KEM_768)),
    "ML-KEM-1024": ("retículos", "nuestro ML-KEM (Fase 3)", lambda: _mlkem(KEM_1024)),
    "HQC-192": ("códigos", "liboqs (C)", lambda: _hqc("HQC-192")),
    "HQC-256": ("códigos", "liboqs (C)", lambda: _hqc("HQC-256")),
}


@cache
def kem(nombre: str) -> KEM:
    if nombre not in _FABRICAS:
        raise ErrorPrimitiva(f"KEM desconocido: {nombre!r} (conozco {', '.join(_FABRICAS)})")
    if not disponible(nombre):
        raise ErrorPrimitiva(f"{nombre} no está disponible: hace falta liboqs (python scripts/instalar_liboqs.py)")
    familia, origen, fabrica = _FABRICAS[nombre]
    return KEM(nombre, familia, origen, *fabrica())


# ---------------------------------------------------------------------------
# Firma híbrida ECDSA P-384 + ML-DSA-65
# ---------------------------------------------------------------------------
CONTEXTO_MLDSA = b"CryptoSerac v2"       # separa nuestras firmas ML-DSA de cualquier otro uso (FIPS 204)


def _mldsa():
    from dilithium_py.ml_dsa import ML_DSA_65

    return ML_DSA_65


@dataclass(frozen=True)
class PublicaHibrida:
    """Lo que el cliente conoce de antemano del servidor (como un certificado "fijado")."""

    ecdsa: bytes        # punto P-384 sin comprimir (97 bytes)
    mldsa: bytes        # clave pública ML-DSA-65 (1952 bytes)

    def codificar(self) -> bytes:
        return campos(self.ecdsa, self.mldsa)

    @classmethod
    def decodificar(cls, datos: bytes) -> PublicaHibrida:
        return cls(*leer_campos(datos, 2))

    def comprobar(self, mensaje: bytes, firma: bytes) -> dict[str, bool]:
        """Comprueba las DOS firmas por separado (para poder enseñarlo en la demo)."""
        try:
            f_ecdsa, f_mldsa = leer_campos(firma, 2)
        except ErrorPrimitiva:
            return {"ECDSA P-384": False, "ML-DSA-65": False}
        try:
            ec.EllipticCurvePublicKey.from_encoded_point(_P384, self.ecdsa).verify(
                f_ecdsa, mensaje, ec.ECDSA(hashes.SHA384()))
            ok_ecdsa = True
        except (InvalidSignature, ValueError):
            ok_ecdsa = False
        try:
            ok_mldsa = bool(_mldsa().verify(self.mldsa, mensaje, f_mldsa, ctx=CONTEXTO_MLDSA))
        except (ValueError, IndexError):
            ok_mldsa = False
        return {"ECDSA P-384": ok_ecdsa, "ML-DSA-65": ok_mldsa}

    def verificar(self, mensaje: bytes, firma: bytes) -> None:
        """Regla del híbrido: valen las dos o no vale ninguna."""
        r = self.comprobar(mensaje, firma)
        if not all(r.values()):
            malas = ", ".join(n for n, ok in r.items() if not ok)
            raise ErrorPrimitiva(f"firma híbrida no válida (falla: {malas})")


@dataclass
class IdentidadHibrida:
    """Claves de LARGA duración del servidor. Solo firman: nunca cifran nada."""

    ecdsa: ec.EllipticCurvePrivateKey
    mldsa_pk: bytes
    mldsa_sk: bytes

    @classmethod
    def generar(cls) -> IdentidadHibrida:
        pk, sk = _mldsa().keygen()
        return cls(ec.generate_private_key(_P384), pk, sk)

    def publica(self) -> PublicaHibrida:
        return PublicaHibrida(_punto(self.ecdsa.public_key()), self.mldsa_pk)

    def firmar(self, mensaje: bytes) -> bytes:
        return campos(self.ecdsa.sign(mensaje, ec.ECDSA(hashes.SHA384())),
                      _mldsa().sign(self.mldsa_sk, mensaje, ctx=CONTEXTO_MLDSA))
