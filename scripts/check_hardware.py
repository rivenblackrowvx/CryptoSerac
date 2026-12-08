#!/usr/bin/env python3
"""Revisión del hardware antes de medir tiempos (pensando en la Fase 5).

En un ataque de canal lateral por tiempo buscamos diferencias de unos pocos
ciclos de CPU. Cualquier cosa que cambie la velocidad del procesador (turbo,
ahorro de energía, otros procesos, una máquina virtual por debajo) mete ruido
y puede tapar la fuga. Este script SOLO LEE el estado del sistema (/proc,
/sys, DMI) y nos dice qué convendría ajustar. Nunca cambia nada: si hay que
tocar algo con sudo, se lo pedimos al usuario.

Uso:
    python scripts/check_hardware.py          # tabla bonita con rich
    python scripts/check_hardware.py --plain  # texto plano (lo usa el vídeo)
    python scripts/check_hardware.py --json   # datos crudos
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SYS_CPU = Path("/sys/devices/system/cpu")


@dataclass
class Check:
    """Una comprobación: qué miramos, qué vale y qué haríamos."""

    nombre: str
    valor: str
    estado: str                 # "ok" | "aviso" | "falta" | "info"
    consejo: str | None = None  # recomendación (no se aplica sola)


ICONO = {"ok": "✓", "aviso": "⚠", "falta": "✗", "info": "·"}


# ---------------------------------------------------------------------------
# Utilidades de lectura (tolerantes: si un fichero no existe devolvemos None)
# ---------------------------------------------------------------------------
def leer(ruta: Path | str) -> str | None:
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def parse_lista_cpus(texto: str | None) -> list[int]:
    """'0-3,8,10-11' -> [0, 1, 2, 3, 8, 10, 11] (formato de /sys)."""
    if not texto:
        return []
    cpus: list[int] = []
    for trozo in texto.split(","):
        trozo = trozo.strip()
        if not trozo:
            continue
        if "-" in trozo:
            a, b = trozo.split("-", 1)
            cpus.extend(range(int(a), int(b) + 1))
        else:
            cpus.append(int(trozo))
    return cpus


def flags_cpu(cpuinfo: str | None) -> set[str]:
    if not cpuinfo:
        return set()
    m = re.search(r"^flags\s*:\s*(.*)$", cpuinfo, re.MULTILINE)
    return set(m.group(1).split()) if m else set()


def gestor_paquetes() -> str | None:
    for gestor, plantilla in (("dnf", "sudo dnf install {}"), ("apt", "sudo apt install {}"),
                              ("pacman", "sudo pacman -S {}"), ("zypper", "sudo zypper install {}")):
        if shutil.which(gestor):
            return plantilla
    return None


def instalar(paquete: str) -> str:
    plantilla = gestor_paquetes()
    return plantilla.format(paquete) if plantilla else f"instala '{paquete}' con tu gestor de paquetes"


# ---------------------------------------------------------------------------
# Detección de virtualización
# ---------------------------------------------------------------------------
VENDORS_VM = ("qemu", "kvm", "vmware", "virtualbox", "innotek", "xen", "bochs",
              "microsoft corporation", "parallels", "amazon ec2", "google compute")


def clasificar_entorno(systemd_virt: str | None, flags: set[str], dmi: str,
                       contenedor: bool) -> tuple[str, str]:
    """Decide si estamos en bare metal, VM o contenedor.

    Usamos varias pistas porque ninguna es perfecta:
    - systemd-detect-virt (la más fiable si existe),
    - el flag 'hypervisor' de CPUID (lo pone el hipervisor),
    - el fabricante en DMI/SMBIOS (QEMU, VMware...),
    - ficheros típicos de Docker/Podman.
    """
    if contenedor:
        return "contenedor", "falta"
    if systemd_virt and systemd_virt not in ("none", ""):
        return f"máquina virtual ({systemd_virt})", "falta"
    if "hypervisor" in flags:
        return "máquina virtual (flag 'hypervisor' en CPUID)", "falta"
    if any(v in dmi.lower() for v in VENDORS_VM):
        return f"máquina virtual (DMI: {dmi})", "falta"
    return "bare metal (sin VM ni contenedor)", "ok"


def en_contenedor() -> bool:
    if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
        return True
    cgroup = leer("/proc/1/cgroup") or ""
    return any(k in cgroup for k in ("docker", "kubepods", "containerd", "libpod"))


def systemd_detect_virt() -> str | None:
    if not shutil.which("systemd-detect-virt"):
        return None
    try:
        r = subprocess.run(["systemd-detect-virt"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or "none"
    except (OSError, subprocess.SubprocessError):
        return None


# ---------------------------------------------------------------------------
# Recogida de datos
# ---------------------------------------------------------------------------
def _proverif_local() -> bool:
    raiz = Path(__file__).resolve().parent.parent
    return any(p.is_file() for p in (raiz / "herramientas").glob("proverif*/proverif"))


def recoger() -> dict:
    """Lee todo lo que nos interesa del sistema. No modifica nada."""
    cpuinfo = leer("/proc/cpuinfo")
    flags = flags_cpu(cpuinfo)
    modelo = None
    if cpuinfo:
        m = re.search(r"^model name\s*:\s*(.*)$", cpuinfo, re.MULTILINE)
        modelo = m.group(1).strip() if m else None
    modelo = modelo or platform.processor() or "desconocido"
    # Quitamos el ruido de marketing: "Intel(R) Core(TM) 7 150U" -> "Intel Core 7 150U".
    modelo = re.sub(r"\((R|TM|tm|r)\)", "", modelo).replace("  ", " ").strip()

    logicos = os.cpu_count() or 0
    # Un núcleo físico = un grupo de CPUs lógicas hermanas (hilos SMT del mismo núcleo).
    hermanas: dict[int, str] = {}
    for d in SYS_CPU.glob("cpu[0-9]*"):
        grupo = leer(d / "topology" / "core_cpus_list") or leer(d / "topology" / "thread_siblings_list")
        if grupo:
            hermanas[int(d.name[3:])] = grupo
    fisicos = len(set(hermanas.values())) or logicos

    # CPUs híbridas de Intel (Alder Lake en adelante): núcleos P (rápidos) y E (eficientes).
    p_cores = parse_lista_cpus(leer("/sys/devices/cpu_core/cpus"))
    e_cores = parse_lista_cpus(leer("/sys/devices/cpu_atom/cpus"))

    def n_fisicos(cpus: list[int]) -> int:
        return len({hermanas.get(c, str(c)) for c in cpus})

    meminfo = leer("/proc/meminfo") or ""

    def kb(campo: str) -> int:
        m = re.search(rf"^{campo}:\s*(\d+)", meminfo, re.MULTILINE)
        return int(m.group(1)) * 1024 if m else 0

    governors = sorted({g for c in SYS_CPU.glob("cpu[0-9]*")
                        if (g := leer(c / "cpufreq" / "scaling_governor"))})
    driver = leer(SYS_CPU / "cpu0" / "cpufreq" / "scaling_driver")
    epp = leer(SYS_CPU / "cpu0" / "cpufreq" / "energy_performance_preference")

    no_turbo = leer(SYS_CPU / "intel_pstate" / "no_turbo")
    boost = leer(SYS_CPU / "cpufreq" / "boost")
    if no_turbo is not None:
        turbo = no_turbo == "0"
    elif boost is not None:
        turbo = boost == "1"
    else:
        turbo = None

    dmi = " ".join(filter(None, (leer("/sys/class/dmi/id/sys_vendor"),
                                 leer("/sys/class/dmi/id/product_name"))))
    entorno, entorno_estado = clasificar_entorno(systemd_detect_virt(), flags, dmi, en_contenedor())

    cmdline = leer("/proc/cmdline") or ""
    isol = parse_lista_cpus(leer(SYS_CPU / "isolated"))
    nohz = re.search(r"nohz_full=(\S+)", cmdline)

    # ¿Portátil con batería? Con batería la CPU baja frecuencias por su cuenta.
    en_bateria = None
    for ps in Path("/sys/class/power_supply").glob("*"):
        if leer(ps / "type") == "Mains":
            en_bateria = leer(ps / "online") == "0"

    disco = shutil.disk_usage(RAIZ)
    os_release = leer("/etc/os-release") or ""
    distro = re.search(r'^PRETTY_NAME="?([^"\n]*)"?', os_release, re.MULTILINE)

    return {
        "cpu_modelo": modelo,
        "nucleos_fisicos": fisicos,
        "nucleos_logicos": logicos,
        "p_cores": p_cores,
        "e_cores": e_cores,
        "p_fisicos": n_fisicos(p_cores),
        "e_fisicos": n_fisicos(e_cores),
        "smt_activo": leer(SYS_CPU / "smt" / "active") == "1",
        "ram_total": kb("MemTotal"),
        "ram_disponible": kb("MemAvailable"),
        "disco_libre": disco.free,
        "governors": governors,
        "driver_frecuencia": driver,
        "epp": epp,
        "turbo": turbo,
        "entorno": entorno,
        "entorno_estado": entorno_estado,
        "isolcpus": isol,
        "nohz_full": nohz.group(1) if nohz else None,
        "constant_tsc": "constant_tsc" in flags,
        "nonstop_tsc": "nonstop_tsc" in flags,
        "rdtscp": "rdtscp" in flags,
        "en_bateria": en_bateria,
        "carga_1min": os.getloadavg()[0] if hasattr(os, "getloadavg") else None,
        "python": platform.python_version(),
        "kernel": platform.release(),
        "distro": distro.group(1) if distro else platform.system(),
        "herramientas": {**{h: shutil.which(h) is not None
                            for h in ("gcc", "cc", "proverif", "ffmpeg", "git", "taskset", "cpupower")},
                         # ProVerif no está en Fedora: lo compilamos en herramientas/ (Fase 7)
                         "proverif": _proverif_local() or shutil.which("proverif") is not None},
    }


# ---------------------------------------------------------------------------
# Interpretación: convertimos datos en comprobaciones con consejo
# ---------------------------------------------------------------------------
def fmt_gb(n_bytes: int) -> str:
    return f"{n_bytes / 1024**3:.1f} GB".replace(".", ",")


def evaluar(d: dict) -> list[Check]:
    """Traduce los datos a una lista de comprobaciones con su consejo."""
    checks: list[Check] = []
    add = checks.append

    add(Check("Entorno", d["entorno"], d["entorno_estado"],
              None if d["entorno_estado"] == "ok"
              else "Fase 5: mide en bare metal; una VM/contenedor añade ruido y puede ocultar la fuga"))
    add(Check("CPU", d["cpu_modelo"], "info"))

    nucleos = f"{d['nucleos_fisicos']} físicos / {d['nucleos_logicos']} lógicos"
    if d["p_cores"] and d["e_cores"]:
        add(Check("Núcleos", nucleos, "info"))
        add(Check("CPU híbrida", f"{d['p_fisicos']}P (CPUs {fmt_cpus(d['p_cores'])}) + "
                  f"{d['e_fisicos']}E (CPUs {fmt_cpus(d['e_cores'])})", "aviso",
                  f"Fase 5: fija la medición a un núcleo P (taskset -c {d['p_cores'][-1]}); "
                  "P y E tienen latencias distintas"))
    else:
        add(Check("Núcleos", nucleos, "info"))

    add(Check("RAM", f"{fmt_gb(d['ram_total'])} ({fmt_gb(d['ram_disponible'])} libres)",
              "ok" if d["ram_disponible"] > 4 * 1024**3 else "aviso",
              None if d["ram_disponible"] > 4 * 1024**3 else "Qiskit y las mediciones van mejor con >4 GB libres"))
    add(Check("Disco libre", fmt_gb(d["disco_libre"]),
              "ok" if d["disco_libre"] > 25 * 1024**3 else "aviso",
              None if d["disco_libre"] > 25 * 1024**3 else "el proyecto puede llegar a 20 GB"))

    gov = ",".join(d["governors"]) or "desconocido"
    if d["governors"] == ["performance"]:
        add(Check("Governor", gov, "ok"))
    else:
        extra = f" (EPP: {d['epp']})" if d["epp"] else ""
        add(Check("Governor", gov + extra, "aviso",
                  "Fase 5: pasar a 'performance' (sudo cpupower frequency-set -g performance)"))

    if d["turbo"] is None:
        add(Check("Turbo boost", "no se puede leer", "info"))
    elif d["turbo"]:
        ruta = ("/sys/devices/system/cpu/intel_pstate/no_turbo" if d["driver_frecuencia"] == "intel_pstate"
                else "/sys/devices/system/cpu/cpufreq/boost")
        valor = "1" if "no_turbo" in ruta else "0"
        add(Check("Turbo boost", "activo", "aviso",
                  f"Fase 5: desactivarlo mientras medimos (echo {valor} | sudo tee {ruta})"))
    else:
        add(Check("Turbo boost", "desactivado", "ok"))

    if d["smt_activo"]:
        add(Check("SMT/HT", "activo", "aviso",
                  "Fase 5: deja libre el hilo hermano del núcleo que usemos"))
    else:
        add(Check("SMT/HT", "desactivado", "ok"))

    if d["isolcpus"]:
        add(Check("isolcpus", fmt_cpus(d["isolcpus"]), "ok"))
    else:
        add(Check("isolcpus", "ninguno", "info",
                  "opcional: isolcpus/nohz_full en GRUB (requiere reiniciar; te preguntaré)"))

    tsc = d["constant_tsc"] and d["nonstop_tsc"]
    add(Check("TSC", "constant_tsc + nonstop_tsc" if tsc else "no invariante",
              "ok" if tsc else "aviso",
              None if tsc else "usaremos clock_gettime en vez de rdtsc"))

    if d["en_bateria"] is True:
        add(Check("Alimentación", "batería", "aviso", "Fase 5: enchufa el cargador; en batería baja la frecuencia"))
    elif d["en_bateria"] is False:
        add(Check("Alimentación", "corriente", "ok"))

    if d["carga_1min"] is not None:
        alta = d["carga_1min"] > max(1.0, d["nucleos_logicos"] / 4)
        add(Check("Carga (1 min)", f"{d['carga_1min']:.2f}".replace(".", ","), "aviso" if alta else "ok",
                  "Fase 5: cierra procesos pesados antes de medir" if alta else None))

    add(Check("Python", d["python"], "ok" if sys.version_info >= (3, 11) else "falta",
              None if sys.version_info >= (3, 11) else "se necesita Python 3.11+"))

    h = d["herramientas"]
    compilador = h["gcc"] or h["cc"]
    add(Check("gcc", "instalado" if compilador else "no encontrado", "ok" if compilador else "falta",
              None if compilador else f"Fase 5: {instalar('gcc')}"))
    add(Check("ProVerif", "instalado" if h["proverif"] else "no encontrado", "ok" if h["proverif"] else "info",
              None if h["proverif"] else "Fase 7: python scripts/instalar_proverif.py (lo compila en herramientas/)"))
    add(Check("taskset", "instalado" if h["taskset"] else "no encontrado", "ok" if h["taskset"] else "aviso",
              None if h["taskset"] else f"Fase 5: {instalar('util-linux')}"))
    return checks


def fmt_cpus(cpus: list[int]) -> str:
    """[0,1,2,3,8] -> '0-3,8' (la notación inversa a parse_lista_cpus)."""
    if not cpus:
        return "-"
    trozos, ini, prev = [], cpus[0], cpus[0]
    for c in [*cpus[1:], None]:
        if c is not None and c == prev + 1:
            prev = c
            continue
        trozos.append(f"{ini}-{prev}" if prev != ini else f"{ini}")
        if c is not None:
            ini = prev = c
    return ",".join(trozos)


def lineas_texto(checks: list[Check]) -> list[str]:
    """Versión en texto plano, estrecha (cabe en la terminal del vídeo)."""
    lineas = []
    for c in checks:
        lineas.append(f"{ICONO[c.estado]} {c.nombre:<13} {c.valor}")
        if c.consejo:
            lineas.append(f"    → {c.consejo}")
    return lineas


def resumen(checks: list[Check]) -> str:
    n_aviso = sum(c.estado == "aviso" for c in checks)
    n_falta = sum(c.estado == "falta" for c in checks)
    def pl(n: int, singular: str, plural: str) -> str:
        return f"{n} {singular if n == 1 else plural}"

    return (f"{pl(len(checks), 'comprobación', 'comprobaciones')} · "
            f"{pl(n_aviso, 'aviso', 'avisos')} · {pl(n_falta, 'pendiente', 'pendientes')}")


def imprimir_rich(checks: list[Check]) -> None:
    from rich.console import Console
    from rich.table import Table

    estilo = {"ok": "green", "aviso": "yellow", "falta": "red", "info": "cyan"}
    tabla = Table(title="CryptoSerac · revisión del hardware", title_style="bold #5FB4E0",
                  border_style="#12344F", show_lines=False)
    tabla.add_column("", width=2)
    tabla.add_column("Comprobación", style="bold")
    tabla.add_column("Valor")
    tabla.add_column("Recomendación (no se aplica sola)", style="dim")
    for c in checks:
        tabla.add_row(f"[{estilo[c.estado]}]{ICONO[c.estado]}[/]", c.nombre, c.valor, c.consejo or "")
    consola = Console()
    consola.print(tabla)
    consola.print(f"[dim]{resumen(checks)}. Este script solo lee; no cambia nada del sistema.[/]")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Revisa el hardware para las mediciones de la Fase 5.")
    modo = ap.add_mutually_exclusive_group()
    modo.add_argument("--plain", action="store_true", help="texto plano")
    modo.add_argument("--json", action="store_true", help="datos crudos en JSON")
    args = ap.parse_args(argv)

    datos = recoger()
    checks = evaluar(datos)
    if args.json:
        print(json.dumps({"datos": datos, "checks": [asdict(c) for c in checks]}, ensure_ascii=False, indent=2))
    elif args.plain:
        print("\n".join(lineas_texto(checks)))
        print(resumen(checks))
    else:
        imprimir_rich(checks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
