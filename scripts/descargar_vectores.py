#!/usr/bin/env python3
"""Descarga los vectores de prueba oficiales del NIST para ML-KEM (ACVP).

ACVP (Automated Cryptographic Validation Protocol) es el sistema con el que el
NIST valida implementaciones certificadas. Su repositorio público publica, para
cada algoritmo, ficheros JSON con entradas y salidas esperadas. Usamos los
"internalProjection.json", que incluyen las respuestas correctas.

Los guardamos imitando la ruta original (una carpeta por fichero) y apuntamos
su SHA-256 en un manifiesto, para poder comprobar más tarde que nadie los ha
tocado. Los tratamos como DATOS: solo se leen con json.loads, nunca se ejecutan.

Si no tienes red, descarga a mano estos dos ficheros y ponlos en
tests/vectores/acvp/<carpeta>/internalProjection.json:
  https://github.com/usnistgov/ACVP-Server/blob/master/gen-val/json-files/ML-KEM-keyGen-FIPS203/internalProjection.json
  https://github.com/usnistgov/ACVP-Server/blob/master/gen-val/json-files/ML-KEM-encapDecap-FIPS203/internalProjection.json

Uso:
    python scripts/descargar_vectores.py            # descarga lo que falte
    python scripts/descargar_vectores.py --verificar  # solo comprueba los hashes
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "tests" / "vectores" / "acvp"
MANIFIESTO = DESTINO / "MANIFIESTO.json"
BASE = "https://raw.githubusercontent.com/usnistgov/ACVP-Server/master/gen-val/json-files"
CONJUNTOS = ("ML-KEM-keyGen-FIPS203", "ML-KEM-encapDecap-FIPS203")
LIMITE_BYTES = 20 * 1024**2  # por si acaso: ningún fichero de vectores debería pasar de 20 MB


def ruta(conjunto: str) -> Path:
    return DESTINO / conjunto / "internalProjection.json"


def url(conjunto: str) -> str:
    return f"{BASE}/{conjunto}/internalProjection.json"


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def descargar(conjunto: str) -> bytes:
    peticion = urllib.request.Request(url(conjunto), headers={"User-Agent": "cryptoserac-vectores/1.0"})
    with urllib.request.urlopen(peticion, timeout=60) as r:  # noqa: S310 (URL fija de GitHub)
        datos = r.read(LIMITE_BYTES + 1)
    if len(datos) > LIMITE_BYTES:
        raise ValueError(f"{conjunto}: el fichero es sospechosamente grande")
    doc = json.loads(datos)  # valida que es JSON
    if doc.get("algorithm") != "ML-KEM" or "testGroups" not in doc:
        raise ValueError(f"{conjunto}: no parece un fichero ACVP de ML-KEM")
    return datos


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Descarga los vectores ACVP de ML-KEM del NIST.")
    ap.add_argument("--verificar", action="store_true", help="no descarga: solo comprueba hashes")
    ap.add_argument("--forzar", action="store_true", help="vuelve a descargar aunque ya existan")
    args = ap.parse_args(argv)

    manifiesto = json.loads(MANIFIESTO.read_text(encoding="utf-8")) if MANIFIESTO.exists() else {}
    codigo = 0
    for c in CONJUNTOS:
        p = ruta(c)
        if args.verificar or (p.exists() and not args.forzar):
            if not p.exists():
                print(f"✗ Falta {p.relative_to(RAIZ)}\n    descárgalo de {url(c)}")
                codigo = 1
                continue
            h = sha256(p.read_bytes())
            esperado = manifiesto.get(c, {}).get("sha256")
            ok = esperado is None or esperado == h
            print(f"{'✓' if ok else '✗'} {c}: sha256 {h[:16]}…{'' if ok else ' (NO coincide con el manifiesto)'}")
            codigo |= 0 if ok else 1
            continue
        datos = descargar(c)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(datos)
        manifiesto[c] = {"url": url(c), "sha256": sha256(datos), "bytes": len(datos)}
        print(f"✓ {c}: {len(datos) / 1024:.0f} KB · sha256 {sha256(datos)[:16]}…")
    if not args.verificar:
        MANIFIESTO.parent.mkdir(parents=True, exist_ok=True)
        MANIFIESTO.write_text(json.dumps(manifiesto, indent=2) + "\n", encoding="utf-8")
    return codigo


if __name__ == "__main__":
    sys.exit(main())
