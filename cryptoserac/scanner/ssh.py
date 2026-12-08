"""Sonda SSH: qué algoritmos ofrece un servidor de MI lista blanca, sin autenticarse.

1. Abro TCP, mando mi banner y leo el del servidor ("SSH-2.0-OpenSSH_10.2").
2. Leo su primer paquete: SSH_MSG_KEXINIT (RFC 4253, 7.1). Va EN CLARO y trae las listas de algoritmos:
   kex, claves de host, cifrados, MACs... Con eso ya sé si ofrece mlkem768x25519-sha256. Y corto.
3. `ssh-keyscan` me da las claves de host de verdad (tipo y tamaño). Tampoco se autentica.
"""

from __future__ import annotations

import shutil
import socket
import struct
import subprocess

from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa
from cryptography.hazmat.primitives.serialization import load_ssh_public_key

from cryptoserac.scanner import clasificar as C
from cryptoserac.scanner.listablanca import ListaBlanca

LISTAS = ("kex", "claves_host", "cifrados_c2s", "cifrados_s2c", "macs_c2s", "macs_s2c", "compresion_c2s",
          "compresion_s2c", "idiomas_c2s", "idiomas_s2c")
PSEUDO = ("ext-info-", "kex-strict-")          # no son algoritmos: son "banderas" dentro de la lista de kex


def _exacto(f, n: int) -> bytes:
    datos = f.read(n)
    if len(datos) != n:
        raise ConnectionError("el servidor cortó antes de tiempo")
    return datos


def kexinit(host: str, puerto: int, timeout: float = 8) -> tuple[str, dict[str, list[str]]]:
    with socket.create_connection((host, puerto), timeout=timeout) as s:
        s.sendall(b"SSH-2.0-CryptoSerac_inventario\r\n")
        f = s.makefile("rb")
        while not (linea := f.readline(256)).startswith(b"SSH-"):   # puede haber líneas antes del banner
            if not linea:
                raise ConnectionError("no es un servidor SSH")
        banner = linea.decode(errors="replace").strip()
        longitud, relleno = struct.unpack(">IB", _exacto(f, 5))
        if not 16 <= longitud <= 35000:
            raise ConnectionError("paquete KEXINIT con longitud absurda")
        carga = _exacto(f, longitud - 1)[: longitud - 1 - relleno]
    if carga[0] != 20:                                                  # 20 = SSH_MSG_KEXINIT
        raise ConnectionError(f"se esperaba KEXINIT y llegó el mensaje {carga[0]}")
    i, listas = 17, {}                                                  # 1 byte de tipo + 16 de cookie
    for nombre in LISTAS:
        (n,) = struct.unpack(">I", carga[i:i + 4])
        texto = carga[i + 4:i + 4 + n].decode()
        listas[nombre] = texto.split(",") if texto else []
        i += 4 + n
    return banner, listas


def claves_host(host: str, puerto: int) -> list[dict]:
    if shutil.which("ssh-keyscan") is None:
        return []
    r = subprocess.run(["ssh-keyscan", "-T", "5", "-p", str(puerto), "-t", "rsa,ecdsa,ed25519", host],
                       capture_output=True, text=True, timeout=30)
    claves = []
    for linea in r.stdout.splitlines():
        if linea.startswith("#") or len(linea.split()) < 3:
            continue
        _, tipo, b64 = linea.split()[:3]
        k = load_ssh_public_key(f"{tipo} {b64}".encode())
        if isinstance(k, rsa.RSAPublicKey):
            claves.append({"tipo": "RSA", "bits": k.key_size, "ssh": tipo})
        elif isinstance(k, ec.EllipticCurvePublicKey):
            claves.append({"tipo": {"secp256r1": "P-256", "secp384r1": "P-384"}.get(k.curve.name, k.curve.name),
                           "bits": k.curve.key_size, "ssh": tipo})
        elif isinstance(k, ed25519.Ed25519PublicKey):
            claves.append({"tipo": "Ed25519", "bits": 256, "ssh": tipo})
    return claves


def sondear(lista: ListaBlanca, nombre: str, host: str, puerto: int) -> dict:
    lista.exigir(host, puerto, "ssh")                         # ← la lista blanca manda, siempre lo primero
    try:
        banner, listas = kexinit(host, puerto)
    except OSError as e:
        return {"objetivo": nombre, "responde": False, "error": str(e), "hallazgos": []}
    claves = claves_host(host, puerto)
    H = []
    for k in listas["kex"]:
        if not k.startswith(PSEUDO):
            H.append(C.hallazgo(nombre, "SSH · kex", k, C.ssh_kex(k)))
    for a in listas["claves_host"]:
        H.append(C.hallazgo(nombre, "SSH · firma de host", a, C.ssh_hostkey_alg(a)))
    for k in claves:
        H.append(C.hallazgo(nombre, "SSH · clave de host", C.etiqueta(k["tipo"], k["bits"]),
                            C.clave_publica(k["tipo"], k["bits"]), **k))
    for c in listas["cifrados_s2c"]:
        H.append(C.hallazgo(nombre, "SSH · cifrado", c, C.cifrado(c)))
    for m in listas["macs_s2c"]:
        H.append(C.hallazgo(nombre, "SSH · MAC", m, C.mac(m)))
    return {"objetivo": nombre, "tipo": "ssh", "host": host, "puerto": puerto, "responde": True, "banner": banner,
            "listas": listas, "claves_host": claves, "hallazgos": H}
