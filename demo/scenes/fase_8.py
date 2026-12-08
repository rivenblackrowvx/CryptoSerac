"""Clip de la Fase 8: inventario criptográfico (CBOM) de mi laboratorio, antes y después de endurecerlo.

1. (0-4,5 s)  El escaneo "antes": lista blanca (un host ajeno se rechaza) y semáforo de cada hallazgo.
2. (4,5-8 s)  Endurecer: el diff de sshd_config y de nginx que lo arregla.
3. (8-12 s)   Donuts antes / después: % vulnerable y rojos a cero. Lo ámbar que queda, explicado.
Datos reales: demo/assets/fase8.json (lo genera `run.py --fase 8`).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from demo import kit

DURACION = 12.0
T_CAMBIOS, T_DONUT = 4.5, 8.0
CRUCE = 0.3
ANCHO, ALTO = kit.IZQ[2] - kit.IZQ[0] - 40, kit.IZQ[3] - kit.IZQ[1] - 40
ORIGEN = (kit.IZQ[0] + 20, kit.IZQ[1] + 20)
COLOR = {"rojo": b.PELIGRO, "ambar": b.AVISO, "verde": b.OK}
SIMBOLO = {"rojo": "✗", "ambar": "!", "verde": "✓"}        # el color nunca va solo
PLURAL = {"rojo": ("rojo", "rojos"), "ambar": ("ámbar", "ámbar"), "verde": ("verde", "verdes")}
GRUPOS = (("TLS", "TLS · "), ("SSH", "SSH · "), ("Ficheros", "fichero · "))


def _datos() -> dict:
    ruta = kit.ASSETS / "fase8.json"
    if not ruta.exists():
        from cryptoserac.scanner.demo import ejecutar

        ejecutar()
    return json.loads(ruta.read_text(encoding="utf-8"))


def escena(d: dict) -> kit.Escena:
    return kit.Escena(
        fase=8, nombre="Inventario criptográfico (CBOM)",
        sistemas=["openssl s_client (OpenSSL 3.5)", "KEXINIT de SSH leído a mano", "CBOM en CycloneDX 1.6"],
        tecnicas=["Lista blanca: solo mis hosts", "Semáforo del ranking de la Fase 1",
                  "Claves privadas: solo tipo y permisos"],
        ingenieria=["Laboratorio local sin root", "Antes / después de endurecer", "TLS y SSH híbridos con ML-KEM"],
    )


def _corto(alg: str) -> str:
    return alg.removesuffix("@openssh.com").replace("WithRSAEncryption", " + RSA")


def _marca(dr: ImageDraw.ImageDraw, x: float, y: float, sem: str, r: int = 11) -> None:
    dr.ellipse((x - r, y - r, x + r, y + r), fill=COLOR[sem])
    dr.text((x, y), SIMBOLO[sem], font=kit.mono(15, "Bold"), fill=b.NOCHE, anchor="mm")


def _cuenta(r: dict, sem: str) -> str:
    return f"{r[sem]} {PLURAL[sem][r[sem] != 1]}"


def _pie_resumen(dr: ImageDraw.ImageDraw, x: float, y: float, r: dict, tam: int = 20) -> None:
    for sem in ("rojo", "ambar", "verde"):
        _marca(dr, x + 11, y, sem)
        texto = _cuenta(r, sem)
        dr.text((x + 30, y), texto, font=kit.fuente(tam, "Medium"), fill=b.NIEVE, anchor="lm")
        x += 30 + kit.fuente(tam, "Medium").getlength(texto) + 30


# ---------------------------------------------------------------------------
# 1 · Semáforo del escaneo "antes"
# ---------------------------------------------------------------------------
class ParteSemaforo:
    INICIO, FIN = 0.6, 3.6                   # los hallazgos van apareciendo, como si escaneara

    def __init__(self, d: dict) -> None:
        self.d = d
        self.e = d["estados"]["antes"]

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        r = self.e["resumen"]
        dr.text((0, 0), "Escaneo de mi laboratorio · antes de endurecer", font=kit.fuente(27, "SemiBold"),
                fill=b.NIEVE)
        dr.text((0, 40), f"Lista blanca: {len(self.d['lista_blanca'])} servicios en 127.0.0.1 + 1 carpeta de claves."
                "  example.com: rechazado sin enviar ni un paquete.", font=kit.fuente(18), fill=b.ESCARCHA)
        hs = self.e["hallazgos"]
        col_w = ANCHO / 3
        y0, y_max = 110, ALTO - 60
        n_max = max(sum(h["categoria"].startswith(p) for h in hs) for _, p in GRUPOS)
        paso = min(46, (y_max - y0 - 46) / max(n_max, 1))
        visibles = len(hs) * min(1.0, max(0.0, (t - self.INICIO) / (self.FIN - self.INICIO)))
        k_global = 0
        for c, (titulo, prefijo) in enumerate(GRUPOS):
            x = c * col_w
            grupo = [h for h in hs if h["categoria"].startswith(prefijo)]
            dr.text((x, y0), f"{titulo} ({len(grupo)})", font=kit.fuente(21, "Bold"), fill=b.HIELO)
            for k, h in enumerate(grupo):
                if k_global + k >= visibles:
                    break
                y = y0 + 46 + k * paso
                _marca(dr, x + 11, y + 10, h["semaforo"])
                dr.text((x + 30, y), _corto(h["algoritmo"]), font=kit.fuente(17, "Medium"), fill=b.NIEVE)
                sub = h["categoria"].removeprefix(prefijo)
                if prefijo == "fichero · ":                  # dos claves privadas OpenSSH: que se distingan
                    sub += " · " + h["objetivo"].rsplit("/", 1)[-1]
                dr.text((x + 30, y + 21), sub, font=kit.fuente(13), fill=b.ESCARCHA)
            k_global += len(grupo)
        if visibles >= len(hs):
            _pie_resumen(dr, 0, ALTO - 18, r)
            dr.text((ANCHO, ALTO - 18), f"{r['pct_vulnerable']:.0f} % vulnerable", font=kit.fuente(24, "Bold"),
                    fill=b.PELIGRO, anchor="rm")
        return img


# ---------------------------------------------------------------------------
# 2 · El diff que lo arregla
# ---------------------------------------------------------------------------
class ParteCambios:
    def __init__(self, d: dict) -> None:
        self.cambios = d["cambios"]

    @property
    def dura(self) -> float:
        return T_DONUT - T_CAMBIOS

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), "Endurecer: lo que cambio en la configuración", font=kit.fuente(27, "SemiBold"), fill=b.NIEVE)
        dr.text((0, 40), "Sin tocar el código de nadie: solo listas de algoritmos, claves nuevas y permisos.",
                font=kit.fuente(18), fill=b.ESCARCHA)
        f = kit.mono(16)
        pares = [(fich, par) for fich, ps in self.cambios.items() for par in ps]
        n = len(pares)
        y, fich_actual = 100, None
        for k, (fich, (antes, despues)) in enumerate(pares):
            alfa = min(1.0, max(0.0, (t - 0.2 - k * 2.4 / n) / 0.3))
            if alfa <= 0:
                break
            if fich != fich_actual:
                y += 10 if fich_actual else 0
                dr.text((0, y), fich, font=kit.fuente(19, "Bold"), fill=b.HIELO)
                y += 32
                fich_actual = fich
            for signo, linea, color in (("-", antes, b.PELIGRO), ("+", despues, b.OK)):
                fondo = b.mezcla(b.ABISMO, color, 0.14 * alfa)
                dr.rectangle((0, y - 2, ANCHO, y + 24), fill=fondo)
                dr.text((10, y + 11), signo, font=kit.mono(18, "Bold"), fill=b.mezcla(b.ABISMO, color, alfa),
                        anchor="lm")
                dr.text((36, y + 11), linea, font=f, fill=b.mezcla(b.ABISMO, b.NIEVE, alfa), anchor="lm")
                y += 28
            y += 6
        return img


# ---------------------------------------------------------------------------
# 3 · Donuts antes / después
# ---------------------------------------------------------------------------
def _donut(dr: ImageDraw.ImageDraw, c: tuple[float, float], radio: int, grosor: int, r: dict, frac: float) -> None:
    caja = (c[0] - radio, c[1] - radio, c[0] + radio, c[1] + radio)
    dr.ellipse(caja, fill=b.mezcla(b.ABISMO, b.GRIETA, 0.6))
    angulo = -90.0
    for sem in ("rojo", "ambar", "verde"):
        barrido = 360 * r[sem] / r["total"] * frac
        if barrido > 0:
            dr.pieslice(caja, angulo, angulo + barrido, fill=COLOR[sem])
            for a in (angulo, angulo + barrido):          # hueco de 2 px entre segmentos
                rad = math.radians(a)
                dr.line((c[0], c[1], c[0] + (radio + 2) * math.cos(rad), c[1] + (radio + 2) * math.sin(rad)),
                        fill=b.ABISMO, width=3)
        angulo += barrido
    dr.ellipse((c[0] - radio + grosor, c[1] - radio + grosor, c[0] + radio - grosor, c[1] + radio - grosor),
               fill=b.ABISMO)


class ParteDonut:
    def __init__(self, d: dict) -> None:
        self.d = d

    @property
    def dura(self) -> float:
        return DURACION - T_DONUT

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), "Antes y después: cuánto de mi criptografía es vulnerable", font=kit.fuente(27, "SemiBold"),
                fill=b.NIEVE)
        dr.text((0, 40), "Vulnerable = rojo + ámbar: lo que Shor, Grover o el tiempo ya tocan.",
                font=kit.fuente(18), fill=b.ESCARCHA)
        frac = kit.suavizar(min(1.0, max(0.0, (t - 0.2) / 1.2)))
        radio, grosor, cy = 175, 58, 310
        for k, estado in enumerate(("antes", "despues")):
            e = self.d["estados"][estado]
            r = e["resumen"]
            cx = ANCHO * (0.25 + 0.5 * k)
            dr.text((cx, 100), "Antes" if estado == "antes" else "Después", font=kit.fuente(24, "Bold"),
                    fill=b.NIEVE, anchor="ma")
            _donut(dr, (cx, cy), radio, grosor, r, frac)
            dr.text((cx, cy - 8), f"{r['pct_vulnerable'] * frac:.0f} %", font=kit.fuente(52, "Bold"), fill=b.NIEVE,
                    anchor="mm")
            dr.text((cx, cy + 38), "vulnerable", font=kit.fuente(19), fill=b.ESCARCHA, anchor="mm")
            ancho_pie = sum(30 + kit.fuente(18, "Medium").getlength(_cuenta(r, s)) + 30
                            for s in ("rojo", "ambar", "verde")) - 30
            _pie_resumen(dr, cx - ancho_pie / 2, cy + radio + 34, r, tam=18)
            dr.text((cx, cy + radio + 66), f"{r['total']} hallazgos", font=kit.fuente(16), fill=b.ESCARCHA,
                    anchor="ma")
        dr.text((ANCHO / 2, cy), "→", font=kit.mono(54, "Bold"), fill=b.HIELO, anchor="mm")
        if t > 1.6:
            alfa = min(1.0, (t - 1.6) / 0.4)
            y = ALTO - 104
            kit.caja(dr, (0, y, ANCHO, ALTO), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45 * alfa),
                     borde=b.mezcla(b.ABISMO, b.GRIETA, alfa))
            rojos = self.d["mejora"]["rojos"]
            dr.text((24, y + 26), f"Rojos: de {rojos[0]} a {rojos[1]}. Intercambio de claves: ML-KEM híbrido en TLS y "
                    "SSH.",
                    font=kit.fuente(22, "Bold"), fill=b.mezcla(b.ABISMO, b.OK, alfa))
            dr.text((24, y + 64), "Lo ámbar que queda es honesto: Ed25519 y P-384 firman en clásico porque aún no hay "
                    "firma PQC en OpenSSH ni en la web.", font=kit.fuente(17), fill=b.mezcla(b.ABISMO, b.NIEVE, alfa))
        return img


def partes(d: dict) -> tuple[ParteSemaforo, ParteCambios, ParteDonut]:
    return ParteSemaforo(d), ParteCambios(d), ParteDonut(d)


def _con_margen(img: Image.Image, margen: int = 40) -> Image.Image:
    lienzo = Image.new("RGB", (img.width + 2 * margen, img.height + 2 * margen), b.ABISMO)
    lienzo.paste(img, (margen, margen))
    return lienzo


def imagenes(d: dict, carpeta: Path) -> None:
    """Las imágenes estáticas son el último fotograma de cada parte del clip."""
    semaforo, cambios, donut = partes(d)
    _con_margen(semaforo.dibujar(99)).save(carpeta / "fase8_semaforo.png", optimize=True)
    _con_margen(cambios.dibujar(cambios.dura)).save(carpeta / "fase8_cambios.png", optimize=True)
    _con_margen(donut.dibujar(donut.dura)).save(carpeta / "fase8_donut.png", optimize=True)


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_8.mp4"
    d = _datos()
    base = kit.marco(escena(d))
    semaforo, cambios, donut = partes(d)
    a, z = d["estados"]["antes"]["resumen"], d["estados"]["despues"]["resumen"]
    subtitulos = (
        (0.0, f"Fase 8: inventario de MI laboratorio. Solo hosts de la lista blanca. {a['rojo']} hallazgos en rojo."),
        (T_CAMBIOS, "Endurecer es cambiar listas: TLS 1.3, ML-KEM híbrido en TLS y SSH, claves nuevas, chmod 600."),
        (T_DONUT, f"De {a['pct_vulnerable']:.0f} % a {z['pct_vulnerable']:.0f} % vulnerable. Lo que queda: "
                  "firmas clásicas que aún no tienen relevo."),
    )

    def sub(t: float) -> tuple[int, float]:
        i = max(k for k, (ti, _) in enumerate(subtitulos) if ti <= t)
        ini = subtitulos[i][0]
        fin = subtitulos[i + 1][0] if i + 1 < len(subtitulos) else DURACION
        alfa = min(1.0, (fin - t) / 0.25) if i == 0 else min(1.0, (t - ini) / 0.25, (fin - t) / 0.25)
        return i, round(max(0.0, alfa), 2)

    def panel(t: float) -> Image.Image:
        if t < T_CAMBIOS:
            return semaforo.dibujar(t)
        if t < T_DONUT:
            img = cambios.dibujar(t - T_CAMBIOS)
            if t < T_CAMBIOS + CRUCE:
                img = Image.blend(semaforo.dibujar(T_CAMBIOS - 0.01), img, (t - T_CAMBIOS) / CRUCE)
            return img
        img = donut.dibujar(t - T_DONUT)
        if t < T_DONUT + CRUCE:
            img = Image.blend(cambios.dibujar(T_DONUT - T_CAMBIOS - 0.01), img, (t - T_DONUT) / CRUCE)
        return img

    with kit.Clip(salida) as clip:
        for n in range(int(DURACION * kit.FPS)):
            t = n / kit.FPS
            s_idx, s_alfa = sub(t)
            img = base.copy()
            img.paste(panel(t), ORIGEN)
            kit.subtitulo(img, subtitulos[s_idx][1], s_alfa)
            clip.add(kit.fundido(img, min(1.0, t / 0.4, (DURACION - t) / 0.4)))
    return salida


if __name__ == "__main__":
    print(construir())
