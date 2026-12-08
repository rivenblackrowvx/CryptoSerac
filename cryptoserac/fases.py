"""Registro de las 11 fases de CryptoSerac v2 (0 a 10).

run.py consulta esta tabla para saber qué ejecutar. Los módulos se importan
de forma perezosa ("module:funcion" como texto) para que, por ejemplo,
`--fase 2` no cargue Qiskit, que tarda en importar y no hace falta ahí.

`estado` deja claro en qué punto está cada fase (lo enseña `run.py --lista`):
  - "v2":        hecha (o revisada) en la versión 2.
  - "heredada":  viene de la v1 y funciona, pero aún no se ha revisado para la v2.
  - "pendiente": todavía no existe.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Fase:
    numero: int
    nombre: str
    resumen: str
    ejecutar: str | None = None   # "paquete.modulo:funcion(rapido: bool) -> int"
    clip: str | None = None       # "paquete.modulo:funcion() -> Path"
    estado: str = "pendiente"     # "v2" | "heredada" | "pendiente"


FASES: tuple[Fase, ...] = (
    Fase(0, "Entorno", "estructura, .venv, hardware, almacenamiento, CI e identidad visual",
         "cryptoserac.entorno:ejecutar", "demo.scenes.fase_0:construir", "v2"),
    Fase(1, "Investigación", "mapa, ranking de seguridad, amenaza cuántica, diciembre 2026 y roadmap",
         "cryptoserac.investigacion.demo:ejecutar", "demo.scenes.fase_1:construir", "v2"),
    Fase(2, "Matemáticas: anillos y NTT", "Z_q, R_q = Z_q[X]/(X^256+1), NTT de FIPS 203",
         "cryptoserac.math.demo:ejecutar", "demo.scenes.fase_2:construir", "v2"),
    Fase(3, "ML-KEM completo (FIPS 203)", "K-PKE, ML-KEM-512/768/1024, vectores ACVP del NIST",
         "cryptoserac.mlkem.demo:ejecutar", "demo.scenes.fase_3:construir", "v2"),
    Fase(4, "Por qué migrar", "RSA débil, Shor de juguete, ECC pequeña, ECB y reutilización de nonce",
         "cryptoserac.classic_attacks.demo:ejecutar", "demo.scenes.fase_4:construir", "v2"),
    Fase(5, "Canal lateral por tiempo", "víctima en C, TVLA, recuperación de clave (KyberSlash)",
         "cryptoserac.sidechannel.demo:ejecutar", "demo.scenes.fase_5:construir", "v2"),
    Fase(6, "Híbrido con crypto-agility + HNDL", "perfiles A/B/C, firma híbrida, chat y harvest now decrypt later",
         "cryptoserac.hybrid.demo:ejecutar", "demo.scenes.fase_6:construir", "v2"),
    Fase(7, "Verificación formal (ProVerif)", "secreto, autenticación y propiedad híbrida",
         "cryptoserac.formal.demo:ejecutar", "demo.scenes.fase_7:construir", "v2"),
    Fase(8, "Escáner de inventario (CBOM)", "TLS, SSH y ficheros de mis hosts: CBOM JSON + semáforo",
         "cryptoserac.scanner.demo:ejecutar", "demo.scenes.fase_8:construir", "v2"),
    Fase(9, "Benchmarks + dashboard", "ML-KEM vs RSA vs X25519 vs P-384 (Python y C), dashboard con Mosca",
         "benchmarks.demo:ejecutar", "demo.scenes.fase_9:construir", "v2"),
    Fase(10, "Vídeo final + cierre", "vídeo de 90-120 s, README, revisión y posts de LinkedIn",
         "cryptoserac.cierre:ejecutar", "demo.scenes.fase_10:construir", "v2"),
)

ULTIMA = FASES[-1].numero


def fase(n: int) -> Fase:
    for f in FASES:
        if f.numero == n:
            return f
    raise KeyError(f"No existe la fase {n} (van de 0 a {ULTIMA})")


def cargar(ref: str) -> Callable:
    """'paquete.modulo:funcion' -> la función (importando el módulo solo ahora)."""
    modulo, _, funcion = ref.partition(":")
    return getattr(importlib.import_module(modulo), funcion)
