"""Fase 8 · Escáner de inventario criptográfico (CBOM), perfil blue team.

Dos formas de usarlo:
  - `run.py --fase 8`: la demo. Enciende el laboratorio "antes" (servidor sin revisar), lo escanea, lo apaga,
    enciende el "después" (endurecido con PQC) y lo vuelve a escanear. Guarda CBOM, informe, JSON e imágenes.
  - `run.py --scan [--lab antes|despues]`: escanea la lista blanca TAL CUAL (por ejemplo, mi servidor de casa
    cuando lo descomente en config/allowed_hosts.toml). Lo guarda en demo/tmp/escaneos/, que no va a git:
    un CBOM real dice exactamente por dónde atacar una máquina, no se publica.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from cryptoserac.rutas import RAIZ, assets
from cryptoserac.scanner import cbom, ficheros, ssh, tls
from cryptoserac.scanner import clasificar as C
from cryptoserac.scanner import laboratorio as L
from cryptoserac.scanner import listablanca as LB

EMOJI = {"rojo": "🔴", "ambar": "🟡", "verde": "🟢"}
ESTILO = {"rojo": "#FF6B6B", "ambar": "#FFC857", "verde": "#4ADE9B"}
AJENO = ("example.com", 443, "tls")          # para enseñar que la lista blanca dice que no (no sale ni un paquete)


def escanear(lista: LB.ListaBlanca) -> dict:
    """Escanea TODOS los objetivos de la lista blanca y las rutas de ficheros. Devuelve resultados + hallazgos."""
    t0 = time.perf_counter()
    resultados = []
    for o in lista.objetivos:
        sonda = tls.sondear if o.tipo == "tls" else ssh.sondear
        resultados.append(sonda(lista, o.nombre, o.host, o.puerto))
    if lista.rutas:
        resultados.append(ficheros.sondear(lista.rutas))
    hallazgos = [h for r in resultados for h in r["hallazgos"]]
    return {"resultados": resultados, "hallazgos": hallazgos, "resumen": C.resumen(hallazgos),
            "segundos": round(time.perf_counter() - t0, 2)}


def _serializable(r: dict) -> dict:
    return {k: ([h.como_dict() for h in v] if k == "hallazgos" else v) for k, v in r.items()}


def informe_md(titulo: str, escaneo: dict) -> str:
    """Informe semáforo en Markdown: primero lo rojo (qué arreglar ya), luego lo ámbar y al final lo verde."""
    r = escaneo["resumen"]
    lineas = [f"# {titulo}", "",
              f"{r['total']} hallazgos · 🔴 {r['rojo']} · 🟡 {r['ambar']} · 🟢 {r['verde']} · "
              f"**{r['pct_vulnerable']:.0f} % vulnerable** (rojo + ámbar)", ""]
    for x in escaneo["resultados"]:
        if not x.get("responde"):
            lineas.append(f"- ⚪ **{x['objetivo']}**: no responde{' (' + x['error'] + ')' if x.get('error') else ''}")
    for color, cabecera in (("rojo", "🔴 Arreglar ya"), ("ambar", "🟡 Planificar la migración"),
                            ("verde", "🟢 Bien")):
        hs = [h for h in escaneo["hallazgos"] if h.semaforo == color]
        if not hs:
            continue
        lineas += ["", f"## {cabecera} ({len(hs)})", "", "| objetivo | qué | algoritmo | por qué | qué hacer |",
                   "|---|---|---|---|---|"]
        lineas += [f"| {h.objetivo} | {h.categoria} | `{h.algoritmo}` | {h.motivo} | {h.recomendacion} |" for h in hs]
    lineas += ["", "_Generado por CryptoSerac (Fase 8). Proyecto educativo: el semáforo sigue el ranking de la "
               "Fase 1 (diciembre de 2026). No sustituye a una auditoría._", ""]
    return "\n".join(lineas)


def _tabla(consola, titulo: str, escaneo: dict, solo: tuple[str, ...] = ("rojo", "ambar", "verde")) -> None:
    from rich.table import Table

    t = Table(title=titulo, title_style="bold #5FB4E0", border_style="#12344F")
    # sin columna "objetivo": la categoría ya dice TLS / SSH / fichero y así cabe en 80 columnas
    t.add_column("", width=2)
    t.add_column("qué", no_wrap=True)
    t.add_column("algoritmo", no_wrap=True, overflow="ellipsis", max_width=34)
    t.add_column("qué hacer", ratio=1)
    hs = sorted(escaneo["hallazgos"], key=lambda h: C.ORDEN[h.semaforo])
    for h in hs:
        if h.semaforo in solo:
            t.add_row(EMOJI[h.semaforo], h.categoria, f"[{ESTILO[h.semaforo]}]{h.algoritmo}[/]", h.recomendacion)
    consola.print(t)
    r = escaneo["resumen"]
    consola.print(f"  {r['total']} hallazgos · 🔴 {r['rojo']} · 🟡 {r['ambar']} · 🟢 {r['verde']} → "
                  f"[bold]{r['pct_vulnerable']:.0f} % vulnerable[/] · {escaneo['segundos']:.1f} s")


def _resumen_json(escaneo: dict) -> dict:
    return {"resumen": escaneo["resumen"], "segundos": escaneo["segundos"],
            "hallazgos": [h.como_dict() for h in escaneo["hallazgos"]],
            "objetivos": [{k: v for k, v in _serializable(r).items() if k != "hallazgos"}
                          for r in escaneo["resultados"]]}


def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.panel import Panel

    consola = Console()
    if motivo := L.disponible():
        consola.print(f"[red]✗ No puedo montar el laboratorio: {motivo}[/]")
        return 1
    lista = LB.cargar()
    consola.print(Panel("\n".join(f"• {o.nombre}: {o.host}:{o.puerto} ({o.tipo})" for o in lista.objetivos)
                        + "\n• ficheros: " + ", ".join(ficheros.mostrar(r) for r in lista.rutas),
                        title="Lista blanca (config/allowed_hosts.toml): SOLO esto se escanea",
                        border_style="#12344F"))
    try:
        lista.exigir(*AJENO)
        consola.print("[red]✗ ¡La lista blanca ha dejado pasar un host ajeno![/]")
        return 1
    except LB.NoPermitido as e:
        rechazo = str(e)
        consola.print(f"[green]✓[/] Prueba de la valla: [dim]{rechazo}[/]")

    A = assets()
    datos: dict = {"modo": "rapido" if rapido else "completo", "rechazo": rechazo,
                   "lista_blanca": [o.nombre for o in lista.objetivos], "cambios": L.cambios(), "estados": {}}
    for estado in ("antes", "despues"):
        with L.Laboratorio(lista, estado):
            esc = escanear(lista)
        titulo = L.ESTADOS[estado]["titulo"]
        _tabla(consola, titulo, esc, ("rojo",) if estado == "antes" else ("rojo", "ambar"))
        (A / f"fase8_cbom_{estado}.json").write_text(json.dumps(cbom.generar(esc["hallazgos"], titulo),
                                                                ensure_ascii=False, indent=2), encoding="utf-8")
        (A / f"fase8_informe_{estado}.md").write_text(informe_md(titulo, esc), encoding="utf-8")
        datos["estados"][estado] = {"titulo": titulo, **_resumen_json(esc)}

    a, d = (datos["estados"][e]["resumen"] for e in ("antes", "despues"))
    datos["mejora"] = {"rojos": (a["rojo"], d["rojo"]), "pct_vulnerable": (a["pct_vulnerable"], d["pct_vulnerable"])}
    (A / "fase8.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    from demo.scenes.fase_8 import imagenes

    imagenes(datos, A)
    consola.print(Panel(f"🔴 {a['rojo']} → {d['rojo']}   ·   vulnerable {a['pct_vulnerable']:.0f} % → "
                        f"{d['pct_vulnerable']:.0f} %\n"
                        "[dim]Lo que queda en ámbar es honesto: Ed25519 y P-384 son firmas clásicas y aún no hay "
                        "firma PQC en OpenSSH ni en los certificados web. Eso se migra cuando exista.[/]",
                        title="Endurecer: antes → después", border_style="#12344F"))
    consola.print("[green]✓[/] CBOM (CycloneDX 1.6) en demo/assets/fase8_cbom_{antes,despues}.json, informes en "
                  "fase8_informe_*.md e imágenes fase8_donut.png, fase8_semaforo.png y fase8_cambios.png")
    return 0 if a["rojo"] > 0 and d["rojo"] == 0 else 1


def escanear_cli(rapido: bool = False, lab: str | None = None) -> int:
    """`run.py --scan`: inventario de la lista blanca tal cual está (opcionalmente con el laboratorio encendido)."""
    from contextlib import nullcontext

    from rich.console import Console

    consola = Console()
    lista = LB.cargar()
    if lab and (motivo := L.disponible()):
        consola.print(f"[red]✗ No puedo montar el laboratorio: {motivo}[/]")
        return 1
    with L.Laboratorio(lista, lab) if lab else nullcontext():
        esc = escanear(lista)
    for r in esc["resultados"]:
        if not r.get("responde"):
            extra = " · es del laboratorio: enciéndelo con --lab antes|despues" if any(
                o.laboratorio and o.nombre == r["objetivo"] for o in lista.objetivos) else ""
            consola.print(f"[dim]⚪ {r['objetivo']}: no responde{extra}[/]")
    _tabla(consola, "Inventario criptográfico de mis hosts", esc)
    carpeta = RAIZ / "demo" / "tmp" / "escaneos"
    carpeta.mkdir(parents=True, exist_ok=True)
    sello = datetime.now().strftime("%Y%m%d-%H%M%S")
    rutas: list[Path] = [carpeta / f"cbom_{sello}.json", carpeta / f"informe_{sello}.md"]
    rutas[0].write_text(json.dumps(cbom.generar(esc["hallazgos"], "mis hosts"), ensure_ascii=False, indent=2),
                        encoding="utf-8")
    rutas[1].write_text(informe_md("Inventario criptográfico de mis hosts", esc), encoding="utf-8")
    consola.print(f"[green]✓[/] {rutas[0].relative_to(RAIZ)} y {rutas[1].name} "
                  "[dim](fuera de git: un CBOM real es un mapa para atacar)[/]")
    return 0
