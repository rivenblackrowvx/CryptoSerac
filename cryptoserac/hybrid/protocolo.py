"""Protocolo de juguete inspirado en TLS 1.3, con crypto-agility: el perfil (config/crypto_profile.toml)
dice qué KEMs se combinan. El código de aquí no menciona ningún algoritmo concreto.

Mensajes (cada uno en una "trama": 1 byte de tipo + 4 bytes de longitud + contenido; dentro, campos con
longitud para que ninguno se coma al siguiente):

  ClientHello  = versión ‖ [perfil, aleatorio_cliente(32), pk_1, …, pk_n]
  ServerHello  = [aleatorio_servidor(32), ct_1, …, ct_n, firma_híbrida]
  Datos        = AES-256-GCM(registro)

Secreto de sesión (programa de claves):
    secreto = ss_1 ‖ … ‖ ss_n              (en el orden del perfil: primero el clásico, luego el PQC)
    claves  = HKDF-SHA256(secreto, sal, info = etiqueta ‖ SHA-256(ClientHello ‖ ServerHello))
  Intuición: todos los secretos entran en la misma "batidora" junto con el resumen de la conversación
  inicial. Para sacar las claves hay que tener TODOS; con uno menos, sale ruido.
  (TLS con X25519MLKEM768 pone ML-KEM delante por un detalle de certificación FIPS; aquí seguimos el
  orden del perfil. Lo importante es que el orden sea fijo y los tamaños también.)

Autenticación: el servidor firma el transcript con su identidad híbrida ECDSA P-384 + ML-DSA-65 y el
cliente exige LAS DOS firmas. El perfil va dentro del ClientHello firmado → si alguien lo cambia por el
camino (downgrade a "clasico"), la firma no cuadra y el cliente corta.

Secreto hacia delante: todas las claves de los KEM son EFÍMERAS (nuevas en cada sesión) y se tiran al
acabar. Las claves de larga duración del servidor solo firman.

Proyecto educativo: protocolo simplificado (sin X.509, sin "Finished", sin reanudación). No usar en producción.
"""

from __future__ import annotations

import hashlib
import os
import struct
from dataclasses import dataclass, field

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from cryptoserac.hybrid import primitivas as pr
from cryptoserac.hybrid.perfiles import Perfil

VERSION = 2
T_CLIENT_HELLO, T_SERVER_HELLO, T_DATOS = 1, 2, 23   # 23: el mismo número que "application_data" en TLS
SAL = b"CryptoSerac v2"
ETIQUETA_FIRMA = b"CryptoSerac ServerHello v2 "      # separa el uso de la firma de cualquier otro
ETIQUETA_CLAVES = b"CryptoSerac claves v2 "
LONG_CLAVES = 32 + 32 + 12 + 12                       # clave c->s, clave s->c, IV c->s, IV s->c


class ErrorProtocolo(Exception):
    """Mensaje mal formado o autenticación fallida: hay que cortar la conexión."""


# ---------------------------------------------------------------------------
# Tramas
# ---------------------------------------------------------------------------
def trama(tipo: int, contenido: bytes) -> bytes:
    return struct.pack(">BI", tipo, len(contenido)) + contenido


def leer_tramas(datos: bytes) -> list[tuple[int, bytes]]:
    """Parte un flujo de bytes en tramas completas (lo usa también el atacante con la captura)."""
    tramas, i = [], 0
    while i + 5 <= len(datos):
        tipo, n = struct.unpack(">BI", datos[i:i + 5])
        if i + 5 + n > len(datos):
            break
        tramas.append((tipo, datos[i + 5:i + 5 + n]))
        i += 5 + n
    return tramas


# ---------------------------------------------------------------------------
# Hellos
# ---------------------------------------------------------------------------
@dataclass
class ClientHello:
    perfil: str
    aleatorio: bytes
    pks: list[bytes]

    def codificar(self) -> bytes:
        return bytes([VERSION]) + pr.campos(self.perfil.encode(), self.aleatorio, *self.pks)

    @staticmethod
    def perfil_de(b: bytes) -> str:
        """Lee solo el perfil (el atacante lo necesita para saber cuántos campos vienen)."""
        if len(b) < 5 or b[0] != VERSION:
            raise ErrorProtocolo("ClientHello de otra versión o vacío")
        (lon,) = struct.unpack(">I", b[1:5])
        return b[5:5 + lon].decode("utf-8", errors="replace")

    @classmethod
    def decodificar(cls, b: bytes, perfiles: dict[str, Perfil]) -> ClientHello:
        pid = cls.perfil_de(b)
        if pid not in perfiles:
            raise ErrorProtocolo(f"perfil {pid!r} no admitido")
        kems = perfiles[pid].primitivas()
        try:
            _, aleatorio, *pks = pr.leer_campos(b[1:], 2 + len(kems))
        except pr.ErrorPrimitiva as e:
            raise ErrorProtocolo(f"ClientHello mal formado: {e}") from e
        if len(aleatorio) != 32 or any(len(pk) != k.tamanos["pk"] for pk, k in zip(pks, kems, strict=True)):
            raise ErrorProtocolo("ClientHello con tamaños que no son los del perfil")
        return cls(pid, aleatorio, pks)


@dataclass
class ServerHello:
    aleatorio: bytes
    cts: list[bytes]
    firma: bytes = b""

    def sin_firma(self) -> bytes:
        return pr.campos(self.aleatorio, *self.cts)

    def codificar(self) -> bytes:
        return self.sin_firma() + pr.campos(self.firma)

    @staticmethod
    def partir(b: bytes) -> tuple[bytes, bytes]:
        """(lo firmado, la firma) sin interpretar nada más: primero se autentica, luego se parsea."""
        try:
            *resto, firma = pr.leer_todos(b)
        except (pr.ErrorPrimitiva, ValueError) as e:
            raise ErrorProtocolo("ServerHello mal formado") from e
        return pr.campos(*resto), firma

    @classmethod
    def decodificar(cls, b: bytes, perfil: Perfil) -> ServerHello:
        kems = perfil.primitivas()
        try:
            aleatorio, *cts, firma = pr.leer_campos(b, 2 + len(kems))
        except pr.ErrorPrimitiva as e:
            raise ErrorProtocolo(f"ServerHello mal formado: {e}") from e
        if len(aleatorio) != 32 or any(len(ct) != k.tamanos["ct"] for ct, k in zip(cts, kems, strict=True)):
            raise ErrorProtocolo("ServerHello con tamaños que no son los del perfil")
        return cls(aleatorio, cts, firma)


def a_firmar(ch: bytes, sh_sin_firma: bytes) -> bytes:
    return ETIQUETA_FIRMA + hashlib.sha256(ch + sh_sin_firma).digest()


# ---------------------------------------------------------------------------
# Programa de claves
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Claves:
    c2s: bytes
    s2c: bytes
    iv_c2s: bytes
    iv_s2c: bytes


def combinar(secretos: list[bytes]) -> bytes:
    """ss_clásico ‖ ss_PQC (en el orden del perfil). Longitudes fijas por perfil → sin ambigüedad."""
    return b"".join(secretos)


def derivar_claves(secreto: bytes, ch: bytes, sh: bytes) -> Claves:
    """HKDF-SHA256(secreto) con el transcript (ClientHello ‖ ServerHello) en el 'info'.

    Meter el transcript ata las claves a ESTA conversación: si alguien cambiara un solo byte de los
    hellos (incluido el perfil), saldrían claves distintas.
    """
    th = hashlib.sha256(ch + sh).digest()
    material = HKDF(algorithm=hashes.SHA256(), length=LONG_CLAVES, salt=SAL,
                    info=ETIQUETA_CLAVES + th).derive(secreto)
    return Claves(material[:32], material[32:64], material[64:76], material[76:88])


# ---------------------------------------------------------------------------
# Capa de registro: AES-256-GCM con número de secuencia
# ---------------------------------------------------------------------------
@dataclass
class Canal:
    """Un sentido de la conversación (cliente->servidor o al revés)."""

    clave: bytes
    iv: bytes
    seq: int = 0

    def _nonce(self) -> bytes:
        # Como en TLS 1.3: IV fijo xor número de secuencia. Nunca se repite un nonce
        # con la misma clave (la lección de la Fase 4).
        return bytes(a ^ b for a, b in zip(self.iv, self.seq.to_bytes(12, "big"), strict=True))

    def cifrar(self, texto: bytes) -> bytes:
        aad = struct.pack(">BQ", T_DATOS, self.seq)   # el tipo y la secuencia van autenticados
        c = AESGCM(self.clave).encrypt(self._nonce(), texto, aad)
        self.seq += 1
        return c

    def descifrar(self, c: bytes) -> bytes:
        aad = struct.pack(">BQ", T_DATOS, self.seq)
        texto = AESGCM(self.clave).decrypt(self._nonce(), c, aad)   # InvalidTag si algo no cuadra
        self.seq += 1
        return texto


@dataclass
class Sesion:
    perfil: str
    enviar: Canal
    recibir: Canal
    transcript: bytes
    medidas: dict = field(default_factory=dict)


def _sesion(perfil: str, claves: Claves, soy_cliente: bool, ch: bytes, sh: bytes) -> Sesion:
    c2s, s2c = Canal(claves.c2s, claves.iv_c2s), Canal(claves.s2c, claves.iv_s2c)
    return Sesion(perfil, c2s if soy_cliente else s2c, s2c if soy_cliente else c2s, ch + sh)


# ---------------------------------------------------------------------------
# Lado cliente
# ---------------------------------------------------------------------------
class Cliente:
    def __init__(self, perfil: Perfil, clave_servidor: pr.PublicaHibrida, chuleta=None) -> None:
        self.perfil = perfil
        self.kems = perfil.primitivas()
        self.clave_servidor = clave_servidor
        self.pares = [k.keygen() for k in self.kems]                        # todas efímeras
        self.ch = ClientHello(perfil.id, os.urandom(32), [pk for pk, _ in self.pares])
        if chuleta is not None:  # SOLO para la simulación del HNDL (ver qday.py)
            for k, (pk, sk) in zip(self.kems, self.pares, strict=True):
                chuleta.apuntar(k.nombre, pk, sk)

    def hola(self) -> bytes:
        return self.ch.codificar()

    def terminar(self, sh_bytes: bytes) -> Sesion:
        ch_bytes = self.hola()
        firmado, firma = ServerHello.partir(sh_bytes)
        try:
            # Se firma sobre NUESTRO ClientHello: si alguien lo cambió por el camino (p. ej. a "clasico"),
            # el servidor firmó otro y aquí no cuadra.
            self.clave_servidor.verificar(a_firmar(ch_bytes, firmado), firma)
        except pr.ErrorPrimitiva as e:
            raise ErrorProtocolo(f"¡{e}! Posible ataque de hombre en medio o de downgrade.") from e
        sh = ServerHello.decodificar(sh_bytes, self.perfil)
        try:
            secretos = [k.decaps(sk, ct) for k, (_, sk), ct in zip(self.kems, self.pares, sh.cts, strict=True)]
        except pr.ErrorPrimitiva as e:
            raise ErrorProtocolo(str(e)) from e
        sesion = _sesion(self.perfil.id, derivar_claves(combinar(secretos), ch_bytes, sh_bytes), True,
                         ch_bytes, sh_bytes)
        # Tiramos las claves efímeras: a partir de aquí ni nosotros podemos rehacer el secreto.
        self.pares = []
        return sesion


# ---------------------------------------------------------------------------
# Lado servidor
# ---------------------------------------------------------------------------
class Servidor:
    def __init__(self, identidad: pr.IdentidadHibrida, perfiles: dict[str, Perfil]) -> None:
        self.identidad = identidad   # claves de LARGA duración: solo firman
        self.perfiles = {i: p for i, p in perfiles.items() if p.disponible}   # lo que este servidor acepta

    def responder(self, ch_bytes: bytes) -> tuple[bytes, Sesion]:
        ch = ClientHello.decodificar(ch_bytes, self.perfiles)
        kems = self.perfiles[ch.perfil].primitivas()
        try:
            pares = [k.encaps(pk) for k, pk in zip(kems, ch.pks, strict=True)]
        except pr.ErrorPrimitiva as e:
            raise ErrorProtocolo(str(e)) from e
        sh = ServerHello(os.urandom(32), [ct for _, ct in pares])
        sh.firma = self.identidad.firmar(a_firmar(ch_bytes, sh.sin_firma()))
        sh_bytes = sh.codificar()
        claves = derivar_claves(combinar([ss for ss, _ in pares]), ch_bytes, sh_bytes)
        return sh_bytes, _sesion(ch.perfil, claves, False, ch_bytes, sh_bytes)
