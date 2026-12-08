"""Lista blanca del escáner: config/allowed_hosts.toml. Es la única puerta de salida a la red.

Toda función que abra un socket o lance openssl / ssh-keyscan llama antes a `exigir(host, puerto, tipo)`.
Si (host, puerto, tipo) no está EXACTAMENTE en la lista, se lanza NoPermitido y no sale ni un paquete.
Nada de rangos, comodines ni "todo el /24": cada objetivo se escribe a mano.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from cryptoserac.rutas import RAIZ

RUTA = RAIZ / "config" / "allowed_hosts.toml"
TIPOS = ("tls", "ssh")


class NoPermitido(PermissionError):
    """Objetivo fuera de la lista blanca: el escáner se niega."""


@dataclass(frozen=True)
class Objetivo:
    nombre: str
    host: str
    puerto: int
    tipo: str
    laboratorio: bool = False

    @property
    def clave(self) -> tuple[str, int, str]:
        return (self.host.lower(), self.puerto, self.tipo)


@dataclass(frozen=True)
class ListaBlanca:
    objetivos: tuple[Objetivo, ...]
    rutas: tuple[Path, ...]

    def permitido(self, host: str, puerto: int, tipo: str) -> bool:
        return (host.lower(), int(puerto), tipo) in {o.clave for o in self.objetivos}

    def exigir(self, host: str, puerto: int, tipo: str) -> None:
        if not self.permitido(host, puerto, tipo):
            raise NoPermitido(f"{host}:{puerto} ({tipo}) no está en config/allowed_hosts.toml: no lo escaneo")


def cargar(ruta: Path = RUTA) -> ListaBlanca:
    datos = tomllib.loads(Path(ruta).read_text(encoding="utf-8"))
    objetivos = []
    for o in datos.get("objetivo", []):
        tipo = o["tipo"]
        if tipo not in TIPOS:
            raise ValueError(f"tipo {tipo!r} no soportado (solo {', '.join(TIPOS)})")
        host = str(o["host"]).strip()
        if not host or any(c in host for c in "*/ ,"):        # nada de comodines ni rangos
            raise ValueError(f"host {host!r} no válido: escribe un host concreto")
        puerto = int(o["puerto"])
        if not 0 < puerto < 65536:
            raise ValueError(f"puerto {puerto} fuera de rango")
        objetivos.append(Objetivo(o.get("nombre", f"{host}:{puerto}"), host, puerto, tipo, bool(o.get("laboratorio"))))
    rutas = tuple((RAIZ / Path(r).expanduser()) if not Path(r).expanduser().is_absolute() else Path(r).expanduser()
                  for r in datos.get("ficheros", {}).get("rutas", []))
    return ListaBlanca(tuple(objetivos), rutas)
