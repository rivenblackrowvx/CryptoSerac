"""Sonda TLS: qué versiones, qué grupos de intercambio y qué certificado ofrece un servidor de MI lista blanca.

Usa `openssl s_client` (OpenSSL >= 3.5 ya habla X25519MLKEM768), una conexión por pregunta:
  - versiones: fuerzo -tls1 ... -tls1_3 y miro cuál cierra el handshake;
  - grupos: ofrezco UN solo grupo y miro cuál se negoció. ¡Ojo! Un servidor TLS 1.2 al que pido solo
    X25519MLKEM768 no falla: cae a DHE. Por eso cuenta como soportado solo si el negociado ES el pedido;
  - certificado: -showcerts y lo leo con `cryptography`.
El cliente usa una configuración de OpenSSL propia (solo para ESTE proceso) para poder preguntar también por
TLS 1.0/1.1, que las políticas de RHEL/Fedora prohíben (TLS 1.0 firma con SHA-1: lo bloquean con un parche
propio, `rh-allow-sha1-signatures`; otras distros ignoran esa línea). No se toca la configuración del sistema.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from functools import cache
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec, ed448, ed25519, rsa

from cryptoserac.scanner import clasificar as C
from cryptoserac.scanner.listablanca import ListaBlanca

VERSIONES = (("TLSv1", "-tls1"), ("TLSv1.1", "-tls1_1"), ("TLSv1.2", "-tls1_2"), ("TLSv1.3", "-tls1_3"))
GRUPOS = ("X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024", "x25519", "secp256r1", "secp384r1",
          "secp521r1")
LAXO = """openssl_conf = d
[d]
ssl_conf = s
alg_section = evp
[evp]
rh-allow-sha1-signatures = yes
[s]
system_default = sd
[sd]
MinProtocol = TLSv1
CipherString = DEFAULT@SECLEVEL=0
"""


@cache
def _conf_laxa() -> str:
    ruta = Path(tempfile.gettempdir()) / f"cryptoserac_openssl_laxo_{os.getuid()}.cnf"
    ruta.write_text(LAXO, encoding="utf-8")
    return str(ruta)


def entorno_laxo() -> dict[str, str]:
    return {**os.environ, "OPENSSL_CONF": _conf_laxa()}


def _s_client(host: str, puerto: int, *args: str, timeout: float = 10) -> str:
    try:
        r = subprocess.run(["openssl", "s_client", "-connect", f"{host}:{puerto}", *args], input="",
                           capture_output=True, text=True, timeout=timeout, env=entorno_laxo())
    except subprocess.TimeoutExpired:
        return ""
    return r.stdout + r.stderr


def _negociado(salida: str) -> dict[str, str]:
    """De la salida de `s_client -brief`: versión, suite y grupo (normalizado a nombres de OpenSSL)."""
    d = {}
    if m := re.search(r"Protocol version: (\S+)", salida):
        d["version"] = m.group(1)
    if m := re.search(r"Ciphersuite: (\S+)", salida):
        d["suite"] = m.group(1)
    if m := re.search(r"Negotiated TLS1\.3 group: (\S+)", salida):
        d["grupo"] = m.group(1)
    elif m := re.search(r"(?:Peer|Server) Temp Key: ([^\n]+)", salida):
        partes = [p.strip() for p in m.group(1).split(",")]
        if partes[0] == "X25519":
            d["grupo"] = "x25519"
        elif partes[0] == "ECDH":
            d["grupo"] = {"prime256v1": "secp256r1"}.get(partes[1], partes[1])
        elif partes[0] == "DH":
            d["grupo"] = f"DHE-{partes[1].split()[0]}"
    return d


def _clave_cert(cert: x509.Certificate) -> tuple[str, int]:
    k = cert.public_key()
    if isinstance(k, rsa.RSAPublicKey):
        return "RSA", k.key_size
    if isinstance(k, ec.EllipticCurvePublicKey):
        return {"secp256r1": "P-256", "secp384r1": "P-384", "secp521r1": "P-521"}.get(k.curve.name, k.curve.name), \
            k.curve.key_size
    if isinstance(k, ed25519.Ed25519PublicKey):
        return "Ed25519", 256
    if isinstance(k, ed448.Ed448PublicKey):
        return "Ed448", 456
    return type(k).__name__, 0


def describir_certificado(cert: x509.Certificate) -> dict:
    tipo, bits = _clave_cert(cert)
    try:
        firma = cert.signature_algorithm_oid._name
    except AttributeError:
        firma = cert.signature_algorithm_oid.dotted_string
    return {"tipo": tipo, "bits": bits, "firma": firma, "sujeto": cert.subject.rfc4514_string(),
            "emisor": cert.issuer.rfc4514_string(), "caduca": cert.not_valid_after_utc.date().isoformat(),
            "autofirmado": cert.subject == cert.issuer}


def sondear(lista: ListaBlanca, nombre: str, host: str, puerto: int) -> dict:
    lista.exigir(host, puerto, "tls")                         # ← la lista blanca manda, siempre lo primero
    if shutil.which("openssl") is None:
        raise RuntimeError("hace falta el comando openssl (>= 3.5 para ver los grupos híbridos)")
    versiones, suites = {}, {}
    for v, flag in VERSIONES:
        neg = _negociado(_s_client(host, puerto, flag, "-brief"))
        versiones[v] = neg.get("version") == v
        if versiones[v] and "suite" in neg:
            suites.setdefault(neg["suite"], v)              # la suite que sale con cada versión aceptada
    if not any(versiones.values()):
        return {"objetivo": nombre, "responde": False, "hallazgos": []}
    grupos, extra = {}, set()
    for g in GRUPOS:
        neg = _negociado(_s_client(host, puerto, "-groups", g, "-brief")).get("grupo", "")
        grupos[g] = neg == g
        if neg.startswith("DHE-"):
            extra.add(neg)                                    # pidió una curva y le dieron DH finito
    normal = _negociado(_s_client(host, puerto, "-brief"))
    pem = re.search(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", _s_client(host, puerto, "-showcerts"),
                    re.S)
    cert = describir_certificado(x509.load_pem_x509_certificate(pem.group(0).encode())) if pem else None

    H = []
    for v, ok in versiones.items():
        if ok:
            H.append(C.hallazgo(nombre, "TLS · versión", v, C.tls_version(v)))
    for g, ok in grupos.items():
        if ok:
            H.append(C.hallazgo(nombre, "TLS · grupo", g, C.grupo(g)))
    for g in sorted(extra):
        H.append(C.hallazgo(nombre, "TLS · grupo", g, C.grupo(g)))
    for s, v in suites.items():
        H.append(C.hallazgo(nombre, "TLS · suite", s, C.suite_tls(s), con=v))
    if cert:
        H.append(C.hallazgo(nombre, "TLS · certificado", C.etiqueta(cert["tipo"], cert["bits"]),
                            C.clave_publica(cert["tipo"], cert["bits"]), **cert))
        H.append(C.hallazgo(nombre, "TLS · firma del certificado", cert["firma"], C.firma_certificado(cert["firma"])))
    return {"objetivo": nombre, "tipo": "tls", "host": host, "puerto": puerto, "responde": True,
            "versiones": versiones, "grupos": grupos, "dh_finito": sorted(extra), "suites": suites,
            "por_defecto": normal, "certificado": cert, "hallazgos": H}
