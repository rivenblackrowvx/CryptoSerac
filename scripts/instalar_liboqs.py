"""Compila liboqs (C) con HQC para el perfil C de la Fase 6. SIN sudo: todo queda en tu carpeta de usuario.

    python scripts/instalar_liboqs.py            # ~1 minuto; instala en ~/_oqs (unos 1 MB)
    python scripts/instalar_liboqs.py --borrar   # deshace la instalación

Qué hace, paso a paso (para que sepas qué se ejecuta en tu máquina):
  1. pip instala en el .venv: cmake, ninja y liboqs-python (el envoltorio Python de liboqs).
  2. git clone de liboqs en la versión fijada (la misma que liboqs-python) en una carpeta temporal.
  3. Compila SOLO lo que usamos (HQC-192/256, ML-KEM-768/1024 para la prueba cruzada, ML-DSA-65), sin OpenSSL.
  4. Instala en ~/_oqs, que es donde liboqs-python la busca por defecto.
Si no la instalas, nada se rompe: el perfil C sale como "no disponible" y sus tests se saltan.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "0.16.0"                          # liboqs-python 0.16.0.x espera liboqs 0.16.0
DESTINO = Path.home() / "_oqs"
ALGORITMOS = "KEM_hqc_3;KEM_hqc_5;KEM_ml_kem_768;KEM_ml_kem_1024;SIG_ml_dsa_65"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--borrar", action="store_true", help=f"borra {DESTINO}")
    args = ap.parse_args(argv)
    if args.borrar:
        shutil.rmtree(DESTINO, ignore_errors=True)
        print(f"Borrado {DESTINO}")
        return 0
    bin_venv = Path(sys.executable).parent
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "cmake", "ninja", f"liboqs-python=={VERSION}.2"],
                   check=True)
    cmake, ninja = str(bin_venv / "cmake"), str(bin_venv / "ninja")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "liboqs"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", VERSION,
                        "https://github.com/open-quantum-safe/liboqs.git", str(src)], check=True)
        subprocess.run([cmake, "-S", str(src), "-B", str(src / "build"), "-GNinja", f"-DCMAKE_MAKE_PROGRAM={ninja}",
                        "-DBUILD_SHARED_LIBS=ON", "-DOQS_BUILD_ONLY_LIB=ON", "-DOQS_USE_OPENSSL=OFF",
                        "-DOQS_DIST_BUILD=ON", "-DCMAKE_BUILD_TYPE=Release", f"-DOQS_MINIMAL_BUILD={ALGORITMOS}",
                        f"-DCMAKE_INSTALL_PREFIX={DESTINO}"], check=True)
        subprocess.run([ninja, "-C", str(src / "build"), "install"], check=True)
    print(f"✓ liboqs {VERSION} instalada en {DESTINO}. Comprueba: python run.py --fase 6")
    return 0


if __name__ == "__main__":
    sys.exit(main())
