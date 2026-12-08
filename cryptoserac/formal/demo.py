"""Fase 7 · Verificación formal con ProVerif: demo en terminal.

Ejecuta los nueve escenarios del handshake v2, enseña una tabla verde/roja comparando lo que dice ProVerif
con lo esperado y traduce las dos trazas de ataque que encuentra:
  - sin_firma:        el cliente no comprueba la firma → hombre en medio sin romper nada.
  - solo_ecdsa_qday:  el cliente solo mira ECDSA y el atacante tiene Shor → falsifica la firma.
Guarda la salida bruta de ProVerif, un JSON y las imágenes (tabla y diagramas de las trazas).
"""

from __future__ import annotations

import json
import re

from cryptoserac.formal import runner as R
from cryptoserac.rutas import assets

ATAQUES = ("sin_firma", "solo_ecdsa_qday")


def pasos_traza(traza: list[str]) -> list[dict]:
    """La traza de ProVerif como flechas de un diagrama de secuencia (de, a, texto, detalle).

    Se construye leyendo la traza de verdad: si ProVerif cambiara el ataque, el diagrama cambiaría con él.
    """
    pasos = []
    for ln in traza:
        if ln.startswith("out(c, (~M_2,~M_3,~M_4,~M_5))"):
            perfil = re.search(r"~M_2 = (\w+)", ln)
            pasos.append({"de": "cliente", "a": "atacante", "texto": "ClientHello: perfil "
                          + (perfil.group(1)[1:] if perfil else "?") + ", g^x, pk de ML-KEM",
                          "detalle": "el atacante lo intercepta; el servidor de verdad no lo recibe"})
        elif ln.startswith("in(c, (a_1,g,kem_ct_de"):
            falsifica = "shor_ecdsa" in ln
            pasos.append({"de": "atacante", "a": "cliente", "texto": "ServerHello falso: g^1 y un ct de ML-KEM suyo",
                          "detalle": ("firma ECDSA falsificada con la clave que le da Shor; la ML-DSA es basura"
                                      if falsifica else "las firmas son basura: el cliente no las comprueba"),
                          "falsifica_ecdsa": falsifica})
        elif ln.startswith("out(c, ~M_6) with ~M_6 = cifrar(secretoC"):
            pasos.append({"de": "cliente", "a": "atacante", "texto": "AES-GCM(secretoC) con la clave derivada",
                          "detalle": "el cliente cree que habla con el servidor"})
        elif ln.startswith("The attacker has the message") and "secretoC" in ln:
            pasos.append({"de": "atacante", "a": "atacante", "texto": "rehace la clave y lee secretoC",
                          "detalle": "eligió él los dos secretos (el de la curva y el de ML-KEM)"})
    return pasos


def resumir_traza(traza: list[str]) -> list[str]:
    """Los mismos pasos, en frases numeradas (terminal, JSON y dashboard)."""
    return [f"{k}. {p['texto'][0].upper()}{p['texto'][1:]}: {p['detalle']}." for k, p in
            enumerate(pasos_traza(traza), 1)]


def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    consola = Console()
    pv = R.binario()
    if pv is None:
        consola.print("[red]✗ No encuentro ProVerif.[/] Instálalo con: python scripts/instalar_proverif.py")
        return 1
    consola.print(f"[dim]ProVerif: {pv.relative_to(R.RAIZ) if R.RAIZ in pv.parents else pv}[/]")
    A = assets()
    salidas = A / "fase7_salidas"
    salidas.mkdir(exist_ok=True)
    for viejo in salidas.glob("*.txt"):            # escenarios que ya no existen no deben quedarse
        if viejo.stem not in {e.nombre for e in R.ESCENARIOS}:
            viejo.unlink()

    tabla = Table(title="Verificación formal del handshake v2 (modelo Dolev-Yao)", title_style="bold #5FB4E0",
                  border_style="#12344F")
    for col in ("escenario", "propiedad", "esperado", "ProVerif", "¿como esperábamos?"):
        tabla.add_column(col)
    resultados, todo_ok = [], True
    for esc in R.ESCENARIOS:
        r = R.verificar(esc)
        (salidas / f"{esc.nombre}.txt").write_text(r["salida"], encoding="utf-8")
        for k, f in enumerate(r["filas"]):
            valor = "[green]se cumple[/]" if f["cumple"] else "[red]FALLA (ataque)[/]"
            tabla.add_row(esc.titulo if k == 0 else "", f["propiedad"], "se cumple" if f["esperado"] else "ataque",
                          valor, "[green]✓[/]" if f["como_esperabamos"] else "[red]✗[/]")
            todo_ok &= f["como_esperabamos"]
        todo_ok &= len(r["filas"]) == len(esc.esperado)
        resultados.append({k: v for k, v in r.items() if k != "salida"})
    consola.print(tabla)

    trazas = {}
    for nombre in ATAQUES:
        r = next(x for x in resultados if x["escenario"] == nombre)
        traza = r["filas"][0]["traza"]
        trazas[nombre] = {"titulo": r["titulo"], "traza": traza, "pasos": pasos_traza(traza),
                          "explicada": resumir_traza(traza)}
        todo_ok &= len(trazas[nombre]["pasos"]) == 4
        consola.print(Panel("\n".join(trazas[nombre]["explicada"]) + "\n\n[dim]Traza original de ProVerif:[/]\n"
                            + "\n".join(f"[dim]{ln[:150]}[/]" for ln in traza),
                            title=f"Ataque encontrado por ProVerif: {r['titulo']}", border_style="#12344F"))
    todo_ok &= trazas["solo_ecdsa_qday"]["pasos"][1].get("falsifica_ecdsa", False)
    consola.print("[dim]Recuerda: ProVerif demuestra que el DISEÑO es correcto en este modelo simbólico; "
                  "no comprueba nuestro código Python ni las matemáticas de las curvas, ML-KEM o HQC.[/]")

    n_props = sum(len(r["filas"]) for r in resultados)
    datos = {"modo": "rapido" if rapido else "completo", "proverif": "2.05", "escenarios": resultados,
             "n_escenarios": len(resultados), "n_propiedades": n_props, "trazas": trazas,
             "traza_mitm": trazas["sin_firma"]["traza"], "traza_mitm_explicada": trazas["sin_firma"]["explicada"],
             "todo_como_esperado": todo_ok}
    (A / "fase7.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    from demo.scenes.fase_7 import imagenes

    imagenes(datos, A)
    consola.print(f"[green]✓[/] {len(resultados)} escenarios, {n_props} propiedades. Salidas en "
                  "demo/assets/fase7_salidas/, resumen en fase7.json e imágenes fase7_tabla.png, fase7_ataque.png "
                  "y fase7_ataque_qday.png")
    return 0 if todo_ok else 1
