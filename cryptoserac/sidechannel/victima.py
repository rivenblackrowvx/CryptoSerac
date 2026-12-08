"""Compila la víctima en C y la expone a Python con cffi.

¿Por qué C y no Python? Porque Python puro NO puede ser constant-time:
  - sus enteros tienen tamaño variable (un número grande ocupa más "trozos" y
    las operaciones tardan más);
  - el intérprete ejecuta caminos distintos según el tipo y el valor de los datos;
  - el recolector de basura y las cachés internas pueden saltar en cualquier momento.
Así que ni podemos escribir aquí una versión segura, ni medir con precisión de
ciclos desde Python. La víctima va en C (compilada con gcc -O2) y medimos DENTRO
de C con el contador de ciclos; Python solo prepara entradas y analiza resultados.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
FUENTE = AQUI / "victima.c"
BUILD = AQUI / "build"
SO = BUILD / "_victima.so"
ASM = BUILD / "victima.s"
FLAGS = ["-O2", "-fPIC", "-Wall", "-Wextra"]

N, Q = 256, 3329
D1_DIV, D1_FIJA, D10_DIV, D10_FIJA = 0, 1, 2, 3
VARIANTES = (D1_DIV, D1_FIJA, D10_DIV, D10_FIJA)
BITS = {D1_DIV: 1, D1_FIJA: 1, D10_DIV: 10, D10_FIJA: 10}          # d de Compress_d
VULNERABLES = (D1_DIV, D10_DIV)
NOMBRES = {D1_DIV: "Compress_1 con div (KyberSlash1)", D1_FIJA: "Compress_1 corregida",
           D10_DIV: "Compress_10 con div (KyberSlash2)", D10_FIJA: "Compress_10 corregida"}
CORTOS = {D1_DIV: "d=1 · div", D1_FIJA: "d=1 · corregida", D10_DIV: "d=10 · div", D10_FIJA: "d=10 · corregida"}

CDEF = """
void victima_fijar_secreto(const int16_t *s);
uint32_t victima_coef(uint32_t w, int variante);
void victima_procesar(int variante, uint32_t c, const uint16_t *v, uint16_t *out);
void victima_medir(int variante, const uint16_t *cs, const uint16_t *vs, const uint32_t *indices,
                   uint64_t n, uint32_t *ciclos);
void victima_procesar_lote(int variante, const uint16_t *cs, const uint16_t *vs, uint64_t n, uint16_t *outs);
void victima_medir_uno(int variante, uint32_t pos, const uint16_t *cs, const uint16_t *vs,
                       const uint32_t *indices, uint64_t n, uint32_t *ciclos);
"""


def dividendo(w, variante: int):
    """El número que se divide entre q en Compress_d: (w << d) + q/2."""
    return (np.asarray(w, dtype=np.int64) << BITS[variante]) + Q // 2


class SinCompilador(RuntimeError):
    pass


def compilador() -> str | None:
    return shutil.which("gcc") or shutil.which("cc")


def _huella() -> str:
    return hashlib.sha256(FUENTE.read_bytes() + " ".join(FLAGS).encode()).hexdigest()[:16]


def compilar(forzar: bool = False) -> Path:
    """gcc -O2 -shared victima.c -> build/_victima.so (solo si el código ha cambiado)."""
    cc = compilador()
    if cc is None:
        raise SinCompilador("No hay compilador de C. Instálalo con: sudo dnf install gcc (o apt install gcc).")
    BUILD.mkdir(exist_ok=True)
    marca = BUILD / "huella.txt"
    if not forzar and SO.exists() and marca.exists() and marca.read_text() == _huella():
        return SO
    subprocess.run([cc, *FLAGS, "-shared", "-o", str(SO), str(FUENTE)], check=True)
    # El ensamblador nos sirve de prueba: ¿hay de verdad una instrucción `div`?
    subprocess.run([cc, *FLAGS, "-S", "-o", str(ASM), str(FUENTE)], check=True)
    marca.write_text(_huella())
    return SO


def instrucciones_division() -> dict[str, int]:
    """Cuenta `div`/`idiv` en el ensamblador de cada función (prueba de que la división existe o no)."""
    if not ASM.exists():
        compilar()
    funcion = None
    cuenta: dict[str, int] = {}
    for linea in ASM.read_text().splitlines():
        m = re.match(r"^([A-Za-z_][\w.]*):", linea)
        if m and not m.group(1).startswith("."):
            funcion = m.group(1)
        elif funcion and re.match(r"^\s+i?div[lq]?\s", linea):
            cuenta[funcion] = cuenta.get(funcion, 0) + 1
    return cuenta


def version_compilador() -> str:
    cc = compilador()
    if not cc:
        return "sin compilador"
    return subprocess.run([cc, "--version"], capture_output=True, text=True).stdout.splitlines()[0]


class Victima:
    """La víctima cargada en memoria. El secreto vive en C; desde aquí solo lo fijamos al montar el escenario."""

    def __init__(self) -> None:
        from cffi import FFI

        self.ffi = FFI()
        self.ffi.cdef(CDEF)
        self.lib = self.ffi.dlopen(str(compilar()))

    def fijar_secreto(self, s: np.ndarray) -> None:
        s = np.ascontiguousarray(s, dtype=np.int16)
        if s.shape != (N,) or np.abs(s).max() > 3:
            raise ValueError("el secreto son 256 coeficientes pequeños (|s_i| <= 3)")
        self.lib.victima_fijar_secreto(self.ffi.from_buffer("int16_t[]", s))

    def coef(self, w: int, variante: int) -> int:
        """Compress_d(w) de un solo coeficiente con la variante pedida."""
        return self.lib.victima_coef(w, variante)

    def procesar(self, variante: int, c: int, v: np.ndarray) -> np.ndarray:
        v = np.ascontiguousarray(v, dtype=np.uint16)
        out = np.zeros(N, dtype=np.uint16)
        self.lib.victima_procesar(variante, c, self.ffi.from_buffer("uint16_t[]", v),
                                  self.ffi.from_buffer("uint16_t[]", out))
        return out

    def procesar_lote(self, variante: int, cs: np.ndarray, vs: np.ndarray) -> np.ndarray:
        cs = np.ascontiguousarray(cs, dtype=np.uint16)
        vs = np.ascontiguousarray(vs, dtype=np.uint16)
        outs = np.zeros((len(cs), N), dtype=np.uint16)
        self.lib.victima_procesar_lote(variante, self.ffi.from_buffer("uint16_t[]", cs),
                                       self.ffi.from_buffer("uint16_t[]", vs), len(cs),
                                       self.ffi.from_buffer("uint16_t[]", outs))
        return outs

    def medir(self, variante: int, cs: np.ndarray, vs: np.ndarray, indices: np.ndarray) -> np.ndarray:
        """Ciclos (TSC) de cada llamada; la k-ésima usa la entrada (cs[indices[k]], vs[indices[k]])."""
        cs = np.ascontiguousarray(cs, dtype=np.uint16)
        vs = np.ascontiguousarray(vs, dtype=np.uint16)
        indices = np.ascontiguousarray(indices, dtype=np.uint32)
        if vs.shape != (len(cs), N) or indices.max(initial=0) >= len(cs):
            raise ValueError("tabla de entradas mal formada")
        ciclos = np.zeros(len(indices), dtype=np.uint32)
        # Calentamiento: unas cuantas llamadas que tiramos (cachés, predictor de saltos y frecuencia
        # se estabilizan). Sin esto, las primeras medidas son más lentas y pueden fingir una fuga.
        calentar = np.ascontiguousarray(indices[: min(len(indices), 2000)])
        basura = np.zeros(len(calentar), dtype=np.uint32)
        self.lib.victima_medir(variante, self.ffi.from_buffer("uint16_t[]", cs),
                               self.ffi.from_buffer("uint16_t[]", vs),
                               self.ffi.from_buffer("uint32_t[]", calentar), len(calentar),
                               self.ffi.from_buffer("uint32_t[]", basura))
        self.lib.victima_medir(variante, self.ffi.from_buffer("uint16_t[]", cs),
                               self.ffi.from_buffer("uint16_t[]", vs),
                               self.ffi.from_buffer("uint32_t[]", indices), len(indices),
                               self.ffi.from_buffer("uint32_t[]", ciclos))
        return ciclos


    def medir_uno(self, variante: int, pos: int, cs: np.ndarray, vs: np.ndarray, indices: np.ndarray) -> np.ndarray:
        """Oráculo reducido: cronometra solo el coeficiente `pos` (vs son escalares: el v de esa posición)."""
        cs = np.ascontiguousarray(cs, dtype=np.uint16)
        vs = np.ascontiguousarray(vs, dtype=np.uint16)
        indices = np.ascontiguousarray(indices, dtype=np.uint32)
        if vs.shape != cs.shape or indices.max(initial=0) >= len(cs):
            raise ValueError("tabla de entradas mal formada")
        ciclos = np.zeros(len(indices), dtype=np.uint32)
        calentar = np.ascontiguousarray(indices[: min(len(indices), 2000)])
        for destino, idx in ((np.zeros(len(calentar), dtype=np.uint32), calentar), (ciclos, indices)):
            self.lib.victima_medir_uno(variante, pos, self.ffi.from_buffer("uint16_t[]", cs),
                                       self.ffi.from_buffer("uint16_t[]", vs),
                                       self.ffi.from_buffer("uint32_t[]", idx), len(idx),
                                       self.ffi.from_buffer("uint32_t[]", destino))
        return ciclos


def fijar_cpu(cpu: int) -> set[int]:
    """Ata este proceso a una sola CPU (como `taskset -c`). Devuelve la afinidad anterior."""
    antes = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {cpu})
    return antes


def _lista_cpus(ruta: str) -> list[int]:
    from scripts.check_hardware import leer, parse_lista_cpus

    return parse_lista_cpus(leer(ruta))


def cpu_p() -> int | None:
    """Último núcleo P (rápido) de una CPU híbrida de Intel; su hilo hermano queda libre."""
    p = _lista_cpus("/sys/devices/cpu_core/cpus")
    return p[-1] if p else None


def cpu_e() -> int | None:
    """Último núcleo E (eficiente). Los núcleos E no tienen SMT: no comparten núcleo con nadie."""
    e = _lista_cpus("/sys/devices/cpu_atom/cpus")
    return e[-1] if e else None


def secreto_aleatorio(eta: int = 2, semilla: int | None = None) -> np.ndarray:
    """Secreto con distribución binomial centrada (como ML-KEM-768: η = 2)."""
    rnd = np.random.default_rng(semilla)
    bits = rnd.integers(0, 2, size=(N, 2 * eta))
    return (bits[:, :eta].sum(1) - bits[:, eta:].sum(1)).astype(np.int16)
