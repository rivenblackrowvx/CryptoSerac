"""Fase 4 · Por qué hay que migrar: demo en terminal.

1. RSA débil: generamos claves de 48 a 112 bits (120 y 128 con --largo) y las
   rompemos factorizando con Pollard rho. Desciframos el mensaje.
2. Shor de juguete: factorizamos 15 y 21 en el simulador cuántico de Qiskit.
3. AES-ECB: el "pingüino" con nuestra imagen.
4. Reutilización de nonce en AES-GCM: recuperamos un mensaje secreto.

Guarda datos e imágenes REALES en demo/assets/ para el clip y el dashboard.
"""

from __future__ import annotations

import json
import multiprocessing as mp
import platform
import time

from cryptoserac.classic_attacks import ecb, ecc_juguete, graficas, nonce, rsa_debil, shor
from cryptoserac.rutas import assets

TAMANOS_RAPIDO = [(48, 3), (56, 3), (64, 3), (72, 2), (80, 2), (88, 1)]
TAMANOS_NORMAL = [(48, 5), (56, 5), (64, 5), (72, 5), (80, 5), (88, 3), (96, 3), (104, 2), (112, 1)]
CASOS_SHOR = ((15, 7), (21, 2))


def _corto(h: str, n: int = 10) -> str:
    h = h.removeprefix("0x")
    return h if len(h) <= 2 * n else f"{h[:n]}…{h[-4:]}"


def _cargar_largo() -> dict | None:
    ruta = assets() / rsa_debil.FICHERO_LARGO
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def ejecutar(rapido: bool = False, largo: bool = False) -> int:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    consola = Console()
    todo_ok = True
    procesos = mp.cpu_count()
    A = assets()

    # ------------------------------------------------------------------ 1) RSA débil
    tamanos = TAMANOS_RAPIDO if rapido else TAMANOS_NORMAL
    consola.rule("[bold #5FB4E0]1 · RSA de juguete contra Pollard rho")
    consola.print(f"[dim]Carrera de {procesos} caminatas en paralelo por cada n; gana la primera que encuentra "
                  f"un factor. Tamaños: {tamanos[0][0]}-{tamanos[-1][0]} bits.[/]")
    tabla = Table(border_style="#12344F")
    for col, just in (("bits", "right"), ("n", "left"), ("p", "left"), ("tiempo", "right"), ("mensaje", "left")):
        tabla.add_column(col, justify=just)

    def mostrar(r: dict) -> None:
        ok = r["correcto"] and r["d_correcta"] and r["descifrado"] == rsa_debil.MENSAJE.decode()
        consola.print(f"  {'[green]✓' if ok else '[red]✗'}[/] RSA-{r['bits']:<3} n = {_corto(r['n'])}  "
                      f"p = {_corto(r['p'], 6)}  en {graficas.fmt_duracion(r['segundos']):>8}  "
                      f"→ descifrado: {r['descifrado']!r}", highlight=False)

    t0 = time.perf_counter()
    resultados = rsa_debil.experimento(tamanos, procesos, al_terminar=mostrar)
    if largo:
        consola.print(f"[yellow]Reto largo: 120 y 128 bits. Puede tardar 20-40 minutos con {procesos} procesos…[/]")
        rsa_debil.reto_largo(procesos=procesos, avisar=lambda m: consola.print(f"  [green]{m}[/]"))
    datos_largo = None if rapido else _cargar_largo()
    if datos_largo:
        for r in datos_largo["resultados"]:
            if not largo:
                consola.print(f"  [dim](guardado)[/] RSA-{r['bits']} roto en {graficas.fmt_duracion(r['segundos'])} "
                              f"→ {r['descifrado']!r}  [dim]· repetir con --largo[/]", highlight=False)
        resultados += datos_largo["resultados"]
    dur_rsa = time.perf_counter() - t0
    todo_ok &= all(r["correcto"] and r["d_correcta"] for r in resultados)
    fit = graficas.ajuste(resultados)
    consola.print(Panel(
        f"Tendencia medida: cada 8 bits más, el tiempo se multiplica por [bold]×{fit['por_8_bits']:.1f}[/] "
        f"(la teoría de rho dice ×4, porque el coste es ~2^(bits/4)).\n"
        f"Extrapolando a RSA-2048 con este método: ~10^{fit['log10_anos_2048']:.0f} años. "
        "Con el mejor algoritmo clásico (GNFS) sigue siendo inalcanzable… [bold]salvo para Shor.[/]",
        border_style="#12344F"))

    # ------------------------------------------------------------------ 1b) ECC de juguete (nuevo en v2)
    consola.rule("[bold #5FB4E0]1b · ECC de juguete contra baby-step giant-step")
    consola.print("[dim]Q = k·P en curvas aleatorias de 16 a 40 bits. BSGS escribe k = i·m + j con m ≈ √n: "
                  "coste ~√n → una curva de b bits da ~b/2 bits de seguridad.[/]")
    tam_ecc = ecc_juguete.TAMANOS_RAPIDO if rapido else ecc_juguete.TAMANOS_NORMAL
    with consola.status("[#5FB4E0]Rompiendo curvas de juguete…"):
        ecc_res = ecc_juguete.experimento(tam_ecc)
    ecc_fit = ecc_juguete.ajuste(ecc_res)
    for bits, seg in ecc_fit["medianas"].items():
        ok = all(r["ok"] for r in ecc_res if r["bits"] == bits)
        consola.print(f"  {'[green]✓' if ok else '[red]✗'}[/] curva de {bits} bits: clave privada recuperada en "
                      f"{graficas.fmt_duracion(seg)} (mediana)", highlight=False)
    todo_ok &= all(r["ok"] for r in ecc_res)
    consola.print(Panel(
        f"Extrapolando la ley √n con este Python: P-256 → ~10^{ecc_fit['log10_anos_p256']:.0f} años · "
        f"P-384 → ~10^{ecc_fit['log10_anos_p384']:.0f} años.\n"
        "Por eso P-256 da 128 bits de seguridad clásica y P-384, 192. [bold]Contra Shor, ninguna de las dos.[/]",
        border_style="#12344F"))

    # ------------------------------------------------------------------ 2) Shor
    consola.rule("[bold #5FB4E0]2 · Algoritmo de Shor en un simulador cuántico (Qiskit Aer)")
    shor_res = []
    for N, a in CASOS_SHOR:
        with consola.status(f"[#5FB4E0]Simulando el circuito de Shor para N = {N}…"):
            r = shor.ejecutar(N, a)
        shor_res.append(r)
        ok = r["factores"] is not None and r["factores"][0] * r["factores"][1] == N
        todo_ok &= ok
        picos = sorted(r["cuentas"].items(), key=lambda kv: -kv[1])[:6]
        consola.print(
            f"  {'[green]✓' if ok else '[red]✗'}[/] N = {N}, a = {a}: {r['qubits']} qúbits "
            f"({r['n_conteo']} de conteo + {r['n_trabajo']} de trabajo), {r['shots']} disparos en "
            f"{r['segundos']:.1f} s\n"
            f"     picos medidos: {', '.join(str(m) for m, _ in picos)} (de {2 ** r['n_conteo']})  →  "
            f"periodo r = {r['r']}  →  [bold]{N} = {r['factores'][0]} × {r['factores'][1]}[/]", highlight=False)

    # ------------------------------------------------------------------ 3) ECB
    consola.rule("[bold #5FB4E0]3 · AES-ECB: el «pingüino» con nuestra imagen")
    e = ecb.demo()
    for clave in ("original", "ecb", "gcm"):
        e[clave].save(A / f"fase4_ecb_{clave}.png")
    todo_ok &= e["repetidos_ecb"] > 0.5 and e["repetidos_gcm"] < 0.01
    consola.print(f"  Bloques de 16 bytes repetidos: original {e['repetidos_original']:.0%} · "
                  f"[red]AES-ECB {e['repetidos_ecb']:.0%}[/] · [green]AES-GCM {e['repetidos_gcm']:.0%}[/] "
                  f"(de {e['bloques']:,} bloques)".replace(",", "."))
    consola.print("  [dim]¿ECB igual que el original? Sí, y es la fuga: ECB es determinista (mismo bloque en claro, "
                  "mismo bloque cifrado), así que conserva exactamente qué bloques se repiten. GCM no.[/]")
    consola.print("  [dim]Imágenes: demo/assets/fase4_ecb_original.png, fase4_ecb_ecb.png y fase4_ecb_gcm.png[/]")

    # ------------------------------------------------------------------ 4) Nonce
    consola.rule("[bold #5FB4E0]4 · AES-GCM con el mismo nonce dos veces")
    nz = nonce.demo()
    todo_ok &= nz["ok"]
    consola.print(f"  C1       = {nz['c1'][:24].hex()}…\n"
                  f"  C2       = {nz['c2'][:24].hex()}…\n"
                  f"  C1 ⊕ C2  = {nz['xor_c'][:24].hex()}…  [dim](= P1 ⊕ P2: ¡el keystream se ha anulado!)[/]\n"
                  f"  P1 (conocido) = {nz['p1'].decode()!r}\n"
                  f"  [bold]P2 recuperado = {nz['recuperado'].decode()!r}[/] "
                  f"{'[green]✓[/]' if nz['ok'] else '[red]✗[/]'}", highlight=False)

    # ------------------------------------------------------------------ Guardar
    g = graficas.GraficaRSA(resultados, procesos=procesos)
    g.guardar(A / "fase4_rsa.png")
    g.cerrar()
    graficas.figura_shor(shor_res[1], (1000, 600)).save(A / "fase4_shor21.png")
    datos = {
        "modo": "rapido" if rapido else ("largo" if largo else "completo"), "python": platform.python_version(),
        "procesos": procesos, "rsa": resultados, "rsa_segundos_totales": dur_rsa, "ajuste": fit,
        "shor": [{**r, "cuentas": {str(k): v for k, v in r["cuentas"].items()}} for r in shor_res],
        "ecb": {k: v for k, v in e.items() if k.startswith(("repetidos", "bloques"))},
        "nonce": {k: v.hex() if isinstance(v, bytes) else v for k, v in nz.items()},
        "ecc": ecc_res, "ecc_ajuste": {**ecc_fit, "medianas": {str(k): v for k, v in ecc_fit["medianas"].items()}},
    }
    (A / "fase4.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    graficas.grafica_ecc(ecc_res, ecc_fit, A / "fase4_ecc.png")
    from cryptoserac.classic_attacks import collage
    from demo.scenes.fase_4 import ParteNonce

    # Viñeta del nonce = último fotograma de esa parte del clip (mismo dibujo, sin duplicar código).
    collage.construir(A, ParteNonce(datos).dibujar(3.0), A / "fase4_collage.png")
    consola.print("[green]✓[/] Datos e imágenes en demo/assets/ (fase4.json, fase4_rsa.png, fase4_ecc.png, "
                  "fase4_shor21.png, fase4_ecb_*.png y fase4_collage.png)")
    return 0 if todo_ok else 1
