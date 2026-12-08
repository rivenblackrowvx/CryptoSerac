"""Tests de la Fase 3: ML-KEM (FIPS 203) completo.

- Funciones auxiliares contra sus definiciones literales del estándar.
- Los 240 vectores oficiales del NIST (ACVP), uno por test.
- Comparación bit a bit con kyber-py (solo como referencia).
- Fuzzing: Decaps nunca falla con ciphertexts corruptos y devuelve la clave de rechazo implícito.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from cryptoserac.math.zq import Q, centrado
from cryptoserac.mlkem import KEM_512, KEM_768, KEM_1024, KEMS, EntradaInvalida, acvp, kem, kpke
from cryptoserac.mlkem import auxiliares as aux
from cryptoserac.mlkem.params import ML_KEM_512, ML_KEM_768, ML_KEM_1024

RAIZ = Path(__file__).resolve().parent.parent
def lento(n: int = 100) -> settings:
    """Ajustes para tests que hacen operaciones de ML-KEM (milisegundos cada una)."""
    return settings(max_examples=n, deadline=None, suppress_health_check=[HealthCheck.too_slow])
semilla = st.binary(min_size=32, max_size=32)
nombre_kem = st.sampled_from(list(KEMS))


# ---------------------------------------------------------------------------
# Parámetros
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("p, ek, dk, c", [
    (ML_KEM_512, 800, 1632, 768), (ML_KEM_768, 1184, 2400, 1088), (ML_KEM_1024, 1568, 3168, 1568)])
def test_tamanos_tabla3_fips203(p, ek, dk, c):
    assert (p.ek_bytes, p.dk_bytes, p.c_bytes) == (ek, dk, c)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------
def test_hashes():
    assert aux.H(b"abc") == hashlib.sha3_256(b"abc").digest()
    assert len(aux.J(b"x")) == 32
    a, b = aux.G(b"abc")
    assert a + b == hashlib.sha3_512(b"abc").digest()
    assert len(aux.PRF(2, bytes(32), 0)) == 128 and len(aux.PRF(3, bytes(32), 0)) == 192
    assert aux.PRF(2, bytes(32), 0) != aux.PRF(2, bytes(32), 1)


@pytest.mark.parametrize("bloque", [3, 7, 168, 504])
def test_xof_exprime_igual_que_shake128(bloque):
    """Aunque se nos acabe el búfer, la secuencia debe ser idéntica a un SHAKE128 largo."""
    x = aux.XOF(b"semilla", bloque=bloque)
    trozos = b"".join(x.squeeze(3) for _ in range(700))
    assert trozos == hashlib.shake_128(b"semilla").digest(2100)


@given(st.binary(max_size=64))
def test_bits_bytes_ida_y_vuelta(B):
    assert aux.bits_to_bytes(aux.bytes_to_bits(B)) == B


def _byte_encode_literal(F, d):
    """Algoritmo 5 de FIPS 203, traducido línea a línea (bit a bit) como referencia."""
    b = [0] * (256 * d)
    for i in range(256):
        a = F[i]
        for j in range(d):
            b[i * d + j] = a % 2
            a = (a - b[i * d + j]) // 2
    return aux.bits_to_bytes(b)


@st.composite
def poly_d(draw):
    d = draw(st.integers(1, 12))
    m = Q if d == 12 else 1 << d
    return d, draw(st.lists(st.integers(0, m - 1), min_size=256, max_size=256))


@lento()
@given(poly_d())
def test_byte_encode_igual_al_algoritmo_literal(dF):
    d, F = dF
    assert aux.byte_encode(F, d) == _byte_encode_literal(F, d)
    assert aux.byte_decode(aux.byte_encode(F, d), d) == F


def test_byte_decode_12_reduce_modulo_q():
    """Un valor de 12 bits >= q se decodifica reducido: la base de la 'comprobación de módulo'."""
    entero = 4000  # cabe en 12 bits pero es >= q
    B = entero.to_bytes(2, "little") + bytes(382)
    assert aux.byte_decode(B, 12)[0] == 4000 % Q


def _redondeo(fr: Fraction) -> int:
    """⌈x⌋ del estándar: entero más cercano, los .5 hacia arriba."""
    return int((fr + Fraction(1, 2)) // 1)


@pytest.mark.parametrize("d", range(1, 12))
def test_compress_exacto_contra_fracciones(d):
    """Compress y Decompress con enteros == su definición con fracciones exactas, para TODO x."""
    for x in range(Q):
        assert aux.compress(x, d) == _redondeo(Fraction(2**d, Q) * x) % 2**d
    for y in range(2**d):
        assert aux.decompress(y, d) == _redondeo(Fraction(Q, 2**d) * y)


@pytest.mark.parametrize("d", [1, 4, 5, 10, 11])
def test_compress_error_acotado(d):
    """|Decompress(Compress(x)) − x| (centrado) <= ⌈q / 2^(d+1)⌋, y Compress(Decompress(y)) = y."""
    cota = _redondeo(Fraction(Q, 2 ** (d + 1)))
    for x in range(Q):
        assert abs(centrado(aux.decompress(aux.compress(x, d), d) - x)) <= cota
    for y in range(2**d):
        assert aux.compress(aux.decompress(y, d), d) == y


@given(st.binary(min_size=32, max_size=32), st.integers(0, 255), st.integers(0, 255))
def test_sample_ntt_uniforme_en_rango(rho, j, i):
    a = aux.sample_ntt(rho + bytes([j, i]))
    assert len(a) == 256 and all(0 <= x < Q for x in a)


@pytest.mark.parametrize("eta", [2, 3])
def test_cbd_distribucion_binomial(eta):
    """Con muchas muestras, la frecuencia de cada valor se parece a la binomial teórica."""
    from math import comb

    cuenta = Counter()
    for n in range(100):
        cuenta.update(centrado(x) for x in aux.sample_poly_cbd(aux.PRF(eta, bytes(32), n), eta))
    total = sum(cuenta.values())
    assert set(cuenta) <= set(range(-eta, eta + 1))
    for v in range(-eta, eta + 1):
        teorica = comb(2 * eta, eta + v) / 4**eta
        assert abs(cuenta[v] / total - teorica) < 0.02, (v, cuenta[v] / total, teorica)


def test_longitudes_invalidas_en_auxiliares():
    with pytest.raises(ValueError):
        aux.sample_ntt(bytes(33))
    with pytest.raises(ValueError):
        aux.sample_poly_cbd(bytes(100), 2)
    with pytest.raises(ValueError):
        aux.byte_decode(bytes(10), 12)
    with pytest.raises(ValueError):
        aux.byte_encode([2] * 256, 1)


# ---------------------------------------------------------------------------
# K-PKE
# ---------------------------------------------------------------------------
@lento(60)
@given(nombre_kem, semilla, semilla, semilla)
def test_kpke_descifra_lo_cifrado(nombre, d, m, r):
    p = kem(nombre).p
    ek, dk = kpke.keygen(p, d)
    assert kpke.decrypt(p, dk, kpke.encrypt(p, ek, m, r)) == m


# ---------------------------------------------------------------------------
# ML-KEM
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("K", [KEM_512, KEM_768, KEM_1024], ids=lambda k: k.p.nombre)
def test_ida_y_vuelta(K):
    for _ in range(5):
        ek, dk = K.keygen()
        assert (len(ek), len(dk)) == (K.p.ek_bytes, K.p.dk_bytes)
        clave, c = K.encaps(ek)
        assert len(c) == K.p.c_bytes and len(clave) == 32
        assert K.decaps(dk, c) == clave


def test_keygen_determinista_y_sensible_a_la_semilla():
    d, z = bytes(range(32)), bytes(32)
    assert KEM_768.keygen_internal(d, z) == KEM_768.keygen_internal(d, z)
    assert KEM_768.keygen_internal(d, z)[0] != KEM_768.keygen_internal(bytes(32), z)[0]
    # La misma d en otro juego de parámetros da claves no relacionadas (G(d ‖ k)).
    assert KEM_512.keygen_internal(d, z)[0][-32:] != KEM_768.keygen_internal(d, z)[0][-32:]


def test_rechazo_implicito():
    ek, dk = KEM_768.keygen()
    clave, c = KEM_768.encaps(ek)
    c_mal = bytes([c[0] ^ 1]) + c[1:]
    k_mal, aceptado = KEM_768.decaps_detalle(dk, c_mal)
    assert not aceptado and k_mal != clave and k_mal == aux.J(dk[-32:] + c_mal)
    assert KEM_768.decaps_detalle(dk, c) == (clave, True)


def test_comprobacion_de_modulo_ek():
    ek, _ = KEM_512.keygen()
    malo = (4000).to_bytes(2, "little") + ek[2:]  # primer coeficiente >= q
    assert KEM_512.ek_valida(ek) and not KEM_512.ek_valida(malo)
    with pytest.raises(EntradaInvalida):
        KEM_512.encaps(malo)


def test_comprobacion_de_hash_dk():
    ek, dk = KEM_512.keygen()
    k = KEM_512.p.k
    malo = dk[:768 * k + 32] + bytes(32) + dk[768 * k + 64:]  # H(ek) manipulado
    assert KEM_512.dk_valida(dk) and not KEM_512.dk_valida(malo)
    _, c = KEM_512.encaps(ek)
    with pytest.raises(EntradaInvalida):
        KEM_512.decaps(malo, c)


def test_kem_desconocido():
    with pytest.raises(ValueError):
        kem("ML-KEM-999")
    assert issubclass(EntradaInvalida, ValueError)


# ---------------------------------------------------------------------------
# Vectores oficiales del NIST (ACVP): un test por caso
# ---------------------------------------------------------------------------
if acvp.disponibles():
    CASOS_ACVP = [pytest.param(c, id=f"{c.funcion}-{c.parametros}-tc{c.tc_id}") for c in acvp.casos()]
else:
    CASOS_ACVP = [pytest.param(None, marks=pytest.mark.skip(reason=acvp.INSTRUCCIONES), id="sin-vectores")]


@pytest.mark.parametrize("caso", CASOS_ACVP)
def test_acvp(caso):
    r = acvp.comprobar(caso)
    assert r.ok, f"{caso.funcion} {caso.parametros} tcId={caso.tc_id} ({r.detalle})"


def test_acvp_estan_todos():
    if not acvp.disponibles():
        pytest.skip(acvp.INSTRUCCIONES)
    resumen = acvp.resumen(acvp.validar()[0])
    assert {f: v["total"] for f, v in resumen.items()} == {
        "keyGen": 75, "encapsulation": 75, "decapsulation": 30,
        "decapsulationKeyCheck": 30, "encapsulationKeyCheck": 30}


def test_vectores_no_manipulados():
    """Los ficheros coinciden con el SHA-256 que apuntamos al descargarlos."""
    if not acvp.disponibles():
        pytest.skip(acvp.INSTRUCCIONES)
    from scripts import descargar_vectores

    assert descargar_vectores.main(["--verificar"]) == 0


# ---------------------------------------------------------------------------
# kyber-py: comparación bit a bit (solo referencia)
# ---------------------------------------------------------------------------
@lento(60)
@given(nombre_kem, semilla, semilla, semilla, st.integers(0, 10**6))
def test_igual_que_kyber_py(nombre, d, z, m, pos):
    ref = pytest.importorskip("kyber_py.ml_kem.default_parameters")
    R = {"ML-KEM-512": ref.ML_KEM_512, "ML-KEM-768": ref.ML_KEM_768, "ML-KEM-1024": ref.ML_KEM_1024}[nombre]
    K = kem(nombre)
    ek, dk = K.keygen_internal(d, z)
    assert (ek, dk) == R._keygen_internal(d, z)
    clave, c = K.encaps_internal(ek, m)
    assert (clave, c) == R._encaps_internal(ek, m)
    c_mal = bytearray(c)
    c_mal[pos % len(c)] ^= 0x80
    assert K.decaps(dk, bytes(c_mal)) == R.decaps(dk, bytes(c_mal))


# ---------------------------------------------------------------------------
# Fuzzing: Decaps nunca "peta"
# ---------------------------------------------------------------------------
_EK, _DK = KEM_512.keygen()
_K, _C = KEM_512.encaps(_EK)


@lento(400)
@given(st.integers(0, len(_C) - 1), st.integers(1, 255))
def test_fuzz_byte_modificado(pos, mascara):
    c = bytearray(_C)
    c[pos] ^= mascara
    clave, aceptado = KEM_512.decaps_detalle(_DK, bytes(c))
    assert not aceptado and clave == aux.J(_DK[-32:] + bytes(c)) and clave != _K


@lento(300)
@given(st.binary(min_size=KEM_512.p.c_bytes, max_size=KEM_512.p.c_bytes))
def test_fuzz_ciphertext_aleatorio(c):
    assert KEM_512.decaps(_DK, c) == aux.J(_DK[-32:] + c)


@lento(200)
@given(st.binary(max_size=2 * KEM_512.p.c_bytes).filter(lambda b: len(b) != KEM_512.p.c_bytes))
def test_fuzz_longitud_incorrecta_falla_de_forma_controlada(c):
    """Con una longitud mala, el único error permitido es EntradaInvalida (nunca IndexError, etc.)."""
    with pytest.raises(EntradaInvalida):
        KEM_512.decaps(_DK, c)


@lento(50)
@given(st.binary(min_size=KEM_1024.p.c_bytes, max_size=KEM_1024.p.c_bytes))
def test_fuzz_1024(c):
    ek, dk = KEM_1024.keygen_internal(bytes(32), bytes(32))
    assert KEM_1024.decaps(dk, c) == aux.J(dk[-32:] + c)


# ---------------------------------------------------------------------------
# Integración
# ---------------------------------------------------------------------------
def test_run_fase3_rapido(tmp_path):
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(tmp_path)}
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--fase", "3", "--rapido"],
                       capture_output=True, text=True, cwd=RAIZ, timeout=300, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Claves iguales" in r.stdout and (tmp_path / "fase3.json").exists()
    for nombre in ("fase3_tamanos.png", "fase3_intercambio.png", "fase3_acvp.png"):
        assert (tmp_path / nombre).exists(), nombre


# ---------------------------------------------------------------------------
# v2 · tamaños con P-384 (el clásico del perfil B) y su gráfica
# ---------------------------------------------------------------------------
def test_tamanos_incluyen_p384_y_son_los_reales():
    from cryptoserac.mlkem.demo import tamanos_clasicos

    f = {x["nombre"]: x for x in tamanos_clasicos()}
    assert f["ECDH P-384"]["publica"] == 97 and f["ECDH P-384"]["privada"] == 48  # 1 + 2·48 sin comprimir
    assert f["ECDH P-256"]["publica"] == 65 and f["X25519"]["publica"] == 32
    assert (f["ML-KEM-768"]["publica"], f["ML-KEM-768"]["cifrado"]) == (1184, 1088)
    assert not f["ECDH P-384"]["cuantico"] and f["ML-KEM-1024"]["cuantico"]


def test_cada_mensaje_mlkem_cabe_en_un_paquete():
    from cryptoserac.mlkem.demo import tamanos_clasicos
    from cryptoserac.mlkem.graficas import MTU

    for x in tamanos_clasicos():
        if x["cuantico"] and x["nombre"] != "ML-KEM-1024":
            assert x["publica"] < MTU and x["cifrado"] < MTU


def test_grafica_tamanos(tmp_path):
    from PIL import Image

    from cryptoserac.mlkem.demo import tamanos_clasicos
    from cryptoserac.mlkem.graficas import tamanos

    ruta = tamanos(tamanos_clasicos(), tmp_path / "t.png")
    assert Image.open(ruta).size == (1900, 960)


def test_veces_del_subtitulo():
    from demo.scenes.fase_3 import _veces

    d = {"tamanos": [{"nombre": "X25519", "publica": 32, "cifrado": 32},
                     {"nombre": "ML-KEM-768", "publica": 1184, "cifrado": 1088}]}
    assert _veces(d) == 36
