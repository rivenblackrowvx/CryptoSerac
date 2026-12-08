"""Tests de la Fase 5: víctima en C, TVLA y ataque de tiempo.

- La lógica del ataque y del test t se prueba contra una víctima SIMULADA (modelo
  de tiempos + ruido): funciona sin compilador y en el CI.
- La víctima real (C) se prueba si hay gcc: que las cuatro versiones calculan lo
  mismo que FIPS 203 y que la división está en el ensamblador.
- Las pruebas que dependen del hardware (¿hay fuga de verdad?) llevan la marca
  `timing` y se saltan en el CI (las máquinas de GitHub son VMs con mucho ruido).
"""

from __future__ import annotations

import os

import numpy as np
import pytest
from scipy import stats

from cryptoserac.mlkem.auxiliares import compress
from cryptoserac.rutas import RAIZ
from cryptoserac.sidechannel import ataque, tvla
from cryptoserac.sidechannel import victima as vic

N, Q = vic.N, vic.Q
hay_gcc = vic.compilador() is not None
con_gcc = pytest.mark.skipif(not hay_gcc, reason="hace falta gcc (sudo dnf install gcc)")


# ---------------------------------------------------------------------------
# Víctima simulada: el modelo de "escalera" que medimos en el núcleo E
# (+1 tick por cada 2 bits de dividendo a partir de 14 bits) + ruido gaussiano.
# ---------------------------------------------------------------------------
def coste(w: np.ndarray, variante: int) -> np.ndarray:
    bits = np.floor(np.log2(vic.dividendo(w, variante))) + 1
    return np.maximum(0, (bits - 13) // 2).astype(float)


class VictimaSimulada:
    def __init__(self, fuga: bool, ruido: float = 1.5, semilla: int = 0) -> None:
        self.fuga, self.ruido = fuga, ruido
        self.s = np.zeros(N, dtype=np.int64)
        self.rnd = np.random.default_rng(semilla)

    def fijar_secreto(self, s):
        self.s = np.asarray(s, dtype=np.int64)

    def _ruido(self, n):
        return self.rnd.normal(0, self.ruido, n)

    def medir_uno(self, variante, pos, cs, vs, indices):
        w = (vs.astype(np.int64) - cs.astype(np.int64) * self.s[pos]) % Q
        t = (coste(w, variante) * 2 if self.fuga else np.zeros(len(cs)))[indices] + 200 + self._ruido(len(indices))
        return np.maximum(t, 0).astype(np.uint32)

    def medir(self, variante, cs, vs, indices):
        w = (vs.astype(np.int64) - cs.astype(np.int64)[:, None] * self.s[None, :]) % Q
        por_entrada = coste(w, variante).sum(axis=1) * 2 if self.fuga else np.zeros(len(cs))
        t = por_entrada[indices] + 5000 + self._ruido(len(indices)) * 5
        return np.maximum(t, 0).astype(np.uint32)


def test_ataque_recupera_la_clave_si_hay_fuga():
    s = vic.secreto_aleatorio(2, semilla=1)
    r = ataque.experimento(VictimaSimulada(fuga=True), vic.D10_DIV, s, eta=2, reps_perfil=10, reps_ataque=30)
    assert r["aciertos"] == N, f"solo {r['aciertos']}/256"


def test_ataque_falla_si_no_hay_fuga():
    s = vic.secreto_aleatorio(2, semilla=2)
    r = ataque.experimento(VictimaSimulada(fuga=False), vic.D10_FIJA, s, eta=2, reps_perfil=10, reps_ataque=30)
    assert r["aciertos"] / N < 0.6  # adivinar: como mucho lo que da decir siempre lo más probable


def test_plantilla_por_bits_es_constante_en_cada_grupo():
    rnd = np.random.default_rng(3)
    P = coste(np.arange(Q), vic.D10_DIV) + rnd.normal(0, 0.3, Q)
    Pm = ataque.plantilla(P, vic.D10_DIV)
    bits = ataque.bits_dividendo(vic.D10_DIV)
    real = coste(np.arange(Q), vic.D10_DIV)
    for k in np.unique(bits):
        grupo = bits == k
        assert len(set(Pm[grupo])) == 1
        if grupo.sum() >= 20:  # con muchos w por grupo, la mediana quita casi todo el ruido
            assert abs(Pm[grupo][0] - real[grupo][0]) < 0.1


def test_bits_dividendo():
    b10 = ataque.bits_dividendo(vic.D10_DIV)
    assert b10[0] == 11 and b10[Q - 1] == 22   # 1664 tiene 11 bits; 3328·1024 + 1664, 22
    assert ataque.bits_dividendo(vic.D1_DIV).max() == 14


def test_elegir_consultas_separa_candidatos():
    P = coste(np.arange(Q), vic.D10_DIV)
    c, consultas, separacion = ataque.elegir_consultas(P, eta=2, n_consultas=6)
    assert separacion > 0 and len(set(consultas.tolist())) == 6
    pat = ataque._patrones(P, c, consultas, np.arange(-2, 3))
    assert len({tuple(np.round(fila, 6)) for fila in pat}) == 5  # cada candidato predice algo distinto


def test_perfil_plano_no_separa():
    _, _, separacion = ataque.elegir_consultas(np.full(Q, 100.0), eta=2, n_consultas=4, cs=(1, 331))
    assert separacion == 0


# ---------------------------------------------------------------------------
# TVLA
# ---------------------------------------------------------------------------
def test_welch_t_igual_que_scipy():
    rnd = np.random.default_rng(0)
    a, b = rnd.normal(100, 5, 3000), rnd.normal(101, 7, 2000)
    assert tvla.welch_t(a, b) == pytest.approx(stats.ttest_ind(a, b, equal_var=False).statistic)


def test_welch_t_sin_fuga_y_con_fuga():
    rnd = np.random.default_rng(1)
    assert abs(tvla.welch_t(rnd.normal(0, 1, 20000), rnd.normal(0, 1, 20000))) < tvla.UMBRAL
    assert abs(tvla.welch_t(rnd.normal(0, 1, 20000), rnd.normal(0.2, 1, 20000))) > tvla.UMBRAL
    assert tvla.welch_t(np.ones(10), np.ones(10)) == 0.0


def test_curva_t_acaba_en_el_t_total():
    rnd = np.random.default_rng(2)
    fija = rnd.random(50_000) < 0.5
    x = rnd.normal(100, 3, 50_000) + 0.3 * fija
    ns, ts = tvla.curva_t(x, fija)
    assert ns[-1] == 50_000
    assert ts[-1] == pytest.approx(tvla.welch_t(x[fija], x[~fija]), rel=1e-6)
    assert abs(ts[-1]) > abs(ts[0])  # con fuga, |t| crece con n


def test_tvla_con_victima_simulada():
    assert tvla.tvla(VictimaSimulada(fuga=True), vic.D10_DIV, n=20_000)["fuga"]
    assert not tvla.tvla(VictimaSimulada(fuga=False), vic.D10_FIJA, n=20_000)["fuga"]


def test_secreto_aleatorio():
    s = vic.secreto_aleatorio(2, semilla=3)
    assert s.shape == (N,) and s.dtype == np.int16 and np.abs(s).max() <= 2
    assert (s == vic.secreto_aleatorio(2, semilla=3)).all()


# ---------------------------------------------------------------------------
# Víctima real en C (si hay compilador)
# ---------------------------------------------------------------------------
@con_gcc
def test_las_cuatro_versiones_dan_compress_de_fips203():
    v = vic.Victima()
    for w in range(Q):
        assert v.coef(w, vic.D1_DIV) == v.coef(w, vic.D1_FIJA) == compress(w, 1), w
        assert v.coef(w, vic.D10_DIV) == v.coef(w, vic.D10_FIJA) == compress(w, 10), w


@con_gcc
def test_procesar_igual_que_referencia_python():
    v = vic.Victima()
    rnd = np.random.default_rng(4)
    s = vic.secreto_aleatorio(2, semilla=4)
    v.fijar_secreto(s)
    cs = rnd.integers(0, Q, 20).astype(np.uint16)
    vs = rnd.integers(0, Q, (20, N)).astype(np.uint16)
    w = (vs.astype(np.int64) - cs.astype(np.int64)[:, None] * s.astype(np.int64)[None, :]) % Q
    for var in vic.VARIANTES:
        esperado = np.vectorize(lambda x, d=vic.BITS[var]: compress(int(x), d))(w)
        assert (v.procesar_lote(var, cs, vs) == esperado).all()
        assert (v.procesar(var, int(cs[0]), vs[0]) == esperado[0]).all()


@con_gcc
def test_hay_division_en_el_ensamblador():
    """El volatile obliga a gcc a emitir una división de verdad en las versiones vulnerables."""
    assert sum(vic.instrucciones_division().values()) >= 2


@con_gcc
def test_medir_y_medir_uno_devuelven_ciclos():
    v = vic.Victima()
    cs, vs = tvla.entradas_tvla(8)
    ciclos = v.medir(vic.D10_FIJA, cs, vs, np.arange(9, dtype=np.uint32).repeat(10))
    assert ciclos.shape == (90,) and (ciclos > 0).all()
    uno = v.medir_uno(vic.D10_DIV, 5, cs, vs[:, 0].copy(), np.arange(9, dtype=np.uint32).repeat(10))
    assert uno.shape == (90,) and (uno > 0).all()


@con_gcc
def test_fijar_secreto_valida():
    v = vic.Victima()
    with pytest.raises(ValueError):
        v.fijar_secreto(np.zeros(10))
    with pytest.raises(ValueError):
        v.fijar_secreto(np.full(N, 7))


# ---------------------------------------------------------------------------
# Hardware real: solo en bare metal con CPU híbrida (marca timing)
# ---------------------------------------------------------------------------
@con_gcc
@pytest.mark.timing
@pytest.mark.skipif(vic.cpu_e() is None, reason="hace falta una CPU híbrida (núcleos E)")
def test_fuga_real_en_nucleo_e_y_ataque():
    v = vic.Victima()
    s = vic.secreto_aleatorio(2, semilla=6)
    v.fijar_secreto(s)
    antes = vic.fijar_cpu(vic.cpu_e())
    try:
        assert tvla.tvla(v, vic.D10_DIV, n=60_000)["fuga"]
        assert not tvla.tvla(v, vic.D10_FIJA, n=60_000)["fuga"]
        r = ataque.experimento(v, vic.D10_DIV, s, reps_perfil=40, reps_ataque=100, coeficientes=np.arange(32))
        # Umbral con margen estadístico, no "casi perfecto": acertando al azar saldrían ~36 % (≈ 12/32).
        # Exigimos 24/32 (75 %): por azar pasa con probabilidad < 10^-5 (binomial), pero no falla porque
        # la CPU esté fuera del modo medición (con turbo activo hemos visto 29/32 en vez de 32/32).
        assert r["aciertos"] >= 24, r["aciertos"]
    finally:
        os.sched_setaffinity(0, antes)


# ---------------------------------------------------------------------------
# v2 · comparativa de modos de CPU e imagen de la clave
# ---------------------------------------------------------------------------
def _copiar_json(tmp_path, medicion: bool):
    import json
    import shutil

    origen = RAIZ / "demo" / "assets" / ("fase5.json" if medicion else "fase5_sin_modo.json")
    if not origen.exists():
        pytest.skip("faltan las medidas de demo/assets (python run.py --fase 5)")
    shutil.copy(origen, tmp_path / "fase5.json")
    return json.loads(origen.read_text(encoding="utf-8"))


def test_sin_modo_medicion_no_pisa_la_comparativa_buena(tmp_path):
    from cryptoserac.sidechannel.demo import imagenes_v2

    d = _copiar_json(tmp_path, medicion=False)
    assert d["modo_medicion"] is False
    imagenes_v2(tmp_path)
    assert (tmp_path / "fase5_sin_modo.json").exists()   # esta medida pasa a ser la "sin preparar"
    assert (tmp_path / "fase5_clave.png").exists()
    assert not (tmp_path / "fase5_modos.png").exists()   # sin medida buena no hay comparativa


def test_con_modo_medicion_dibuja_la_comparativa(tmp_path):
    import shutil

    from cryptoserac.sidechannel.demo import imagenes_v2

    _copiar_json(tmp_path, medicion=True)
    shutil.copy(RAIZ / "demo" / "assets" / "fase5_sin_modo.json", tmp_path / "fase5_sin_modo.json")
    imagenes_v2(tmp_path)
    assert (tmp_path / "fase5_modos.png").exists() and (tmp_path / "fase5_clave.png").exists()


def test_la_fuga_del_nucleo_e_no_depende_del_modo():
    import json

    a = RAIZ / "demo" / "assets"
    if not (a / "fase5_sin_modo.json").exists():
        pytest.skip("falta fase5_sin_modo.json")
    for f in ("fase5.json", "fase5_sin_modo.json"):
        d = json.loads((a / f).read_text(encoding="utf-8"))
        assert abs(d["tvla"]["núcleo E · div"]["t"]) > 100
        assert not d["tvla"]["núcleo E · corregida"]["fuga"]


def test_figura_modos_tolera_t_cero():
    from cryptoserac.sidechannel.graficas import figura_modos

    img = figura_modos({"a": 0.0, "b": 300.0}, {"a": 0.02, "b": 250.0})
    assert img.size == (1280, 640)


def test_panel_dice_con_que_cpu_se_midio():
    from demo.scenes.fase_5 import _estado_cpu

    assert "performance" in _estado_cpu({"modo_medicion": True})
    texto = _estado_cpu({"modo_medicion": False, "estado_cpu": {"governors": ["powersave"], "no_turbo": "0"}})
    assert "powersave" in texto and "turbo activo" in texto
