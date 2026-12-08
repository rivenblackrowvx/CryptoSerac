"""Clip de la Fase 5 ⭐: ataque de canal lateral por tiempo (estilo KyberSlash).

1. (0-4,4 s)   El código vulnerable vs el corregido y la "huella" de la división en el núcleo E.
2. (4,4-8,4 s) TVLA: la curva |t| subiendo (vulnerable) frente a la plana (corregida) + histogramas.
3. (8,4-12 s)  La clave secreta revelándose coeficiente a coeficiente (256/256).
4. (12-14,5 s) El mismo ataque contra la versión corregida: solo adivina.
5. (14,5-17,5 s) Nuevo en v2: ¿hace falta preparar la CPU? |t| con y sin modo medición (fase5_modos.png).
Datos reales: demo/assets/fase5.json y fase5_mediciones.npz (los genera `run.py --fase 5`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from cryptoserac import branding as b
from cryptoserac.sidechannel import graficas as g
from demo import kit

DURACION = 17.5
T_TVLA, T_CLAVE, T_FIJA, T_MODOS = 4.4, 8.4, 12.0, 14.5
CRUCE = 0.3
ANCHO, ALTO = kit.IZQ[2] - kit.IZQ[0] - 40, kit.IZQ[3] - kit.IZQ[1] - 40
ORIGEN = (kit.IZQ[0] + 20, kit.IZQ[1] + 20)


def _clave(n: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in n)


def _datos() -> tuple[dict, dict]:
    ruta = kit.ASSETS / "fase5.json"
    if not ruta.exists():
        from cryptoserac.sidechannel.demo import ejecutar

        ejecutar()
    d = json.loads(ruta.read_text(encoding="utf-8"))
    npz = dict(np.load(kit.ASSETS / "fase5_mediciones.npz"))
    return d, npz


def _es(x: float, dec: int = 1) -> str:
    return f"{x:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _estado_cpu(d: dict) -> str:
    """Lo que dice el panel sale de los datos: con qué CPU se midió de verdad."""
    if d.get("modo_medicion"):
        return "Linux bare metal · governor performance · sin turbo"
    e = d.get("estado_cpu", {})
    gov = (e.get("governors") or ["?"])[0]
    return f"Linux bare metal · governor {gov} · turbo {'activo' if e.get('no_turbo') == '0' else 'apagado'}"


def escena(d: dict) -> kit.Escena:
    m = re.search(r"\d+\.\d+(\.\d+)?", d["compilador"])   # "gcc (GCC) 16.2.1 ..." -> "16.2.1"
    return kit.Escena(
        fase=5, nombre="Ataque de canal lateral por tiempo",
        sistemas=[f"gcc {m.group(0) if m else ''} -O2 · C llamado con cffi",
                  f"Intel Core 7 150U: núcleo P (CPU {d['cpu_p']}) y E (CPU {d['cpu_e']})",
                  _estado_cpu(d)],
        tecnicas=["TVLA / dudect: test t de Welch", "Ataque de plantillas con ciphertexts elegidos",
                  "Cronómetro de ciclos: rdtsc + lfence"],
        ingenieria=["Arreglo: multiplicar y desplazar (sin dividir)", "Barreras del compilador (asm volatile)",
                    f"Medidas en .npz comprimido ({_es(d['npz_bytes'] / 1e6)} MB)"],
    )


# ---------------------------------------------------------------------------
# 1 · Código + huella
# ---------------------------------------------------------------------------
class ParteHuella:
    ALTO_COD = 250

    def __init__(self, d: dict) -> None:
        self.huellas = {n: (h["bits"], h["ticks"]) for n, h in d["huellas"].items()}
        self.n_bits = len(next(iter(self.huellas.values()))[0])
        self.cache: dict[int, Image.Image] = {}

    def _codigo(self) -> Image.Image:
        img = Image.new("RGB", (ANCHO, self.ALTO_COD), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), "El mismo cálculo, Compress_10(w), escrito de dos formas", font=kit.fuente(26, "SemiBold"),
                fill=b.NIEVE)
        filas = ((b.PELIGRO, "✗", "vulnerable (KyberSlash2)", "((w << 10) + q/2) / q",
                  "divide entre q un dato secreto: la CPU emite `div`"),
                 (b.OK, "✓", "corregida (parche oficial)", "((w << 10) + 1665) * 1290167 >> 32",
                  "multiplicar y desplazar: tarda siempre lo mismo"))
        for k, (color, icono, titulo, codigo, nota) in enumerate(filas):
            y = 52 + k * 96
            kit.caja(dr, (0, y, ANCHO, y + 84), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45),
                     borde=b.mezcla(b.ABISMO, color, 0.7))
            dr.text((22, y + 42), icono, font=kit.mono(30, "Bold"), fill=color, anchor="lm")
            dr.text((62, y + 22), titulo, font=kit.fuente(19, "Medium"), fill=b.ESCARCHA, anchor="lm")
            dr.text((62, y + 56), codigo, font=kit.mono(23, "Bold"), fill=b.NIEVE, anchor="lm")
            dr.text((ANCHO - 22, y + 56), nota, font=kit.fuente(18), fill=b.ESCARCHA, anchor="rm")
        return img

    def dibujar(self, t: float) -> Image.Image:
        k = max(2, min(self.n_bits, int(2 + (self.n_bits - 2) * kit.suavizar((t - 0.8) / 2.6))))
        if k not in self.cache:
            img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
            img.paste(self._codigo(), (0, 0))
            parcial = {n: (bits[:k], ticks[:k]) for n, (bits, ticks) in self.huellas.items()}
            graf = g.figura_huella(parcial, tam_px=(ANCHO, ALTO - self.ALTO_COD - 10))
            img.paste(graf, (0, self.ALTO_COD + 10))
            self.cache[k] = img
        return self.cache[k]


# ---------------------------------------------------------------------------
# 2 · TVLA
# ---------------------------------------------------------------------------
class ParteTVLA:
    ANCHO_T = 760
    Y_GRAF = 76

    def __init__(self, d: dict, npz: dict) -> None:
        nombres = (g.E_DIV, g.E_FIJA, g.P_DIV)
        curvas = {n: d["tvla"][n] for n in nombres}
        # En estrecho, el título de matplotlib no cabe: lo dibujamos nosotros encima.
        self.graf = g.GraficaT(curvas, tam_px=(self.ANCHO_T, ALTO - self.Y_GRAF), titulo=False)
        tvlas = {}
        for n in (g.E_DIV, g.E_FIJA):
            k = _clave(n)
            c = npz[f"tvla_{k}_ciclos"]
            tvlas[n] = {"ciclos": c, "es_fija": npz[f"tvla_{k}_es_fija"], "t": d["tvla"][n]["t"],
                        "tope": float(np.percentile(c, 99))}
        alto_h = ALTO // 2 - 10
        self.hist = [g.figura_histogramas({n: tvlas[n]}, tam_px=(ANCHO - self.ANCHO_T - 20, alto_h), titulo=False)
                     for n in tvlas]
        self.cache: dict[float, Image.Image] = {}

    def dibujar(self, t: float) -> Image.Image:
        p = round(kit.suavizar((t - 0.3) / 3.0), 3)
        if p not in self.cache:
            img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
            dr = ImageDraw.Draw(img)
            dr.text((0, 0), "¿Hay fuga? Test t de Welch", font=kit.fuente(26, "SemiBold"), fill=b.NIEVE)
            dr.text((0, 38), "Entrada fija vs aleatoria · por encima de 4,5 hay fuga", font=kit.fuente(19),
                    fill=b.ESCARCHA)
            img.paste(self.graf.dibujar(p), (0, self.Y_GRAF))
            for k, h in enumerate(self.hist):
                img.paste(h, (self.ANCHO_T + 20, k * (ALTO // 2 + 10)))
            self.cache[p] = img
        return self.cache[p]


# ---------------------------------------------------------------------------
# 3 y 4 · La clave
# ---------------------------------------------------------------------------
class ParteClave:
    LADO, HUECO = 38, 4  # 16 filas × 42 px + cabecera caben en el panel

    def __init__(self, d: dict, nombre: str, titulo: str, nota: str) -> None:
        a = d["ataque"][nombre]
        self.estimado = np.array(a["estimado"])
        self.secreto = np.array(d["secreto"])[: len(self.estimado)]
        self.ok = np.array(a["acierto_por_coef"], dtype=bool)
        self.titulo, self.nota = titulo, nota
        self.medidas = a["medidas"] + a["medidas_perfil"]
        self.segundos = a["t_perfil"] + a["t_ataque"]
        self.n = len(self.estimado)
        self.cache: dict[int, Image.Image] = {}

    def dibujar(self, revelados: int) -> Image.Image:
        revelados = max(0, min(self.n, revelados))
        if revelados in self.cache:
            return self.cache[revelados]
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), self.titulo, font=kit.fuente(26, "SemiBold"), fill=b.NIEVE)
        dr.text((0, 40), self.nota, font=kit.fuente(19), fill=b.ESCARCHA)
        lado, hueco = self.LADO, self.HUECO
        x0, y0 = 0, 92
        f = kit.mono(18, "Bold")
        for i in range(self.n):
            fila, col = divmod(i, 16)
            x, y = x0 + col * (lado + hueco), y0 + fila * (lado + hueco)
            if i < revelados:
                color = b.OK if self.ok[i] else b.PELIGRO
                dr.rounded_rectangle((x, y, x + lado, y + lado), radius=6, fill=b.mezcla(b.ABISMO, color, 0.25),
                                     outline=color, width=2)
                dr.text((x + lado / 2, y + lado / 2), f"{int(self.estimado[i]):+d}".replace("+0", "0"), font=f,
                        fill=b.NIEVE, anchor="mm")
            else:
                dr.rounded_rectangle((x, y, x + lado, y + lado), radius=6, fill=b.ABISMO, outline=b.GRIETA, width=2)
        # Marcador a la derecha
        xm = x0 + 16 * (lado + hueco) + 30
        aciertos = int(self.ok[:revelados].sum())
        dr.text((xm, y0), "coeficientes", font=kit.fuente(22), fill=b.ESCARCHA)
        dr.text((xm, y0 + 30), f"{revelados}/{self.n}", font=kit.fuente(52, "Bold"), fill=b.NIEVE)
        dr.text((xm, y0 + 110), "aciertos", font=kit.fuente(22), fill=b.ESCARCHA)
        color = b.PELIGRO if aciertos > 0.9 * max(revelados, 1) else b.OK
        dr.text((xm, y0 + 140), f"{aciertos}", font=kit.fuente(52, "Bold"), fill=color)
        dr.text((xm, y0 + 230), "cada casilla: s_i, entre −2 y +2", font=kit.fuente(18), fill=b.ESCARCHA)
        dr.text((xm, y0 + 258), "verde = acierto · rojo = fallo", font=kit.fuente(18), fill=b.ESCARCHA)
        dr.text((xm, y0 + 310), f"{_es(self.medidas, 0)} medidas", font=kit.fuente(20, "Medium"), fill=b.NIEVE)
        dr.text((xm, y0 + 340), f"{_es(self.segundos)} s reales", font=kit.fuente(20, "Medium"), fill=b.NIEVE)
        self.cache[revelados] = img
        return img


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_5.mp4"
    d, npz = _datos()
    base = kit.marco(escena(d))
    huella = ParteHuella(d)
    tv = ParteTVLA(d, npz)
    clave = ParteClave(d, g.E_DIV, "La clave secreta, coeficiente a coeficiente (núcleo E, versión con div)",
                       "Ciphertexts elegidos + cronómetro + plantilla por tamaño del dividendo")
    fija = ParteClave(d, g.E_FIJA, "El mismo ataque contra la versión corregida",
                      "Sin fuga, la plantilla es plana: el atacante solo puede adivinar")
    t_div, t_fija = d["tvla"][g.E_DIV]["t"], d["tvla"][g.E_FIJA]["t"]
    lento = clave.segundos / (T_FIJA - 0.4 - (T_CLAVE + 0.4))

    subtitulos = (
        (0.0, "Fase 5: el código vulnerable divide entre q un dato secreto (el patrón de KyberSlash)."),
        (2.2, "En los núcleos E de este portátil, dividir tarda más cuanto más grande es el dividendo."),
        (T_TVLA, f"Test t de Welch: con la división, |t| sube hasta {_es(abs(t_div))}; corregida, {_es(abs(t_fija))}."),
        (T_CLAVE, f"Con ciphertexts elegidos y el cronómetro sacamos la clave: "
                  f"{clave.ok.sum()}/{clave.n} coeficientes."),
        (T_FIJA, f"Con la versión corregida, el mismo ataque solo adivina: {fija.ok.sum()}/{fija.n}."),
        (T_MODOS, "Sin tocar la CPU, la fuga del núcleo E se sigue viendo. La mínima del P, no."),
    )
    modos = None
    if (kit.ASSETS / "fase5_modos.png").exists():
        m = Image.open(kit.ASSETS / "fase5_modos.png").convert("RGB")
        k = min(ANCHO / m.width, ALTO / m.height)
        m = m.resize((round(m.width * k), round(m.height * k)), Image.LANCZOS)
        modos = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        modos.paste(m, ((ANCHO - m.width) // 2, (ALTO - m.height) // 2))
    fin = T_MODOS if modos is not None else DURACION

    def sub(t: float) -> tuple[int, float]:
        i = max(k for k, (ti, _) in enumerate(subtitulos) if ti <= t)
        ini = subtitulos[i][0]
        fin = subtitulos[i + 1][0] if i + 1 < len(subtitulos) else DURACION
        alfa = min(1.0, (fin - t) / 0.25) if i == 0 else min(1.0, (t - ini) / 0.25, (fin - t) / 0.25)
        return i, round(max(0.0, alfa), 2)

    def revelados(t: float, t0: float, t1: float, n: int) -> int:
        return int(n * kit.suavizar((t - t0) / (t1 - t0))) if t >= t0 else 0

    def panel(t: float) -> Image.Image:
        if t < T_TVLA:
            img = huella.dibujar(t)
            return img
        if t < T_CLAVE:
            img = tv.dibujar(t - T_TVLA)
            if t < T_TVLA + CRUCE:
                img = Image.blend(huella.dibujar(T_TVLA - 0.01), img, (t - T_TVLA) / CRUCE)
            return img
        if t < T_FIJA:
            img = clave.dibujar(revelados(t, T_CLAVE + 0.4, T_FIJA - 0.4, clave.n))
            if t < T_CLAVE + CRUCE:
                img = Image.blend(tv.dibujar(T_CLAVE - T_TVLA - 0.01), img, (t - T_CLAVE) / CRUCE)
            return img
        if t >= fin:
            final_fija = fija.dibujar(fija.n)
            return modos if t >= fin + CRUCE else Image.blend(final_fija, modos, (t - fin) / CRUCE)
        img = fija.dibujar(revelados(t, T_FIJA + 0.3, fin - 0.6, fija.n))
        if t < T_FIJA + CRUCE:
            img = Image.blend(clave.dibujar(clave.n), img, (t - T_FIJA) / CRUCE)
        return img

    with kit.Clip(salida) as clip:
        duracion = DURACION if modos is not None else T_MODOS
        for n_f in range(int(duracion * kit.FPS)):
            t = n_f / kit.FPS
            s_idx, s_alfa = sub(t)
            img = base.copy()
            img.paste(panel(t), ORIGEN)
            if T_CLAVE + 0.2 <= t < T_FIJA - 0.1 and 0 < lento < 1:
                detalle = f"{_es(clave.medidas, 0)} medidas en {_es(clave.segundos)} s reales"
                kit.insignia(img, f"x{_es(lento)}", detalle, texto="cámara lenta", icono="🐢")
            kit.subtitulo(img, subtitulos[s_idx][1], s_alfa)
            clip.add(kit.fundido(img, min(1.0, t / 0.4, (duracion - t) / 0.4)))
    tv.graf.cerrar()
    return salida


if __name__ == "__main__":
    print(construir())
