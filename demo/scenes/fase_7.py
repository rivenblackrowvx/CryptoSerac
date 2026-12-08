"""Clip de la Fase 7: la tabla de ProVerif y las trazas de ataque dibujadas como diagramas de secuencia.

1. (0-4 s)   9 escenarios del handshake v2: secreto y autenticación, verde/rojo frente a lo esperado.
2. (4-8 s)   Versión sin firma: el hombre en medio que encuentra ProVerif, flecha a flecha.
3. (8-12 s)  Solo ECDSA tras el Q-Day: el atacante falsifica la firma con Shor. La cura: ML-DSA.
(12 s: el vídeo final tiene que caber en 120 s con todas las fases.)
Datos reales: demo/assets/fase7.json (lo genera `run.py --fase 7`).
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from demo import kit

DURACION = 12.0
T_SIN, T_QDAY = 4.0, 8.0
CRUCE = 0.3
ANCHO, ALTO = kit.IZQ[2] - kit.IZQ[0] - 40, kit.IZQ[3] - kit.IZQ[1] - 40
ORIGEN = (kit.IZQ[0] + 20, kit.IZQ[1] + 20)
ROTOS = {"solo_ecdsa_qday", "sin_firma"}


def _datos() -> dict:
    ruta = kit.ASSETS / "fase7.json"
    if not ruta.exists():
        from cryptoserac.formal.demo import ejecutar

        ejecutar()
    return json.loads(ruta.read_text(encoding="utf-8"))


def escena(d: dict) -> kit.Escena:
    return kit.Escena(
        fase=7, nombre="Verificación formal con ProVerif",
        sistemas=["ProVerif 2.05 compilado con OCaml", "Python lanza ProVerif e interpreta la salida",
                  f"primitivas.pvl + {d['n_escenarios']} escenarios .pv"],
        tecnicas=["Modelo Dolev-Yao: el atacante es la red", "Secreto: query attacker(secretoC)",
                  "Autenticación: correspondencia de eventos"],
        ingenieria=["Shor modelado: rompe curva y ECDSA", "Perfil firmado: downgrade imposible",
                    "Dos versiones rotas a propósito"],
    )


def _pildora(dr: ImageDraw.ImageDraw, xy: tuple[float, float], valor: bool | None) -> None:
    if valor is None:
        dr.text((xy[0] + 70, xy[1]), "—", font=kit.fuente(22), fill=b.mezcla(b.ESCARCHA, b.ABISMO, 0.4),
                anchor="mm")
        return
    color = b.OK if valor else b.PELIGRO
    texto = "se cumple" if valor else "ataque"
    dr.rounded_rectangle((xy[0], xy[1] - 17, xy[0] + 140, xy[1] + 17), radius=17, fill=b.mezcla(b.ABISMO, color, 0.25),
                         outline=color, width=2)
    dr.text((xy[0] + 70, xy[1]), texto, font=kit.fuente(19, "Bold"), fill=b.NIEVE, anchor="mm")


# ---------------------------------------------------------------------------
# 1 · Tabla
# ---------------------------------------------------------------------------
class ParteTabla:
    COLS = (0, 700, 880, 1090)

    def __init__(self, d: dict) -> None:
        self.d = d
        self.esc = d["escenarios"]

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), f"¿Qué demuestra ProVerif? {self.d['n_escenarios']} escenarios, "
                f"{self.d['n_propiedades']} propiedades", font=kit.fuente(27, "SemiBold"), fill=b.NIEVE)
        dr.text((0, 40), "Atacante Dolev-Yao: lee, borra, cambia e inventa cualquier mensaje. "
                "Shor, solo si se lo damos.", font=kit.fuente(19), fill=b.ESCARCHA)
        for x, titulo in zip(self.COLS, ("escenario", "secreto", "autenticación", "¿esperado?"), strict=True):
            dr.text((x + (70 if x in self.COLS[1:3] else 0), 96), titulo, font=kit.fuente(19, "SemiBold"),
                    fill=b.ESCARCHA, anchor="ma" if x in self.COLS[1:3] else "la")
        dr.line((0, 126, ANCHO, 126), fill=b.GRIETA, width=2)
        alto_fila = (ALTO - 140 - 44) // len(self.esc)
        visibles = int(len(self.esc) * min(1.0, max(0.0, t - 0.3) / 2.6)) + (1 if t > 0.3 else 0)
        y = 136
        for k, e in enumerate(self.esc[:visibles]):
            if e["escenario"] in ROTOS and self.esc[k - 1]["escenario"] not in ROTOS:
                f_et = kit.fuente(15)
                ancho_et = f_et.getlength("rotas a propósito") + 12
                dr.line((ancho_et, y - 2, ANCHO, y - 2), fill=b.mezcla(b.PELIGRO, b.ABISMO, 0.5), width=1)
                dr.text((0, y - 2), "rotas a propósito", font=f_et, fill=b.mezcla(b.PELIGRO, b.ABISMO, 0.2),
                        anchor="lm")
            props = {f["propiedad"]: f for f in e["filas"]}
            yc = y + alto_fila / 2
            dr.text((0, yc - 12), f"{k + 1}. {e['titulo']}", font=kit.fuente(21, "Medium"), fill=b.NIEVE, anchor="lm")
            dr.text((26, yc + 14), e["explicacion"], font=kit.fuente(16), fill=b.ESCARCHA, anchor="lm")
            for x, prop in ((self.COLS[1], "secreto"), (self.COLS[2], "autenticación")):
                _pildora(dr, (x, yc), props[prop]["cumple"] if prop in props else None)
            ok = all(f["como_esperabamos"] for f in e["filas"])
            dr.text((self.COLS[3] + 50, yc), "✓" if ok else "✗", font=kit.mono(28, "Bold"),
                    fill=b.OK if ok else b.PELIGRO, anchor="mm")
            y += alto_fila
        if visibles >= len(self.esc):
            nota = ("Todo como esperábamos: los ataques solo aparecen sin ML-KEM y curva a la vez, sin firma, "
                    "o con firma solo clásica." if self.d["todo_como_esperado"] else "¡Algo no sale como esperábamos!")
            dr.text((0, ALTO - 26), nota, font=kit.fuente(18), fill=b.ESCARCHA)
        return img


# ---------------------------------------------------------------------------
# 2 y 3 · Traza como diagrama de secuencia
# ---------------------------------------------------------------------------
def _flecha(dr: ImageDraw.ImageDraw, x1: float, x2: float, y: float, color: str, frac: float) -> None:
    xf = x1 + (x2 - x1) * frac
    dr.line((x1, y, xf, y), fill=color, width=4)
    if frac >= 0.999:
        s = 1 if x2 > x1 else -1
        dr.polygon([(x2, y), (x2 - s * 18, y - 10), (x2 - s * 18, y + 10)], fill=color)


class ParteDiagrama:
    X = {"cliente": 130, "atacante": 690, "servidor": 1120}
    PASO = 0.6
    INICIO = 0.3

    def __init__(self, d: dict, nombre: str, titulo: str, cura: tuple[str, str]) -> None:
        self.pasos = d["trazas"][nombre]["pasos"]
        self.titulo, self.cura = titulo, cura
        self.sub = d["trazas"][nombre]["titulo"]

    @property
    def dura(self) -> float:
        return self.INICIO + self.PASO * len(self.pasos) + 0.8

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), self.titulo, font=kit.fuente(27, "SemiBold"), fill=b.NIEVE)
        dr.text((0, 40), f"Traza real de ProVerif · {self.sub}", font=kit.fuente(19), fill=b.ESCARCHA)
        y_cab, y_fin = 92, ALTO - 150
        for quien, x in self.X.items():                                   # cabeceras y líneas de vida
            color = b.PELIGRO if quien == "atacante" else (b.HIELO if quien == "cliente" else b.ESCARCHA)
            kit.caja(dr, (x - 110, y_cab, x + 110, y_cab + 52), fondo=b.mezcla(b.ABISMO, color, 0.15), borde=color)
            dr.text((x, y_cab + 26), quien.capitalize(), font=kit.fuente(22, "Bold"), fill=b.NIEVE, anchor="mm")
            if quien == "servidor":
                for yy in range(y_cab + 60, y_fin, 22):
                    dr.line((x, yy, x, yy + 10), fill=b.mezcla(b.ESCARCHA, b.ABISMO, 0.5), width=2)
                dr.text((x, y_fin + 8), "ni se entera", font=kit.fuente(17), fill=b.ESCARCHA, anchor="ma")
            else:
                dr.line((x, y_cab + 54, x, y_fin), fill=b.mezcla(color, b.ABISMO, 0.4), width=3)
        hueco = (y_fin - y_cab - 90) / max(1, len(self.pasos))
        for k, p in enumerate(self.pasos):
            t0 = self.INICIO + k * self.PASO
            if t < t0:
                break
            frac = min(1.0, (t - t0) / 0.3)
            y = y_cab + 110 + k * hueco
            color = b.PELIGRO if p["de"] == "atacante" else b.HIELO
            if p.get("falsifica_ecdsa"):
                color = b.AVISO
            x1, x2 = self.X[p["de"]], self.X[p["a"]]
            xt = min(x1, x2) + 24
            if x1 == x2:                                                  # nota sobre el propio atacante
                kit.caja(dr, (x1 - 200, y - 24, x1 + 200, y + 30), fondo=b.mezcla(b.ABISMO, b.PELIGRO, 0.3 * frac),
                         borde=b.PELIGRO)
                dr.text((x1, y + 3), p["texto"], font=kit.fuente(20, "Bold"), fill=b.NIEVE, anchor="mm")
                if frac >= 1:
                    caja = dr.textbbox((x1, y + 44), p["detalle"], font=kit.fuente(16), anchor="mm")
                    dr.rectangle((caja[0] - 6, caja[1] - 3, caja[2] + 6, caja[3] + 3), fill=b.ABISMO)  # tapa la línea
                    dr.text((x1, y + 44), p["detalle"], font=kit.fuente(16), fill=b.ESCARCHA, anchor="mm")
                continue
            _flecha(dr, x1, x2, y, color, frac)
            dr.text((xt, y - 34), f"{k + 1}. {p['texto']}", font=kit.fuente(19, "SemiBold"), fill=b.NIEVE)
            if frac >= 1:
                dr.text((xt, y + 12), p["detalle"], font=kit.fuente(16),
                        fill=b.AVISO if p.get("falsifica_ecdsa") else b.ESCARCHA)
        if t >= self.INICIO + self.PASO * len(self.pasos):
            kit.caja(dr, (0, ALTO - 104, ANCHO, ALTO), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45),
                     borde=b.mezcla(b.ABISMO, b.OK, 0.7))
            dr.text((24, ALTO - 78), self.cura[0], font=kit.fuente(22, "Bold"), fill=b.OK)
            dr.text((24, ALTO - 40), self.cura[1], font=kit.fuente(19), fill=b.NIEVE)
        return img


def partes(d: dict) -> tuple[ParteTabla, ParteDiagrama, ParteDiagrama]:
    sin = ParteDiagrama(d, "sin_firma", "Sin firma: hombre en medio sin romper nada",
                        ("La cura: comprobar la firma del transcript",
                         "Escenario 1: con la firma híbrida, secreto y autenticación quedan demostrados."))
    qday = ParteDiagrama(d, "solo_ecdsa_qday", "Solo ECDSA tras el Q-Day: Shor falsifica la firma",
                         ("La cura: exigir también ML-DSA",
                          "Escenario 2: con Shor rompiendo curva y ECDSA, secreto y autenticación aguantan."))
    return ParteTabla(d), sin, qday


def _con_margen(img: Image.Image, margen: int = 40) -> Image.Image:
    lienzo = Image.new("RGB", (img.width + 2 * margen, img.height + 2 * margen), b.ABISMO)
    lienzo.paste(img, (margen, margen))
    return lienzo


def imagenes(d: dict, carpeta: Path) -> None:
    """Las imágenes estáticas son el último fotograma de cada parte del clip."""
    tabla, sin, qday = partes(d)
    _con_margen(tabla.dibujar(99)).save(carpeta / "fase7_tabla.png", optimize=True)
    _con_margen(sin.dibujar(sin.dura)).save(carpeta / "fase7_ataque.png", optimize=True)
    _con_margen(qday.dibujar(qday.dura)).save(carpeta / "fase7_ataque_qday.png", optimize=True)


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_7.mp4"
    d = _datos()
    base = kit.marco(escena(d))
    tabla, sin, qday = partes(d)
    subtitulos = (
        (0.0, "Fase 7: ProVerif prueba el diseño contra un atacante que controla la red y tiene Shor."),
        (T_SIN, "Sin comprobar la firma, ProVerif encuentra al hombre en medio. El servidor ni se entera."),
        (T_QDAY, "Con solo ECDSA, Shor la falsifica. Por eso la firma también es híbrida: ML-DSA."),
    )

    def sub(t: float) -> tuple[int, float]:
        i = max(k for k, (ti, _) in enumerate(subtitulos) if ti <= t)
        ini = subtitulos[i][0]
        fin = subtitulos[i + 1][0] if i + 1 < len(subtitulos) else DURACION
        alfa = min(1.0, (fin - t) / 0.25) if i == 0 else min(1.0, (t - ini) / 0.25, (fin - t) / 0.25)
        return i, round(max(0.0, alfa), 2)

    def panel(t: float) -> Image.Image:
        if t < T_SIN:
            return tabla.dibujar(t)
        if t < T_QDAY:
            img = sin.dibujar(t - T_SIN)
            return Image.blend(tabla.dibujar(T_SIN - 0.01), img, (t - T_SIN) / CRUCE) if t < T_SIN + CRUCE else img
        img = qday.dibujar(t - T_QDAY)
        if t < T_QDAY + CRUCE:
            img = Image.blend(sin.dibujar(T_QDAY - T_SIN - 0.01), img, (t - T_QDAY) / CRUCE)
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
