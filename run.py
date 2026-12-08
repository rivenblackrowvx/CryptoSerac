#!/usr/bin/env python3
"""CryptoSerac · post-quantum cryptography lab — punto de entrada único.

    python run.py --fase N        ejecuta la fase N (demo + comprobaciones)
    python run.py --fase N --clip ejecuta la fase N y genera su clip de vídeo
    python run.py --clip N        solo genera el clip de la fase N
    python run.py --fase N --rapido   versión corta (menos iteraciones)
    python run.py --fase N --largo    versión larga, si la fase la tiene
    python run.py --demo          recorrido guiado: explica cada concepto y ejecuta las fases 2-9
    python run.py --demo --pausa  lo mismo, parando entre pasos (para presentarlo en directo)
    python run.py --demo --fase 5 recorrido guiado de una sola fase
    python run.py --lista         muestra las fases y cuáles están listas
    python run.py --servir        sala de demo en el navegador (http://127.0.0.1:8765, solo local)
    python run.py --scan          escáner de inventario criptográfico (Fase 8, solo hosts en lista blanca)

Proyecto educativo. No usar esta implementación en producción.
Don't roll your own crypto.
"""

from __future__ import annotations

import argparse
import inspect
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))  # para importar cryptoserac/, scripts/ y demo/ sin instalar nada

from cryptoserac.fases import FASES, ULTIMA, cargar, fase  # noqa: E402


def _consola():
    from rich.console import Console

    return Console()


def listar() -> int:
    from rich.table import Table

    tabla = Table(title="CryptoSerac · fases", title_style="bold #5FB4E0", border_style="#12344F")
    tabla.add_column("Fase", justify="right")
    tabla.add_column("Nombre", style="bold")
    tabla.add_column("Qué incluye", style="dim")
    tabla.add_column("Estado")
    etiquetas = {"v2": "[green]v2 ✓[/]", "heredada": "[yellow]heredada de v1[/]", "pendiente": "[dim]pendiente[/]"}
    for f in FASES:
        estado = etiquetas[f.estado]
        tabla.add_row(str(f.numero), f.nombre, f.resumen, estado)
    _consola().print(tabla)
    return 0


def ejecutar_fase(n: int, rapido: bool = False, largo: bool = False) -> int:
    f = fase(n)
    consola = _consola()
    if not f.ejecutar:
        consola.print(f"[yellow]La fase {n} ({f.nombre}) aún no está implementada.[/] "
                      "Consulta docs/ para ver qué cubre cada fase.")
        return 2
    consola.rule(f"[bold #5FB4E0]Fase {n} · {f.nombre}")
    t0 = time.perf_counter()
    funcion = cargar(f.ejecutar)
    extra = {"largo": True} if largo and "largo" in inspect.signature(funcion).parameters else {}
    if largo and not extra:
        consola.print(f"[dim]La fase {n} no tiene versión larga; se ejecuta la normal.[/]")
    codigo = funcion(rapido=rapido, **extra)
    consola.print(f"[dim]Fase {n} terminada en {time.perf_counter() - t0:.1f} s (código {codigo}).[/]")
    return codigo


def generar_clip(n: int) -> int:
    f = fase(n)
    if not f.clip:
        _consola().print(f"[yellow]La fase {n} todavía no tiene clip.[/]")
        return 2
    ruta = cargar(f.clip)()
    _consola().print(f"[green]✓[/] Clip generado: {Path(ruta).relative_to(RAIZ)}")
    return 0


def demo(fases: list[int] | None = None, pausa: bool = False) -> int:
    """Modo demo: recorrido guiado (concepto + ejecución real + conclusión) por las fases de contenido."""
    from cryptoserac.tour import recorrido

    return recorrido(fases, pausa=pausa)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="run.py", description="CryptoSerac · post-quantum cryptography lab",
        epilog="Proyecto educativo. No usar en producción. Don't roll your own crypto.")
    ap.add_argument("--fase", type=int, choices=range(ULTIMA + 1), metavar="N", help=f"ejecuta la fase N (0-{ULTIMA})")
    ap.add_argument("--demo", action="store_true",
                    help="recorrido guiado: explica cada concepto y ejecuta las fases 2-9 (con --fase N, solo esa)")
    ap.add_argument("--pausa", action="store_true", help="con --demo: espera a Enter entre pasos")
    ap.add_argument("--lista", action="store_true", help="lista las fases")
    ap.add_argument("--servir", action="store_true",
                    help="sala de demo en el navegador: vídeo, fases, recorrido, dashboard y docs (solo 127.0.0.1)")
    ap.add_argument("--scan", action="store_true",
                    help="escáner de inventario criptográfico (CBOM) de MIS hosts (config/allowed_hosts.toml)")
    ap.add_argument("--lab", choices=("antes", "despues"),
                    help="con --scan: enciende antes el laboratorio local (servidor sin revisar o endurecido)")
    ap.add_argument("--puerto", type=int, default=8765, help="puerto de --servir (por defecto 8765)")
    ap.add_argument("--clip", nargs="?", const=-1, type=int, metavar="N",
                    help="genera el clip: con --fase, el de esa fase; solo, el de la fase N")
    ap.add_argument("--rapido", action="store_true", help="versión corta (menos iteraciones)")
    ap.add_argument("--largo", action="store_true",
                    help="versión larga cuando la fase la tiene (Fase 4: romper RSA de 120 y 128 bits, ~30 min)")
    args = ap.parse_args(argv)

    if args.lista:
        return listar()
    if args.servir:
        from demo.sala import servir

        return servir(args.puerto)
    if args.scan:
        from cryptoserac.scanner.demo import escanear_cli

        return escanear_cli(rapido=args.rapido, lab=args.lab)
    if args.demo:
        from cryptoserac.guion import PARADAS

        recorrido = [p.fase for p in PARADAS]
        if args.fase is not None and args.fase not in recorrido:
            ap.error(f"el recorrido guiado cubre las fases {', '.join(map(str, recorrido))}")
        return demo([args.fase] if args.fase is not None else None, pausa=args.pausa)
    if args.fase is not None:
        codigo = ejecutar_fase(args.fase, rapido=args.rapido, largo=args.largo)
        if codigo == 0 and args.clip is not None:
            codigo = generar_clip(args.fase)
        return codigo
    if args.clip is not None and 0 <= args.clip <= ULTIMA:
        return generar_clip(args.clip)
    ap.error("indica --fase N, --clip N, --demo o --lista")  # sale con código 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
