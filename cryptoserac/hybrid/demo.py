"""Fase 6 · Protocolo híbrido con crypto-agility + "harvest now, decrypt later" (HNDL): demo en terminal.

0. Perfiles leídos de config/crypto_profile.toml (clásico, A, B y C).
1. La MISMA conversación en una sesión real por perfil (sockets en 127.0.0.1). Un espía lo graba todo.
2. Escenario 1 · Q-Day: Shor rompe las curvas. La sesión clásica se lee entera.
3. Escenario 2 · Las híbridas A y B aguantan: les falta el secreto de ML-KEM.
4. Escenario 3 · Supuesto "cae ML-KEM": A y B caen. Cambio UNA línea del TOML (A → C) y la sesión nueva,
   con HQC (códigos), vuelve a aguantar. El código del protocolo no se toca.
5. Firma híbrida ECDSA P-384 + ML-DSA-65: hombre en medio, impostor, downgrade y la "media firma" que un
   atacante con Shor podría falsificar. Las cuatro, rechazadas.
6. Coste: bytes y tiempo del handshake por perfil.
"""

from __future__ import annotations

import json
import platform
import shutil

from cryptoserac.hybrid import perfiles as pf
from cryptoserac.hybrid import primitivas as pr
from cryptoserac.hybrid import protocolo as P
from cryptoserac.hybrid import qday, red
from cryptoserac.rutas import RAIZ, assets

CONVERSACION = [
    ("Hola, ¿me pasas la contraseña del servidor de backups?", "Claro: Hielo-Serac-2026!"),
    ("¿Y el código de la caja fuerte de la oficina?", "4815-1623. Bórralo después de leerlo."),
    ("Hecho. ¡Gracias!", "De nada. ¡Hasta el lunes!"),
]
ORDEN = ("clasico", "A", "B", "C")
COPIA = RAIZ / "demo" / "tmp" / "crypto_profile.toml"     # la demo edita una COPIA, nunca tu config


def _primer_registro(s: dict) -> bytes:
    """El primer mensaje de datos del cliente tal y como lo vio el espía (cifrado)."""
    flujo = b"".join(d for _, sentido, d in s["trozos"] if sentido == "c2s")
    return next((d for t, d in P.leer_tramas(flujo) if t == P.T_DATOS), b"")


def _grabacion(s: dict) -> qday.Grabacion:
    flujos = {sentido: b"".join(d for _, x, d in s["trozos"] if x == sentido) for sentido in ("c2s", "s2c")}
    return qday.analizar(flujos)


def _ataques_firma(identidad: pr.IdentidadHibrida, servidor: P.Servidor, perfiles: dict) -> dict:
    """Cuatro intentos de engañar al cliente. Para cada uno: ¿lo detecta? y qué mitad de la firma falla."""
    pub = identidad.publica()
    impostor = P.Servidor(pr.IdentidadHibrida.generar(), perfiles)
    resultados = {}

    def probar(nombre: str, cli: P.Cliente, sh: bytes) -> None:
        firmado, firma = P.ServerHello.partir(sh)
        detalle = pub.comprobar(P.a_firmar(cli.hola(), firmado), firma)
        try:
            cli.terminar(sh)
            detectado = False
        except P.ErrorProtocolo:
            detectado = True
        resultados[nombre] = {"detectado": detectado, "comprobacion": detalle}

    # 1) Hombre en medio que cambia un byte del "sobre" del KEM clásico.
    cli = P.Cliente(perfiles["A"], pub)
    sh, _ = servidor.responder(cli.hola())
    sh_mal = bytearray(sh)
    sh_mal[4 + 32 + 4 + 5] ^= 1          # campo aleatorio (4+32) → longitud del primer ct (4) → un byte dentro
    probar("cambia un byte del intercambio", cli, bytes(sh_mal))
    # 2) Impostor: responde con su propia identidad.
    cli = P.Cliente(perfiles["A"], pub)
    probar("se hace pasar por el servidor", cli, impostor.responder(cli.hola())[0])
    # 3) Downgrade: reescribe el ClientHello a "clasico" (sin la parte ML-KEM) antes de que llegue.
    cli = P.Cliente(perfiles["A"], pub)
    rebajado = P.ClientHello("clasico", cli.ch.aleatorio, cli.ch.pks[:1]).codificar()
    probar("rebaja el perfil A a clásico (downgrade)", cli, servidor.responder(rebajado)[0])
    # 4) Tras el Q-Day: tiene la clave ECDSA del servidor (Shor), no la de ML-DSA.
    cli = P.Cliente(perfiles["A"], pub)
    sh, _ = servidor.responder(cli.hola())
    firmado, _ = P.ServerHello.partir(sh)
    falsa = qday.falsificar_firma_tras_qday(identidad, P.a_firmar(cli.hola(), firmado))
    probar("tras el Q-Day: ECDSA buena, ML-DSA inventada", cli, firmado + pr.campos(falsa))
    return resultados


def ejecutar(rapido: bool = False) -> int:
    from rich.columns import Columns
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    consola = Console()
    A = assets()
    todo_ok = True
    activo_usuario, perfiles = pf.cargar()

    # ------------------------------------------------------------------ 0) perfiles
    t = Table(title="config/crypto_profile.toml", title_style="bold #5FB4E0", border_style="#12344F")
    for col in ("perfil", "KEMs combinados", "familias", "disponible"):
        t.add_column(col)
    for pid in ORDEN:
        p = perfiles[pid]
        familias = " + ".join(pr._FABRICAS[k][0] for k in p.kems)
        t.add_row(f"{pid}{'  ← activo' if pid == activo_usuario else ''}", p.nombre, familias,
                  "[green]sí[/]" if p.disponible else "[yellow]no: python scripts/instalar_liboqs.py[/]")
    consola.print(t)
    hay_c = perfiles["C"].disponible

    identidad = pr.IdentidadHibrida.generar()                  # claves de larga duración del servidor
    servidor = P.Servidor(identidad, perfiles)
    chuleta = qday.Chuleta()

    def sesion(perfil: pf.Perfil) -> dict:
        respuestas = iter(r for _, r in CONVERSACION)
        s = red.sesion_grabada(perfil, [m for m, _ in CONVERSACION], lambda _t: next(respuestas), servidor,
                               identidad.publica(), chuleta)
        s["captura"] = qday.guardar_captura(A / f"fase6_captura_{perfil.id}.jsonl", s["trozos"]).name
        g = _grabacion(s)
        s["bytes_ch"], s["bytes_sh"] = len(g.ch_bytes), len(g.sh_bytes)
        return s

    # ------------------------------------------------------------------ 1) sesiones grabadas
    # A y C salen de una COPIA del TOML: primero con activo = "A"; en el escenario 3 cambiamos esa línea.
    COPIA.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(pf.RUTA, COPIA)
    pf.cambiar_activo(COPIA, "A")
    sesiones = {"clasico": sesion(perfiles["clasico"]), "A": sesion(pf.activo(COPIA)), "B": sesion(perfiles["B"])}
    for pid, s in sesiones.items():
        todo_ok &= s["servidor"].error is None and [r for _, r in s["conversacion"]] == [r for _, r in CONVERSACION]
        chat = "\n".join(f"[#5FB4E0]cliente›[/] {m}\n[#E2733F]servidor›[/] {r}" for m, r in s["conversacion"][:1])
        espia = (f"{s['bytes_grabados']:,} bytes → {s['captura']}\n".replace(",", ".")
                 + f"[dim]{_primer_registro(s).hex()[:64]}…[/]")
        consola.print(Columns([Panel(chat, title=f"Sesión {perfiles[pid].nombre}", border_style="#12344F", width=62),
                               Panel(espia, title="👀 espía grabando", border_style="#12344F", width=54)]))

    # ------------------------------------------------------------------ 2-3) Q-Day
    escenarios: dict[str, dict] = {e: {"titulo": tit, "rotos": sorted(rotos, key=lambda k: (k not in qday.CLASICOS, k)),
                                       "resultados": {}}
                                   for e, (tit, rotos) in qday.ESCENARIOS.items()}

    def atacar(esc: str, pid: str) -> dict:
        r = qday.ataque(_grabacion(sesiones[pid]), perfiles, qday.Oraculo(chuleta, qday.ESCENARIOS[esc][1]))
        escenarios[esc]["resultados"][pid] = r
        return r

    def mostrar(r: dict, pid: str, conversacion: bool) -> None:
        cuerpo = "\n".join(f"· {p}" for p in r["pasos"])
        if r["exito"] and conversacion:
            cuerpo += "\n\n" + "\n".join(f"[bold]cliente›[/] {m}\n[bold]servidor›[/] {rr}"
                                         for m, rr in zip(r["cliente"], r["servidor"], strict=False))
        veredicto = "[bold red]🔓 DESCIFRADO[/]" if r["exito"] else "[bold green]🔒 SEGURO[/]"
        consola.print(Panel(cuerpo, title=f"{perfiles[pid].nombre}: {veredicto}", border_style="#12344F"))

    consola.rule("[bold #5FB4E0]Escenarios 1 y 2 · Años después, Q-Day: Shor rompe X25519 y P-384")
    for pid in ("clasico", "A", "B"):
        mostrar(atacar("qday", pid), pid, conversacion=pid == "clasico")
    todo_ok &= escenarios["qday"]["resultados"]["clasico"]["exito"]
    todo_ok &= not any(escenarios["qday"]["resultados"][p]["exito"] for p in ("A", "B"))

    consola.rule("[bold #5FB4E0]Escenario 3 · Supuesto: además cae ML-KEM")
    for pid in ("clasico", "A", "B"):
        r = atacar("cae_mlkem", pid)
        if pid == "A":
            mostrar(r, pid, conversacion=False)
    todo_ok &= all(escenarios["cae_mlkem"]["resultados"][p]["exito"] for p in ("clasico", "A", "B"))

    una_linea = None
    if hay_c:
        antes, despues = pf.cambiar_activo(COPIA, "C")
        consola.print(Panel(f"[red]- {antes}[/]\n[green]+ {despues}[/]", title="config/crypto_profile.toml · "
                            "el único cambio", border_style="#12344F", width=60))
        sesiones["C"] = sesion(pf.activo(COPIA))
        todo_ok &= sesiones["C"]["servidor"].error is None
        r_c = atacar("cae_mlkem", "C")
        mostrar(r_c, "C", conversacion=False)
        atacar("qday", "C")
        todo_ok &= not r_c["exito"] and not escenarios["qday"]["resultados"]["C"]["exito"]
        una_linea = {"antes": antes, "despues": despues, "perfil_antes": "A", "perfil_despues": "C",
                     "escenario": "cae_mlkem", "exito_antes": escenarios["cae_mlkem"]["resultados"]["A"]["exito"],
                     "exito_despues": r_c["exito"]}
    else:
        consola.print("[yellow]Perfil C no disponible (falta liboqs con HQC):[/] python scripts/instalar_liboqs.py")

    m = Table(title="Matriz HNDL: ¿se puede leer lo grabado?", title_style="bold #5FB4E0", border_style="#12344F")
    m.add_column("escenario")
    for pid in ORDEN:
        m.add_column(pid, justify="center")
    for d in escenarios.values():
        celdas = [("[red]🔓[/]" if d["resultados"][p]["exito"] else "[green]🔒[/]") if p in d["resultados"] else "—"
                  for p in ORDEN]
        m.add_row(d["titulo"], *celdas)
    consola.print(m)

    # ------------------------------------------------------------------ 5) firma híbrida
    firma = _ataques_firma(identidad, servidor, perfiles)
    todo_ok &= all(f["detectado"] for f in firma.values())
    for nombre, f in firma.items():
        mitades = " · ".join(f"{n} {'✓' if ok else '✗'}" for n, ok in f["comprobacion"].items())
        consola.print(f"{'[green]✓' if f['detectado'] else '[red]✗'}[/] {nombre}: "
                      f"{'rechazado' if f['detectado'] else '¡ACEPTADO!'}  [dim]({mitades})[/]")

    # ------------------------------------------------------------------ 6) coste
    t = Table(title="¿Cuánto cuesta cada perfil?", title_style="bold #5FB4E0", border_style="#12344F")
    for col in ("perfil", "ClientHello", "ServerHello", "total", "ms", "Q-Day", "+ML-KEM"):
        t.add_column(col, justify="right", no_wrap=True)
    for pid, s in sesiones.items():
        ok = {e: escenarios[e]["resultados"][pid]["exito"] for e in escenarios}
        t.add_row(pid, f"{s['bytes_ch']:,} B".replace(",", "."), f"{s['bytes_sh']:,} B".replace(",", "."),
                  f"{s['bytes_handshake']:,} B".replace(",", "."), f"{s['t_handshake'] * 1e3:.0f}",
                  "[red]cae[/]" if ok["qday"] else "[green]aguanta[/]",
                  "[red]cae[/]" if ok["cae_mlkem"] else "[green]aguanta[/]")
    consola.print(t)
    ej = identidad.firmar(b"x")
    tam_firma = {"total": len(ej), **dict(zip(("ECDSA P-384", "ML-DSA-65"), map(len, pr.leer_campos(ej, 2)),
                                                strict=True))}
    total, mldsa = (f"{tam_firma[k]:,}".replace(",", ".") for k in ("total", "ML-DSA-65"))
    consola.print(f"[dim]La firma híbrida pesa {total} B (ML-DSA-65: {mldsa} B) y va en todos los perfiles, también "
                  "en el clásico. El tiempo incluye nuestro ML-KEM y dilithium-py en Python puro; en C son "
                  "microsegundos.[/]")

    datos = {
        "modo": "rapido" if rapido else "completo", "python": platform.python_version(),
        "liboqs": pr._oqs().oqs_version() if pr._oqs() else None,
        "config": {"ruta": "config/crypto_profile.toml", "activo": activo_usuario},
        "perfiles": {pid: {"nombre": p.nombre, "kems": list(p.kems), "nota": p.nota, "disponible": p.disponible,
                           "familias": [pr._FABRICAS[k][0] for k in p.kems],
                           "tamanos": {k: pr.kem(k).tamanos for k in p.kems} if p.disponible else {}}
                     for pid, p in ((i, perfiles[i]) for i in ORDEN)},
        "sesiones": {pid: {"conversacion": s["conversacion"], "bytes_grabados": s["bytes_grabados"],
                           "bytes_handshake": s["bytes_handshake"], "bytes_ch": s["bytes_ch"],
                           "bytes_sh": s["bytes_sh"],
                           "t_handshake": s["t_handshake"], "captura": s["captura"],
                           "primer_registro": _primer_registro(s).hex(), "trozos": len(s["trozos"])}
                     for pid, s in sesiones.items()},
        "escenarios": escenarios,
        "una_linea": una_linea,
        "firma": {"bytes": tam_firma, "ataques": firma},
    }
    (A / "fase6.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    from cryptoserac.hybrid.graficas import imagenes

    imagenes(datos, A)
    consola.print("[green]✓[/] Capturas en demo/assets/fase6_captura_*.jsonl, resumen en fase6.json e imágenes "
                  "fase6_hndl.png, fase6_una_linea.png y fase6_perfiles.png")
    return 0 if todo_ok else 1
