"""Tests de la Fase 2: Z_q, R_q y la NTT de FIPS 203.

La prueba reina: la multiplicación con NTT y la ingenua deben dar EXACTAMENTE
lo mismo. Lo comprobamos con hypothesis, que genera miles de polinomios
aleatorios (y casos raros a propósito: todo ceros, todo q-1...) y, si algo
falla, reduce el ejemplo al caso mínimo que lo rompe.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from cryptoserac.math import bench, ntt, poly, zq
from cryptoserac.math.ntt_generico import NTTNegaciclica

Q = zq.Q
RAIZ = Path(__file__).resolve().parent.parent

# Un polinomio de R_q: 256 coeficientes en [0, q).
polinomio = st.lists(st.integers(0, Q - 1), min_size=256, max_size=256)


def _de_bytes(bs: bytes) -> list[int]:
    return [int.from_bytes(bs[2 * i:2 * i + 2], "little") % Q for i in range(256)]


# Versión rápida para las campañas de miles de casos: hypothesis genera un único
# bloque de 512 bytes (en vez de 256 enteros sueltos) y lo convertimos a
# coeficientes. Es ~10 veces más rápido de generar. Los casos extremos (todo
# q-1, etc.) los cubren tests explícitos.
polinomio_rapido = st.binary(min_size=512, max_size=512).map(_de_bytes)
MUCHOS = settings(max_examples=2000, deadline=None, suppress_health_check=[HealthCheck.too_slow])
MILES = settings(max_examples=5000, deadline=None, suppress_health_check=[HealthCheck.too_slow])
ALGUNOS = settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])


# ---------------------------------------------------------------------------
# Z_q
# ---------------------------------------------------------------------------
def test_q_es_primo_y_admite_raices_256():
    assert all(Q % d for d in range(2, int(Q**0.5) + 1))
    assert (Q - 1) % 256 == 0  # 3328 = 2^8 · 13: hay raíces 256-ésimas de la unidad


@given(st.integers(1, Q - 1))
def test_inverso(a):
    assert a * zq.inverso(a) % Q == 1


def test_inverso_de_cero_falla():
    with pytest.raises(ZeroDivisionError):
        zq.inverso(0)


@given(st.integers(-10**9, 10**9))
def test_centrado_rango_y_congruencia(a):
    c = zq.centrado(a)
    assert -(Q - 1) // 2 <= c <= (Q - 1) // 2
    assert (c - a) % Q == 0


def test_barrett_en_los_bordes():
    """Justo antes, en y después de cada múltiplo de q: donde suelen fallar las reducciones."""
    for k in range(Q + 1):
        for a in (k * Q - 1, k * Q, k * Q + 1):
            if 0 <= a < zq.BARRETT_MAX:
                assert zq.barrett(a) == a % Q, a


def test_barrett_barrido():
    assert all(zq.barrett(a) == a % Q for a in range(0, zq.BARRETT_MAX, 11))


@MILES
@given(st.integers(0, Q - 1), st.integers(0, Q - 1))
def test_barrett_productos(a, b):
    assert zq.barrett(a * b) == (a * b) % Q


@pytest.mark.parametrize("a", [-1, zq.BARRETT_MAX])
def test_barrett_fuera_de_rango(a):
    with pytest.raises(ValueError):
        zq.barrett(a)


# ---------------------------------------------------------------------------
# Tablas de la NTT (FIPS 203, Apéndice A)
# ---------------------------------------------------------------------------
ZETAS_FIPS = [1, 1729, 2580, 3289, 2642, 630, 1897, 848, 1062, 1919, 193, 797, 2786, 3260, 569, 1746]
GAMMAS_FIPS = [17, -17, 2761, -2761, 583, -583, 2649, -2649]


def test_tablas_coinciden_con_fips203():
    assert list(ntt.ZETAS[:16]) == ZETAS_FIPS
    assert list(ntt.GAMMAS[:8]) == [g % Q for g in GAMMAS_FIPS]
    assert len(ntt.ZETAS) == len(ntt.GAMMAS) == 128


def test_zeta_es_raiz_primitiva_256():
    assert pow(ntt.ZETA, 128, Q) == Q - 1      # 17^128 = -1
    assert pow(ntt.ZETA, 256, Q) == 1
    assert all(pow(ntt.ZETA, k, Q) != 1 for k in range(1, 256))
    assert 128 * ntt.N_INV_128 % Q == 1


def test_bitrev7():
    assert ntt.bitrev7(1) == 64 and ntt.bitrev7(0) == 0 and ntt.bitrev7(127) == 127
    assert all(ntt.bitrev7(ntt.bitrev7(i)) == i for i in range(128))
    assert sorted(ntt.bitrev7(i) for i in range(128)) == list(range(128))


def test_estructura_de_mariposas():
    lista = list(ntt.mariposas())
    assert len(lista) == 896
    for capa in range(7):
        indices = [k for c, j, jl, _ in lista if c == capa for k in (j, jl)]
        assert sorted(indices) == list(range(256)), f"la capa {capa} no toca cada coeficiente una vez"


# ---------------------------------------------------------------------------
# NTT: propiedades
# ---------------------------------------------------------------------------
@MUCHOS
@given(polinomio_rapido)
def test_ntt_inversa_deshace(f):
    assert ntt.ntt_inv(ntt.ntt(f)) == f


@ALGUNOS
@given(polinomio)
def test_ntt_deshace_inversa(f_hat):
    assert ntt.ntt(ntt.ntt_inv(f_hat)) == f_hat


@ALGUNOS
@given(polinomio, polinomio)
def test_ntt_es_lineal(f, g):
    assert ntt.ntt(poly.suma(f, g)) == poly.suma(ntt.ntt(f), ntt.ntt(g))


@pytest.mark.slow
@MUCHOS
@given(polinomio_rapido, polinomio_rapido)
def test_ntt_igual_a_ingenua(f, g):
    """LA prueba de la fase: 2000 pares, contra la multiplicación de colegio en Python puro."""
    assert ntt.mul_ntt(f, g) == poly.mul_ingenua(f, g)


@MILES
@given(polinomio_rapido, polinomio_rapido)
def test_ntt_igual_a_ingenua_numpy(f, g):
    """5000 pares más contra el mismo algoritmo O(n²) vectorizado (más rápido de comprobar)."""
    assert ntt.mul_ntt(f, g) == poly.mul_ingenua_np(f, g)


@ALGUNOS
@given(polinomio, polinomio)
def test_las_dos_ingenuas_coinciden(f, g):
    assert poly.mul_ingenua(f, g) == poly.mul_ingenua_np(f, g)


@ALGUNOS
@given(polinomio, polinomio)
def test_conmutativa(f, g):
    assert ntt.mul_ntt(f, g) == ntt.mul_ntt(g, f)


@settings(max_examples=150, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(polinomio, polinomio, polinomio)
def test_distributiva(f, g, h):
    assert ntt.mul_ntt(f, poly.suma(g, h)) == poly.suma(ntt.mul_ntt(f, g), ntt.mul_ntt(f, h))


@given(st.integers(0, 255), st.integers(0, 255))
def test_monomios_negaciclicos(a, b):
    """X^a · X^b = X^(a+b) si a+b < 256, y -X^(a+b-256) si nos pasamos (X^256 = -1)."""
    r = ntt.mul_ntt(poly.monomio(a), poly.monomio(b))
    k = a + b
    esperado = poly.monomio(k) if k < 256 else poly.monomio(k - 256, -1)
    assert r == esperado


@pytest.mark.slow
def test_todos_los_pares_de_monomios():
    """Demostración (no solo prueba) de que mul_ntt == multiplicación en R_q.

    Las dos multiplicaciones son bilineales: f·g = Σ_a Σ_b f_a·g_b·(X^a·X^b).
    Si coinciden en los 256 × 256 = 65.536 pares de monomios, coinciden en
    TODOS los pares de polinomios. Precalculamos la NTT de cada monomio una vez.
    """
    nt = [ntt.ntt(poly.monomio(a)) for a in range(256)]
    for a in range(256):
        for b in range(256):
            r = ntt.ntt_inv(ntt.multiply_ntts(nt[a], nt[b]))
            k = a + b
            pos, signo = (k, 1) if k < 256 else (k - 256, Q - 1)
            assert r[pos] == signo and sum(r) == signo, (a, b)


def test_x255_por_x_es_menos_uno():
    r = ntt.mul_ntt(poly.monomio(255), poly.monomio(1))
    assert r[0] == Q - 1 and not any(r[1:])


@pytest.mark.parametrize("f", [[0] * 256, [Q - 1] * 256, [1] + [0] * 255, list(range(256))])
def test_casos_extremos(f):
    uno = poly.monomio(0)
    assert ntt.mul_ntt(f, uno) == f
    assert ntt.mul_ntt(f, f) == poly.mul_ingenua(f, f)


def test_longitud_incorrecta():
    with pytest.raises(ValueError):
        ntt.ntt([0] * 255)
    with pytest.raises(ValueError):
        ntt.ntt_inv([0] * 257)
    with pytest.raises(ValueError):
        poly.mul_ingenua([0] * 4, [0] * 5)


# ---------------------------------------------------------------------------
# Comparación con kyber-py (solo como referencia externa, nunca como implementación)
# ---------------------------------------------------------------------------
@ALGUNOS
@given(polinomio, polinomio)
def test_igual_que_kyber_py(f, g):
    ml_kem = pytest.importorskip("kyber_py.ml_kem.default_parameters")
    anillo = ml_kem.ML_KEM_512.R
    assert ntt.ntt(f) == list(anillo(f).to_ntt().coeffs)
    assert ntt.ntt_inv(g) == list(anillo(g, is_ntt=True).from_ntt().coeffs)
    assert ntt.mul_ntt(f, g) == list((anillo(f) * anillo(g)).coeffs)


# ---------------------------------------------------------------------------
# NTT genérica (benchmark y animación)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("n, q", [(2 ** k, 12289) for k in range(1, 12)] + [(16, 97), (256, 7681)])
def test_ntt_generica_igual_a_ingenua(n, q):
    import random

    t = NTTNegaciclica(n, q)
    rnd = random.Random(n * q)
    for _ in range(5):
        f = [rnd.randrange(q) for _ in range(n)]
        g = [rnd.randrange(q) for _ in range(n)]
        assert t.mul(f, g) == poly.mul_ingenua_np(f, g, q)
        assert t.intt(t.ntt(f)) == f


@settings(max_examples=300, deadline=None)
@given(st.sampled_from([2, 4, 8, 16, 32, 64, 128, 256, 512]), st.data())
def test_ntt_generica_propiedad(n, data):
    q = 12289
    f = data.draw(st.lists(st.integers(0, q - 1), min_size=n, max_size=n))
    g = data.draw(st.lists(st.integers(0, q - 1), min_size=n, max_size=n))
    assert NTTNegaciclica(n, q).mul(f, g) == poly.mul_ingenua_np(f, g, q)


@pytest.mark.parametrize("n, q", [(12, 12289), (16, 12290), (16, 101), (4096, 12289)])
def test_ntt_generica_parametros_invalidos(n, q):
    with pytest.raises(ValueError):
        NTTNegaciclica(n, q)


def test_ntt_por_capas():
    t = NTTNegaciclica(16, 97)
    estados = t.ntt_por_capas([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3])
    assert len(estados) == 5 and estados[-1] == t.ntt(estados[0])
    assert estados[1][0] == (3 + 22 * 5) % 97 == 16  # la primera mariposa, hecha a mano
    assert len(t.mariposas()) == 8 * 4


# ---------------------------------------------------------------------------
# Benchmark y gráfica
# ---------------------------------------------------------------------------
def test_contadores_de_multiplicaciones():
    assert bench.multiplicaciones_ingenua(256) == 65536
    assert bench.MULTS_MLKEM_NTT == 3 * 896 + 128 * 5 + 256
    assert bench.multiplicaciones_ntt(2048) < bench.multiplicaciones_ingenua(2048) / 100


def test_cronometrar():
    t = bench.cronometrar(lambda: sum(range(1000)), presupuesto_s=0.01, min_reps=3)
    assert 0 < t < 1


def test_crecimiento_mini():
    filas = bench.crecimiento((16, 32), presupuesto_s=0.005)
    assert [f["n"] for f in filas] == [16, 32]
    assert all(f["t_ingenua_ms"] > 0 and f["t_ntt_ms"] > 0 for f in filas)


def test_grafica_se_dibuja():
    from cryptoserac.math.graficas import GraficaCrecimiento, fmt_ms

    filas = [{"n": n, "t_ingenua_ms": n * n / 1e4, "t_ntt_ms": n / 1e3} for n in (16, 64, 256, 1024)]
    g = GraficaCrecimiento(filas, tam_px=(640, 400))
    for p in (0.0, 0.5, 1.0):
        assert g.dibujar(p).size == (640, 400)
    g.cerrar()
    assert fmt_ms(0.01) == "0,01 ms" and fmt_ms(10) == "10 ms" and fmt_ms(1000) == "1 s"


def test_run_fase2_rapido(tmp_path):
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(tmp_path)}  # no pisamos demo/assets
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--fase", "2", "--rapido"],
                       capture_output=True, text=True, cwd=RAIZ, timeout=300, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "100/100" in r.stdout
    for nombre in ("fase2.json", "fase2_benchmark.png", "fase2_lwe.png", "fase2_mariposas.png",
                   "fase2_mariposas.gif"):
        assert (tmp_path / nombre).exists(), nombre
    import json

    assert json.loads((tmp_path / "fase2.json").read_text(encoding="utf-8"))["lwe"]["ok"] is True


# ---------------------------------------------------------------------------
# v2 · LWE explicado con una imagen (números reales, no dibujados a mano)
# ---------------------------------------------------------------------------
def test_lwe_sin_ruido_gauss_recupera_el_secreto():
    from cryptoserac.math import lwe

    j = lwe.lwe_juguete()
    assert j.gauss_sin_ruido == list(j.s)
    assert all(e != 0 and abs(e) <= 2 for e in j.e)


@pytest.mark.parametrize("semilla", range(20))
def test_lwe_con_ruido_gauss_falla(semilla):
    from cryptoserac.math import lwe

    j = lwe.lwe_juguete(semilla)
    assert j.gauss_sin_ruido == list(j.s)
    assert j.gauss_con_ruido != list(j.s)  # A invertible y e ≠ 0 → nunca coincide


@given(st.lists(st.lists(st.integers(0, 96), min_size=3, max_size=3), min_size=3, max_size=3),
       st.lists(st.integers(0, 96), min_size=3, max_size=3))
@settings(max_examples=300, deadline=None)
def test_resolver_mod_cumple_el_sistema(A, x):
    from cryptoserac.math import lwe

    b = [sum(a * v for a, v in zip(fila, x, strict=True)) % 97 for fila in A]
    sol = lwe.resolver_mod(A, b)
    if sol is not None:  # si A es invertible, la solución es única → es x
        assert sol == x


def test_base_mala_genera_la_misma_reticula():
    from cryptoserac.math import lwe

    (a, c), (b, d) = lwe.base_mala()
    (g1, g2), (g3, g4) = lwe.BASE_BUENA
    assert abs(a * d - b * c) == abs(g1 * g4 - g2 * g3)  # mismo volumen (U unimodular)
    # Los vectores de la base mala son combinaciones enteras de la buena (y al revés).
    for v in lwe.base_mala():
        assert v in set(lwe.puntos_reticula(40, 40, radio=20))


def test_babai_acierta_con_base_buena_y_falla_con_la_mala():
    from cryptoserac.math import lwe

    real = lwe.mas_cercano(lwe.OBJETIVO)
    assert lwe.babai(lwe.OBJETIVO, lwe.BASE_BUENA) == real == (9, 5)
    assert lwe.babai(lwe.OBJETIVO, lwe.base_mala()) == (18, 10)


def test_imagen_lwe(tmp_path):
    from PIL import Image

    from cryptoserac.math import lwe

    ruta = lwe.imagen(tmp_path / "lwe.png")
    assert Image.open(ruta).size == (1900, 1040)
