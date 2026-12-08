"""Fase 5 · Ataque de canal lateral por tiempo (estilo KyberSlash): demo en terminal.

1. Compila la víctima (gcc -O2) y comprueba en el ensamblador que hay `div`.
2. Apunta las condiciones de medida (governor, turbo) y localiza los núcleos P y E.
3. Comprueba que las cuatro versiones calculan EXACTAMENTE lo mismo que FIPS 203.
4. Huella: ticks según los bits del dividendo (un coeficiente por llamada), en P y E.
5. TVLA (test t de Welch) con la víctima completa: versiones × núcleos.
6. Ataque: recupera los 256 coeficientes del secreto (oráculo reducido) y lo
   repite contra la versión corregida, contra el núcleo P y contra la víctima completa.
7. Guarda las medidas comprimidas (.npz, con tope de tamaño) y un resumen JSON.
"""

from __future__ import annotations

import json
import os
import platform
import time

import numpy as np

from cryptoserac.rutas import assets
from cryptoserac.sidechannel import ataque, graficas, tvla
from cryptoserac.sidechannel import victima as vic

LIMITE_NPZ = 50 * 1024**2  # las medidas guardadas no deben pasar de 50 MB


def huella(victima: vic.Victima, variante: int, reps: int, semilla: int = 0) -> tuple[list[int], list[float]]:
    """Ticks típicos (mediana) de UN coeficiente según los bits de su dividendo."""
    P = ataque.perfil(victima, variante, reps, semilla, modo="reducido")
    bits = ataque.bits_dividendo(variante)
    ks = sorted(set(bits.tolist()))
    return ks, [float(np.median(P[bits == k])) for k in ks]


def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.table import Table

    from cryptoserac.mlkem.auxiliares import compress
    from scripts import modo_medicion

    consola = Console()
    A = assets()
    todo_ok = True

    # ------------------------------------------------------------------ 1) compilar
    consola.rule("[bold #5FB4E0]1 · La víctima en C")
    try:
        victima = vic.Victima()
    except vic.SinCompilador as e:
        consola.print(f"[red]✗ {e}[/]")
        return 1
    divs = vic.instrucciones_division()
    consola.print(f"Compilada con [bold]{vic.version_compilador()}[/] ({' '.join(vic.FLAGS)}) · "
                  "divisiones en el ensamblador: " + (", ".join(f"{f}: {n}" for f, n in divs.items()) or "ninguna"))

    # ------------------------------------------------------------------ 2) entorno
    cpu_p, cpu_e = vic.cpu_p(), vic.cpu_e()
    estado = modo_medicion.estado()
    listo = modo_medicion.preparado(estado)
    consola.print(f"Núcleo P: CPU {cpu_p} · núcleo E: CPU {cpu_e} · governor {', '.join(estado['governors'])} · "
                  f"turbo {'apagado' if estado['no_turbo'] == '1' else 'activo'} · "
                  + ("[green]modo medición ✓[/]" if listo else "[yellow]⚠ sin modo medición (más ruido)[/]"))
    if cpu_e is None or cpu_p is None:
        consola.print("[yellow]Esta CPU no es híbrida: usaremos la misma CPU para todo.[/]")
        cpu_e = cpu_p = max(os.sched_getaffinity(0))
    afinidad_antes = os.sched_getaffinity(0)

    try:
        # -------------------------------------------------------------- 3) mismas salidas
        iguales = all(victima.coef(w, vic.D1_DIV) == victima.coef(w, vic.D1_FIJA) == compress(w, 1)
                      and victima.coef(w, vic.D10_DIV) == victima.coef(w, vic.D10_FIJA) == compress(w, 10)
                      for w in range(vic.Q))
        todo_ok &= iguales
        consola.print(f"{'[green]✓' if iguales else '[red]✗'}[/] Las cuatro versiones dan exactamente Compress_1 y "
                      "Compress_10 de FIPS 203 (los 3329 valores de w): solo puede cambiar el TIEMPO.")

        # -------------------------------------------------------------- 4) huella
        consola.rule("[bold #5FB4E0]2 · La huella de la división (un coeficiente por llamada)")
        reps_h = 20 if rapido else 80
        huellas = {}
        for nombre, cpu, var in ((graficas.E_DIV, cpu_e, vic.D10_DIV), (graficas.E_FIJA, cpu_e, vic.D10_FIJA),
                                 (graficas.P_DIV, cpu_p, vic.D10_DIV)):
            vic.fijar_cpu(cpu)
            huellas[nombre] = huella(victima, var, reps_h)
            bits, ticks = huellas[nombre]
            consola.print(f"  {nombre:<22} " + " ".join(f"{t - ticks[0]:+3.0f}" for t in ticks)
                          + f"   [dim](ticks extra para {bits[0]}..{bits[-1]} bits de dividendo)[/]")

        # -------------------------------------------------------------- 5) TVLA
        consola.rule("[bold #5FB4E0]3 · ¿Hay fuga? Test t de Welch con la víctima completa (256 coeficientes)")
        secreto = vic.secreto_aleatorio(eta=2, semilla=2026)
        victima.fijar_secreto(secreto)
        n_tvla = 30_000 if rapido else 300_000
        casos_tvla = [(graficas.E_DIV, cpu_e, vic.D10_DIV), (graficas.E_FIJA, cpu_e, vic.D10_FIJA),
                      (graficas.P_DIV, cpu_p, vic.D10_DIV), ("núcleo E · d=1 div", cpu_e, vic.D1_DIV),
                      ("núcleo E · d=1 corregida", cpu_e, vic.D1_FIJA), ("núcleo P · corregida", cpu_p, vic.D10_FIJA)]
        tvlas: dict[str, dict] = {}
        tabla = Table(border_style="#12344F")
        for col in ("núcleo · versión", "medidas", "media fija", "media aleatoria", "|t|", "¿fuga?"):
            tabla.add_column(col, justify="left" if col.startswith("núcleo") else "right")
        t0 = time.perf_counter()
        for k, (nombre, cpu, var) in enumerate(casos_tvla):
            vic.fijar_cpu(cpu)
            r = tvla.tvla(victima, var, n=n_tvla, semilla=10 + k)
            tvlas[nombre] = r
            tabla.add_row(f"{nombre}  [dim]({vic.CORTOS[var]})[/]", f"{r['n_validas']:,}".replace(",", "."),
                          f"{r['media_fija']:.1f}", f"{r['media_aleatoria']:.1f}", f"{abs(r['t']):.1f}",
                          "[red]SÍ[/]" if r["fuga"] else "[green]no[/]")
        t_tvla = time.perf_counter() - t0
        consola.print(tabla)
        todo_ok &= tvlas[graficas.E_DIV]["fuga"] and not tvlas[graficas.E_FIJA]["fuga"]

        # -------------------------------------------------------------- 6) ataque
        consola.rule("[bold #5FB4E0]4 · Ataque: recuperar la clave secreta con el cronómetro")
        # Las repeticiones NO se recortan en modo rápido: el ataque tarda décimas de segundo y, sin el modo
        # medición (turbo activo), con pocas repeticiones el ruido tapa la señal (vimos 58 % en vez de 100 %).
        reps_perfil, reps_ataque = 60, 150
        if rapido:
            # Calentamiento: en modo rápido el TVLA dura poco y el núcleo E aún está subiendo de frecuencia.
            # rdtsc cuenta a frecuencia fija, así que si la CPU acelera entre el perfil y el ataque, la
            # plantilla ya no encaja. 2 s de trabajo continuo la estabilizan (medido: 18/64 en frío, ~60/64 así).
            vic.fijar_cpu(cpu_e)
            t_cal = time.perf_counter()
            while time.perf_counter() - t_cal < 2.0:
                tvla.tvla(victima, vic.D10_DIV, n=5_000)
            victima.fijar_secreto(secreto)
        coef = np.arange(64) if rapido else None
        casos_ataque = [(graficas.E_DIV, cpu_e, vic.D10_DIV, "reducido"),
                        (graficas.E_FIJA, cpu_e, vic.D10_FIJA, "reducido"),
                        (graficas.P_DIV, cpu_p, vic.D10_DIV, "reducido"),
                        (graficas.E_DIV + " (víctima completa)", cpu_e, vic.D10_DIV, "completo")]
        ataques: dict[str, dict] = {}
        tabla = Table(border_style="#12344F")
        for col in ("objetivo", "coeficientes acertados", "medidas", "tiempo"):
            tabla.add_column(col)
        for nombre, cpu, var, modo in casos_ataque:
            vic.fijar_cpu(cpu)
            r = ataque.experimento(victima, var, secreto, eta=2, reps_perfil=reps_perfil, reps_ataque=reps_ataque,
                                   semilla=40, modo=modo, coeficientes=coef)
            ataques[nombre] = r
            pct = 100 * r["aciertos"] / r["total"]
            color = "red" if pct > 90 else "green" if pct < 60 else "yellow"
            tabla.add_row(nombre, f"[{color}]{r['aciertos']}/{r['total']} ({pct:.0f} %)[/]",
                          f"{r['medidas'] + r['medidas_perfil']:,}".replace(",", "."),
                          f"{r['t_perfil'] + r['t_ataque']:.1f} s")
        consola.print(tabla)
        azar = 100 * ataques[graficas.E_DIV]["referencia_azar"]
        consola.print(f"[dim]Referencia: decir siempre «0» acierta el {azar:.0f} % (es el valor más probable con "
                      "η = 2). Rojo = clave robada; verde = el ataque fracasa.[/]")
        principal = ataques[graficas.E_DIV]
        # Éxito del ataque: > 95 % en modo medición. Sin él (turbo y governor normales) hay más ruido y pedimos
        # > 85 %, que sigue estando muy lejos del 36 % que se acierta al azar.
        todo_ok &= principal["aciertos"] / principal["total"] > (0.95 if listo else 0.85)
        todo_ok &= ataques[graficas.E_FIJA]["aciertos"] / ataques[graficas.E_FIJA]["total"] < 0.6
    finally:
        os.sched_setaffinity(0, afinidad_antes)  # devolvemos el proceso a todas sus CPUs

    # ------------------------------------------------------------------ 7) guardar
    def clave(n: str) -> str:
        return "".join(ch if ch.isalnum() else "_" for ch in n)

    guardar = {"secreto": secreto}
    for n, r in tvlas.items():
        for campo in ("ciclos", "es_fija", "curva_n", "curva_t"):
            guardar[f"tvla_{clave(n)}_{campo}"] = r[campo]
    for n, r in ataques.items():
        guardar[f"ataque_{clave(n)}_estimado"] = r["estimado"].astype(np.int8)
        guardar[f"ataque_{clave(n)}_perfil"] = r["perfil"].astype(np.float32)
    npz = A / "fase5_mediciones.npz"
    np.savez_compressed(npz, **guardar)
    if npz.stat().st_size > LIMITE_NPZ:  # tope: si nos pasamos, guardamos sin las medidas crudas
        np.savez_compressed(npz, **{k: x for k, x in guardar.items() if not k.endswith(("_ciclos", "_es_fija"))})

    principales = {n: tvlas[n] for n in (graficas.E_DIV, graficas.E_FIJA, graficas.P_DIV)}
    g = graficas.GraficaT(principales)
    g.guardar(A / "fase5_tvla.png")
    g.cerrar()
    graficas.figura_histogramas(principales).save(A / "fase5_histogramas.png")
    graficas.figura_huella(huellas).save(A / "fase5_huella.png")

    resumen = {
        "modo": "rapido" if rapido else "completo", "python": platform.python_version(),
        "compilador": vic.version_compilador(), "flags": vic.FLAGS, "divisiones_asm": divs,
        "cpu_p": cpu_p, "cpu_e": cpu_e, "estado_cpu": estado, "modo_medicion": listo, "salidas_iguales": iguales,
        "huellas": {n: {"bits": b_, "ticks": t_} for n, (b_, t_) in huellas.items()}, "segundos_tvla": t_tvla,
        "tvla": {n: {"t": float(r["t"]), "fuga": bool(r["fuga"]), "n": r["n_validas"],
                     "media_fija": r["media_fija"], "media_aleatoria": r["media_aleatoria"],
                     "curva_n": np.asarray(r["curva_n"]).tolist(), "curva_t": np.asarray(r["curva_t"]).tolist()}
                 for n, r in tvlas.items()},
        "ataque": {n: {"aciertos": r["aciertos"], "total": r["total"], "modo": r["modo"], "medidas": r["medidas"],
                       "medidas_perfil": r["medidas_perfil"], "t_perfil": r["t_perfil"], "t_ataque": r["t_ataque"],
                       "c": r["c"], "consultas": r["consultas"], "referencia_azar": r["referencia_azar"],
                       "estimado": r["estimado"].astype(int).tolist(),
                       "acierto_por_coef": r["acierto_por_coef"].astype(int).tolist()} for n, r in ataques.items()},
        "secreto": secreto.astype(int).tolist(), "npz_bytes": npz.stat().st_size,
    }
    (A / "fase5.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    consola.print(f"[green]✓[/] Medidas en demo/assets/fase5_mediciones.npz ({npz.stat().st_size / 1e6:.1f} MB) "
                  "y gráficas fase5_tvla.png, fase5_histogramas.png y fase5_huella.png")
    imagenes_v2(A)
    if not listo:
        consola.print("[yellow]Consejo:[/] python scripts/modo_medicion.py te da los comandos para medir "
                      "con menos ruido.")
    return 0 if todo_ok else 1


def imagenes_v2(A) -> None:
    """Imágenes nuevas de la v2: la clave revelada y la comparativa de modos de CPU.

    Comparativa: fase5.json (la medida "buena") frente a la otra condición guardada. Si fase5.json se midió en
    modo medición, la otra es fase5_sin_modo.json; si no, se guarda ESTA medida como fase5_sin_modo.json.
    Así una ejecución sin preparar la CPU nunca pisa la medida buena de la comparativa.
    """
    from PIL import Image

    from cryptoserac import branding as b
    from demo.scenes.fase_5 import ParteClave

    d = json.loads((A / "fase5.json").read_text(encoding="utf-8"))
    if not d["modo_medicion"]:
        (A / "fase5_sin_modo.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    objetivo = "núcleo E · div"
    if objetivo in d["ataque"]:
        clave = ParteClave(d, objetivo, f"Clave secreta recuperada con el cronómetro ({objetivo})",
                           "oráculo reducido: un coeficiente por consulta · verde = acierto")
        img = clave.dibujar(clave.n)
        lienzo = Image.new("RGB", (img.width + 80, img.height + 80), b.ABISMO)
        lienzo.paste(img, (40, 40))
        lienzo.save(A / "fase5_clave.png", optimize=True)
    normal = A / "fase5_sin_modo.json"
    if d["modo_medicion"] and normal.exists():
        dn = json.loads(normal.read_text(encoding="utf-8"))
        graficas.figura_modos({n: r["t"] for n, r in d["tvla"].items()},
                              {n: r["t"] for n, r in dn["tvla"].items()}).save(A / "fase5_modos.png")
