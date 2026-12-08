"""Detección de fugas por tiempo: TVLA / dudect con el test t de Welch.

Intuición: medimos muchas veces el descifrado con DOS tipos de
entrada mezclados al azar:
  - clase "fija": siempre el mismo ciphertext;
  - clase "aleatoria": un ciphertext distinto cada vez.
Si el código fuera constant-time, las dos clases tardarían lo mismo de media.
El test t de Welch mide cuántas "desviaciones típicas" separan las dos medias:

    t = (media_fija − media_aleatoria) / √(var_fija/n_fija + var_aleatoria/n_aleatoria)

  Intuición: si |t| pasa de 4,5, la probabilidad de que la diferencia sea
  casualidad es menor que 1 entre 100.000. Hay fuga. Con fuga real, |t| crece
  como √(número de medidas); sin fuga, se queda bailando cerca de 0.

Mezclar las clases al azar (y no medir primero todas las fijas y luego las
aleatorias) es clave: así el ruido lento (temperatura, frecuencia) afecta a las
dos por igual y no crea diferencias falsas.
"""

from __future__ import annotations

import numpy as np

from cryptoserac.sidechannel.victima import N, Q, Victima

UMBRAL = 4.5


def welch_t(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    va, vb = a.var(ddof=1), b.var(ddof=1)
    den = np.sqrt(va / len(a) + vb / len(b))
    return float((a.mean() - b.mean()) / den) if den > 0 else 0.0


def umbral_recorte(ciclos: np.ndarray, percentil: float = 99.0) -> float:
    """Las interrupciones del sistema producen picos enormes y raros: los quitamos (como dudect)."""
    return float(np.percentile(ciclos, percentil))


def curva_t(ciclos: np.ndarray, es_fija: np.ndarray, puntos: int = 60,
            minimo: int = 200) -> tuple[np.ndarray, np.ndarray]:
    """t de Welch acumulado tras las primeras n medidas, para n en escala logarítmica."""
    x = ciclos.astype(np.float64)
    f = es_fija.astype(bool)
    ns = np.unique(np.geomspace(minimo, len(x), puntos).astype(int))
    # Sumas acumuladas por clase: así cada punto de la curva cuesta O(1).
    s1f, s2f = np.cumsum(np.where(f, x, 0)), np.cumsum(np.where(f, x * x, 0))
    s1a, s2a = np.cumsum(np.where(~f, x, 0)), np.cumsum(np.where(~f, x * x, 0))
    nf, na = np.cumsum(f), np.cumsum(~f)
    ts = []
    for n in ns:
        i = n - 1
        mf, ma = s1f[i] / nf[i], s1a[i] / na[i]
        vf = (s2f[i] - nf[i] * mf * mf) / max(nf[i] - 1, 1)
        va = (s2a[i] - na[i] * ma * ma) / max(na[i] - 1, 1)
        den = np.sqrt(vf / nf[i] + va / na[i])
        ts.append((mf - ma) / den if den > 0 else 0.0)
    return ns, np.array(ts)


def entradas_tvla(n_aleatorias: int = 4096, c: int = 1291, semilla: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Tabla de entradas: la 0 es la 'fija' (v = 0), las demás son aleatorias. Todas con el mismo c."""
    rnd = np.random.default_rng(semilla)
    vs = rnd.integers(0, Q, size=(n_aleatorias + 1, N), dtype=np.uint16)
    vs[0] = 0
    cs = np.full(n_aleatorias + 1, c, dtype=np.uint16)
    return cs, vs


def tvla(victima: Victima, variante: int, n: int = 200_000, semilla: int = 1, n_aleatorias: int = 4096) -> dict:
    """Mide n descifrados (mitad fija, mitad aleatoria, mezclados) y calcula t y su curva."""
    rnd = np.random.default_rng(semilla)
    cs, vs = entradas_tvla(n_aleatorias, semilla=semilla)
    es_fija = rnd.random(n) < 0.5
    indices = np.where(es_fija, 0, rnd.integers(1, n_aleatorias + 1, size=n)).astype(np.uint32)
    ciclos = victima.medir(variante, cs, vs, indices)
    tope = umbral_recorte(ciclos)
    ok = ciclos <= tope
    c_ok, f_ok = ciclos[ok], es_fija[ok]
    t = welch_t(c_ok[f_ok], c_ok[~f_ok])
    ns, ts = curva_t(c_ok, f_ok)
    return {
        "variante": variante, "n": int(n), "n_validas": int(ok.sum()), "t": t, "fuga": abs(t) > UMBRAL,
        "media_fija": float(c_ok[f_ok].mean()), "media_aleatoria": float(c_ok[~f_ok].mean()),
        "mediana_fija": float(np.median(c_ok[f_ok])), "mediana_aleatoria": float(np.median(c_ok[~f_ok])),
        "curva_n": ns, "curva_t": ts, "ciclos": ciclos, "es_fija": es_fija, "tope": tope,
    }
