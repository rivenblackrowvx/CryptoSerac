"""Red de verdad (sockets TCP en 127.0.0.1): servidor, cliente y un espía que lo graba todo.

    cliente ──► espía (graba) ──► servidor
            ◄──               ◄──

El espía es un proxy TCP pasivo: reenvía cada byte sin tocarlo y apunta una copia
con su sentido y su instante. Es lo que haría alguien con acceso a un router, a un
cable submarino o a una red Wi-Fi: no puede leer nada… todavía.

Todo escucha SOLO en 127.0.0.1 (nada sale de tu máquina).
"""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from cryptoserac.hybrid import protocolo as P

LOCAL = "127.0.0.1"


def recibir_exacto(s: socket.socket, n: int) -> bytes:
    datos = b""
    while len(datos) < n:
        trozo = s.recv(n - len(datos))
        if not trozo:
            raise ConnectionError("conexión cerrada")
        datos += trozo
    return datos


def recibir_trama(s: socket.socket) -> tuple[int, bytes]:
    cabecera = recibir_exacto(s, 5)
    tipo, n = cabecera[0], int.from_bytes(cabecera[1:], "big")
    if n > 1 << 20:
        raise P.ErrorProtocolo("trama demasiado grande")
    return tipo, recibir_exacto(s, n)


def enviar_trama(s: socket.socket, tipo: int, contenido: bytes) -> None:
    s.sendall(P.trama(tipo, contenido))


def escuchar(puerto: int = 0) -> socket.socket:
    """Socket en 127.0.0.1. Con puerto 0, el sistema elige uno libre."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((LOCAL, puerto))
    s.listen(4)
    return s


# ---------------------------------------------------------------------------
# Servidor
# ---------------------------------------------------------------------------
@dataclass
class RegistroServidor:
    recibidos: list[str] = field(default_factory=list)
    enviados: list[str] = field(default_factory=list)
    perfil: str | None = None
    error: str | None = None


def atender(conexion: socket.socket, servidor: P.Servidor, responder: Callable[[str], str]) -> RegistroServidor:
    """Atiende UNA conexión: handshake y luego responde a cada mensaje."""
    reg = RegistroServidor()
    with conexion:
        try:
            tipo, ch = recibir_trama(conexion)
            if tipo != P.T_CLIENT_HELLO:
                raise P.ErrorProtocolo("se esperaba un ClientHello")
            sh, sesion = servidor.responder(ch)
            reg.perfil = sesion.perfil
            enviar_trama(conexion, P.T_SERVER_HELLO, sh)
            while True:
                try:
                    tipo, c = recibir_trama(conexion)
                except ConnectionError:
                    break
                texto = sesion.recibir.descifrar(c).decode()
                reg.recibidos.append(texto)
                respuesta = responder(texto)
                reg.enviados.append(respuesta)
                enviar_trama(conexion, P.T_DATOS, sesion.enviar.cifrar(respuesta.encode()))
        except Exception as e:  # noqa: BLE001 - el servidor no debe morir por un cliente malo
            reg.error = f"{type(e).__name__}: {e}"
    return reg


# ---------------------------------------------------------------------------
# Espía (proxy que graba)
# ---------------------------------------------------------------------------
class Espia:
    def __init__(self, destino: tuple[str, int], puerto: int = 0) -> None:
        self.destino = destino
        self.escucha = escuchar(puerto)
        self.puerto = self.escucha.getsockname()[1]
        self.trozos: list[tuple[float, str, bytes]] = []
        self._t0 = time.perf_counter()
        self._cerrojo = threading.Lock()
        self._hilo = threading.Thread(target=self._aceptar, daemon=True)
        self._hilo.start()

    def _bombear(self, origen: socket.socket, destino: socket.socket, sentido: str) -> None:
        try:
            while trozo := origen.recv(65536):
                with self._cerrojo:
                    self.trozos.append((time.perf_counter() - self._t0, sentido, trozo))
                destino.sendall(trozo)
        except OSError:
            pass
        finally:
            for s in (origen, destino):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def _aceptar(self) -> None:
        cliente, _ = self.escucha.accept()
        servidor = socket.create_connection(self.destino)
        hilos = [threading.Thread(target=self._bombear, args=(cliente, servidor, "c2s"), daemon=True),
                 threading.Thread(target=self._bombear, args=(servidor, cliente, "s2c"), daemon=True)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        cliente.close()
        servidor.close()

    def esperar(self, timeout: float = 10) -> None:
        self._hilo.join(timeout)
        self.escucha.close()

    @property
    def bytes_grabados(self) -> int:
        return sum(len(d) for _, _, d in self.trozos)


# ---------------------------------------------------------------------------
# Una sesión completa y grabada (para la demo y los tests)
# ---------------------------------------------------------------------------
def sesion_grabada(perfil, mensajes: list[str], responder: Callable[[str], str], servidor: P.Servidor,
                   clave_servidor, chuleta=None) -> dict:
    """Servidor + espía + cliente en hilos, todo en 127.0.0.1. Devuelve la conversación y la grabación."""
    escucha = escuchar()
    puerto_srv = escucha.getsockname()[1]
    resultado_srv: dict = {}

    def hilo_servidor() -> None:
        conexion, _ = escucha.accept()
        resultado_srv["reg"] = atender(conexion, servidor, responder)
        escucha.close()

    hs = threading.Thread(target=hilo_servidor, daemon=True)
    hs.start()
    espia = Espia((LOCAL, puerto_srv))

    cliente = P.Cliente(perfil, clave_servidor, chuleta)
    conversacion: list[tuple[str, str]] = []
    t0 = time.perf_counter()
    with socket.create_connection((LOCAL, espia.puerto)) as s:
        enviar_trama(s, P.T_CLIENT_HELLO, cliente.hola())
        tipo, sh = recibir_trama(s)
        sesion = cliente.terminar(sh)
        t_handshake = time.perf_counter() - t0
        for m in mensajes:
            enviar_trama(s, P.T_DATOS, sesion.enviar.cifrar(m.encode()))
            _, c = recibir_trama(s)
            conversacion.append((m, sesion.recibir.descifrar(c).decode()))
    hs.join(10)
    espia.esperar()
    return {"perfil": perfil.id, "conversacion": conversacion, "servidor": resultado_srv.get("reg"),
            "trozos": espia.trozos, "bytes_grabados": espia.bytes_grabados,
            "bytes_handshake": len(cliente.hola()) + len(sh) + 10, "t_handshake": t_handshake,
            "puertos": {"servidor": puerto_srv, "espia": espia.puerto}}
