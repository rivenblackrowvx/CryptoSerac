"""Modo demo: `python run.py --demo` (recorrido guiado por las fases de contenido: 2-9).

Para cada fase:
  1. un panel con la pregunta, el concepto, la analogía y qué mirar;
  2. la fase de verdad, en modo rápido, ejecutándose en esta máquina;
  3. la idea que hay que llevarse.

Detalle importante de ingeniería: el modo rápido genera datos "cortos". Para no
pisar los resultados buenos de demo/assets/ (los usan el vídeo y el dashboard),
el recorrido trabaja sobre una COPIA temporal (variables CRYPTOSERAC_ASSETS y
CRYPTOSERAC_WEB) que se borra al terminar.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import traceback
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

from cryptoserac import guion
from cryptoserac.fases import cargar, fase
from cryptoserac.rutas import RAIZ

HIELO, ABISMO = "#5FB4E0", "#12344F"


@contextmanager
def caja_de_arena():
    """Copia temporal de demo/assets y web: el recorrido no toca los datos reales."""
    viejo = {k: os.environ.get(k) for k in ("CRYPTOSERAC_ASSETS", "CRYPTOSERAC_WEB")}
    tmp = Path(tempfile.mkdtemp(prefix="cryptoserac_demo_"))
    dash = None
    try:
        shutil.copytree(RAIZ / "demo" / "assets", tmp / "assets")
        os.environ["CRYPTOSERAC_ASSETS"] = str(tmp / "assets")
        os.environ["CRYPTOSERAC_WEB"] = str(tmp / "web")
        # dashboard.py lee CRYPTOSERAC_WEB al importarse: si ya estaba cargado, lo redirigimos a mano.
        dash = sys.modules.get("benchmarks.dashboard")
        web_antes = getattr(dash, "WEB", None)
        if dash is not None:
            dash.WEB = tmp / "web"
        yield tmp
    finally:
        if dash is not None:
            dash.WEB = web_antes
        for k, v in viejo.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def panel_concepto(p: guion.Parada):
    from rich.panel import Panel

    f = fase(p.fase)
    fijate = "\n".join(f"  👀 {x}" for x in p.fijate)
    texto = (f"[bold {HIELO}]{p.pregunta}[/]\n\n{p.concepto}\n\n"
             f"[italic]Analogía:[/] {p.en_cristiano}\n\n[bold]En qué fijarse:[/]\n{fijate}")
    return Panel(texto, title=f"Fase {p.fase} · {f.nombre}", title_align="left", border_style=HIELO,
                 padding=(1, 2))


def recorrido(fases: list[int] | None = None, pausa: bool = False,
              esperar: Callable[[str], object] = input) -> int:
    """Ejecuta el recorrido guiado. Devuelve 0 si todas las fases han ido bien."""
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    consola = Console()
    elegidas = [p for p in guion.PARADAS if fases is None or p.fase in fases]

    def siguiente(msg: str = "Pulsa Enter para continuar…") -> None:
        if pausa:
            esperar(f"\n  ⏎  {msg}")

    consola.print(Panel(guion.INTRO, title="❄  CryptoSerac · post-quantum cryptography lab", title_align="left",
                        border_style=HIELO, padding=(1, 2)))
    siguiente("Pulsa Enter para empezar el recorrido…")

    resultados: list[tuple[int, str, float, int]] = []
    with caja_de_arena():
        for p in elegidas:
            consola.print()
            consola.print(panel_concepto(p))
            siguiente("Pulsa Enter para ejecutar la fase…")
            consola.rule(f"[bold {HIELO}]▶ Ejecutando la Fase {p.fase} de verdad (modo rápido)")
            t0 = time.perf_counter()
            try:
                codigo = cargar(fase(p.fase).ejecutar)(rapido=True)
            except Exception as e:  # una fase rota no debe tumbar el recorrido entero
                consola.print(f"[red]✗ La Fase {p.fase} ha fallado: {type(e).__name__}: {e}[/]")
                consola.print(f"[dim]{traceback.format_exc(limit=3)}[/]")
                codigo = 1
            segundos = time.perf_counter() - t0
            resultados.append((p.fase, fase(p.fase).nombre, segundos, codigo))
            color = "green" if codigo == 0 else "red"
            consola.print(Panel(f"💡 {p.conclusion}", border_style=color, padding=(0, 2)))
            siguiente()

    tabla = Table(title="Recorrido completado", title_style=f"bold {HIELO}", border_style=ABISMO)
    for col in ("Fase", "Nombre", "Tiempo", "Resultado"):
        tabla.add_column(col, justify="right" if col in ("Fase", "Tiempo") else "left")
    for n, nombre, s, c in resultados:
        tabla.add_row(str(n), nombre, f"{s:.1f} s", "[green]✓ ok[/]" if c == 0 else f"[red]✗ código {c}[/]")
    consola.print()
    consola.print(tabla)
    consola.print(Panel(guion.CIERRE, border_style=HIELO, padding=(1, 2)))
    consola.print("[dim]Los datos de este recorrido eran de una copia temporal y ya se han borrado; "
                  "los resultados completos siguen en demo/assets/.[/]")
    return max((c for *_, c in resultados), default=0)
