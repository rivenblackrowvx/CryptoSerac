"""Mini chat cifrado para usar en varias terminales (todo en 127.0.0.1).

  Terminal 1:  python -m cryptoserac.hybrid.chat servidor
  Terminal 2:  python -m cryptoserac.hybrid.chat espia                     (opcional: graba el tráfico)
  Terminal 3:  python -m cryptoserac.hybrid.chat cliente [--perfil A] [--simular-hndl]
  Después:     python -m cryptoserac.hybrid.chat ataque --escenario qday   (o cae_mlkem)

  - El perfil sale de config/crypto_profile.toml (línea `activo`), salvo que pases --perfil.
  - El servidor crea su identidad híbrida (ECDSA P-384 + ML-DSA-65) al arrancar y deja la parte PÚBLICA
    en demo/tmp/chat/servidor.pub; el cliente la lee de ahí ("certificado fijado").
  - Con --simular-hndl, el cliente apunta sus claves privadas EFÍMERAS en demo/tmp/chat/chuleta.json:
    es la simulación de lo que un atacante del futuro sabría calcular. Sin esa opción no se apunta nada.
  - El espía escucha en el puerto 5051, reenvía al 5050 y guarda la captura en demo/tmp/chat/captura.jsonl.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys

from cryptoserac.hybrid import perfiles as pf
from cryptoserac.hybrid import primitivas as pr
from cryptoserac.hybrid import protocolo as P
from cryptoserac.hybrid import qday, red
from cryptoserac.rutas import RAIZ

CARPETA = RAIZ / "demo" / "tmp" / "chat"
PUB = CARPETA / "servidor.pub"
CHULETA = CARPETA / "chuleta.json"
CAPTURA = CARPETA / "captura.jsonl"


def servidor(puerto: int) -> None:
    CARPETA.mkdir(parents=True, exist_ok=True)
    identidad = pr.IdentidadHibrida.generar()          # vive solo en memoria
    PUB.write_bytes(identidad.publica().codificar())
    _, perfiles = pf.cargar()
    srv = P.Servidor(identidad, perfiles)
    print(f"[servidor] escuchando en {red.LOCAL}:{puerto} · perfiles aceptados: {', '.join(srv.perfiles)}")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((red.LOCAL, puerto))
        s.listen(1)
        conexion, _ = s.accept()

        def responder(texto: str) -> str:
            print(f"cliente> {texto}")
            return input("tú (servidor)> ")

        reg = red.atender(conexion, srv, responder)
        print(f"[servidor] fin de la sesión (perfil {reg.perfil})" + (f" · error: {reg.error}" if reg.error else ""))


def cliente(puerto: int, perfil_id: str | None, simular: bool) -> None:
    activo, perfiles = pf.cargar()
    perfil = perfiles[perfil_id or activo]
    chuleta = qday.Chuleta() if simular else None
    c = P.Cliente(perfil, pr.PublicaHibrida.decodificar(PUB.read_bytes()), chuleta)
    if chuleta:
        CHULETA.write_text(json.dumps([[a, pk.hex(), sk.hex()] for (a, pk), sk in chuleta.claves.items()]))
        print("[cliente] ⚠ simulación HNDL: claves privadas efímeras apuntadas en la chuleta")
    with socket.create_connection((red.LOCAL, puerto)) as s:
        red.enviar_trama(s, P.T_CLIENT_HELLO, c.hola())
        _, sh = red.recibir_trama(s)
        sesion = c.terminar(sh)
        print(f"[cliente] sesión {perfil.nombre} establecida; servidor autenticado (ECDSA P-384 + ML-DSA-65). "
              "Escribe mensajes; línea vacía para salir.")
        while texto := input("tú (cliente)> "):
            red.enviar_trama(s, P.T_DATOS, sesion.enviar.cifrar(texto.encode()))
            _, r = red.recibir_trama(s)
            print(f"servidor> {sesion.recibir.descifrar(r).decode()}")


def espia(puerto: int, destino: int) -> None:
    CARPETA.mkdir(parents=True, exist_ok=True)
    e = red.Espia((red.LOCAL, destino), puerto)
    print(f"[espía] conéctate a {red.LOCAL}:{e.puerto} (reenvío a {destino}). Grabando…")
    e.esperar(timeout=None)
    qday.guardar_captura(CAPTURA, e.trozos)
    print(f"[espía] {e.bytes_grabados} bytes grabados en {CAPTURA.relative_to(RAIZ)}. Toca esperar.")


def ataque(escenario: str) -> None:
    _, perfiles = pf.cargar()
    g = qday.analizar(qday.cargar_captura(CAPTURA))
    chuleta = qday.Chuleta({(a, bytes.fromhex(pk)): bytes.fromhex(sk)
                            for a, pk, sk in json.loads(CHULETA.read_text())})
    titulo, rotos = qday.ESCENARIOS[escenario]
    print(f"Escenario: {titulo}")
    r = qday.ataque(g, perfiles, qday.Oraculo(chuleta, rotos))
    for p in r["pasos"]:
        print("·", p)
    for i, m in enumerate(r["cliente"]):
        print(f"  cliente> {m}")
        if i < len(r["servidor"]):
            print(f"  servidor> {r['servidor'][i]}")
    print("🔓 DESCIFRADO" if r["exito"] else "🔒 La sesión sigue a salvo")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Mini chat cifrado con perfiles (solo 127.0.0.1)")
    sub = ap.add_subparsers(dest="rol", required=True)
    s = sub.add_parser("servidor")
    s.add_argument("--puerto", type=int, default=5050)
    c = sub.add_parser("cliente")
    c.add_argument("--puerto", type=int, default=5051, help="5051 para pasar por el espía; 5050 directo")
    c.add_argument("--perfil", help="por defecto, el activo de config/crypto_profile.toml")
    c.add_argument("--simular-hndl", action="store_true", help="apunta las claves efímeras para el ataque")
    e = sub.add_parser("espia")
    e.add_argument("--puerto", type=int, default=5051, help=argparse.SUPPRESS)
    e.add_argument("--destino", type=int, default=5050)
    a = sub.add_parser("ataque")
    a.add_argument("--escenario", choices=list(qday.ESCENARIOS), default="qday")
    args = ap.parse_args(argv)
    if args.rol == "servidor":
        servidor(args.puerto)
    elif args.rol == "cliente":
        cliente(args.puerto, args.perfil, args.simular_hndl)
    elif args.rol == "espia":
        espia(args.puerto, args.destino)
    else:
        ataque(args.escenario)
    return 0


if __name__ == "__main__":
    sys.exit(main())
