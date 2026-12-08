"""Fase 9 · Benchmarks y dashboard: demo en terminal.

1. Mide ML-KEM (nuestro, kyber-py y OpenSSL), RSA-2048/3072, X25519, P-384 y el híbrido X25519MLKEM768.
2. Enseña la tabla de tiempos y tamaños.
3. Guarda demo/assets/fase9.json y construye el dashboard estático web/index.html
   con los datos reales de todas las fases.
"""

from __future__ import annotations

import json

from benchmarks.comparativa import ejecutar_benchmarks
from cryptoserac.rutas import RAIZ, assets


def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.table import Table

    consola = Console()
    with consola.status("[#5FB4E0]Midiendo…") as estado:
        datos = ejecutar_benchmarks(rapido, avisar=lambda m: estado.update(f"[#5FB4E0]{m}"))
    ops = datos["operaciones"]
    t = Table(title=f"Benchmarks (mediana de {datos['repeticiones']}+ repeticiones, ms)", title_style="bold #5FB4E0",
              border_style="#12344F")
    for col in ("algoritmo", "implementación", *ops, "pública", "mensaje", "¿Shor?"):
        t.add_column(col, justify="left" if col in ("algoritmo", "implementación") else "right")
    for f in datos["filas"]:
        t.add_row(f["algoritmo"], f["lenguaje"], *[f"{f['tiempos'][o]:.3f}" for o in ops],
                  str(f["tamanos"]["publica"]), str(f["tamanos"]["mensaje"]),
                  "[green]aguanta[/]" if f["cuantico"] else "[red]cae[/]")
    consola.print(t)
    nuestro = {f["algoritmo"]: f for f in datos["filas"]}
    a, k = nuestro.get("ML-KEM-768 (nuestro)"), nuestro.get("ML-KEM-768 (kyber-py)")
    if a and k:
        ratio = sum(a["tiempos"].values()) / sum(k["tiempos"].values())
        consola.print(f"[dim]Nuestro ML-KEM-768 frente a kyber-py (los dos en Python puro): ×{ratio:.2f}. "
                      "Python contra C no es justo en tiempo; en tamaños, sí. Para el tiempo, C contra C:[/]")
    c, x, p = nuestro.get("ML-KEM-768 (OpenSSL)"), nuestro.get("X25519"), nuestro.get("P-384")
    if c and x and p:
        e = "Encaps / cifrar"
        consola.print(f"[bold]C contra C[/] ({datos['openssl']}): encapsular con ML-KEM-768 cuesta "
                      f"{1000 * c['tiempos'][e]:.0f} µs; X25519, {1000 * x['tiempos'][e]:.0f} µs; P-384, "
                      f"{1000 * p['tiempos'][e]:.0f} µs. [green]Migrar cuesta bytes, no CPU.[/]")
    io = datos.get("interoperabilidad")
    if io:
        ok = io["nuestro_a_openssl"] == io["openssl_a_nuestro"] == io["casos"]
        consola.print(f"{'[green]✓[/]' if ok else '[red]✗[/]'} Interoperabilidad con OpenSSL: nuestro → OpenSSL "
                      f"{io['nuestro_a_openssl']}/{io['casos']}, OpenSSL → nuestro {io['openssl_a_nuestro']}/"
                      f"{io['casos']} (mismo secreto compartido).")
        if not ok:
            return 1
    cpu = datos["estado_cpu"]
    if cpu:
        consola.print(f"[dim]CPU durante la medida: governor {', '.join(cpu.get('governors', []))}, turbo "
                      f"{'apagado' if cpu.get('no_turbo') == '1' else 'activo'}.[/]")
    (assets() / "fase9.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")

    from benchmarks.dashboard import construir

    pagina = construir(datos)
    peso = sum(p.stat().st_size for p in pagina.parent.rglob("*") if p.is_file())
    donde = pagina.relative_to(RAIZ) if RAIZ in pagina.parents else pagina
    from benchmarks.dashboard import capturas

    if capturas(assets()):
        consola.print("[green]✓[/] Capturas reales del dashboard (Firefox sin ventana): fase9_dashboard.png y la "
                      "calculadora de Mosca en dos estados, fase9_mosca_a.png y fase9_mosca_b.png")
    consola.print(f"[green]✓[/] Dashboard en {donde} ({peso / 1e6:.1f} MB con plotly.min.js). "
                  "Ábrelo en el navegador o publícalo en GitHub Pages: es estático.")
    return 0
