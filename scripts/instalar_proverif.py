#!/usr/bin/env python3
"""Instala ProVerif 2.05 compilándolo desde el código fuente oficial (sin sudo).

ProVerif no está en los repositorios de Fedora y su binario oficial es solo para
Windows. Así que:
  1. comprobamos que hay compilador de OCaml (ocamlopt, ocamllex, ocamlyacc);
     si no, te decimos qué paquete instalar (eso sí pide sudo y lo haces tú);
  2. descargamos el código fuente de la web oficial a herramientas/;
  3. comprobamos su SHA-256 (fijado la primera vez que lo descargamos);
  4. descomprimimos con el filtro "data" de tarfile (impide rutas peligrosas como ../);
  5. compilamos con el script oficial: ./build -nointeract (sin la interfaz gráfica);
  6. borramos los ficheros intermedios de la compilación (solo queda el binario).

Todo queda en herramientas/ (ignorado por git), dentro del proyecto: cuenta en los 20 GB.

Uso:
    python scripts/instalar_proverif.py
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VERSION = "2.05"
URL = f"https://bblanche.gitlabpages.inria.fr/proverif/proverif{VERSION}.tar.gz"
SHA256 = "4871f53c32ab4a04669a060c4886ba5d9080496963fb980a9a62d2c429ceabc4"  # fijado el 2026-12-01
HERRAMIENTAS = RAIZ / "herramientas"
CARPETA = HERRAMIENTAS / f"proverif{VERSION}"
BINARIO = CARPETA / "proverif"
NECESARIOS = ("ocamlopt", "ocamllex", "ocamlyacc")


def main() -> int:
    if BINARIO.exists():
        print(f"✓ ProVerif ya está compilado en {BINARIO.relative_to(RAIZ)}")
        return 0
    faltan = [h for h in NECESARIOS if shutil.which(h) is None]
    if faltan:
        print(f"✗ Falta el compilador de OCaml ({', '.join(faltan)}). Instálalo en TU terminal:\n"
              "    sudo dnf install -y ocaml        (Fedora)\n"
              "    sudo apt install -y ocaml        (Debian/Ubuntu)")
        return 1

    descargas = HERRAMIENTAS / "descargas"
    descargas.mkdir(parents=True, exist_ok=True)
    tar = descargas / f"proverif{VERSION}.tar.gz"
    if not tar.exists():
        print(f"· Descargando {URL}")
        peticion = urllib.request.Request(URL, headers={"User-Agent": "cryptoserac-instalador/1.0"})
        with urllib.request.urlopen(peticion, timeout=120) as r:  # noqa: S310 (URL fija oficial)
            tar.write_bytes(r.read(20 * 1024**2))
    h = hashlib.sha256(tar.read_bytes()).hexdigest()
    if h != SHA256:
        print(f"✗ El SHA-256 no coincide ({h}). No compilamos nada: revisa la descarga.")
        return 1
    print(f"✓ SHA-256 correcto ({h[:16]}…)")

    with tarfile.open(tar) as t:
        t.extractall(HERRAMIENTAS, filter="data")   # el filtro "data" bloquea rutas fuera de la carpeta
    print("· Compilando (./build -nointeract)… puede tardar un minuto")
    r = subprocess.run(["sh", "./build", "-nointeract"], cwd=CARPETA, capture_output=True, text=True)
    if r.returncode != 0 or not BINARIO.exists():
        print("✗ La compilación falló:\n" + r.stdout[-2000:] + r.stderr[-2000:])
        return 1

    # Limpieza: fuera los intermedios (.cmx, .cmi, .o, lexers/parsers generados) y la descarga.
    borrados = 0
    for patron in ("*.cmx", "*.cmi", "*.cmo", "*.o"):
        for f in (CARPETA / "src").glob(patron):
            f.unlink()
            borrados += 1
    tar.unlink()
    descargas.rmdir()
    salida = subprocess.run([str(BINARIO), "-help"], capture_output=True, text=True)
    primera = (salida.stdout or salida.stderr).splitlines()[:1]
    print(f"✓ ProVerif {VERSION} listo en {BINARIO.relative_to(RAIZ)} ({borrados} intermedios borrados)"
          + (f" · {primera[0]}" if primera else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
