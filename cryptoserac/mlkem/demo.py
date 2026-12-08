"""Fase 3 · Demo en terminal: ML-KEM completo y su validación.

1. Alice y Bob se ponen de acuerdo en una clave con ML-KEM-768.
2. Mallory manipula el ciphertext: rechazo implícito (sin error, clave falsa).
3. Tamaños frente a RSA y curvas elípticas (medidos con `cryptography`).
4. Vectores oficiales del NIST (ACVP).
5. Comparación bit a bit con kyber-py (solo como referencia).
6. Fuzzing: ciphertexts corruptos -> Decaps nunca falla.

Guarda los resultados REALES en demo/assets/fase3.json para el clip y el dashboard.
"""

from __future__ import annotations

import json
import platform
import random
import secrets
import time

from cryptoserac.mlkem import acvp
from cryptoserac.mlkem.auxiliares import J
from cryptoserac.mlkem.mlkem import KEM_768, KEMS, MLKEM
from cryptoserac.rutas import assets


def corromper(c: bytes, rnd: random.Random) -> bytes:
    """Estropea un ciphertext de una de varias formas (siempre conservando la longitud)."""
    b = bytearray(c)
    modo = rnd.randrange(4)
    if modo == 0:                                   # un solo bit
        i = rnd.randrange(len(b))
        b[i] ^= 1 << rnd.randrange(8)
    elif modo == 1:                                 # varios bytes al azar
        for _ in range(rnd.randint(2, 16)):
            b[rnd.randrange(len(b))] = rnd.randrange(256)
    elif modo == 2:                                 # un trozo a ceros (misma longitud)
        i = rnd.randrange(len(b))
        n = len(b[i:i + rnd.randint(1, 64)])
        b[i:i + n] = bytes(n)
    else:                                           # ciphertext completamente aleatorio
        b = bytearray(rnd.randbytes(len(c)))
    if bytes(b) == c:                               # por si la "corrupción" no cambió nada
        b[0] ^= 1
    return bytes(b)


def fuzzing(K: MLKEM, casos: int, semilla: int = 7) -> dict:
    """Decaps con ciphertexts corruptos: debe devolver siempre J(z ‖ c) sin lanzar excepciones."""
    rnd = random.Random(semilla)
    ek, dk = K.keygen()
    z = dk[-32:]
    _, c = K.encaps(ek)
    rechazos = excepciones = 0
    t0 = time.perf_counter()
    for _ in range(casos):
        c_mal = corromper(c, rnd)
        try:
            clave, aceptado = K.decaps_detalle(dk, c_mal)
            rechazos += (not aceptado) and clave == J(z + c_mal)
        except Exception:  # noqa: BLE001 - justo lo que queremos detectar: cualquier fallo
            excepciones += 1
    return {"param": K.p.nombre, "casos": casos, "rechazos_implicitos": rechazos,
            "excepciones": excepciones, "segundos": time.perf_counter() - t0}


def comparar_kyber_py(n: int, semilla: int = 11) -> dict | None:
    try:
        from kyber_py.ml_kem import default_parameters as ref
    except ImportError:
        return None
    rnd = random.Random(semilla)
    referencia = {"ML-KEM-512": ref.ML_KEM_512, "ML-KEM-768": ref.ML_KEM_768, "ML-KEM-1024": ref.ML_KEM_1024}
    iguales = total = 0
    for nombre, K in KEMS.items():
        R = referencia[nombre]
        for _ in range(n):
            d, z, m = rnd.randbytes(32), rnd.randbytes(32), rnd.randbytes(32)
            ek, dk = K.keygen_internal(d, z)
            clave, c = K.encaps_internal(ek, m)
            c_mal = corromper(c, rnd)
            iguales += ((ek, dk) == R._keygen_internal(d, z) and (clave, c) == R._encaps_internal(ek, m)
                        and K.decaps(dk, c) == R.decaps(dk, c) and K.decaps(dk, c_mal) == R.decaps(dk, c_mal))
            total += 1
    return {"casos": total, "iguales": iguales}


def tamanos_clasicos() -> list[dict]:
    """Tamaños reales de RSA y curvas elípticas, medidos con la librería `cryptography`."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec, rsa, x25519

    filas = []
    for bits, seguridad in ((2048, "112 bits"), (3072, "128 bits")):
        k = rsa.generate_private_key(public_exponent=65537, key_size=bits)
        priv = k.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                               serialization.NoEncryption())
        filas.append({"nombre": f"RSA-{bits}", "seguridad": seguridad, "publica": bits // 8,
                      "privada": len(priv), "cifrado": bits // 8, "cuantico": False})
    x = x25519.X25519PrivateKey.generate()
    filas.append({"nombre": "X25519", "seguridad": "128 bits", "cuantico": False,
                  "publica": len(x.public_key().public_bytes_raw()), "privada": len(x.private_bytes_raw()),
                  "cifrado": 32})
    # P-256 y P-384: en diciembre de 2026 la NSA pide inventariar las curvas distintas de P-384/P-521,
    # así que medimos las dos (P-384 es el clásico del perfil B de la Fase 6).
    for curva, nombre, seguridad, priv in ((ec.SECP256R1(), "ECDH P-256", "128 bits", 32),
                                           (ec.SECP384R1(), "ECDH P-384", "192 bits", 48)):
        p = ec.generate_private_key(curva)
        pub = p.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        filas.append({"nombre": nombre, "seguridad": seguridad, "cuantico": False,
                      "publica": len(pub), "privada": priv, "cifrado": len(pub)})
    for K in KEMS.values():
        seg = {1: "≈ AES-128", 3: "≈ AES-192", 5: "≈ AES-256"}  # categorías 1, 3 y 5 del NIST
        filas.append({"nombre": K.p.nombre, "seguridad": seg[K.p.categoria], "cuantico": True,
                      "publica": K.p.ek_bytes, "privada": K.p.dk_bytes, "cifrado": K.p.c_bytes})
    return filas


def ejecutar(rapido: bool = False) -> int:
    from rich.console import Console
    from rich.panel import Panel
    from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn
    from rich.table import Table

    consola = Console()
    K = KEM_768
    todo_ok = True

    # 1) Alice y Bob
    t0 = time.perf_counter()
    ek, dk = K.keygen()
    t1 = time.perf_counter()
    k_bob, c = K.encaps(ek)
    t2 = time.perf_counter()
    k_alice = K.decaps(dk, c)
    t3 = time.perf_counter()
    iguales = secrets.compare_digest(k_bob, k_alice)
    todo_ok &= iguales
    intercambio = {
        "param": K.p.nombre, "ek_bytes": len(ek), "dk_bytes": len(dk), "c_bytes": len(c),
        "ek_hex": ek[:20].hex(), "dk_hex": dk[:20].hex(), "c_hex": c[:20].hex(),
        "k_bob": k_bob.hex(), "k_alice": k_alice.hex(), "iguales": iguales,
        "t_keygen_ms": 1e3 * (t1 - t0), "t_encaps_ms": 1e3 * (t2 - t1), "t_decaps_ms": 1e3 * (t3 - t2),
    }
    consola.print(Panel(
        f"[bold #5FB4E0]Alice[/] KeyGen()      → ek {len(ek)} B (pública)   {ek[:6].hex()}…  "
        f"{(t1 - t0) * 1e3:4.1f} ms\n"
        f"                      dk {len(dk)} B ([bold]secreta[/], no sale de Alice)\n"
        f"[bold #E2733F]Bob[/]   Encaps(ek)    → K  = {k_bob.hex()[:24]}…     {(t2 - t1) * 1e3:4.1f} ms\n"
        f"                      c  {len(c)} B (viaja a Alice) {c[:6].hex()}…\n"
        f"[bold #5FB4E0]Alice[/] Decaps(dk, c) → K' = {k_alice.hex()[:24]}…     {(t3 - t2) * 1e3:4.1f} ms\n\n"
        + ("[bold green]✓ Claves iguales: Alice y Bob comparten 32 bytes secretos.[/]" if iguales
           else "[bold red]✗ Las claves NO coinciden[/]"),
        title=f"{K.p.nombre} · intercambio de claves", border_style="#12344F"))

    # 2) Mallory manipula el ciphertext
    c_mal = bytearray(c)
    c_mal[100] ^= 0x01  # un único bit
    k_mal, aceptado = K.decaps_detalle(dk, bytes(c_mal))
    rechazo_ok = not aceptado and k_mal != k_bob and k_mal == J(dk[-32:] + bytes(c_mal))
    todo_ok &= rechazo_ok
    consola.print(Panel(
        f"Mallory cambia 1 bit del ciphertext (byte 100).\n"
        f"Alice Decaps → K'' = {k_mal.hex()[:32]}…  (≠ K de Bob)\n"
        f"Sin error ni aviso: es la clave de [bold]rechazo implícito[/] J(z ‖ c). "
        f"Mallory no aprende nada de la reacción de Alice. "
        + ("[green]✓[/]" if rechazo_ok else "[red]✗[/]"),
        title="Fujisaki-Okamoto · rechazo implícito", border_style="#12344F"))

    # 3) Tamaños
    tamanos = tamanos_clasicos()
    tt = Table(title="Tamaños en bytes: clásico vs post-cuántico", title_style="bold #5FB4E0",
               border_style="#12344F")
    for col in ("Algoritmo", "Seguridad", "Pública", "Privada", "Ciphertext", "¿Aguanta a Shor?"):
        tt.add_column(col, no_wrap=True, justify="right" if col in ("Pública", "Privada", "Ciphertext") else "left")
    for f in tamanos:
        tt.add_row(f["nombre"], f["seguridad"], str(f["publica"]), str(f["privada"]), str(f["cifrado"]),
                   "[green]sí*[/]" if f["cuantico"] else "[red]no[/]")
    consola.print(tt)
    consola.print("[dim]* que se sepa. RSA: pública = módulo n; privada = PKCS#8 DER. ML-KEM: dk incluye ek, "
                  "H(ek) y z (también se puede guardar solo la semilla de 64 B).[/]")

    # 4) Vectores ACVP
    acvp_datos: dict = {"disponibles": acvp.disponibles()}
    if acvp.disponibles():
        total = sum(1 for _ in acvp.casos())
        with Progress(TextColumn("[#5FB4E0]Vectores NIST ACVP"), BarColumn(), MofNCompleteColumn(),
                      TimeElapsedColumn(), console=consola, transient=True) as barra:
            tarea = barra.add_task("", total=total)
            resultados, segundos = acvp.validar(lambda _r: barra.advance(tarea))
        res = acvp.resumen(resultados)
        ta = Table(title=f"NIST ACVP · {len(resultados)} casos en {segundos:.1f} s", title_style="bold #5FB4E0",
                   border_style="#12344F")
        ta.add_column("Prueba")
        ta.add_column("Resultado", justify="right")
        for funcion, fila in res.items():
            color = "green" if fila["ok"] == fila["total"] else "red"
            ta.add_row(funcion, f"[{color}]{fila['ok']}/{fila['total']}[/]")
        consola.print(ta)
        todo_ok &= all(r.ok for r in resultados)
        acvp_datos.update({
            "segundos": segundos, "resumen": res,
            "casos": [{"f": r.caso.funcion, "p": r.caso.parametros, "id": r.caso.tc_id, "ok": r.ok}
                      for r in resultados],
        })
    else:
        consola.print(f"[yellow]⚠ {acvp.INSTRUCCIONES}[/]")
        todo_ok = False

    # 5) kyber-py
    n_ref = 3 if rapido else 20
    with consola.status("[#5FB4E0]Comparando con kyber-py bit a bit"):
        ref = comparar_kyber_py(n_ref)
    if ref:
        ok = ref["iguales"] == ref["casos"]
        todo_ok &= ok
        consola.print(f"{'[green]✓' if ok else '[red]✗'}[/] kyber-py: {ref['iguales']}/{ref['casos']} casos "
                      "idénticos bit a bit (KeyGen, Encaps, Decaps válido y Decaps con ciphertext corrupto)")

    # 6) Fuzzing
    n_fuzz = 30 if rapido else 300
    with consola.status(f"[#5FB4E0]Fuzzing: {n_fuzz} ciphertexts corruptos"):
        fz = fuzzing(K, n_fuzz)
    ok = fz["rechazos_implicitos"] == fz["casos"] and fz["excepciones"] == 0
    todo_ok &= ok
    consola.print(f"{'[green]✓' if ok else '[red]✗'}[/] Fuzzing: {fz['casos']} ciphertexts corruptos → "
                  f"{fz['rechazos_implicitos']} rechazos implícitos, {fz['excepciones']} excepciones "
                  f"({fz['segundos']:.1f} s)")

    datos = {"modo": "rapido" if rapido else "completo", "python": platform.python_version(),
             "intercambio": intercambio, "rechazo": {"k_mallory": k_mal.hex(), "ok": rechazo_ok},
             "tamanos": tamanos, "acvp": acvp_datos, "kyber_py": ref, "fuzzing": fz}
    A = assets()
    (A / "fase3.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    imagenes(datos, A)
    consola.print("[green]✓[/] demo/assets/: fase3.json, fase3_tamanos.png, fase3_intercambio.png y fase3_acvp.png")
    return 0 if todo_ok else 1


def imagenes(datos: dict, carpeta) -> None:
    """Imágenes estáticas para la doc: tamaños, el intercambio terminado y la rejilla ACVP en verde.

    Las dos últimas son el último fotograma de cada parte del clip: el mismo dibujo, sin duplicar código.
    """
    from PIL import Image

    from cryptoserac import branding as b
    from cryptoserac.mlkem.graficas import tamanos
    from demo.scenes.fase_3 import T_B, Intercambio, Vectores

    def con_margen(img: Image.Image, m: int = 40) -> Image.Image:
        lienzo = Image.new("RGB", (img.width + 2 * m, img.height + 2 * m), b.ABISMO)
        lienzo.paste(img, (m, m))
        return lienzo

    tamanos(datos["tamanos"], carpeta / "fase3_tamanos.png")
    con_margen(Intercambio(datos).dibujar(T_B - 0.01)).save(carpeta / "fase3_intercambio.png", optimize=True)
    if datos["acvp"].get("casos"):
        con_margen(Vectores(datos).dibujar(len(datos["acvp"]["casos"]), 1.0)).save(carpeta / "fase3_acvp.png",
                                                                                  optimize=True)
