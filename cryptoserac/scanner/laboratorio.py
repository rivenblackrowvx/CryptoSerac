"""Laboratorio local para el "antes / después": un servidor TLS y uno SSH en 127.0.0.1, SIN root.

En vez de tocar mi servidor de verdad (eso necesita sudo y es cosa mía), el proyecto levanta dos servicios de
usuario en los puertos de la lista blanca marcados `laboratorio = true`:
  - TLS: `openssl s_server` con su certificado;
  - SSH: `sshd` en primer plano con sus claves de host (sin root solo se llega al intercambio de claves: el
    escáner no necesita más).
Dos configuraciones: "antes" (la típica de un servidor sin revisar) y "despues" (endurecida, con PQC).
Todo vive en demo/tmp/laboratorio y se para al salir del `with`.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
from pathlib import Path

from cryptoserac.rutas import RAIZ
from cryptoserac.scanner.listablanca import ListaBlanca
from cryptoserac.scanner.tls import entorno_laxo

CARPETA = RAIZ / "demo" / "tmp" / "laboratorio"
CLAVES = CARPETA / "claves"
SSHD = Path("/usr/sbin/sshd")

ESTADOS: dict[str, dict] = {
    "antes": {
        "titulo": "Antes: servidor sin revisar",
        "tls": {"protocolos": ("TLSv1", "TLSv1.2"), "grupos": "x25519:secp256r1",
                "certificado": ("rsa:2048", "sha256"), "permisos_clave": 0o644},
        "ssh": {"claves": (("rsa", "2048"), ("ecdsa", "256")),
                "KexAlgorithms": "curve25519-sha256,ecdh-sha2-nistp256,diffie-hellman-group14-sha1",
                "HostKeyAlgorithms": "ssh-rsa,rsa-sha2-256,ecdsa-sha2-nistp256",
                "Ciphers": "aes128-ctr,aes256-cbc,chacha20-poly1305@openssh.com",
                "MACs": "hmac-sha1,hmac-sha2-256"},
    },
    "despues": {
        "titulo": "Después: endurecido con PQC",
        "tls": {"protocolos": ("TLSv1.3", "TLSv1.3"), "grupos": "X25519MLKEM768:SecP384r1MLKEM1024",
                "certificado": ("ec:P-384", "sha384"), "permisos_clave": 0o600},
        "ssh": {"claves": (("ed25519", ""),),
                "KexAlgorithms": "mlkem768x25519-sha256,mlkem1024nistp384-sha384",
                "HostKeyAlgorithms": "ssh-ed25519",
                "Ciphers": "chacha20-poly1305@openssh.com,aes256-gcm@openssh.com",
                "MACs": "hmac-sha2-512-etm@openssh.com"},
    },
}


def disponible() -> str | None:
    """None si se puede montar; si no, el motivo."""
    if shutil.which("openssl") is None:
        return "falta openssl"
    if not SSHD.exists() or shutil.which("ssh-keygen") is None:
        return "falta OpenSSH (sshd / ssh-keygen)"
    return None


def _versiones_tls(desde: str, hasta: str) -> str:
    todas = ("TLSv1", "TLSv1.1", "TLSv1.2", "TLSv1.3")
    return " ".join(todas[todas.index(desde):todas.index(hasta) + 1])


def cambios(estado: str = "despues") -> dict[str, list[tuple[str, str]]]:
    """Lo que cambia entre "antes" y `estado`, escrito como en los ficheros reales (sshd_config y nginx)."""
    a, d = ESTADOS["antes"], ESTADOS[estado]
    claves = [" + ".join(f"{t} {b}".strip() for t, b in e["ssh"]["claves"]) for e in (a, d)]
    ssh = [(f"# claves de host: {claves[0]}", f"# claves de host: {claves[1]}")]
    ssh += [(f"{k} {a['ssh'][k]}", f"{k} {d['ssh'][k]}") for k in ("KexAlgorithms", "HostKeyAlgorithms", "Ciphers",
                                                                    "MACs")]
    ta, td = a["tls"], d["tls"]
    cert = {"rsa:2048": "rsa2048", "ec:P-384": "p384"}
    tls = [(f"ssl_protocols {_versiones_tls(*ta['protocolos'])};",
            f"ssl_protocols {_versiones_tls(*td['protocolos'])};"),
           (f"ssl_ecdh_curve {ta['grupos']};", f"ssl_ecdh_curve {td['grupos']};"),
           (f"ssl_certificate cert_{cert[ta['certificado'][0]]}_{ta['certificado'][1]}.pem;",
            f"ssl_certificate cert_{cert[td['certificado'][0]]}_{td['certificado'][1]}.pem;"),
           (f"# chmod {oct(ta['permisos_clave'])[2:]} clave.pem", f"# chmod {oct(td['permisos_clave'])[2:]} clave.pem")]
    return {"sshd_config": ssh, "nginx (TLS)": tls}


def _esperar_puerto(puerto: int, segundos: float = 8) -> None:
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        try:
            with socket.create_connection(("127.0.0.1", puerto), timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"el laboratorio no abrió el puerto {puerto}")


class Laboratorio:
    def __init__(self, lista: ListaBlanca, estado: str) -> None:
        self.estado = estado
        self.cfg = ESTADOS[estado]
        lab = [o for o in lista.objetivos if o.laboratorio]
        self.tls = next(o for o in lab if o.tipo == "tls")
        self.ssh = next(o for o in lab if o.tipo == "ssh")
        for o in (self.tls, self.ssh):
            if o.host != "127.0.0.1":                   # el laboratorio no sale de la máquina
                raise ValueError(f"{o.nombre}: un objetivo de laboratorio tiene que ser 127.0.0.1")
            lista.exigir(o.host, o.puerto, o.tipo)
        self.procesos: list[subprocess.Popen] = []

    def _claves(self) -> None:
        if CLAVES.exists():
            shutil.rmtree(CLAVES)
        CLAVES.mkdir(parents=True)
        t = self.cfg["tls"]
        alg, hash_ = t["certificado"]
        opts = ["-newkey", "rsa:" + alg.split(":")[1]] if alg.startswith("rsa") else \
            ["-newkey", "ec", "-pkeyopt", f"ec_paramgen_curve:{alg.split(':')[1]}"]
        subprocess.run(["openssl", "req", "-x509", *opts, f"-{hash_}", "-nodes", "-days", "90",
                        "-subj", f"/CN=laboratorio-{self.estado}.cryptoserac.local",
                        "-keyout", str(CLAVES / "tls_clave.pem"), "-out", str(CLAVES / "tls_cert.pem")],
                       check=True, capture_output=True)
        os.chmod(CLAVES / "tls_clave.pem", t["permisos_clave"])
        for tipo, bits in self.cfg["ssh"]["claves"]:
            subprocess.run(["ssh-keygen", "-q", "-t", tipo, *(["-b", bits] if bits else []), "-N", "", "-C",
                            f"laboratorio-{self.estado}", "-f", str(CLAVES / f"ssh_host_{tipo}_key")],
                           check=True, capture_output=True)

    def __enter__(self) -> Laboratorio:
        self._claves()
        s = self.cfg["ssh"]
        conf = CARPETA / "sshd_config"
        lineas = [f"ListenAddress {self.ssh.host}", f"Port {self.ssh.puerto}", f"PidFile {CARPETA / 'sshd.pid'}",
                  "StrictModes no", "PasswordAuthentication no", "KbdInteractiveAuthentication no",
                  "AuthorizedKeysFile none", *(f"HostKey {CLAVES / f'ssh_host_{t}_key'}" for t, _ in s["claves"]),
                  *(f"{k} {s[k]}" for k in ("KexAlgorithms", "HostKeyAlgorithms", "Ciphers", "MACs"))]
        conf.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        t = self.cfg["tls"]
        self._log = open(CARPETA / "sshd.log", "w")                                    # noqa: SIM115 (se cierra al salir)
        self.procesos.append(subprocess.Popen(
            [str(SSHD), "-D", "-e", "-f", str(conf)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=self._log))
        self.procesos.append(subprocess.Popen(
            ["openssl", "s_server", "-accept", f"{self.tls.host}:{self.tls.puerto}",
             "-cert", str(CLAVES / "tls_cert.pem"), "-key", str(CLAVES / "tls_clave.pem"),
             "-min_protocol", t["protocolos"][0],
             "-max_protocol", t["protocolos"][1], "-groups", t["grupos"], "-quiet"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=entorno_laxo()))
        try:
            _esperar_puerto(self.ssh.puerto)
            _esperar_puerto(self.tls.puerto)
        except RuntimeError:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *_) -> None:
        for p in self.procesos:
            p.terminate()
        for p in self.procesos:
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
        self.procesos = []
        if getattr(self, "_log", None):
            self._log.close()
            self._log = None
