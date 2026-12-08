"""Validación contra los vectores oficiales del NIST (ACVP) para ML-KEM.

Cada caso de prueba trae las entradas (semillas, claves, ciphertexts) y las
salidas que debe producir una implementación correcta. Si nuestro código saca
EXACTAMENTE los mismos bytes en todos, se comporta como el estándar.

Tipos de caso (campo "function" del JSON):
  keyGen                 (d, z)      -> (ek, dk)
  encapsulation          (ek, m)     -> (c, K)
  decapsulation          (dk, c)     -> K       (incluye ciphertexts modificados: rechazo implícito)
  decapsulationKeyCheck  dk          -> ¿válida?  (comprobación del hash H(ek))
  encapsulationKeyCheck  ek          -> ¿válida?  (comprobación de módulo: coeficientes < q)
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from cryptoserac.mlkem.mlkem import kem
from cryptoserac.rutas import RAIZ

CARPETA = RAIZ / "tests" / "vectores" / "acvp"
FICHEROS = {
    "keyGen": CARPETA / "ML-KEM-keyGen-FIPS203" / "internalProjection.json",
    "encapDecap": CARPETA / "ML-KEM-encapDecap-FIPS203" / "internalProjection.json",
}
INSTRUCCIONES = (
    "Faltan los vectores ACVP del NIST. Con red: python scripts/descargar_vectores.py\n"
    "Sin red, descarga a mano y guarda en tests/vectores/acvp/<carpeta>/internalProjection.json:\n"
    "  https://github.com/usnistgov/ACVP-Server/tree/master/gen-val/json-files/ML-KEM-keyGen-FIPS203\n"
    "  https://github.com/usnistgov/ACVP-Server/tree/master/gen-val/json-files/ML-KEM-encapDecap-FIPS203"
)


class VectoresNoEncontrados(FileNotFoundError):
    pass


@dataclass(frozen=True)
class Caso:
    funcion: str
    parametros: str
    tc_id: int
    datos: dict


@dataclass(frozen=True)
class Resultado:
    caso: Caso
    ok: bool
    detalle: str = ""


def disponibles() -> bool:
    return all(p.exists() for p in FICHEROS.values())


def casos() -> Iterator[Caso]:
    """Recorre todos los casos de ambos ficheros (los JSON se leen como datos, nada más)."""
    if not disponibles():
        raise VectoresNoEncontrados(INSTRUCCIONES)
    for clave, ruta in FICHEROS.items():
        doc = json.loads(Path(ruta).read_text(encoding="utf-8"))
        for g in doc["testGroups"]:
            funcion = "keyGen" if clave == "keyGen" else g["function"]
            for t in g["tests"]:
                yield Caso(funcion, g["parameterSet"], t["tcId"], t)


def _b(caso: Caso, campo: str) -> bytes:
    return bytes.fromhex(caso.datos[campo])


def comprobar(caso: Caso) -> Resultado:
    """Ejecuta un caso y compara con la respuesta esperada."""
    K = kem(caso.parametros)
    f = caso.funcion
    if f == "keyGen":
        ek, dk = K.keygen_internal(_b(caso, "d"), _b(caso, "z"))
        ok = ek == _b(caso, "ek") and dk == _b(caso, "dk")
    elif f == "encapsulation":
        clave, c = K.encaps_internal(_b(caso, "ek"), _b(caso, "m"))
        ok = clave == _b(caso, "k") and c == _b(caso, "c")
    elif f == "decapsulation":
        ok = K.decaps(_b(caso, "dk"), _b(caso, "c")) == _b(caso, "k")
    elif f == "decapsulationKeyCheck":
        ok = K.dk_valida(_b(caso, "dk")) == caso.datos["testPassed"]
    elif f == "encapsulationKeyCheck":
        ok = K.ek_valida(_b(caso, "ek")) == caso.datos["testPassed"]
    else:
        return Resultado(caso, False, f"función desconocida: {f}")
    return Resultado(caso, ok, caso.datos.get("reason", ""))


def validar(progreso: Callable[[Resultado], None] | None = None) -> tuple[list[Resultado], float]:
    """Ejecuta todos los casos. Devuelve los resultados y los segundos empleados."""
    resultados = []
    t0 = time.perf_counter()
    for c in casos():
        r = comprobar(c)
        resultados.append(r)
        if progreso:
            progreso(r)
    return resultados, time.perf_counter() - t0


def resumen(resultados: list[Resultado]) -> dict[str, dict[str, int]]:
    """{funcion: {"ok": n, "total": n}} en el orden en que aparecen."""
    res: dict[str, dict[str, int]] = {}
    for r in resultados:
        fila = res.setdefault(r.caso.funcion, {"ok": 0, "total": 0})
        fila["total"] += 1
        fila["ok"] += r.ok
    return res
