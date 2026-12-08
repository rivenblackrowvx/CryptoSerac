"""RSA débil (64-128 bits) y cómo romperlo factorizando con Pollard rho.

RSA se basa en que multiplicar dos primos p·q = n es fácil, pero recuperar p y
q a partir de n es muy difícil SI n es grande. Aquí usamos n de juguete
(48-128 bits) para ver con nuestros ojos cómo crece el esfuerzo: con Pollard
rho, cada 8 bits más multiplican el tiempo por ~4 (el coste es ~2^(bits/4)).

Esto es RSA "de libro" (sin padding): solo sirve para enseñar. Nunca así en real.
"""

from __future__ import annotations

import multiprocessing as mp
import random
import time
from dataclasses import dataclass
from math import gcd

# ---------------------------------------------------------------------------
# Primos y claves
# ---------------------------------------------------------------------------
_BASES_MR = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)  # deterministas para n < 3,3·10^24 (> 2^81)


def es_primo(n: int) -> bool:
    """Miller-Rabin con bases fijas: DETERMINISTA para los tamaños que usamos (< 2^81)."""
    if n < 2:
        return False
    for p in _BASES_MR:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in _BASES_MR:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def primo_aleatorio(bits: int, rnd: random.Random) -> int:
    """Primo de exactamente `bits` bits con los dos bits altos a 1 (así p·q tiene 2·bits bits)."""
    if bits > 80:
        raise ValueError("Miller-Rabin con bases fijas solo es determinista hasta ~81 bits")
    while True:
        c = rnd.getrandbits(bits) | (0b11 << (bits - 2)) | 1
        if es_primo(c):
            return c


@dataclass(frozen=True)
class ClaveRSA:
    n: int
    e: int
    d: int
    p: int
    q: int

    @property
    def bits(self) -> int:
        return self.n.bit_length()


def generar(bits: int, semilla: int | None = None, e: int = 65537) -> ClaveRSA:
    """Clave RSA de `bits` bits (p y q de bits/2 cada uno, "equilibrados" como en RSA real)."""
    if bits % 2:
        raise ValueError("usa un número par de bits")
    rnd = random.Random(semilla)
    while True:
        p = primo_aleatorio(bits // 2, rnd)
        q = primo_aleatorio(bits // 2, rnd)
        phi = (p - 1) * (q - 1)
        if p != q and gcd(e, phi) == 1:
            return ClaveRSA(n=p * q, e=e, d=pow(e, -1, phi), p=min(p, q), q=max(p, q))


def cifrar(m: int, clave: ClaveRSA) -> int:
    return pow(m, clave.e, clave.n)


def descifrar(c: int, d: int, n: int) -> int:
    return pow(c, d, n)


def texto_a_entero(t: bytes) -> int:
    return int.from_bytes(t, "big")


def entero_a_texto(x: int) -> bytes:
    return x.to_bytes((x.bit_length() + 7) // 8, "big")


def romper(n: int, e: int, p: int) -> int:
    """Con un factor p de n, la clave privada sale sola: d = e⁻¹ mod (p−1)(q−1)."""
    q = n // p
    return pow(e, -1, (p - 1) * (q - 1))


# ---------------------------------------------------------------------------
# Pollard rho (variante de Brent)
# ---------------------------------------------------------------------------
def rho_brent(n: int, c: int, y0: int, m: int = 128, parar=None) -> tuple[int | None, int]:
    """Busca un factor de n. Devuelve (factor o None, iteraciones hechas).

    Intuición: recorremos la secuencia y -> y² + c (mod n). Mirada
    "módulo p" (el factor secreto), esa secuencia acaba repitiéndose en unos
    √p pasos, como cuando en una clase de 23 personas ya es probable que dos
    cumplan años el mismo día (paradoja del cumpleaños). Cuando se repite,
    gcd(x − y, n) nos regala p sin conocerlo de antemano.

    Brent acumula el producto de muchas diferencias y hace un solo gcd cada
    `m` pasos: el gcd es caro y así lo pagamos mucho menos.
    `parar` es una función que, si devuelve True, corta la búsqueda (carrera).
    """
    if n % 2 == 0:
        return 2, 0
    BLOQUE = 1 << 16  # cada ~65.000 pasos (~20 ms) miramos si otra caminata ya ganó
    y, r, q, g = y0 % n, 1, 1, 1
    x = ys = y
    iteraciones = 0
    while g == 1:
        x = y
        pendientes = r  # avanzar r pasos, troceado para poder parar a tiempo
        while pendientes:
            trozo = min(pendientes, BLOQUE)
            for _ in range(trozo):
                y = (y * y + c) % n
            pendientes -= trozo
            iteraciones += trozo
            if parar is not None and parar():
                return None, iteraciones
        k = 0
        desde_aviso = 0
        while k < r and g == 1:
            ys = y
            paso = min(m, r - k)
            for _ in range(paso):
                y = (y * y + c) % n
                q = q * abs(x - y) % n
            iteraciones += paso
            desde_aviso += paso
            g = gcd(q, n)
            k += m
            if parar is not None and desde_aviso >= BLOQUE:
                desde_aviso = 0
                if parar():
                    return None, iteraciones
        r <<= 1
    if g == n:  # nos pasamos: repetimos paso a paso desde el último punto guardado
        g = 1
        while g == 1:
            ys = (ys * ys + c) % n
            g = gcd(abs(x - ys), n)
            iteraciones += 1
    return (g, iteraciones) if 1 < g < n else (None, iteraciones)


# ---------------------------------------------------------------------------
# Carrera en paralelo: varias caminatas sobre el mismo n, gana la primera.
# ---------------------------------------------------------------------------
_ENSAYO_RESUELTO = None  # mp.Value compartido con los procesos (se hereda al crearlos)


def _init_trabajador(valor) -> None:
    global _ENSAYO_RESUELTO
    _ENSAYO_RESUELTO = valor


def _caminata(args: tuple[int, int, int, int]) -> tuple[int, int | None, int]:
    n, c, y0, ensayo = args
    factor, it = rho_brent(n, c, y0, parar=lambda: _ENSAYO_RESUELTO.value == ensayo)
    return ensayo, factor, it


class Carrera:
    """Un 'pool' de procesos que factoriza lanzando k caminatas a la vez.

    Cada caminata usa una constante c distinta, así que son independientes. La
    primera que encuentra un factor gana y avisa a las demás (un número
    compartido) para que paren. Con k caminatas, el tiempo esperado baja ~√k.
    """

    def __init__(self, procesos: int | None = None) -> None:
        self.procesos = procesos or mp.cpu_count()
        self._valor = mp.Value("q", -1)
        self._pool = mp.Pool(self.procesos, initializer=_init_trabajador, initargs=(self._valor,))
        self._ensayo = 0

    def factorizar(self, n: int, semilla: int = 0) -> dict:
        rnd = random.Random(semilla)
        t0 = time.perf_counter()
        while True:
            self._ensayo += 1
            ensayo = self._ensayo
            tareas = [(n, rnd.randrange(1, n - 1), rnd.randrange(2, n - 1), ensayo) for _ in range(self.procesos)]
            ganador = None
            iteraciones = 0
            for _, factor, it in self._pool.imap_unordered(_caminata, tareas):
                iteraciones += it
                if factor and ganador is None:
                    ganador = factor
                    self._valor.value = ensayo  # ¡las demás, a parar!
            if ganador:
                return {"factor": ganador, "segundos": time.perf_counter() - t0,
                        "iteraciones_totales": iteraciones, "caminatas": self.procesos}

    def cerrar(self) -> None:
        self._pool.terminate()
        self._pool.join()

    def __enter__(self) -> Carrera:
        return self

    def __exit__(self, *exc) -> None:
        self.cerrar()


MENSAJE = b"Q-Day!"  # 48 bits: cabe en cualquier n >= 56 bits


def experimento(tamanos_y_ensayos: list[tuple[int, int]], procesos: int | None = None,
                al_terminar=None) -> list[dict]:
    """Para cada tamaño: genera claves, cifra MENSAJE, factoriza n, recalcula d y descifra.

    al_terminar(resultado) se llama tras cada ensayo (para ir guardando/pintando).
    """
    resultados = []
    with Carrera(procesos) as carrera:
        for bits, ensayos in tamanos_y_ensayos:
            for k in range(ensayos):
                clave = generar(bits, semilla=1000 * bits + k)
                m = texto_a_entero(MENSAJE)
                c = cifrar(m, clave) if m < clave.n else None
                r = carrera.factorizar(clave.n, semilla=bits * 7919 + k)
                p = r["factor"]
                d = romper(clave.n, clave.e, p)
                descifrado = entero_a_texto(descifrar(c, d, clave.n)).decode(errors="replace") if c else None
                res = {
                    "bits": bits, "ensayo": k, "n": hex(clave.n), "p": hex(min(p, clave.n // p)),
                    "q": hex(max(p, clave.n // p)), "correcto": {p, clave.n // p} == {clave.p, clave.q},
                    "d_correcta": d == clave.d, "descifrado": descifrado, **r,
                }
                resultados.append(res)
                if al_terminar:
                    al_terminar(res)
    return resultados


# ---------------------------------------------------------------------------
# Reto largo (120 y 128 bits): tarda decenas de minutos, así que se guarda en
# demo/assets/fase4_rsa_largo.json y la demo normal lo reutiliza.
# ---------------------------------------------------------------------------
FICHERO_LARGO = "fase4_rsa_largo.json"
RETO_LARGO = ((120, 1), (128, 1))


def reto_largo(tamanos=RETO_LARGO, procesos: int | None = None, avisar=print) -> list[dict]:
    """Factoriza claves de 120 y 128 bits y guarda cada resultado nada más tenerlo."""
    import json
    import platform

    from cryptoserac.rutas import assets

    ruta = assets() / FICHERO_LARGO
    resultados: list[dict] = []
    procesos = procesos or mp.cpu_count()

    def guardar(r: dict) -> None:
        resultados.append(r)
        ruta.write_text(json.dumps({"procesos": procesos, "python": platform.python_version(),
                                    "resultados": resultados}, indent=2), encoding="utf-8")
        avisar(f"✓ RSA-{r['bits']} roto en {r['segundos'] / 60:.1f} min · n = p·q · "
               f"mensaje descifrado: {r['descifrado']!r}")

    experimento(list(tamanos), procesos, al_terminar=guardar)
    return resultados


if __name__ == "__main__":  # python -m cryptoserac.classic_attacks.rsa_debil
    reto_largo()
