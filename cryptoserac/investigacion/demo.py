"""Fase 1 · Investigación: `python run.py --fase 1`.

1. Genera TODOS los diagramas de research/diagrams/ a partir de datos.py.
2. Escribe research/sources.md y research/glosario.md desde los datos (una sola fuente de verdad).
3. Comprueba la coherencia: cada hecho y cada fila del ranking cita fuentes que existen,
   y todos los .md de research/ cumplen la regla "imagen > texto".
4. Enseña en la terminal la timeline (✅ 🟡 ❌) y el ranking semáforo.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from cryptoserac.investigacion import datos
from cryptoserac.rutas import RAIZ, assets

RESEARCH = RAIZ / "research"
DIAG = RESEARCH / "diagrams"


# ---------------------------------------------------------------------------
# Generación
# ---------------------------------------------------------------------------
def generar_diagramas(carpeta: Path = DIAG) -> dict[str, Path]:
    from cryptoserac.investigacion import diagramas as dg
    from cryptoserac.investigacion import graficas as gr

    carpeta.mkdir(parents=True, exist_ok=True)
    rutas: dict[str, Path] = {}
    for nombre, fabrica in (("mapa", dg.mapa), ("ranking", dg.ranking), ("timeline_dic2026", dg.timeline),
                            ("afectado", dg.afectado), ("hndl", dg.hndl), ("roadmap", dg.roadmap),
                            ("dilema", dg.dilema), ("checklist_blue_team", dg.checklist)):
        rutas[nombre] = carpeta / f"{nombre}.png"
        fabrica().save(rutas[nombre], optimize=True)
    # La checklist también en PDF: es para imprimirla.
    rutas["checklist_pdf"] = carpeta / "checklist_blue_team.pdf"
    dg.checklist().save(rutas["checklist_pdf"], "PDF", resolution=150.0)
    rutas["bits_seguridad"] = gr.bits_seguridad(carpeta / "bits_seguridad.png")
    rutas["shor_grover"] = gr.shor_grover(carpeta / "shor_grover.png")
    rutas["mosca"] = gr.mosca(carpeta / "mosca.png")
    rutas["fuentes"] = gr.fuentes(carpeta / "fuentes.png")
    for f in datos.FAMILIAS:
        rutas[f"familia_{f.clave}"] = gr.familia(f.clave, carpeta / f"familia_{f.clave}.png")
    return rutas


def sources_md() -> str:
    """research/sources.md: cada fuente con fecha, fiabilidad y si la he leído entera."""
    icono = {"oficial": "🏛️", "experto": "🎓", "prensa": "📰", "rumor": "💬"}
    out = ["# 📚 Fuentes", "",
           "<!-- Generado por `python run.py --fase 1` desde cryptoserac/investigacion/datos.py: edita allí. -->", "",
           "![Fuentes por fiabilidad](diagrams/fuentes.png)", "",
           f"Consultadas el **{datos.CONSULTA:%d/%m/%Y}**. ✅ leída entera · 🔎 solo buscador o no accesible.", ""]
    for fiab in datos.FIABILIDAD:
        grupo = sorted(((k, f) for k, f in datos.FUENTES.items() if f.fiabilidad == fiab),
                       key=lambda kv: kv[1].fecha or datos.CONSULTA)
        out += [f"## {icono[fiab]} {fiab.capitalize()}", "", "| | Fecha | Fuente | Nota |", "|---|---|---|---|"]
        for clave, f in grupo:
            titulo = f"[{f.titulo}]({f.url})" if f.url else f.titulo
            fecha = f"{f.fecha:%d/%m/%Y}" if f.fecha else "—"
            out.append(f"| {'✅' if f.leida else '🔎'} | {fecha} | {titulo} · *{f.org}* `{clave}` | {f.nota} |")
        out.append("")
    return "\n".join(out)


def glosario_md() -> str:
    out = ["# 📖 Glosario", "",
           "<!-- Generado por `python run.py --fase 1` desde cryptoserac/investigacion/datos.py: edita allí. -->", "",
           "![Mapa de la criptografía](diagrams/mapa.png)", ""]
    out += [f"- **{t}** → {v}" for t, v in sorted(datos.GLOSARIO.items(), key=lambda kv: kv[0].lower())]
    return "\n".join(out) + "\n"


def escribir_documentos(carpeta: Path = RESEARCH) -> list[Path]:
    rutas = [carpeta / "sources.md", carpeta / "glosario.md"]
    rutas[0].write_text(sources_md() + "\n", encoding="utf-8")
    rutas[1].write_text(glosario_md(), encoding="utf-8")
    return rutas


# ---------------------------------------------------------------------------
# Comprobaciones
# ---------------------------------------------------------------------------
# sources.md y glosario.md son listas de referencia: no se les aplica el límite de 150 palabras.
REFERENCIA = {"sources.md", "glosario.md"}


def comprobar(carpeta: Path = RESEARCH) -> list[str]:
    from cryptoserac import estilo

    fallos = []
    for e in datos.EVENTOS:
        fallos += [f"evento '{e.corto}': fuente desconocida {f}" for f in e.fuentes if f not in datos.FUENTES]
        if e.estado not in datos.ESTADOS or not e.fuentes:
            fallos.append(f"evento '{e.corto}': estado o fuentes no válidos")
    for a in datos.RANKING:
        fallos += [f"ranking {a.clave}: fuente desconocida {f}" for f in a.fuentes if f not in datos.FUENTES]
    for _, _, _, fuentes in datos.AFECTADO:
        fallos += [f"afectado: fuente desconocida {f}" for f in fuentes if f not in datos.FUENTES]
    for f in datos.FUENTES.values():
        if f.fiabilidad not in datos.FIABILIDAD:
            fallos.append(f"fuente '{f.titulo}': fiabilidad {f.fiabilidad}")
    for md in sorted(carpeta.rglob("*.md")):
        if md.name in REFERENCIA:
            continue
        fallos += [f"{md.relative_to(RAIZ)}: {p}" for p in estilo.problemas(md)]
    return fallos


# ---------------------------------------------------------------------------
# Demo en terminal
# ---------------------------------------------------------------------------
def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.table import Table

    consola = Console()
    A = assets()
    redirigido = A.resolve() != (RAIZ / "demo" / "assets").resolve()
    carpeta = A / "research" if redirigido else DIAG  # los tests nunca escriben en research/ del repo

    consola.print("[bold #5FB4E0]1) Diagramas[/] (datos → imágenes)")
    rutas = generar_diagramas(carpeta / "diagrams" if redirigido else carpeta)
    consola.print(f"   {len(rutas)} ficheros en {'una carpeta temporal' if redirigido else 'research/diagrams/'}")
    if not redirigido:
        escribir_documentos()
        consola.print("   research/sources.md y research/glosario.md regenerados")

    consola.print("\n[bold #5FB4E0]2) Diciembre de 2026[/] (hecho ✅ · interpretación 🟡 · rumor ❌)")
    t = Table(border_style="#12344F", show_header=True, header_style="bold #5FB4E0")
    t.add_column("Fecha")
    t.add_column("")
    t.add_column("Qué pasó")
    t.add_column("Fuentes", style="dim")
    for e in datos.EVENTOS:
        t.add_row(f"{e.fecha:%d/%m}", datos.ESTADOS[e.estado], e.corto, ", ".join(e.fuentes))
    consola.print(t)

    consola.print("\n[bold #5FB4E0]3) Ranking semáforo[/]")
    r = Table(border_style="#12344F", header_style="bold #5FB4E0")
    for c in ("", "Algoritmo", "Clásica", "Cuántica", "Recomendación"):
        r.add_column(c)
    for a in datos.RANKING:
        r.add_row(datos.SEMAFORO[a.semaforo], a.nombre, f"{a.bits_clasico}",
                  "0 (Shor)" if a.bits_cuantico == 0 else f"{a.bits_cuantico}", a.recomendacion)
    consola.print(r)

    margen, tarde = datos.mosca(25, 5, 9)
    consola.print(f"\n[bold #5FB4E0]4) Mosca[/]: historial médico (X=25) + migración (Y=5) frente a Q-Day en 2035 "
                  f"(Z=9) → margen {margen:+g} años → {'[red]ya voy tarde[/]' if tarde else '[green]a tiempo[/]'}")

    fallos = comprobar()
    estados = Counter(e.estado for e in datos.EVENTOS)
    resumen = {
        "fuentes": len(datos.FUENTES), "leidas": sum(f.leida for f in datos.FUENTES.values()),
        "por_fiabilidad": dict(Counter(f.fiabilidad for f in datos.FUENTES.values())),
        "eventos": len(datos.EVENTOS), "por_estado": dict(estados),
        "ranking": {a.clave: a.semaforo for a in datos.RANKING},
        "diagramas": len(rutas), "fallos": fallos, "consulta": datos.CONSULTA.isoformat(),
    }
    (A / "fase1.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    if fallos:
        consola.print("\n[red]✗ Incoherencias:[/]")
        for f in fallos:
            consola.print(f"   · {f}")
        return 1
    consola.print(f"\n[green]✓[/] {resumen['fuentes']} fuentes ({resumen['leidas']} leídas enteras) · "
                  f"{estados['hecho']} hechos, {estados['interpretacion']} interpretaciones, "
                  f"{estados['rumor']} rumores "
                  "· todo cita fuentes existentes · research/ cumple 'imagen > texto'")
    return 0
