"""Fase 9 · Benchmarks: ML-KEM (512/768/1024) frente a RSA-2048/3072, X25519 y P-384.

Medimos, con la mediana de varias repeticiones:
  - generar claves (KeyGen),
  - "enviar" el secreto: Encaps en ML-KEM, cifrar con RSA-OAEP, o el intercambio X25519 del que manda,
  - "recibir" el secreto: Decaps, descifrar RSA-OAEP, o el intercambio X25519 del que recibe;
y los tamaños de clave pública, clave privada y mensaje que viaja.

MUY IMPORTANTE para leer los números:
  - Nuestro ML-KEM es Python puro y educativo: es cientos de veces más lento que
    una implementación en C. Para comparar "en igualdad", medimos también kyber-py
    (otra implementación en Python puro) y lo comparamos con la nuestra.
  - RSA, X25519 y P-384 vienen de la librería `cryptography`, que llama a OpenSSL (C con
    ensamblador optimizado). Compararlos con nuestro Python no es justo en tiempo;
    sí lo es en TAMAÑOS (los bytes son los mismos en cualquier lenguaje).
  - Para la comparación justa en C usamos el ML-KEM de OpenSSL (OpenSSL >= 3.5 lo trae de serie; el
    wheel de `cryptography` lleva su propio OpenSSL, no el del sistema): C contra C. Y antes
    de medirlo comprobamos que habla con el nuestro.
  - El híbrido X25519MLKEM768 (el de Chrome, Cloudflare y OpenSSH) se mide haciendo de verdad
    las dos operaciones, no sumando números.
"""

from __future__ import annotations

import gc
import os
import platform
import statistics
import time
from collections.abc import Callable

KEYGEN, ENVIAR, RECIBIR = "KeyGen", "Encaps / cifrar", "Decaps / descifrar"


def mediana_ms(fn: Callable[[], object], reps: int) -> float:
    tiempos = []
    gc.disable()
    try:
        fn()  # calentamiento
        for _ in range(reps):
            t0 = time.perf_counter()
            fn()
            tiempos.append(time.perf_counter() - t0)
    finally:
        gc.enable()
    return 1e3 * statistics.median(tiempos)


def _mlkem_nuestro(nombre: str, reps: int) -> dict:
    from cryptoserac.mlkem import kem

    K = kem(nombre)
    ek, dk = K.keygen()
    _, c = K.encaps(ek)
    return {"algoritmo": f"{nombre} (nuestro)", "familia": "ML-KEM · Python (CryptoSerac)", "lenguaje": "Python",
            "cuantico": True, "tiempos": {KEYGEN: mediana_ms(K.keygen, reps),
                                          ENVIAR: mediana_ms(lambda: K.encaps(ek), reps),
                                          RECIBIR: mediana_ms(lambda: K.decaps(dk, c), reps)},
            "tamanos": {"publica": len(ek), "privada": len(dk), "mensaje": len(c)}}


def _mlkem_kyberpy(nombre: str, reps: int) -> dict | None:
    try:
        from kyber_py.ml_kem import default_parameters as ref
    except ImportError:
        return None
    K = getattr(ref, nombre.replace("-", "_"))
    ek, dk = K.keygen()
    _, c = K.encaps(ek)
    return {"algoritmo": f"{nombre} (kyber-py)", "familia": "ML-KEM · Python (kyber-py)", "lenguaje": "Python",
            "cuantico": True, "tiempos": {KEYGEN: mediana_ms(K.keygen, reps),
                                          ENVIAR: mediana_ms(lambda: K.encaps(ek), reps),
                                          RECIBIR: mediana_ms(lambda: K.decaps(dk, c), reps)},
            "tamanos": {"publica": len(ek), "privada": len(dk), "mensaje": len(c)}}


def _rsa(bits: int, reps: int, reps_keygen: int) -> dict:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    oaep = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
    k = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    secreto = os.urandom(32)
    c = k.public_key().encrypt(secreto, oaep)
    priv = k.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                           serialization.NoEncryption())
    pub = k.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return {"algoritmo": f"RSA-{bits}", "familia": "RSA-OAEP · OpenSSL (C)", "lenguaje": "C (OpenSSL)",
            "cuantico": False,
            "tiempos": {KEYGEN: mediana_ms(lambda: rsa.generate_private_key(public_exponent=65537, key_size=bits),
                                           reps_keygen),
                        ENVIAR: mediana_ms(lambda: k.public_key().encrypt(secreto, oaep), reps),
                        RECIBIR: mediana_ms(lambda: k.decrypt(c, oaep), reps)},
            "tamanos": {"publica": len(pub), "privada": len(priv), "mensaje": len(c)}}


def _mlkem_openssl(nombre: str, reps: int) -> dict | None:
    """ML-KEM de OpenSSL (C). `cryptography` solo expone 768 y 1024. La privada es la semilla de 64 B
    (d ‖ z): FIPS 203 permite guardar la semilla en vez de la clave expandida de 2.400 B."""
    try:
        from cryptography.hazmat.primitives.asymmetric import mlkem
    except ImportError:
        return None
    clase = getattr(mlkem, f"MLKEM{nombre.split('-')[-1]}PrivateKey", None)
    if clase is None:
        return None
    k = clase.generate()
    pk = k.public_key()
    _, c = pk.encapsulate()
    return {"algoritmo": f"{nombre} (OpenSSL)", "familia": "ML-KEM · OpenSSL (C)", "lenguaje": "C (OpenSSL)",
            "cuantico": True, "tiempos": {KEYGEN: mediana_ms(clase.generate, reps),
                                          ENVIAR: mediana_ms(pk.encapsulate, reps),
                                          RECIBIR: mediana_ms(lambda: k.decapsulate(c), reps)},
            "tamanos": {"publica": len(pk.public_bytes_raw()), "privada": len(k.private_bytes_raw()),
                        "mensaje": len(c)}}


def interoperabilidad(n: int = 5) -> dict | None:
    """¿Nuestro ML-KEM-768 y el de OpenSSL se entienden? En los dos sentidos, n veces cada uno."""
    try:
        from cryptography.hazmat.primitives.asymmetric import mlkem
    except ImportError:
        return None
    from cryptoserac.mlkem import kem

    K = kem("ML-KEM-768")
    ok_a = ok_b = 0
    for _ in range(n):
        k = mlkem.MLKEM768PrivateKey.generate()                   # clave de OpenSSL, encapsula el nuestro
        ss, c = K.encaps(k.public_key().public_bytes_raw())
        ok_a += k.decapsulate(c) == ss
        ek, dk = K.keygen()                                       # clave nuestra, encapsula OpenSSL
        ss, c = mlkem.MLKEM768PublicKey.from_public_bytes(ek).encapsulate()
        ok_b += K.decaps(dk, c) == ss
    return {"casos": n, "nuestro_a_openssl": ok_a, "openssl_a_nuestro": ok_b}


def _p384(reps: int) -> dict:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    curva = ec.SECP384R1()
    b = ec.generate_private_key(curva)
    pub_b = b.public_key()

    def enviar():
        e = ec.generate_private_key(curva)
        return e.exchange(ec.ECDH(), pub_b), e.public_key()

    pub_a = ec.generate_private_key(curva).public_key()
    crudo = pub_b.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return {"algoritmo": "P-384", "familia": "ECDH P-384 · OpenSSL (C)", "lenguaje": "C (OpenSSL)",
            "cuantico": False,
            "tiempos": {KEYGEN: mediana_ms(lambda: ec.generate_private_key(curva), reps),
                        ENVIAR: mediana_ms(enviar, reps),
                        RECIBIR: mediana_ms(lambda: b.exchange(ec.ECDH(), pub_a), reps)},
            "tamanos": {"publica": len(crudo), "privada": 48, "mensaje": len(crudo)}}


def _hibrido(reps: int) -> dict | None:
    """X25519MLKEM768 tal y como lo hace TLS: las dos mitades, de verdad, en cada operación."""
    try:
        from cryptography.hazmat.primitives.asymmetric import mlkem
    except ImportError:
        return None
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey

    def keygen():
        return mlkem.MLKEM768PrivateKey.generate(), X25519PrivateKey.generate()

    kq, kc = keygen()
    pq, pc = kq.public_key(), kc.public_key()

    def enviar():
        e = X25519PrivateKey.generate()
        ss_q, ct = pq.encapsulate()
        return ss_q + e.exchange(pc), ct + e.public_key().public_bytes_raw()

    _, ct = enviar()

    def recibir():                                  # el sobre trae ct de ML-KEM (1.088 B) + efímera X25519 (32 B)
        return kq.decapsulate(ct[:1088]) + kc.exchange(X25519PublicKey.from_public_bytes(ct[1088:]))

    return {"algoritmo": "X25519MLKEM768", "familia": "híbrido · OpenSSL (C)", "lenguaje": "C (OpenSSL)",
            "cuantico": True,
            "tiempos": {KEYGEN: mediana_ms(keygen, reps), ENVIAR: mediana_ms(enviar, reps),
                        RECIBIR: mediana_ms(recibir, reps)},
            # privada en formato expandido de FIPS 203 (2.400 B), como el resto de filas de ML-KEM del gráfico;
            # OpenSSL guarda solo la semilla de 64 B
            "tamanos": {"publica": len(pq.public_bytes_raw()) + 32, "privada": 2400 + 32, "mensaje": len(ct)}}


def _x25519(reps: int) -> dict:
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

    a, b = X25519PrivateKey.generate(), X25519PrivateKey.generate()
    pub_b = b.public_key()

    def enviar():  # el que "envía": genera su clave efímera y hace el intercambio
        e = X25519PrivateKey.generate()
        return e.exchange(pub_b), e.public_key()

    pub_a = a.public_key()
    return {"algoritmo": "X25519", "familia": "X25519 · OpenSSL (C)", "lenguaje": "C (OpenSSL)", "cuantico": False,
            "tiempos": {KEYGEN: mediana_ms(X25519PrivateKey.generate, reps), ENVIAR: mediana_ms(enviar, reps),
                        RECIBIR: mediana_ms(lambda: b.exchange(pub_a), reps)},
            "tamanos": {"publica": 32, "privada": 32, "mensaje": 32}}


def ejecutar_benchmarks(rapido: bool = False, avisar: Callable[[str], None] = print) -> dict:
    reps = 5 if rapido else 30
    filas = []
    for nombre in ("ML-KEM-512", "ML-KEM-768", "ML-KEM-1024"):
        avisar(f"midiendo {nombre} (nuestro)…")
        filas.append(_mlkem_nuestro(nombre, reps))
    for nombre in ("ML-KEM-512", "ML-KEM-768", "ML-KEM-1024"):
        avisar(f"midiendo {nombre} (kyber-py)…")
        if (r := _mlkem_kyberpy(nombre, reps)) is not None:
            filas.append(r)
    for bits in (2048, 3072):
        avisar(f"midiendo RSA-{bits}…")
        filas.append(_rsa(bits, reps * 4, 3 if rapido else 10))
    for nombre in ("ML-KEM-768", "ML-KEM-1024"):
        avisar(f"midiendo {nombre} (OpenSSL, C)…")
        if (r := _mlkem_openssl(nombre, reps * 20)) is not None:
            filas.append(r)
    avisar("midiendo X25519…")
    filas.append(_x25519(reps * 20))
    avisar("midiendo P-384…")
    filas.append(_p384(reps * 20))
    avisar("midiendo el híbrido X25519MLKEM768…")
    if (r := _hibrido(reps * 20)) is not None:
        filas.append(r)
    avisar("comprobando que nuestro ML-KEM habla con el de OpenSSL…")
    inter = interoperabilidad(3 if rapido else 10)
    try:
        from scripts.modo_medicion import estado

        cpu = estado()
    except Exception:  # noqa: BLE001
        cpu = {}
    from cryptography.hazmat.backends.openssl import backend

    return {"filas": filas, "python": platform.python_version(), "openssl": backend.openssl_version_text(),
            "estado_cpu": cpu,
            "repeticiones": reps, "operaciones": [KEYGEN, ENVIAR, RECIBIR], "interoperabilidad": inter}
