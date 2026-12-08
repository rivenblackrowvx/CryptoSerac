"""Fase 10 · Cierre: vídeo final + revisión antes de publicar (`python run.py --fase 10`).

Primero monta el vídeo final (demo/build_video.py). Después pasa una lista de comprobación
automática, como la que haría un equipo de seguridad antes de subir un repositorio público:

  1. Los tests pasan (pytest) y el código está limpio (ruff).
  2. El proyecto cabe en el presupuesto de 20 GB.
  3. No hay claves, tokens ni datos personales en lo que se va a publicar.
  4. Están la licencia MIT y las advertencias del README.
  5. Está toda la documentación (plantilla de 8 apartados) y todos los vídeos.

Guarda el resultado en demo/assets/fase10.json y fase10_revision.txt (para el clip).
"""

from __future__ import annotations

import getpass
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from cryptoserac.fases import FASES, fase
from cryptoserac.rutas import RAIZ, assets

APARTADOS = ("Qué hacemos", "Por qué importa en ciberseguridad", "Sistemas y herramientas usadas",
             "Técnicas aplicadas", "Ingeniería detrás", "Cómo ejecutarlo", "Qué hemos aprendido",
             "Limitaciones honestas")

# Patrones típicos de secretos reales (los mismos que buscan gitleaks o trufflehog, en versión mínima).
# Están escritos de forma que este fichero no se detecta a sí mismo.
SECRETOS = {
    "clave privada PEM/OpenSSH": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
    "token de GitHub": re.compile(r"\b(?:ghp|gho|ghs|ghu)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{60,}"),
    "clave de AWS": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "token de Slack": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "clave de API (sk-)": re.compile(r"\bsk-[A-Za-z0-9_-]{32,}"),
}


def fases_listas() -> list[int]:
    """Fases ya implementadas (con algo que ejecutar). Las pendientes no se exigen todavía."""
    return [f.numero for f in FASES if f.ejecutar]


def doc_en_regla(n: int, doc: Path) -> bool:
    """Fases v2: regla "imagen > texto" (≤150 palabras + ≥1 imagen). Heredadas de v1: sus 8 apartados."""
    if not doc.exists():
        return False
    if fase(n).estado == "v2":
        from cryptoserac import estilo

        return not estilo.problemas(doc)
    texto = doc.read_text(encoding="utf-8")
    return all(f"## {i}. {a}" in texto for i, a in enumerate(APARTADOS, 1))


FICHEROS_PROHIBIDOS = (".env", "id_rsa", "id_ed25519", ".estado_cpu_antes.json", "credentials.json")


@dataclass
class Check:
    nombre: str
    ok: bool
    detalle: str


def publicables() -> list[Path]:
    """Lo que acabaría en GitHub: lo versionado + lo nuevo que no ignora .gitignore."""
    try:
        salida = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                                cwd=RAIZ, capture_output=True, text=True, check=True).stdout
        return sorted({RAIZ / p for p in salida.split("\0") if p and (RAIZ / p).is_file()})
    except (OSError, subprocess.CalledProcessError):  # sin git: recorremos a mano, sin .venv ni herramientas
        fuera = {".venv", ".git", "herramientas", "__pycache__", "build", "tmp"}
        return sorted(p for p in RAIZ.rglob("*") if p.is_file() and not fuera & set(p.relative_to(RAIZ).parts))


def buscar_secretos(ficheros: list[Path]) -> list[str]:
    """Devuelve "fichero: motivo" por cada hallazgo. Solo mira ficheros de texto."""
    usuario = getpass.getuser()
    personales = {f"ruta personal ({Path.home()})": str(Path.home())}
    # Nombres muy cortos ("pi", "dev") darían falsos positivos. Y en CI el usuario es el de la VM ("runner"):
    # no es un dato personal y choca con palabras del código (formal/runner.py).
    if len(usuario) >= 4 and not os.environ.get("CI"):
        personales[f"nombre de usuario ({usuario})"] = usuario
    hallazgos = []
    for p in ficheros:
        rel = p.relative_to(RAIZ).as_posix() if RAIZ in p.parents else str(p)
        if p.name in FICHEROS_PROHIBIDOS:
            hallazgos.append(f"{rel}: fichero que nunca debería publicarse")
            continue
        if p.stat().st_size > 5_000_000:
            continue
        try:
            texto = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binario (png, mp4, npz…): no contiene texto que podamos filtrar
        for motivo, patron in SECRETOS.items():
            if patron.search(texto):
                hallazgos.append(f"{rel}: {motivo}")
        for motivo, cadena in personales.items():
            if cadena in texto:
                hallazgos.append(f"{rel}: {motivo}")
    return hallazgos


def _cmd(args: list[str], timeout: int = 900) -> tuple[int, str]:
    env = {**os.environ, "COLUMNS": "200"}
    r = subprocess.run(args, cwd=RAIZ, capture_output=True, text=True, timeout=timeout, env=env)
    return r.returncode, (r.stdout + r.stderr).strip()


def revisar(rapido: bool = False) -> list[Check]:
    checks: list[Check] = []

    # 1) Tests y lint
    if rapido:
        checks.append(Check("Tests (pytest)", True, "omitidos en modo rápido: ejecuta `pytest`"))
    else:
        codigo, salida = _cmd([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"])
        lineas = reversed(salida.splitlines())
        resumen = next((ln for ln in lineas if " passed" in ln or " failed" in ln), salida[-120:])
        checks.append(Check("Tests (pytest)", codigo == 0, resumen.strip("= ")))
    codigo, salida = _cmd([sys.executable, "-m", "ruff", "check", "."])
    checks.append(Check("Lint (ruff)", codigo == 0, salida.splitlines()[-1] if salida else "sin salida"))

    # 2) Almacenamiento
    from scripts import check_storage

    inf = check_storage.informe(RAIZ, check_storage.rutas_extra([]))
    gb = inf["total"] / check_storage.GB
    detalle = f"{gb:.2f} GB de 20 GB (límite de seguridad: {check_storage.LIMITE_GB:g} GB)".replace(".", ",")
    checks.append(Check("Almacenamiento", gb <= check_storage.LIMITE_GB, detalle))

    # 3) Secretos y datos personales en lo publicable
    ficheros = publicables()
    hallazgos = buscar_secretos(ficheros)
    peso = sum(p.stat().st_size for p in ficheros) / 1e6
    checks.append(Check("Sin secretos ni datos personales", not hallazgos,
                        f"{len(ficheros)} ficheros revisados ({peso:.1f} MB)".replace(".", ",") if not hallazgos
                        else "; ".join(hallazgos[:5])))
    ignorados = (RAIZ / ".gitignore").read_text(encoding="utf-8") if (RAIZ / ".gitignore").exists() else ""
    faltan = [x for x in (".venv/", ".env", "herramientas/", "scripts/.estado_cpu_antes.json") if x not in ignorados]
    checks.append(Check(".gitignore protege lo local", not faltan,
                        "entorno, .env, herramientas y estado de la CPU fuera" if not faltan
                        else f"faltan: {', '.join(faltan)}"))

    # 4) Licencia y advertencias
    lic = RAIZ / "LICENSE"
    texto_lic = lic.read_text(encoding="utf-8") if lic.exists() else ""
    titular = re.search(r"Copyright \(c\) (\d{4}) (.+)", texto_lic)
    checks.append(Check("Licencia MIT", "MIT License" in texto_lic and titular is not None,
                        f"© {titular.group(1)} {titular.group(2)}" if titular else "falta LICENSE"))
    readme = (RAIZ / "README.md").read_text(encoding="utf-8") if (RAIZ / "README.md").exists() else ""
    avisos = ("Proyecto educativo. No usar en producción. Don't roll your own crypto.", "serac")
    falta_aviso = [a for a in avisos if a not in readme]
    checks.append(Check("README con advertencias", not falta_aviso,
                        "aviso educativo + metáfora del serac" if not falta_aviso else f"falta: {falta_aviso}"))

    # 5) Documentación y vídeos
    sin_plantilla = []
    for n in fases_listas():
        doc = RAIZ / "docs" / f"fase_{n}.md"
        if not doc_en_regla(n, doc):
            sin_plantilla.append(f"fase_{n}.md")
    extra = [d for d in ("conceptos.md", "linkedin.md") if not (RAIZ / "docs" / d).exists()]
    checks.append(Check("Documentación (fases + guías)", not sin_plantilla and not extra,
                        "docs (estilo v2 o plantilla v1) · conceptos · linkedin" if not (sin_plantilla or extra)
                        else f"revisar: {', '.join(sin_plantilla + extra)}"))
    clips = [RAIZ / "demo" / "clips" / f"fase_{n}.mp4" for n in fases_listas() if fase(n).clip]
    faltan_clips = [c.name for c in clips if not c.exists()]
    final = RAIZ / "demo" / "final_demo.mp4"
    dur = None
    if final.exists():
        from demo.kit import duracion_mp4

        dur = duracion_mp4(final)
    piezas_ok = not faltan_clips and dur is not None and 90 <= dur <= 120 and \
        (RAIZ / "demo" / "cryptoserac.gif").exists() and (RAIZ / "demo" / "miniatura.png").exists()
    checks.append(Check("Vídeos", piezas_ok,
                        f"{len(clips)} clips · final_demo.mp4 {f'{dur:.1f}'.replace('.', ',')} s · GIF · miniatura"
                        if piezas_ok else f"faltan: {faltan_clips or 'final_demo.mp4 / GIF / miniatura'}"))
    web = RAIZ / "web" / "index.html"
    checks.append(Check("Dashboard estático", web.exists() and (RAIZ / "web" / "assets" / "plotly.min.js").exists(),
                        "web/index.html listo para GitHub Pages"))
    return checks


def lineas_texto(checks: list[Check]) -> list[str]:
    return [f"[{'OK' if c.ok else 'XX'}] {c.nombre:<34} {c.detalle}" for c in checks]


def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.table import Table

    consola = Console()
    t0 = time.perf_counter()
    if not rapido:  # el vídeo tarda ~1 min; en modo rápido se revisa el que ya haya
        from demo import build_video

        build_video.ejecutar()
    with consola.status("[#5FB4E0]Revisando el proyecto (tests, lint, almacenamiento, secretos, docs, vídeos)…"):
        checks = revisar(rapido)
    tabla = Table(title="Revisión final antes de publicar", title_style="bold #5FB4E0", border_style="#12344F")
    tabla.add_column("", justify="center")
    tabla.add_column("Comprobación", style="bold")
    tabla.add_column("Detalle")
    for c in checks:
        tabla.add_row("[green]✓[/]" if c.ok else "[red]✗[/]", c.nombre, c.detalle)
    consola.print(tabla)
    todo_ok = all(c.ok for c in checks)
    segundos = time.perf_counter() - t0
    if todo_ok:
        consola.print(f"[green]✓ Todo listo para publicar[/] [dim]({segundos:.0f} s)[/]. El proyecto NO se sube solo: "
                      "el commit y el push los decides tú.")
    else:
        consola.print("[red]✗ Hay puntos que revisar antes de publicar.[/]")
    A = assets()
    (A / "fase10_revision.txt").write_text("\n".join(lineas_texto(checks)) + "\n", encoding="utf-8")
    (A / "fase10.json").write_text(json.dumps({"modo": "rapido" if rapido else "completo", "segundos": segundos,
                                              "todo_ok": todo_ok, "checks": [asdict(c) for c in checks]},
                                             ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if todo_ok else 1
