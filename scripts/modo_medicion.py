#!/usr/bin/env python3
"""Modo medición (Fase 5): enseña el estado de la CPU y los comandos para prepararla y dejarla como estaba.

Este script NO cambia nada por sí mismo (no ejecuta sudo). Solo:
  1. lee el governor, el EPP y el turbo actuales;
  2. los guarda en scripts/.estado_cpu_antes.json (para poder volver EXACTAMENTE al estado original);
  3. imprime los comandos que el usuario ejecuta él mismo (con su contraseña de sudo).

¿Por qué estos ajustes?
  - governor "performance": la CPU no baja la frecuencia entre medida y medida;
  - turbo desactivado: la frecuencia no sube y baja según la temperatura.
El contador de tiempo (TSC) avanza a ritmo fijo; si la frecuencia real de la CPU
cambia, el mismo código "tarda" distinto en TSC y eso es ruido que tapa la fuga.

Uso:
    python scripts/modo_medicion.py            # estado + comandos para activar y para restaurar
    python scripts/modo_medicion.py --estado   # solo el estado
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CPU = Path("/sys/devices/system/cpu")
GUARDADO = Path(__file__).resolve().parent / ".estado_cpu_antes.json"


def leer(ruta: Path) -> str | None:
    try:
        return ruta.read_text().strip()
    except OSError:
        return None


def estado() -> dict:
    governors = sorted({g for c in CPU.glob("cpu[0-9]*") if (g := leer(c / "cpufreq" / "scaling_governor"))})
    epps = sorted({e for c in CPU.glob("cpu[0-9]*")
                   if (e := leer(c / "cpufreq" / "energy_performance_preference"))})
    no_turbo = leer(CPU / "intel_pstate" / "no_turbo")
    return {"governors": governors, "epp": epps, "no_turbo": no_turbo,
            "driver": leer(CPU / "cpu0" / "cpufreq" / "scaling_driver")}


def preparado(e: dict | None = None) -> bool:
    """¿Está la CPU en modo medición? (governor performance y turbo apagado)."""
    e = e or estado()
    return e["governors"] == ["performance"] and e["no_turbo"] in ("1", None)


def comandos(antes: dict) -> tuple[list[str], list[str]]:
    gov = "/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"
    epp = "/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference"
    turbo = "/sys/devices/system/cpu/intel_pstate/no_turbo"
    activar = [f"echo performance | sudo tee {gov} > /dev/null"]
    if antes["no_turbo"] is not None:
        activar.append(f"echo 1 | sudo tee {turbo} > /dev/null")
    gov_antes = antes["governors"][0] if len(antes["governors"]) == 1 else "powersave"
    restaurar = [f"echo {gov_antes} | sudo tee {gov} > /dev/null"]
    # El EPP solo se puede escribir con el governor powersave (con performance da error).
    if antes["epp"] and len(antes["epp"]) == 1 and gov_antes == "powersave":
        restaurar.append(f"echo {antes['epp'][0]} | sudo tee {epp} > /dev/null")
    if antes["no_turbo"] is not None:
        restaurar.append(f"echo {antes['no_turbo']} | sudo tee {turbo} > /dev/null")
    return activar, restaurar


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Estado de la CPU y comandos del modo medición (no cambia nada).")
    ap.add_argument("--estado", action="store_true", help="solo muestra el estado actual")
    args = ap.parse_args(argv)
    e = estado()
    print(f"Governor: {', '.join(e['governors']) or '?'} · EPP: {', '.join(e['epp']) or '-'} · "
          f"turbo: {'apagado' if e['no_turbo'] == '1' else 'activo' if e['no_turbo'] == '0' else '?'} · "
          f"{'✓ modo medición' if preparado(e) else '⚠ sin preparar'}")
    if args.estado:
        return 0
    # Guardamos el estado ORIGINAL solo si aún no estamos en modo medición (para no guardar el modificado).
    if not preparado(e) or not GUARDADO.exists():
        GUARDADO.write_text(json.dumps(e, indent=2))
    antes = json.loads(GUARDADO.read_text())
    activar, restaurar = comandos(antes)
    print("\nPara ACTIVAR el modo medición (ejecútalo tú en una terminal normal: sudo pide contraseña):")
    print("  " + " && ".join(activar))
    print("\nPara DEJARLO COMO ESTABA al terminar:")
    print("  " + " && ".join(restaurar))
    return 0


if __name__ == "__main__":
    sys.exit(main())
