"""Runner de ProVerif: ejecuta los escenarios, interpreta la salida y la compara con lo esperado.

ProVerif responde a cada consulta con una línea como:
    RESULT not attacker(secretoC[]) is true.          -> el atacante NO aprende el secreto
    RESULT inj-event(ClienteAcepta(...)) ==> ... is false.  -> la autenticación FALLA
Cuando algo es falso, antes imprime la TRAZA del ataque (los mensajes que manda
y recibe el atacante) y termina con "A trace has been found.".

Comparamos cada resultado con lo que ESPERAMOS. Que una propiedad salga falsa
donde esperábamos un ataque (versión rota, Q-Day clásico) también es un acierto
del modelo; lo preocupante sería lo contrario.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from cryptoserac.rutas import RAIZ

AQUI = Path(__file__).resolve().parent
BIBLIOTECA = AQUI / "primitivas"   # ProVerif añade la extensión .pvl


@dataclass(frozen=True)
class Escenario:
    nombre: str
    titulo: str
    explicacion: str
    esperado: tuple[tuple[str, bool], ...]   # (propiedad, ¿esperamos que se cumpla?)

    @property
    def fichero(self) -> Path:
        return AQUI / f"{self.nombre}.pv"


ESCENARIOS = (
    Escenario("handshake", "Perfil A con firma híbrida (Fase 6)",
              "El atacante controla la red pero no rompe nada.",
              (("secreto", True), ("autenticación", True))),
    Escenario("hibrido_qday", "Q-Day contra el perfil A",
              "Shor rompe la curva y ECDSA; quedan ML-KEM y ML-DSA.",
              (("secreto", True), ("autenticación", True))),
    Escenario("clasico_qday", "Q-Day contra el perfil clásico",
              "Solo curva: harvest now, decrypt later (aunque la firma híbrida aguante).",
              (("secreto", False), ("autenticación", True))),
    Escenario("kem_roto", "ML-KEM roto, curvas sanas",
              "Un fallo futuro en ML-KEM: el híbrido sigue en pie (defensa en profundidad).",
              (("secreto", True),)),
    Escenario("ambos_rotos", "Comprobación: curva y ML-KEM rotos",
              "Si se rompen los dos, debe caer; si no, el modelo estaría mal.",
              (("secreto", False),)),
    Escenario("perfil_c", "Mismo atacante, perfil C (HQC)",
              "Crypto-agility: cambiar de perfil devuelve la seguridad.",
              (("secreto", True), ("autenticación", True))),
    Escenario("downgrade", "Downgrade: el servidor también acepta clásico",
              "Con Shor, rebajar a clásico lo leería todo; el perfil va firmado.",
              (("secreto", True), ("autenticación", True))),
    Escenario("solo_ecdsa_qday", "Versión rota: solo ECDSA tras el Q-Day",
              "Un atacante ACTIVO con Shor falsifica la firma y se pone en medio.",
              (("secreto", False), ("autenticación", False))),
    Escenario("sin_firma", "Versión rota: sin firma",
              "Nadie autentica al servidor: ataque de hombre en medio.",
              (("secreto", False), ("autenticación", False))),
)

PATRON_RESULTADO = re.compile(r"^RESULT (.+) is (true|false|cannot be proved)\.\s*$", re.MULTILINE)


class SinProVerif(RuntimeError):
    pass


def binario() -> Path | None:
    """ProVerif: variable CRYPTOSERAC_PROVERIF, el compilado en herramientas/ o el del PATH."""
    candidatos = [os.environ.get("CRYPTOSERAC_PROVERIF"), str(RAIZ / "herramientas" / "proverif2.05" / "proverif"),
                  shutil.which("proverif")]
    for c in candidatos:
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return Path(c)
    return None


def propiedad_de(consulta: str) -> str:
    if "attacker(" in consulta:
        return "secreto"
    if "event(" in consulta:
        return "autenticación"
    return consulta


def interpretar(salida: str) -> list[dict]:
    """Saca de la salida de ProVerif cada consulta, su resultado y (si falla) la traza del ataque."""
    resultados = []
    inicio_bloque = 0
    for m in PATRON_RESULTADO.finditer(salida):
        consulta, valor = m.group(1), m.group(2)
        bloque = salida[inicio_bloque:m.start()]
        resultados.append({"consulta": consulta, "propiedad": propiedad_de(consulta), "valor": valor,
                           "traza": extraer_traza(bloque) if valor == "false" else []})
        inicio_bloque = m.end()
    return resultados


def extraer_traza(bloque: str) -> list[str]:
    """Las líneas de la traza del ataque: qué crea, envía y recibe cada parte, y qué acaba sabiendo el atacante."""
    if "A trace has been found" not in bloque:
        return []
    trozo = bloque.rsplit("A trace has been found", 1)[0]
    if "set traceDisplay = long." in trozo:
        trozo = trozo.rsplit("set traceDisplay = long.", 1)[1]
    lineas = []
    for ln in trozo.splitlines():
        ln = ln.strip()
        if re.match(r"^(new |out\(|in\(|event\(|The attacker has the message|The event|insert |get )", ln):
            lineas.append(re.sub(r"\s+", " ", ln))
    return lineas


def verificar(esc: Escenario, timeout: int = 600) -> dict:
    pv = binario()
    if pv is None:
        raise SinProVerif("No encuentro ProVerif. Instálalo con: python scripts/instalar_proverif.py")
    t0 = time.perf_counter()
    r = subprocess.run([str(pv), "-lib", str(BIBLIOTECA), str(esc.fichero)], capture_output=True, text=True,
                       timeout=timeout)
    segundos = time.perf_counter() - t0
    salida = r.stdout + r.stderr
    if r.returncode != 0 or "Error" in r.stderr:
        raise RuntimeError(f"ProVerif falló en {esc.fichero.name}:\n{salida[-1500:]}")
    obtenidos = interpretar(salida)
    filas = []
    for (prop, esperado), res in zip(esc.esperado, obtenidos, strict=False):
        cumple = res["valor"] == "true"
        filas.append({"propiedad": prop, "esperado": esperado, "valor": res["valor"], "cumple": cumple,
                      "como_esperabamos": cumple == esperado and res["propiedad"] == prop,
                      "consulta": res["consulta"], "traza": res["traza"]})
    return {"escenario": esc.nombre, "titulo": esc.titulo, "explicacion": esc.explicacion, "filas": filas,
            "segundos": segundos, "salida": salida, "n_consultas": len(obtenidos)}
