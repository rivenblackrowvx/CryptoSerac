"""Tests de la Fase 4: RSA débil, Pollard rho, Shor de juguete, ECB y reutilización de nonce."""

from __future__ import annotations

import os
import random
import subprocess
import sys
from math import gcd
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cryptoserac.classic_attacks import ecb, graficas, nonce, rsa_debil, shor

RAIZ = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Primos y RSA
# ---------------------------------------------------------------------------
def _primo_lento(n: int) -> bool:
    return n >= 2 and all(n % d for d in range(2, int(n**0.5) + 1))


def test_miller_rabin_igual_que_division_hasta_20000():
    assert all(rsa_debil.es_primo(n) == _primo_lento(n) for n in range(20000))


@pytest.mark.parametrize("n", [561, 1105, 1729, 2465, 2821, 6601, 8911, 3215031751, 2**67 - 1])
def test_miller_rabin_detecta_compuestos_traicioneros(n):
    """Números de Carmichael (engañan al test de Fermat) y 2^67−1 = 193707721 × 761838257287."""
    assert not rsa_debil.es_primo(n)


@pytest.mark.parametrize("p", [2**31 - 1, 2**61 - 1, 1_000_000_007, 18446744073709551557])
def test_miller_rabin_reconoce_primos_grandes(p):
    assert rsa_debil.es_primo(p)


@pytest.mark.parametrize("bits", [48, 64, 96, 128])
def test_generar_clave(bits):
    k = rsa_debil.generar(bits, semilla=bits)
    assert k.n.bit_length() == bits and k.n == k.p * k.q
    assert rsa_debil.es_primo(k.p) and rsa_debil.es_primo(k.q)
    assert k.e * k.d % ((k.p - 1) * (k.q - 1)) == 1
    m = rsa_debil.texto_a_entero(rsa_debil.MENSAJE)
    assert rsa_debil.descifrar(rsa_debil.cifrar(m, k), k.d, k.n) == m


def test_generar_es_reproducible():
    assert rsa_debil.generar(64, semilla=1) == rsa_debil.generar(64, semilla=1)
    assert rsa_debil.generar(64, semilla=1).n != rsa_debil.generar(64, semilla=2).n


def test_romper_con_un_factor_da_la_clave_privada():
    k = rsa_debil.generar(64, semilla=5)
    assert rsa_debil.romper(k.n, k.e, k.p) == k.d


# ---------------------------------------------------------------------------
# Pollard rho
# ---------------------------------------------------------------------------
@settings(max_examples=40, deadline=None)
@given(st.integers(40, 64).filter(lambda b: b % 2 == 0), st.integers(0, 10**9))
def test_rho_factoriza(bits, semilla):
    k = rsa_debil.generar(bits, semilla=semilla)
    rnd = random.Random(semilla)
    factor = None
    while factor is None:  # alguna constante c puede fallar: se prueba otra, como en la carrera
        factor, it = rsa_debil.rho_brent(k.n, rnd.randrange(1, k.n - 1), rnd.randrange(2, k.n - 1))
    assert factor in (k.p, k.q) and it > 0


def test_rho_numero_par():
    assert rsa_debil.rho_brent(2 * 1_000_003, 1, 2) == (2, 0)


def test_rho_se_para_cuando_se_le_pide():
    k = rsa_debil.generar(128, semilla=3)  # imposible en el tiempo del test: debe obedecer a parar()
    factor, it = rsa_debil.rho_brent(k.n, 1, 2, parar=lambda: True)
    assert factor is None and it <= 2 * (1 << 16) + 128


def test_carrera_en_paralelo():
    resultados = rsa_debil.experimento([(48, 2), (56, 1)], procesos=2)
    assert len(resultados) == 3
    for r in resultados:
        assert r["correcto"] and r["d_correcta"] and r["descifrado"] == "Q-Day!"


# ---------------------------------------------------------------------------
# Shor
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("a, N, r", [(7, 15, 4), (2, 15, 4), (2, 21, 6), (5, 21, 6), (4, 21, 3)])
def test_orden_clasico(a, N, r):
    assert shor.orden(a, N) == r


def test_fracciones_continuas_y_factores():
    # 171/512 ≈ 1/3: el denominador 3 no vale (2^3 ≠ 1 mod 21) pero su múltiplo 6 sí.
    assert shor.periodo_desde_medida(171, 9, 21, 2) == 6
    assert shor.factores_desde_periodo(2, 6, 21) == (3, 7)
    assert shor.factores_desde_periodo(7, 4, 15) == (3, 5)
    assert shor.factores_desde_periodo(4, 3, 21) is None   # r impar: hay que probar otra a
    assert shor.periodo_desde_medida(0, 9, 21, 2) is None   # medir 0 no da información


def test_puerta_multiplicar_es_permutacion():
    import numpy as np

    M = shor.puerta_multiplicar(7, 15, 4).to_matrix()
    assert np.allclose(M @ M.conj().T, np.eye(16))           # unitaria (reversible)
    assert np.allclose(np.abs(M).sum(axis=0), 1)              # una sola entrada por columna
    assert abs(M[7, 1]) == 1                                  # |1⟩ -> |7⟩


@pytest.mark.slow
@pytest.mark.parametrize("N, a, esperado", [(15, 7, (3, 5)), (21, 2, (3, 7))])
def test_shor_factoriza(N, a, esperado):
    r = shor.ejecutar(N, a, shots=1024, semilla=3)
    assert r["factores"] == esperado
    assert r["r"] == r["r_real"]
    # Los picos más altos caen cerca de múltiplos de 2^n / r
    total, rr = 2 ** r["n_conteo"], r["r_real"]
    top = sorted(r["cuentas"], key=lambda m: -r["cuentas"][m])[:rr]
    assert all(min(abs(m - k * total / rr) for k in range(rr + 1)) < 2 for m in top)


def test_shor_atajo_si_a_comparte_factor():
    assert shor.ejecutar(21, 7)["factores"] == (7, 3)


# ---------------------------------------------------------------------------
# ECB
# ---------------------------------------------------------------------------
def test_ecb_repite_bloques_y_gcm_no():
    d = ecb.demo(clave=bytes(16), nonce=bytes(12))
    assert d["repetidos_ecb"] == pytest.approx(d["repetidos_original"])  # ECB conserva la estructura
    assert d["repetidos_ecb"] > 0.5 and d["repetidos_gcm"] < 0.001
    assert d["ecb"].size == d["original"].size == ecb.TAM


def test_ecb_bloques_iguales_cifrados_iguales():
    clave = os.urandom(16)
    c = ecb.cifrar_ecb(b"A" * 16 + b"B" * 16 + b"A" * 16, clave)
    assert c[:16] == c[32:48] and c[:16] != c[16:32]
    with pytest.raises(ValueError):
        ecb.cifrar_ecb(b"corto", clave)


def test_bloques_repetidos():
    assert ecb.bloques_repetidos(b"x" * 64) == 0.75
    assert ecb.bloques_repetidos(bytes(range(64))) == 0.0
    assert ecb.bloques_repetidos(b"") == 0.0


# ---------------------------------------------------------------------------
# Reutilización de nonce
# ---------------------------------------------------------------------------
@given(st.binary(min_size=1, max_size=200), st.binary(min_size=1, max_size=200))
def test_nonce_repetido_filtra_el_xor(p1, p2):
    d = nonce.demo(p1, p2, clave=bytes(32), nonce=bytes(12))
    n = min(len(p1), len(p2))
    assert d["xor_c"] == nonce.xor(p1, p2) and len(d["xor_c"]) == n
    assert d["recuperado"] == p2[:n]


def test_nonce_nuevo_no_filtra():
    d = nonce.demo()
    assert d["ok"] and d["recuperado"] == nonce.P2
    assert d["xor_con_nonce_nuevo"] != d["xor_p"]


# ---------------------------------------------------------------------------
# Gráficas e integración
# ---------------------------------------------------------------------------
def _resultados_sinteticos() -> list[dict]:
    return [{"bits": b, "ensayo": k, "segundos": 0.001 * 2 ** ((b - 48) / 4) * (1 + 0.1 * k)}
            for b in range(48, 121, 8) for k in range(3)]


def test_ajuste_recupera_x4_cada_8_bits():
    f = graficas.ajuste(_resultados_sinteticos())
    assert f["por_8_bits"] == pytest.approx(4.0, rel=0.01)
    assert f["log10_anos_2048"] > 100


def test_graficas_se_dibujan():
    g = graficas.GraficaRSA(_resultados_sinteticos(), tam_px=(640, 400), procesos=4)
    for p in (0.0, 0.5, 1.0):
        assert g.dibujar(p).size == (640, 400)
    g.cerrar()
    res = {"N": 15, "a": 7, "n_conteo": 4, "r_real": 4, "cuentas": {0: 10, 4: 9, 8: 11, 12: 8}}
    assert graficas.figura_shor(res, (400, 300)).size == (400, 300)
    assert graficas.fmt_tiempo(0.01) == "10 ms" and graficas.fmt_tiempo(600) == "10 min"
    assert graficas.fmt_duracion(200) == "3,3 min"


def test_run_fase4_rapido(tmp_path):
    # COLUMNS ancho: si no, rich parte las líneas a 80 columnas y "21 = 3 × 7" puede quedar cortado.
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(tmp_path), "COLUMNS": "200"}
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--fase", "4", "--rapido"],
                       capture_output=True, text=True, cwd=RAIZ, timeout=600, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "21 = 3 × 7" in r.stdout and "Hielo-Serac-2026" in r.stdout
    for f in ("fase4.json", "fase4_rsa.png", "fase4_shor21.png", "fase4_ecb_ecb.png", "fase4_ecc.png",
              "fase4_collage.png"):
        assert (tmp_path / f).exists(), f


def test_gcd_basico():  # sanity: el post-proceso de Shor se apoya en gcd
    assert gcd(2**3 - 1, 21) == 7 and gcd(2**3 + 1, 21) == 3


def test_ecb_conserva_exactamente_los_bloques_repetidos():
    """Que ECB dé el MISMO porcentaje que el original no es un fallo: es la fuga (cifrado determinista)."""
    from cryptoserac.classic_attacks import ecb

    e = ecb.demo()
    assert e["repetidos_ecb"] == e["repetidos_original"] > 0.5
    assert e["repetidos_gcm"] < 0.01


# ---------------------------------------------------------------------------
# v2 · ECC de juguete con baby-step giant-step
# ---------------------------------------------------------------------------
def test_curva_aritmetica_basica():
    import random

    from cryptoserac.classic_attacks.ecc_juguete import curva_aleatoria

    curva, P = curva_aleatoria(24, random.Random(1))
    assert curva.esta(P) and curva.p % 4 == 3
    assert curva.suma(P, curva.negar(P)) is None                       # P + (−P) = infinito
    assert curva.mul(5, P) == curva.suma(curva.mul(2, P), curva.mul(3, P))  # 2P + 3P = 5P
    assert curva.esta(curva.mul(12345, P))


@given(st.integers(1, 10**6))
@settings(max_examples=50, deadline=None)
def test_mul_es_lineal(k):
    import random

    from cryptoserac.classic_attacks.ecc_juguete import curva_aleatoria

    curva, P = curva_aleatoria(20, random.Random(7))
    assert curva.mul(k + 1, P) == curva.suma(curva.mul(k, P), P)


@pytest.mark.parametrize("bits", [12, 16, 20, 24])
def test_bsgs_recupera_una_clave_valida(bits):
    from cryptoserac.classic_attacks.ecc_juguete import romper

    for semilla in range(5):
        r = romper(bits, semilla)
        assert r["ok"], r  # k encontrada cumple k·P = Q (k o una equivalente)


def test_bsgs_devuelve_none_si_no_hay_solucion():
    import random

    from cryptoserac.classic_attacks.ecc_juguete import bsgs, curva_aleatoria

    curva, P = curva_aleatoria(16, random.Random(3))
    Q = curva.mul(1000, P)
    assert bsgs(curva, P, Q, cota=10) is None  # k = 1000 no cabe por debajo de la cota (si el orden > 1000)


def test_ajuste_raiz_de_n():
    from cryptoserac.classic_attacks.ecc_juguete import ajuste

    sinteticos = [{"bits": b, "segundos": 1e-6 * 2 ** (b / 2)} for b in (16, 20, 24, 28, 32)]
    f = ajuste(sinteticos)
    assert f["c"] == pytest.approx(1e-6)
    assert f["log10_anos_p384"] - f["log10_anos_p256"] == pytest.approx(64 * 0.30103, rel=1e-3)
