"""Fase 2 · Demo en terminal: Z_q, R_q, la NTT de FIPS 203 y el benchmark.

Guarda los resultados REALES en demo/assets/fase2.json (y una gráfica PNG)
para el clip de vídeo y para el dashboard de la Fase 9.
"""

from __future__ import annotations

import json
import platform
import random
import time

from cryptoserac.math import bench, ntt, poly, zq
from cryptoserac.rutas import assets


def es(x: float, dec: int = 2) -> str:
    """Formato español: punto de miles y coma decimal (1.234,56)."""
    return f"{x:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def verificar(pares: int, semilla: int = 2024, progreso=None) -> dict:
    """Compara ingenua vs NTT (y vs kyber-py, solo como referencia externa) con pares aleatorios."""
    try:
        from kyber_py.ml_kem.default_parameters import ML_KEM_512

        anillo_ref = ML_KEM_512.R
    except ImportError:  # kyber-py es opcional: sin él solo comparamos entre nosotros
        anillo_ref = None
    rnd = random.Random(semilla)
    iguales = iguales_ref = 0
    for _ in range(pares):
        f = [rnd.randrange(zq.Q) for _ in range(256)]
        g = [rnd.randrange(zq.Q) for _ in range(256)]
        nuestro = ntt.mul_ntt(f, g)
        iguales += nuestro == poly.mul_ingenua(f, g)
        if anillo_ref is not None:
            iguales_ref += nuestro == list((anillo_ref(f) * anillo_ref(g)).coeffs)
        if progreso:
            progreso()
    return {"pares": pares, "ntt_igual_ingenua": iguales,
            "ntt_igual_kyber_py": iguales_ref if anillo_ref is not None else None}


def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.panel import Panel
    from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn
    from rich.table import Table

    consola = Console()
    q = zq.Q

    # 1) Z_q: el reloj de 3329 posiciones.
    t = Table(title="Z_q con q = 3329 (aritmética de reloj)", title_style="bold #5FB4E0",
              border_style="#12344F", show_header=True)
    t.add_column("Operación")
    t.add_column("Resultado", justify="right")
    t.add_column("Por qué", style="dim")
    t.add_row("3000 + 500", str(zq.suma(3000, 500)), "3500 se pasa de 3329: damos la vuelta")
    t.add_row("5 − 10", str(zq.resta(5, 10)), "los negativos también dan la vuelta")
    t.add_row("centrado(3328)", str(zq.centrado(3328)), "3328 es en realidad −1 (ruido pequeño)")
    t.add_row("17⁻¹", str(zq.inverso(17)), f"17 · {zq.inverso(17)} = {17 * zq.inverso(17)} ≡ 1")
    t.add_row("barrett(3328 · 3328)", str(zq.barrett(3328 * 3328)), "mod q sin dividir (mult. + desplaz.)")
    consola.print(t)

    # 2) R_q: la regla X^256 = −1.
    x255, x1 = poly.monomio(255), poly.monomio(1)
    prod = ntt.mul_ntt(x255, x1)
    consola.print(Panel(
        f"X²⁵⁵ · X = X²⁵⁶ = −1  →  coeficiente 0 = {prod[0]} (= −1 mod q), resto a cero: "
        f"{all(c == 0 for c in prod[1:])}",
        title="R_q = Z_q[X]/(X²⁵⁶ + 1): anillo negacíclico", border_style="#12344F"))

    # 3) Tablas de la NTT (FIPS 203, Apéndice A).
    n_mariposas = sum(1 for _ in ntt.mariposas())
    consola.print(Panel(
        f"ζ = 17 (17¹²⁸ ≡ {pow(17, 128, q)} = −1)\n"
        f"ζ^BitRev7(i), i = 0..7:      {list(ntt.ZETAS[:8])}\n"
        f"ζ^(2·BitRev7(i)+1), i = 0..7: {list(ntt.GAMMAS[:8])}\n"
        f"Estructura: 7 capas · {n_mariposas} mariposas · 128 multiplicaciones base",
        title="NTT de ML-KEM", border_style="#12344F"))

    # 4) Verificación: NTT == ingenua (== kyber-py) con pares aleatorios.
    pares = 100 if rapido else 1000
    t0 = time.perf_counter()
    with Progress(TextColumn("[#5FB4E0]Verificando NTT == ingenua"), BarColumn(), MofNCompleteColumn(),
                  TimeElapsedColumn(), console=consola, transient=True) as barra:
        tarea = barra.add_task("", total=pares)
        verif = verificar(pares, progreso=lambda: barra.advance(tarea))
    verif["segundos"] = time.perf_counter() - t0
    ok = verif["ntt_igual_ingenua"] == pares and verif["ntt_igual_kyber_py"] in (pares, None)
    ref = (f" · igual a kyber-py en {verif['ntt_igual_kyber_py']}/{pares}"
           if verif["ntt_igual_kyber_py"] is not None else "")
    consola.print(f"{'[green]✓' if ok else '[red]✗'}[/] NTT == ingenua en "
                  f"{verif['ntt_igual_ingenua']}/{pares} pares aleatorios{ref}")

    # 5) Benchmark.
    tamanos = bench.TAMANOS[:-2] if rapido else bench.TAMANOS
    presupuesto = 0.05 if rapido else 0.3
    t0 = time.perf_counter()
    with consola.status("[#5FB4E0]Midiendo ingenua vs NTT para n = 16 … 2048"):
        filas = bench.crecimiento(tamanos, presupuesto)
        caso = bench.caso_mlkem(presupuesto)
    dur_bench = time.perf_counter() - t0

    tb = Table(title="Benchmark (Python puro, mediana)", title_style="bold #5FB4E0", border_style="#12344F")
    for col in ("n", "ingenua", "NTT", "veces más rápida", "mults ingenua", "mults NTT"):
        tb.add_column(col, justify="right")
    for f in filas:
        tb.add_row(str(f["n"]), f"{es(f['t_ingenua_ms'])} ms", f"{es(f['t_ntt_ms'])} ms",
                   f"×{es(f['t_ingenua_ms'] / f['t_ntt_ms'], 1)}", es(f["mults_ingenua"], 0), es(f["mults_ntt"], 0))
    consola.print(tb)
    consola.print(
        f"ML-KEM (n = 256, q = 3329, NTT de FIPS 203): ingenua {es(caso['t_ingenua_ms'])} ms · "
        f"con NTT {es(caso['t_mul_ntt_ms'])} ms ([bold]×{es(caso['aceleracion'], 1)}[/]) · "
        f"una NTT sola {es(caso['t_ntt_ms'], 3)} ms · multiplicaciones {es(caso['mults_ingenua'], 0)} vs "
        f"{es(caso['mults_ntt'], 0)}")
    consola.print(f"[dim]Benchmark: {es(dur_bench, 1)} s reales. Python puro: sirve para comparar formas, "
                  "no velocidades absolutas.[/]")

    # 6) LWE de juguete: por qué el ruido lo cambia todo (números reales, q = 97).
    from cryptoserac.math import lwe

    j = lwe.lwe_juguete()
    lwe_ok = j.gauss_sin_ruido == list(j.s) and j.gauss_con_ruido != list(j.s)
    consola.print(Panel(
        f"secreto s = {list(j.s)} · ruido e = {j.e}\n"
        f"Gauss con b = A·s      → s = {j.gauss_sin_ruido}  [green]recuperado[/]\n"
        f"Gauss con b = A·s + e  → s = {j.gauss_con_ruido}  [red]basura[/]\n"
        f"Retícula 2D: base buena → {lwe.babai(lwe.OBJETIVO, lwe.BASE_BUENA)} (el más cercano) · "
        f"base mala → {lwe.babai(lwe.OBJETIVO, lwe.base_mala())}",
        title=f"LWE de juguete (q = {lwe.Q_JUGUETE})", border_style="#12344F"))

    # 7) Guardamos datos reales para el vídeo y el dashboard.
    ASSETS = assets()
    datos = {
        "modo": "rapido" if rapido else "completo",
        "python": platform.python_version(),
        "verificacion": verif,
        "crecimiento": filas,
        "mlkem": caso,
        "duracion_benchmark_s": dur_bench,
        "q_generico": bench.Q_GENERICO,
        "lwe": {"q": lwe.Q_JUGUETE, "s": list(j.s), "e": j.e, "gauss_sin_ruido": j.gauss_sin_ruido,
                "gauss_con_ruido": j.gauss_con_ruido, "ok": lwe_ok},
    }
    (ASSETS / "fase2.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    from cryptoserac.math.graficas import GraficaCrecimiento

    g = GraficaCrecimiento(filas, tam_px=(1280, 780))
    g.guardar(ASSETS / "fase2_benchmark.png")
    g.cerrar()
    lwe.imagen(ASSETS / "fase2_lwe.png")
    mariposas_png_gif(ASSETS)
    consola.print("[green]✓[/] demo/assets/: fase2.json, fase2_benchmark.png, fase2_lwe.png, "
                  "fase2_mariposas.png y .gif")
    return 0 if ok and lwe_ok else 1


def mariposas_png_gif(carpeta) -> None:
    """La NTT de 16 puntos (mod 97) de la animación: completa en PNG y paso a paso en un GIF ligero para el README."""
    from PIL import Image

    from demo.scenes.fase_2 import Mariposas

    mar = Mariposas()
    total = len(mar.lista)
    mar.dibujar(total).save(carpeta / "fase2_mariposas.png", optimize=True)
    ancho = 720  # GIF para el README: ligero antes que grande
    fotos = []
    for k in range(total + 1):
        img = mar.dibujar(k)
        img = img.resize((ancho, round(img.height * ancho / img.width)), Image.LANCZOS)
        fotos.append(img.convert("P", palette=Image.ADAPTIVE, colors=24))
    # Cada mariposa 0,2 s y una pausa al final para leer el resultado.
    duraciones = [200] * total + [2500]
    fotos[0].save(carpeta / "fase2_mariposas.gif", save_all=True, append_images=fotos[1:], duration=duraciones,
                  loop=0, optimize=True)
