"""Semáforo 🟢🟡🔴 de cada algoritmo encontrado, alineado con el ranking de la Fase 1.

Si el algoritmo está en el ranking (cryptoserac/investigacion/datos.py, campo `clave`), se usan SU color y SU
recomendación: una sola fuente de verdad. Lo que el ranking no cubre (TLS 1.0, SHA-1, CBC, DH finito...) lleva
una regla propia, con el motivo escrito.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from cryptoserac.investigacion.datos import RANKING

RANK = {a.clave: a for a in RANKING}
ORDEN = {"rojo": 0, "ambar": 1, "verde": 2}


@dataclass(frozen=True)
class Hallazgo:
    objetivo: str
    categoria: str          # "TLS · versión", "SSH · kex", "fichero · clave privada"...
    algoritmo: str
    semaforo: str           # rojo | ambar | verde
    motivo: str
    recomendacion: str
    ranking: str | None = None
    detalle: dict = field(default_factory=dict)

    def como_dict(self) -> dict:
        return asdict(self)


def _rank(clave: str, motivo: str = "") -> tuple[str, str, str, str]:
    a = RANK[clave]
    motivo = motivo or f"{a.nombre}: {a.estado} (ataque cuántico: {a.ataque_cuantico})"
    return a.semaforo, motivo, a.recomendacion, clave


def _propio(semaforo: str, motivo: str, recomendacion: str) -> tuple[str, str, str, None]:
    return semaforo, motivo, recomendacion, None


def tls_version(v: str):
    if v in ("TLSv1", "TLSv1.1"):
        return _propio("rojo", f"{v} está retirado (RFC 8996, 2021)", "desactivar; mínimo TLS 1.2, mejor solo 1.3")
    if v == "TLSv1.2":
        return _propio("ambar", "TLS 1.2 no negocia los grupos híbridos PQC en la práctica",
                       "dejar TLS 1.3 (con X25519MLKEM768) como principal")
    return _propio("verde", "TLS 1.3: el único con grupos híbridos PQC", "sin cambios")


def grupo(g: str):
    """Grupos de intercambio de TLS (nombres de OpenSSL)."""
    if g in ("X25519MLKEM768", "SecP256r1MLKEM768"):
        return _rank("mlkem768", f"{g}: híbrido con ML-KEM-768, aguanta el HNDL")
    if g == "SecP384r1MLKEM1024":
        return _rank("mlkem1024", f"{g}: híbrido con ML-KEM-1024")
    if g.startswith("MLKEM"):
        return _rank("mlkem768" if "768" in g else "mlkem1024", f"{g}: ML-KEM puro (sin parte clásica)")
    return {"x25519": lambda: _rank("x25519"), "secp256r1": lambda: _rank("p256"), "secp384r1": lambda: _rank("p384"),
            "secp521r1": lambda: _propio("ambar", "P-521: clásico (Shor)", "puente; ofrecer un grupo híbrido"),
            }.get(g, lambda: _propio("ambar", f"{g}: Diffie-Hellman clásico (Shor)",
                                      "ofrecer X25519MLKEM768 primero"))()


def clave_publica(tipo: str, bits: int, uso: str = "clave"):
    """Tipo de clave de un certificado, clave de host SSH o fichero."""
    t = tipo.upper()
    if t == "RSA":
        if bits < 2048:
            return _propio("rojo", f"RSA-{bits}: por debajo del mínimo (2048)",
                           "regenerar ya (ML-DSA o P-384 de puente)")
        return _rank("rsa2048" if bits < 3072 else "rsa3072")
    if t in ("P-256", "SECP256R1"):
        return _rank("p256")
    if t in ("P-384", "SECP384R1"):
        return _rank("p384")
    if t in ("ED25519", "ED448"):
        return _propio("ambar", f"{tipo}: firma clásica de curva (Shor)",
                       "aún no hay firma PQC en OpenSSH/WebPKI: vigilar y migrar en cuanto la haya")
    if t.startswith("ML-DSA"):
        return _rank("mldsa65")
    if t == "DSA":
        return _propio("rojo", "DSA: obsoleto (retirado en OpenSSH y FIPS 186-5)", "regenerar")
    return _propio("ambar", f"{tipo}: clave clásica", "revisar")


def ssh_kex(k: str):
    if k.startswith("mlkem768"):
        return _rank("mlkem768", f"{k}: híbrido con ML-KEM-768, aguanta el HNDL")
    if k.startswith("mlkem1024"):
        return _rank("mlkem1024", f"{k}: híbrido con ML-KEM-1024")
    if k.startswith("sntrup761"):
        return _propio("ambar", f"{k}: híbrido PQC, pero NTRU Prime no es estándar del NIST",
                       "ofrecer mlkem768x25519-sha256 primero")
    if k.startswith("curve25519"):
        return _rank("x25519")
    if "nistp256" in k:
        return _rank("p256")
    if "nistp384" in k or "nistp521" in k:
        return _rank("p384")
    if k.startswith("diffie-hellman") and k.endswith("sha1"):
        return _propio("rojo", f"{k}: DH clásico con SHA-1", "quitar de KexAlgorithms")
    if k.startswith("diffie-hellman"):
        return _propio("ambar", f"{k}: DH finito clásico (Shor)", "quitar; usar mlkem768x25519-sha256")
    return _propio("ambar", f"{k}: desconocido", "revisar")


def ssh_hostkey_alg(a: str):
    if a in ("ssh-rsa", "ssh-dss"):
        return _propio("rojo", f"{a}: firma con SHA-1", "quitar de HostKeyAlgorithms")
    if a.startswith("rsa-sha2"):
        return _propio("ambar", f"{a}: RSA (Shor)", "puente: clave de host Ed25519 o P-384")
    if "nistp256" in a:
        return _rank("p256")
    if "nistp384" in a or "nistp521" in a:
        return _rank("p384")
    return clave_publica("Ed25519", 256) if "ed25519" in a else _propio("ambar", a, "revisar")


def cifrado(c: str):
    c = c.lower()
    if "3des" in c or "rc4" in c or "arcfour" in c or c.startswith("des"):
        return _propio("rojo", f"{c}: cifrado roto u obsoleto", "quitar")
    if "cbc" in c:
        return _propio("ambar", f"{c}: modo CBC (sin autenticar)", "usar AEAD: AES-256-GCM o ChaCha20-Poly1305")
    if "chacha20" in c or "aes256" in c or "aes-256" in c or "aes_256" in c:
        return _rank("aes256", f"{c}: 256 bits, AEAD o CTR")
    if "aes128" in c or "aes-128" in c or "aes_128" in c:
        return _rank("aes128")
    return _propio("ambar", f"{c}: desconocido", "revisar")


def suite_tls(s: str):
    """Suite de TLS (nombre de OpenSSL). Las CBC de OpenSSL no dicen "CBC": ECDHE-RSA-AES256-SHA lo es."""
    u = s.upper()
    if any(x in u for x in ("RC4", "DES", "NULL", "EXPORT", "MD5")):
        return _propio("rojo", f"{s}: cifrado roto u obsoleto", "quitar")
    if not u.startswith("TLS_") and "DHE" not in u:
        return _propio("rojo", f"{s}: intercambio RSA, sin secreto hacia delante (HNDL de libro)",
                       "solo suites ECDHE o TLS 1.3")
    if not any(x in u for x in ("GCM", "CHACHA20", "CCM")):
        return _propio("ambar", f"{s}: modo CBC con HMAC (Lucky13, POODLE en TLS 1.0)",
                       "solo suites AEAD (GCM o ChaCha20-Poly1305)")
    if "AES_128" in u or "AES128" in u:
        return _rank("aes128", f"{s}: AEAD con AES-128 (Grover lo deja en 64 bits)")
    return _rank("aes256", f"{s}: AEAD de 256 bits")


def etiqueta(tipo: str, bits: int) -> str:
    """'RSA-2048', pero 'P-256' y 'Ed25519' tal cual (ya llevan el tamaño en el nombre)."""
    return tipo if tipo.startswith(("P-", "Ed")) else f"{tipo}-{bits}"


def mac(m: str):
    if "sha1" in m or "md5" in m:
        return _propio("ambar" if "sha1" in m else "rojo", f"{m}: hash viejo", "hmac-sha2-512-etm@openssh.com")
    if "umac-64" in m:
        return _propio("ambar", f"{m}: etiqueta de 64 bits", "hmac-sha2-512-etm@openssh.com")
    return _rank("sha256", f"{m}: SHA-2 o UMAC-128")


def firma_certificado(alg: str):
    a = alg.lower()
    if "sha1" in a or "md5" in a:
        return _propio("rojo", f"{alg}: hash roto en la firma del certificado", "reemitir con SHA-256 o más")
    return _rank("sha256", f"{alg}: hash de la firma correcto")


def hallazgo(objetivo: str, categoria: str, algoritmo: str, regla, **detalle) -> Hallazgo:
    semaforo, motivo, recomendacion, ranking = regla
    return Hallazgo(objetivo, categoria, algoritmo, semaforo, motivo, recomendacion, ranking, detalle)


def resumen(hallazgos: list[Hallazgo]) -> dict:
    """Cuenta por color y el porcentaje "vulnerable" (rojo + ámbar: lo que Shor o el tiempo ya tocan)."""
    n = {c: sum(h.semaforo == c for h in hallazgos) for c in ORDEN}
    total = len(hallazgos)
    return {"total": total, **n, "pct_vulnerable": round(100 * (n["rojo"] + n["ambar"]) / total, 1) if total else 0.0,
            "pct_rojo": round(100 * n["rojo"] / total, 1) if total else 0.0}
