"""Fase 0 · Entorno.

Ejecuta las comprobaciones del laboratorio y guarda sus salidas REALES en
demo/assets/ para que el clip y las imágenes enseñen datos de verdad:

  - fase0_hardware.{txt,json} y fase0_hardware.png  → la "tarjeta de hardware"
  - fase0_almacenamiento.txt                         → el presupuesto de 20 GB
  - fase0_arbol.{txt,png}                            → el árbol del proyecto
  - assets/ (logo, banner, paleta)                   → identidad visual generada con código
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path

from cryptoserac import branding as b
from cryptoserac.rutas import RAIZ, assets

# Lo que no enseñamos en el árbol: entornos, cachés, temporales y herramientas compiladas (todo eso está en
# .gitignore: el árbol enseña lo que verá quien clone el repo).
IGNORAR = {".venv", ".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".hypothesis", ".mypy_cache",
           "herramientas", "tmp", "build", "vectores", "notas"}

# Una nota corta por carpeta: así el árbol se explica solo (F = fase).
NOTAS = {
    "run.py": "punto de entrada único",
    "assets": "logo, banner, paleta",
    "research": "F1 · mi investigación",
    "research/notes": "apuntes por fase",
    "research/diagrams": "esquemas generados",
    "cryptoserac/math": "F2 · Z_q, NTT",
    "cryptoserac/mlkem": "F3 · FIPS 203",
    "cryptoserac/classic_attacks": "F4 · RSA, Shor, ECC, ECB",
    "cryptoserac/sidechannel": "F5 · timing (C)",
    "cryptoserac/hybrid": "F6 · híbrido + agility",
    "cryptoserac/formal": "F7 · ProVerif",
    "cryptoserac/scanner": "F8 · CBOM",
    "benchmarks": "F9 · benchmarks",
    "web": "F9 · dashboard",
    "demo": "F10 · vídeo",
    "docs": "fase_0 … fase_10",
    "scripts": "hardware y almacenamiento",
    "tests": "pytest + hypothesis",
    ".github/workflows": "CI: ruff + pytest",
}


def arbol(raiz: Path = RAIZ, profundidad: int = 2, ficheros_hasta: int = 1) -> list[str]:
    """Árbol del proyecto como líneas de texto (estilo `tree`, sin depender de él).

    - Carpetas hasta `profundidad` niveles; ficheros solo hasta `ficheros_hasta`.
    - Carpetas primero, luego ficheros, ambos en orden alfabético.
    - Ocultos fuera, salvo .github (el CI también es parte del proyecto).
    """
    filas: list[tuple[str, str]] = [(f"{raiz.name.lower()}/", "")]  # (rama + nombre, nota)

    def visibles(carpeta: Path, nivel: int) -> list[Path]:
        hijos = []
        for p in carpeta.iterdir():
            if p.name in IGNORAR or p.name.endswith(".egg-info"):
                continue
            if p.name.startswith(".") and p.name != ".github":
                continue
            if p.is_file() and (nivel > ficheros_hasta or p.name == "__init__.py"):
                continue
            hijos.append(p)
        return sorted(hijos, key=lambda p: (not p.is_dir(), p.name.lower()))

    def recorrer(carpeta: Path, prefijo: str, nivel: int) -> None:
        hijos = visibles(carpeta, nivel)
        for i, p in enumerate(hijos):
            ultimo = i == len(hijos) - 1
            rel = p.relative_to(raiz).as_posix()
            nombre = p.name + ("/" if p.is_dir() else "")
            filas.append((f"{prefijo}{'└── ' if ultimo else '├── '}{nombre}", NOTAS.get(rel, "")))
            if p.is_dir() and nivel < profundidad:
                recorrer(p, prefijo + ("    " if ultimo else "│   "), nivel + 1)

    recorrer(raiz, "", 1)
    # Alineamos las notas en una columna: se lee mucho mejor.
    col = max(len(izq) for izq, _ in filas) + 2
    return [f"{izq:<{col}}# {nota}" if nota else izq for izq, nota in filas]


# ---------------------------------------------------------------------------
# Imágenes de la fase
# ---------------------------------------------------------------------------
def imagen_arbol(lineas: list[str]):
    """El árbol dibujado como una ventana de terminal (mismo estilo que el vídeo)."""
    from PIL import Image

    from demo import kit

    term = kit.Terminal(ancho=10, alto=10, tam=20, interlineado=29)  # solo para medir el carácter
    ancho = int(max(len(ln) for ln in lineas) * term.cw + 60)
    alto = 56 + 24 + len(lineas) * 29
    term = kit.Terminal(ancho=ancho, alto=alto, tam=20, interlineado=29, titulo="tree · cryptoserac",
                        colorear=kit.colorear_arbol)
    lienzo = Image.new("RGB", (ancho + 60, alto + 60), b.NOCHE)
    lienzo.paste(term.dibujar(lineas, cursor=False), (30, 30))
    return lienzo


COLOR_ESTADO = {"ok": b.OK, "aviso": b.AVISO, "falta": b.PELIGRO, "info": b.HIELO}


# Lo que se PUBLICA de la máquina (demo/assets, clip, repo): solo lo que explica las medidas de tiempo.
# RAM, disco, distro, kernel, batería, carga y herramientas se ven en la terminal, pero no salen del equipo.
DATOS_PUBLICOS = ("cpu_modelo", "nucleos_fisicos", "nucleos_logicos", "p_cores", "e_cores", "p_fisicos",
                  "e_fisicos", "smt_activo", "governors", "driver_frecuencia", "epp", "turbo", "entorno",
                  "entorno_estado", "isolcpus", "nohz_full", "constant_tsc", "nonstop_tsc", "rdtscp", "python")
CHECKS_PUBLICOS = ("Entorno", "CPU", "Núcleos", "CPU híbrida", "Governor", "Turbo boost", "SMT/HT", "isolcpus",
                   "TSC", "Python")


def publicable(datos: dict, checks: list) -> tuple[dict, list]:
    """Recorta la ficha de hardware a lo imprescindible antes de guardarla."""
    return ({k: datos[k] for k in DATOS_PUBLICOS if k in datos},
            [c for c in checks if c.nombre in CHECKS_PUBLICOS])


def tarjeta_hardware(datos: dict, checks: list, almacen: dict, limite_gb: float, fallo_gb: float):
    """Tarjeta de 1600 x 900 con lo que sabemos de la máquina antes de medir nada.

    Izquierda: la CPU dibujada (núcleos P con sus 2 hilos, núcleos E con 1).
    Derecha: los checks con un punto de color (verde ok · ámbar aviso · rojo falta · azul info).
    Abajo: el presupuesto de disco con la marca donde fallamos.
    """
    from PIL import Image, ImageDraw

    from demo import kit

    W, H = 1600, 900
    img = Image.new("RGB", (W, H), b.NOCHE)
    d = ImageDraw.Draw(img)
    F = kit.fuente

    # Cabecera
    img.paste(b.logo_imagen(84), (40, 26), b.logo_imagen(84))
    d.text((140, 62), "Tarjeta de hardware", font=F(42, "Bold"), fill=b.NIEVE, anchor="ls")
    d.text((140, 100), "lo que sé de la máquina antes de cronometrar nada", font=F(24), fill=b.ESCARCHA,
           anchor="ls")
    metal = datos.get("entorno_estado") == "ok"
    sello = "BARE METAL" if metal else "VM / CONTENEDOR"
    ancho_sello = d.textlength(sello, font=F(24, "Bold")) + 70
    color = b.OK if metal else b.PELIGRO
    d.rounded_rectangle((W - 40 - ancho_sello, 40, W - 40, 92), radius=26, outline=color, width=3,
                        fill=b.mezcla(color, b.NOCHE, 0.85))
    d.ellipse((W - 40 - ancho_sello + 22, 58, W - 40 - ancho_sello + 38, 74), fill=color)
    d.text((W - 40 - ancho_sello + 50, 75), sello, font=F(24, "Bold"), fill=color, anchor="ls")

    # Panel izquierdo: la CPU
    kit.caja(d, (40, 130, 820, 760))
    d.text((70, 178), datos.get("cpu_modelo", "CPU"), font=F(34, "Bold"), fill=b.NIEVE, anchor="ls")
    p, e = datos.get("p_cores") or [], datos.get("e_cores") or []
    if p and e:
        sub = f"{datos['p_fisicos']} núcleos P ({len(p)} hilos) + {datos['e_fisicos']} núcleos E · CPU híbrida"
    else:
        sub = f"{datos.get('nucleos_fisicos')} núcleos físicos · {datos.get('nucleos_logicos')} hilos"
    d.text((70, 216), sub, font=F(22), fill=b.ESCARCHA, anchor="ls")

    y = 250
    if p and e:
        # Núcleos P: caja grande con sus hilos hermanos (SMT) dentro.
        hilos_por_p = max(1, len(p) // max(1, datos["p_fisicos"]))
        x = 70
        for k in range(datos["p_fisicos"]):
            ids = p[k * hilos_por_p:(k + 1) * hilos_por_p]
            d.rounded_rectangle((x, y, x + 200, y + 150), radius=14, fill=b.mezcla(b.HIELO, b.NOCHE, 0.55),
                                outline=b.HIELO, width=3)
            d.text((x + 16, y + 34), f"P{k}", font=F(24, "Bold"), fill=b.NIEVE, anchor="ls")
            for j, cpu in enumerate(ids):
                cx = x + 16 + j * 90
                d.rounded_rectangle((cx, y + 52, cx + 78, y + 132), radius=10, fill=b.HIELO)
                d.text((cx + 39, y + 100), f"cpu{cpu}", font=F(20, "SemiBold"), fill=b.NOCHE, anchor="ms")
            x += 220
        d.text((x + 6, y + 70), "rápidos, con 2 hilos", font=F(20), fill=b.ESCARCHA, anchor="ls")
        d.text((x + 6, y + 98), "(el hermano se deja libre)", font=F(20), fill=b.ESCARCHA, anchor="ls")
        y += 180
        x = 70
        for k, cpu in enumerate(e):
            fila, col = divmod(k, 8)
            cx, cy = x + col * 88, y + fila * 96
            d.rounded_rectangle((cx, cy, cx + 76, cy + 80), radius=10, fill=b.PROFUNDO, outline=b.HIELO, width=1)
            d.text((cx + 38, cy + 30), f"E{k}", font=F(18, "Bold"), fill=b.NIEVE, anchor="ms")
            d.text((cx + 38, cy + 60), f"cpu{cpu}", font=F(17), fill=b.ESCARCHA, anchor="ms")
        y += ((len(e) - 1) // 8 + 1) * 96 + 6
        d.text((70, y + 22), "eficientes: su división (div) tarda según el dato: la fuga de la Fase 5",
               font=F(20), fill=b.AVISO, anchor="ls")
        y += 40
        # Plan de medida: lo que haremos en la Fase 5 (pidiendo permiso antes de tocar nada del sistema).
        kit.caja(d, (70, y + 14, 790, y + 128), fondo=b.NOCHE, radio=12)
        d.text((90, y + 50), "Plan de medida (Fase 5)", font=F(21, "Bold"), fill=b.HIELO, anchor="ls")
        d.text((90, y + 82), f"taskset a un núcleo E (cpu{e[-1]}): ahí el div filtra", font=F(20),
               fill=b.ESCARCHA, anchor="ls")
        d.text((90, y + 110), f"control: núcleo P (cpu{p[-1]}), tiempo constante", font=F(20),
               fill=b.ESCARCHA, anchor="ls")
    pie = [f"Python {datos.get('python', '?')}", "Linux", "bare metal" if metal else "virtualizado"]
    yb = 712
    x = 70
    for t in pie:
        ancho = d.textlength(t, font=F(20)) + 28
        d.rounded_rectangle((x, yb, x + ancho, yb + 36), radius=18, fill=b.NOCHE, outline=b.GRIETA, width=2)
        d.text((x + 14, yb + 25), t, font=F(20), fill=b.ESCARCHA, anchor="ls")
        x += ancho + 10

    # Panel derecho: checks
    kit.caja(d, (850, 130, W - 40, 760))
    d.text((880, 178), "Checks antes de medir (Fase 5)", font=F(28, "Bold"), fill=b.NIEVE, anchor="ls")
    yc = 218
    paso = min(34, (740 - yc) / max(1, len(checks)))
    for c in checks:
        col = COLOR_ESTADO.get(c.estado, b.HIELO)
        d.ellipse((884, yc - 15, 900, yc + 1), fill=col)
        d.text((914, yc), c.nombre, font=F(21, "SemiBold"), fill=b.NIEVE, anchor="ls")
        valor = c.valor if len(c.valor) <= 40 else c.valor[:39] + "…"
        d.text((1120, yc), valor, font=F(20), fill=b.ESCARCHA, anchor="ls")
        yc += paso

    # Abajo: presupuesto de almacenamiento
    total_gb = almacen["total"] / 1024**3
    kit.caja(d, (40, 784, W - 40, 870))
    d.text((70, 820), "Almacenamiento", font=F(24, "Bold"), fill=b.NIEVE, anchor="ls")
    d.text((70, 852), f"{total_gb:.2f} GB de {limite_gb:.0f} GB".replace(".", ","), font=F(21),
           fill=b.ESCARCHA, anchor="ls")
    x0, x1, yb0, yb1 = 330, W - 80, 812, 842
    d.rounded_rectangle((x0, yb0, x1, yb1), radius=15, fill=b.NOCHE, outline=b.GRIETA, width=2)
    lleno = x0 + (x1 - x0) * min(1.0, total_gb / limite_gb)
    d.rounded_rectangle((x0, yb0, max(x0 + 30, lleno), yb1), radius=15, fill=b.OK if total_gb < fallo_gb else b.PELIGRO)
    xf = x0 + (x1 - x0) * fallo_gb / limite_gb
    d.line((xf, yb0 - 8, xf, yb1 + 8), fill=b.PELIGRO, width=3)
    d.text((xf - 8, yb1 + 24), f"fallo a {fallo_gb:.0f} GB", font=F(18), fill=b.PELIGRO, anchor="rs")
    return img


# ---------------------------------------------------------------------------
# Ejecución de la fase
# ---------------------------------------------------------------------------
def ejecutar(rapido: bool = False) -> int:
    """Corre la Fase 0. Devuelve 0 si todo está en orden (1 si nos pasamos de disco)."""
    from rich.console import Console

    from cryptoserac import identidad
    from scripts import check_hardware, check_storage

    consola = Console()
    ASSETS = assets()
    t0 = time.perf_counter()

    # 1) Hardware: solo lectura, con recomendaciones para la Fase 5 (no cambiamos nada).
    datos = check_hardware.recoger()
    checks = check_hardware.evaluar(datos)
    check_hardware.imprimir_rich(checks)               # en la terminal, la ficha completa
    datos, checks = publicable(datos, checks)          # a disco (y al repo), solo lo necesario
    lineas_hw = [*check_hardware.lineas_texto(checks), check_hardware.resumen(checks)]

    # 2) Almacenamiento: el presupuesto de 20 GB (fallamos a partir de 18).
    consola.print()
    almacen = check_storage.informe(RAIZ, check_storage.rutas_extra([]))
    lineas_alm = check_storage.lineas_texto(almacen)
    for ln in lineas_alm:
        consola.print(ln, highlight=False)
    cabe = almacen["total"] <= check_storage.LIMITE_GB * check_storage.GB

    # 3) Árbol del proyecto.
    consola.print()
    lineas_arbol = arbol()
    for ln in lineas_arbol:
        consola.print(ln, style=b.ESCARCHA, highlight=False)

    # 4) Identidad visual generada por código. Si los tests redirigen los assets a una carpeta temporal,
    #    la identidad también va ahí: un test nunca escribe en el repo.
    redirigido = ASSETS.resolve() != (RAIZ / "demo" / "assets").resolve()
    rutas_id = identidad.guardar(ASSETS / "identidad" if redirigido else identidad.ASSETS_ID)

    # 5) Salidas reales para el clip, la doc y el apunte.
    (ASSETS / "fase0_hardware.txt").write_text("\n".join(lineas_hw) + "\n", encoding="utf-8")
    (ASSETS / "fase0_almacenamiento.txt").write_text("\n".join(lineas_alm) + "\n", encoding="utf-8")
    (ASSETS / "fase0_arbol.txt").write_text("\n".join(lineas_arbol) + "\n", encoding="utf-8")
    (ASSETS / "fase0_hardware.json").write_text(
        json.dumps({"datos": datos, "checks": [asdict(c) for c in checks],
                    "almacenamiento_bytes": almacen["total"],
                    "segundos": round(time.perf_counter() - t0, 2)}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    imagen_arbol(lineas_arbol).save(ASSETS / "fase0_arbol.png", optimize=True)
    tarjeta_hardware(datos, checks, almacen, check_storage.LIMITE_DURO_GB, check_storage.LIMITE_GB).save(
        ASSETS / "fase0_hardware.png", optimize=True)

    consola.print()
    consola.print(f"[green]✓[/] Identidad visual: {len(rutas_id)} ficheros en "
                  f"{'assets/ (temporal)' if redirigido else 'assets/'} · "
                  "imágenes fase0_arbol.png y fase0_hardware.png en demo/assets/")
    if not cabe:
        consola.print("[red]✗ El proyecto supera el límite de almacenamiento.[/]")
    return 0 if cabe else 1
