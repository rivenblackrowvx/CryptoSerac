"""Harvest now, decrypt later: el atacante que graba hoy y descifra el día que rompe algo.

1. HOY: un espía en el camino de red graba TODO el tráfico. No puede leer nada (AES-256-GCM).
2. AÑOS DESPUÉS: el atacante sabe romper ciertos algoritmos. Lo SIMULAMOS con un oráculo:
     - Escenario "Q-Day": un ordenador cuántico con Shor rompe X25519 y P-384 (curvas elípticas).
     - Escenario "cae ML-KEM": además, un avance (hipotético) contra retículos rompe ML-KEM.
   Como no tenemos esos ordenadores ni ese avance, durante la demo el cliente apunta sus claves
   privadas EFÍMERAS en una "chuleta" y el oráculo se las da al atacante, PERO solo las de los
   algoritmos que en ese escenario están rotos. Las demás siguen siendo un muro.
3. Con cada clave privada rota, el atacante rehace ese secreto. Si le falta UNO solo, HKDF da otras
   claves y AES-GCM rechaza cada mensaje (InvalidTag).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.exceptions import InvalidTag

from cryptoserac.hybrid import primitivas as pr
from cryptoserac.hybrid import protocolo as P
from cryptoserac.hybrid.perfiles import Perfil

CLASICOS = frozenset({"X25519", "P-384"})
RETICULOS = frozenset({"ML-KEM-768", "ML-KEM-1024"})
ESCENARIOS = {
    "qday": ("Q-Day: Shor rompe las curvas elípticas", CLASICOS),
    "cae_mlkem": ("Q-Day y además cae ML-KEM (supuesto)", CLASICOS | RETICULOS),
}


class NoSeRompe(Exception):
    """En este escenario nadie sabe romper ese algoritmo."""


def motivo(nombre: str) -> str:
    if nombre.startswith("ML-KEM"):
        return f"{nombre}: Shor no sirve contra retículos (Module-LWE) y su clave nunca viajó por la red"
    if nombre.startswith("HQC"):
        return f"{nombre}: se basa en códigos correctores, no en retículos; aquí nadie lo ha roto"
    return f"{nombre}: en este escenario sigue en pie"


@dataclass
class Chuleta:
    """Lo que el cliente apunta durante la demo (clave pública → privada de cada KEM efímero)."""

    claves: dict[tuple[str, bytes], bytes] = field(default_factory=dict)

    def apuntar(self, alg: str, pk: bytes, sk: bytes) -> None:
        self.claves[(alg, pk)] = sk


@dataclass
class Oraculo:
    """Simula al atacante del futuro: rompe SOLO los algoritmos de `rotos`."""

    chuleta: Chuleta
    rotos: frozenset[str]
    consultas: int = 0

    def romper(self, alg: str, pk: bytes) -> bytes:
        if alg not in self.rotos:
            raise NoSeRompe(motivo(alg))
        self.consultas += 1
        if (alg, pk) not in self.chuleta.claves:
            raise KeyError("el oráculo no conoce esta clave (¿no se apuntó en la demo?)")
        return self.chuleta.claves[(alg, pk)]


# ---------------------------------------------------------------------------
# Captura de tráfico (la "grabación" del espía)
# ---------------------------------------------------------------------------
def guardar_captura(ruta: Path, trozos: list[tuple[float, str, bytes]]) -> Path:
    """Formato propio y legible: una línea JSON por trozo (instante, sentido, bytes en hex)."""
    with Path(ruta).open("w", encoding="utf-8") as f:
        for t, sentido, datos in trozos:
            f.write(json.dumps({"t": round(t, 6), "dir": sentido, "hex": datos.hex()}) + "\n")
    return Path(ruta)


def cargar_captura(ruta: Path) -> dict[str, bytes]:
    flujos = {"c2s": b"", "s2c": b""}
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        flujos[r["dir"]] += bytes.fromhex(r["hex"])
    return flujos


@dataclass
class Grabacion:
    """Lo que el atacante entiende de una captura sin saber ninguna clave."""

    perfil: str
    ch_bytes: bytes
    sh_bytes: bytes
    c2s: list[bytes]
    s2c: list[bytes]

    @property
    def bytes_handshake(self) -> int:
        return len(self.ch_bytes) + len(self.sh_bytes)


def analizar(flujos: dict[str, bytes]) -> Grabacion:
    c2s = P.leer_tramas(flujos["c2s"])
    s2c = P.leer_tramas(flujos["s2c"])
    if not c2s or c2s[0][0] != P.T_CLIENT_HELLO or not s2c or s2c[0][0] != P.T_SERVER_HELLO:
        raise P.ErrorProtocolo("la captura no empieza por un handshake")
    return Grabacion(P.ClientHello.perfil_de(c2s[0][1]), c2s[0][1], s2c[0][1],
                     [d for t, d in c2s[1:] if t == P.T_DATOS], [d for t, d in s2c[1:] if t == P.T_DATOS])


# ---------------------------------------------------------------------------
# El ataque
# ---------------------------------------------------------------------------
def ataque(g: Grabacion, perfiles: dict[str, Perfil], oraculo: Oraculo) -> dict:
    """Intenta leer una sesión grabada con lo que el oráculo sepa romper."""
    t0 = time.perf_counter()
    perfil = perfiles[g.perfil]
    ch = P.ClientHello.decodificar(g.ch_bytes, perfiles)
    sh = P.ServerHello.decodificar(g.sh_bytes, perfil)
    tam = f"{g.bytes_handshake:,}".replace(",", ".")
    pasos = [f"Handshake leído de la captura: {tam} bytes, perfil {perfil.nombre}"]
    secretos, rotos = [], []
    for k, pk, ct in zip(perfil.primitivas(), ch.pks, sh.cts, strict=True):
        try:
            sk = oraculo.romper(k.nombre, pk)
            secretos.append(k.decaps(sk, ct))
            rotos.append(k.nombre)
            pasos.append(f"roto: {k.nombre}, ya tiene su secreto")
        except NoSeRompe as e:
            # Sin la clave, lo mejor que puede hacer es adivinar: 2^(8·ss) posibilidades. Probamos ceros.
            secretos.append(bytes(k.tamanos["ss"]))
            pasos.append(f"en pie: {e}")
    claves = P.derivar_claves(P.combinar(secretos), g.ch_bytes, g.sh_bytes)
    r = {"perfil": perfil.id, "pasos": pasos, "rotos": rotos, "consultas": oraculo.consultas}
    try:
        canal_c, canal_s = P.Canal(claves.c2s, claves.iv_c2s), P.Canal(claves.s2c, claves.iv_s2c)
        cliente = [canal_c.descifrar(c).decode("utf-8", errors="replace") for c in g.c2s]
        servidor = [canal_s.descifrar(c).decode("utf-8", errors="replace") for c in g.s2c]
        pasos.append(f"AES-256-GCM: {len(cliente) + len(servidor)} mensajes descifrados")
        r.update(exito=True, cliente=cliente, servidor=servidor)
    except InvalidTag:
        pasos.append("AES-256-GCM rechaza el primer mensaje (InvalidTag): le falta un secreto")
        r.update(exito=False, cliente=[], servidor=[])
    r["segundos"] = time.perf_counter() - t0
    return r


def falsificar_firma_tras_qday(identidad: pr.IdentidadHibrida, mensaje: bytes) -> bytes:
    """Atacante que, tras el Q-Day, ya tiene la clave ECDSA del servidor (Shor) pero NO la de ML-DSA:
    firma bien la mitad clásica y se inventa la otra. La firma híbrida lo tiene que rechazar."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    from cryptoserac.hybrid.primitivas import _mldsa

    _, sk_falsa = _mldsa().keygen()
    return pr.campos(identidad.ecdsa.sign(mensaje, ec.ECDSA(hashes.SHA384())),
                     _mldsa().sign(sk_falsa, mensaje, ctx=pr.CONTEXTO_MLDSA))
