"""Perfiles criptográficos leídos de config/crypto_profile.toml (crypto-agility).

Un perfil es solo una lista de nombres de KEM. El protocolo los combina todos:
    secreto = HKDF(ss_clásico ‖ ss_PQC, transcript)
Cambiar de algoritmo = cambiar la línea `activo = "..."`. Nada más.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from cryptoserac.hybrid import primitivas as pr
from cryptoserac.rutas import RAIZ

RUTA = RAIZ / "config" / "crypto_profile.toml"


@dataclass(frozen=True)
class Perfil:
    id: str
    nombre: str
    kems: tuple[str, ...]
    nota: str = ""

    @property
    def disponible(self) -> bool:
        return all(pr.disponible(k) for k in self.kems)

    def primitivas(self) -> list[pr.KEM]:
        return [pr.kem(k) for k in self.kems]

    @property
    def hibrido(self) -> bool:
        return len(self.kems) > 1


def cargar(ruta: Path = RUTA) -> tuple[str, dict[str, Perfil]]:
    """Devuelve (id del perfil activo, todos los perfiles)."""
    return _validar(Path(ruta).read_text(encoding="utf-8"))


def _validar(texto: str) -> tuple[str, dict[str, Perfil]]:
    """Un error de tecleo en el TOML debe pararse aquí, no a mitad de un handshake."""
    datos = tomllib.loads(texto)
    perfiles = {}
    for pid, p in datos.get("perfiles", {}).items():
        kems = tuple(p["kems"])
        if not kems or any(k not in pr._FABRICAS for k in kems):
            raise ValueError(f"perfil {pid!r}: KEM desconocido en {kems}")
        if len(pid.encode()) > 32:
            raise ValueError(f"perfil {pid!r}: nombre demasiado largo")
        perfiles[pid] = Perfil(pid, p.get("nombre", pid), kems, p.get("nota", ""))
    activo = datos.get("activo")
    if activo not in perfiles:
        raise ValueError(f"activo = {activo!r} no es ningún perfil ({', '.join(perfiles)})")
    return activo, perfiles


def activo(ruta: Path = RUTA) -> Perfil:
    pid, perfiles = cargar(ruta)
    return perfiles[pid]


def cambiar_activo(ruta: Path, nuevo: str) -> tuple[str, str]:
    """El "cambio de una línea": reescribe SOLO la línea `activo = ...`. Devuelve (antes, después)."""
    texto = Path(ruta).read_text(encoding="utf-8")
    patron = re.compile(r'^activo\s*=\s*"[^"]*"\s*$', re.MULTILINE)
    lineas = patron.findall(texto)
    if len(lineas) != 1:
        raise ValueError("no encuentro una (y solo una) línea activo = \"...\"")
    nueva = f'activo = "{nuevo}"'
    nuevo_texto = patron.sub(nueva, texto)
    _validar(nuevo_texto)                # primero se valida; si el perfil no existe, el fichero no se toca
    Path(ruta).write_text(nuevo_texto, encoding="utf-8")
    return lineas[0], nueva
