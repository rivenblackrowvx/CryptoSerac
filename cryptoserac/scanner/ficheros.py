"""Sonda de ficheros: certificados y claves en las carpetas que YO indico en config/allowed_hosts.toml.

- Certificados X.509 (PEM o DER) y claves públicas SSH (.pub): tipo, tamaño, firma, caducidad.
- Claves PRIVADAS: solo la cabecera (qué tipo es) y los PERMISOS. Nunca se carga, se imprime ni se copia su
  contenido: un inventario no necesita el secreto. Una privada legible por otros usuarios es un hallazgo rojo.
No se recorren subcarpetas ni se siguen enlaces: solo lo que he puesto.
"""

from __future__ import annotations

import re
import stat
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.serialization import load_ssh_public_key

from cryptoserac.rutas import RAIZ
from cryptoserac.scanner import clasificar as C
from cryptoserac.scanner.tls import _clave_cert, describir_certificado

MAX_BYTES = 256 * 1024
CABECERAS = {"RSA PRIVATE KEY": "RSA", "EC PRIVATE KEY": "EC", "OPENSSH PRIVATE KEY": "OpenSSH",
             "PRIVATE KEY": "PKCS#8", "ENCRYPTED PRIVATE KEY": "PKCS#8 cifrada", "DSA PRIVATE KEY": "DSA"}


def _publica_ssh(texto: str) -> tuple[str, int] | None:
    partes = texto.split()
    if len(partes) < 2 or not partes[0].startswith(("ssh-", "ecdsa-")):
        return None
    try:
        k = load_ssh_public_key(f"{partes[0]} {partes[1]}".encode())
    except ValueError:
        return None

    class _Falso:                       # reutilizamos _clave_cert, que espera algo con public_key()
        def public_key(self):
            return k
    return _clave_cert(_Falso())


def analizar(ruta: Path, etiqueta: str) -> list[C.Hallazgo]:
    H = []
    if ruta.is_symlink() or not ruta.is_file() or ruta.stat().st_size > MAX_BYTES:
        return H
    crudo = ruta.read_bytes()
    texto = crudo.decode("latin-1")
    nombre = f"{etiqueta}/{ruta.name}"
    if m := re.search(r"-----BEGIN ((?:\w+ )*PRIVATE KEY)-----", texto):
        tipo = CABECERAS.get(m.group(1), m.group(1))
        modo = stat.S_IMODE(ruta.stat().st_mode)
        H.append(C.hallazgo(nombre, "fichero · clave privada", tipo,
                            ("verde", f"clave privada {tipo}: inventariada (contenido no leído)", "sin cambios", None),
                            permisos=f"{modo:o}"))
        if modo & 0o077:
            H.append(C.hallazgo(nombre, "fichero · permisos", f"{modo:o}",
                                ("rojo", f"clave privada legible por otros usuarios ({modo:o})",
                                 f"chmod 600 {ruta.name}", None), permisos=f"{modo:o}"))
        return H                                      # de una privada no miramos nada más
    certs = []
    for pem in re.findall(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", texto, re.S):
        certs.append(x509.load_pem_x509_certificate(pem.encode()))
    if not certs and ruta.suffix.lower() in (".der", ".cer", ".crt"):
        try:
            certs.append(x509.load_der_x509_certificate(crudo))
        except ValueError:
            pass
    for cert in certs:
        d = describir_certificado(cert)
        H.append(C.hallazgo(nombre, "fichero · certificado", C.etiqueta(d["tipo"], d["bits"]),
                            C.clave_publica(d["tipo"], d["bits"]), **d))
        H.append(C.hallazgo(nombre, "fichero · firma del certificado", d["firma"], C.firma_certificado(d["firma"])))
    if not certs and (pub := _publica_ssh(texto)):
        H.append(C.hallazgo(nombre, "fichero · clave pública", C.etiqueta(*pub), C.clave_publica(*pub)))
    return H


def mostrar(ruta: Path) -> str:
    """Ruta sin datos personales: relativa al repo, o con ~ en vez de /home/<usuario>."""
    if ruta.is_relative_to(RAIZ):
        return str(ruta.relative_to(RAIZ))
    if ruta.is_relative_to(Path.home()):
        return "~/" + str(ruta.relative_to(Path.home()))
    return str(ruta)


def sondear(rutas: tuple[Path, ...]) -> dict:
    H, vistos = [], 0
    for base in rutas:
        candidatos = [base] if base.is_file() else sorted(p for p in base.glob("*") if p.is_file()) if base.is_dir() \
            else []
        for p in candidatos:
            vistos += 1
            H.extend(analizar(p, base.name))
    return {"objetivo": "ficheros", "tipo": "ficheros", "rutas": [mostrar(r) for r in rutas], "ficheros_vistos": vistos,
            "responde": True, "hallazgos": H}
