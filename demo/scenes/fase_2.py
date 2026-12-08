"""Clip de la Fase 2: las mariposas de la NTT y la carrera ingenua vs NTT.

Parte A (0-6,4 s): una NTT de 16 puntos módulo 97 con números REALES (los
coeficientes de entrada son los dígitos de π). Las mariposas se encienden capa a
capa y un zoom enseña la cuenta exacta de la mariposa activa.
Parte B (6,4-12 s): la gráfica del benchmark real (demo/assets/fase2.json)
dibujándose y la verificación NTT == ingenua == kyber-py.
Parte C (12-15 s, nueva en v2): LWE explicado con una imagen (demo/assets/fase2_lwe.png),
con un LWE reducido resuelto de verdad: sin ruido sale el secreto; con ruido, Gauss falla.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from cryptoserac.math.ntt_generico import NTTNegaciclica
from demo import kit

DURACION = 15.0
T_B = 6.4            # empieza la parte B
T_C = 12.0           # empieza la parte C (LWE)
CRUCE = 0.3          # fundido entre partes
ANCHO, ALTO = kit.IZQ[2] - kit.IZQ[0] - 40, kit.IZQ[3] - kit.IZQ[1] - 40  # contenido del panel izquierdo
ORIGEN = (kit.IZQ[0] + 20, kit.IZQ[1] + 20)

PI = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3]  # entrada: dígitos de π
N_MINI, Q_MINI = 16, 97


def _datos() -> dict:
    ruta = kit.ASSETS / "fase2.json"
    if not ruta.exists():
        from cryptoserac.math.demo import ejecutar

        ejecutar()
    return json.loads(ruta.read_text(encoding="utf-8"))


def _es(x: float, dec: int = 1) -> str:
    return f"{x:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def escena(d: dict) -> kit.Escena:
    return kit.Escena(
        fase=2, nombre="Las matemáticas: anillos y NTT",
        sistemas=[f"Python {d['python']} puro, sin librerías de cripto", "NumPy y kyber-py solo como referencia",
                  "pytest + hypothesis"],
        tecnicas=["Aritmética modular en Z_q (q = 3329)", "Anillo negacíclico: X²⁵⁶ = −1",
                  "NTT de FIPS 203 (ζ = 17, bit-reverse)", "Tests de propiedades con miles de casos"],
        ingenieria=["De O(n²) a O(n·log n)", "Tablas de raíces precalculadas", "Barrett: módulo sin dividir",
                    "NTT incompleta: 7 capas + multiplicación base"],
    )


# ---------------------------------------------------------------------------
# Parte A: diagrama de mariposas
# ---------------------------------------------------------------------------
class Mariposas:
    X0, DX = 70, 196          # columnas de nodos
    Y0, Y1 = 150, 760         # filas
    R = 16

    def __init__(self) -> None:
        self.t = NTTNegaciclica(N_MINI, Q_MINI)
        self.estados = self.t.ntt_por_capas(PI)
        self.lista = self.t.mariposas()                   # (capa, j, j+len, ζ)
        self.capas = len(self.estados) - 1
        self.por_capa = N_MINI // 2
        self.dy = (self.Y1 - self.Y0) / (N_MINI - 1)

    def xy(self, col: int, fila: int) -> tuple[float, float]:
        return self.X0 + col * self.DX, self.Y0 + fila * self.dy

    def dibujar(self, hechas: int) -> Image.Image:
        """hechas = número de mariposas ya calculadas (0..32). La activa es la última hecha."""
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        d = ImageDraw.Draw(img)
        f_mono = kit.mono(15, "Bold")
        activa = self.lista[hechas - 1] if hechas else None

        # Cabecera
        d.text((0, 0), "La NTT en miniatura: 16 coeficientes · 4 capas · módulo 97",
               font=kit.fuente(27, "SemiBold"), fill=b.NIEVE)
        d.text((0, 40), "En ML-KEM: 256 coeficientes · 7 capas · 896 mariposas · módulo 3329",
               font=kit.fuente(21), fill=b.ESCARCHA)
        nombres = ["f (dígitos de π)", "capa 1", "capa 2", "capa 3", "NTT(f)"]
        for c, nombre in enumerate(nombres):
            d.text((self.xy(c, 0)[0], self.Y0 - 34), nombre, font=kit.fuente(18, "Medium"),
                   fill=b.NIEVE if c == self.capas else b.ESCARCHA, anchor="ms")

        # Líneas de las mariposas
        pendiente = b.mezcla(b.GRIETA, b.ABISMO, 0.2)
        hecha = b.mezcla(b.HIELO, b.ABISMO, 0.55)
        for k, (capa, j, jl, _) in enumerate(self.lista):
            color, ancho = (pendiente, 2) if k >= hechas else (hecha, 2)
            if activa and k == hechas - 1:
                color, ancho = b.HIELO, 4
            for a, c in ((j, j), (j, jl), (jl, j), (jl, jl)):
                d.line((*self.xy(capa, a), *self.xy(capa + 1, c)), fill=color, width=ancho)

        # Nodos: un valor aparece cuando su mariposa ya se ha calculado
        calculados = {(0, r) for r in range(N_MINI)}
        for capa, j, jl, _ in self.lista[:hechas]:
            calculados |= {(capa + 1, j), (capa + 1, jl)}
        for c in range(self.capas + 1):
            for r in range(N_MINI):
                x, y = self.xy(c, r)
                caja = (x - self.R, y - self.R, x + self.R, y + self.R)
                es_salida_activa = activa and c == activa[0] + 1 and r in (activa[1], activa[2])
                if (c, r) not in calculados:
                    d.ellipse(caja, fill=b.ABISMO, outline=b.GRIETA, width=2)
                    continue
                fondo = b.HIELO if es_salida_activa else b.mezcla(b.PROFUNDO, b.ABISMO, 0.35)
                d.ellipse(caja, fill=fondo, outline=b.HIELO, width=2)
                d.text((x, y), str(self.estados[c][r]), font=f_mono,
                       fill=b.NOCHE if es_salida_activa else b.NIEVE, anchor="mm")

        self._zoom(d, activa, hechas)
        return img

    def _zoom(self, d: ImageDraw.ImageDraw, activa, hechas: int) -> None:
        """Recuadro con la cuenta exacta de la mariposa activa."""
        x0, y0, x1 = 900, 120, ANCHO - 6
        kit.caja(d, (x0, y0, x1, y0 + 390), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.4))
        d.text((x0 + 24, y0 + 20), "Una mariposa", font=kit.fuente(25, "Bold"), fill=b.NIEVE)
        # Mini diagrama
        ax, bx = x0 + 60, x1 - 70
        ya, yb = y0 + 100, y0 + 190
        for p, q in (((ax, ya), (bx, ya)), ((ax, ya), (bx, yb)), ((ax, yb), (bx, ya)), ((ax, yb), (bx, yb))):
            d.line((*p, *q), fill=b.HIELO, width=3)
        for x, y, t in ((ax, ya, "a"), (ax, yb, "b"), (bx, ya, "a+ζb"), (bx, yb, "a−ζb")):
            d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=b.HIELO)
            d.text((x - 18 if x == ax else x + 18, y), t, font=kit.mono(19, "Bold"), fill=b.NIEVE,
                   anchor="rm" if x == ax else "lm")
        d.text(((ax + bx) / 2, (ya + yb) / 2 - 22), "ζ", font=kit.fuente(22, "Bold"), fill=b.ESCARCHA, anchor="mm")
        if activa:
            capa, j, jl, z = activa
            a, bb = self.estados[capa][j], self.estados[capa][jl]
            s, r = self.estados[capa + 1][j], self.estados[capa + 1][jl]
            f = kit.mono(20)
            d.text((x0 + 24, y0 + 236), f"a = {a}   b = {bb}   ζ = {z}", font=f, fill=b.ESCARCHA)
            d.text((x0 + 24, y0 + 276), f"{a} + {z}·{bb} ≡ {s}", font=kit.mono(22, "Bold"), fill=b.NIEVE)
            d.text((x0 + 24, y0 + 312), f"{a} − {z}·{bb} ≡ {r}", font=kit.mono(22, "Bold"), fill=b.NIEVE)
            d.text((x0 + 24, y0 + 350), "(mod 97) · 1 multiplicación", font=kit.fuente(18), fill=b.ESCARCHA)
        # Contadores
        capa_txt = f"Capa {min(self.capas, hechas // self.por_capa + (1 if hechas % self.por_capa else 0)) or 1}"
        d.text((x0 + 4, y0 + 430), f"{capa_txt} de {self.capas}", font=kit.fuente(32, "Bold"), fill=b.NIEVE)
        d.text((x0 + 4, y0 + 478), f"Mariposas: {hechas} / {len(self.lista)}", font=kit.fuente(23),
               fill=b.ESCARCHA)
        d.text((x0 + 4, y0 + 514), "Cada capa: n/2 mariposas", font=kit.fuente(23), fill=b.ESCARCHA)
        d.text((x0 + 4, y0 + 550), "Capas: log₂ n", font=kit.fuente(23), fill=b.ESCARCHA)
        d.text((x0 + 4, y0 + 600), "Total: n/2 · log₂ n", font=kit.fuente(24, "SemiBold"), fill=b.HIELO)


# ---------------------------------------------------------------------------
# Parte B: benchmark + verificación
# ---------------------------------------------------------------------------
def tira_verificacion(img: Image.Image, d: dict, frac: float) -> None:
    """Barra 'NTT == ingenua == kyber-py' que se llena (acelerada)."""
    v = d["verificacion"]
    n = round(v["pares"] * frac)
    draw = ImageDraw.Draw(img)
    x0, y0 = 30, ALTO - 104
    x1 = ANCHO - 30
    kit.caja(draw, (x0, y0, x1, y0 + 90), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.4))
    listo = frac >= 1
    icono, color = ("✓", b.OK) if listo else ("…", b.ESCARCHA)
    draw.text((x0 + 26, y0 + 28), icono, font=kit.mono(30, "Bold"), fill=color, anchor="lm")
    ref = " · == kyber-py" if v.get("ntt_igual_kyber_py") is not None else ""
    draw.text((x0 + 64, y0 + 28), f"NTT == ingenua{ref}", font=kit.fuente(25, "SemiBold"), fill=b.NIEVE,
              anchor="lm")
    draw.text((x1 - 26, y0 + 28), f"{_es(n, 0)} / {_es(v['pares'], 0)} pares aleatorios",
              font=kit.mono(22), fill=b.NIEVE, anchor="rm")
    bx0, bx1, by = x0 + 26, x1 - 26, y0 + 64
    draw.rounded_rectangle((bx0, by, bx1, by + 10), radius=5, fill=b.GRIETA)
    if n:
        draw.rounded_rectangle((bx0, by, bx0 + (bx1 - bx0) * frac, by + 10), radius=5,
                               fill=b.OK if listo else b.HIELO)


def construir(salida: Path | None = None) -> Path:
    from cryptoserac.math.graficas import GraficaCrecimiento

    salida = salida or kit.CLIPS / "fase_2.mp4"
    d = _datos()
    base = kit.marco(escena(d))
    mar = Mariposas()
    graf = GraficaCrecimiento(d["crecimiento"], tam_px=(ANCHO, ALTO - 120))
    acel = d["mlkem"]["aceleracion"]
    t_verif = d["verificacion"].get("segundos", 0.0)

    subtitulos = (
        (0.0, "Un polinomio de ML-KEM son 256 números módulo 3329. Aquí, uno de 16 para que se vea."),
        (2.1, "La NTT los mezcla por capas de «mariposas»: cada una saca a + ζ·b y a − ζ·b."),
        (4.3, "Tras log₂ n capas, multiplicar polinomios es casi multiplicar número a número."),
        (T_B, f"El método directo cuesta n²; con la NTT, n·log n. Con n = 256 ya es ×{acel:.0f} más rápido."),
        (9.7, "Y el resultado es idéntico: miles de pares aleatorios, también contra kyber-py."),
        (T_C, "LWE: sin ruido, Gauss recupera el secreto. Con un ruido de ±2, el resultado no se parece."),
        (13.6, "Con una base mala, ni redondear sirve: el punto más cercano se pierde."),
    )
    # Ritmo de la parte A: 4 capas × 8 mariposas entre 0,6 s y 5,6 s.
    a_ini, a_fin = 0.6, 5.6
    # Parte B: gráfica de 6,7 a 9,9 s; verificación (acelerada) de 9,9 a 11,2 s.
    g_ini, g_fin, v_ini, v_fin = T_B + 0.3, 9.9, 9.9, 11.2
    factor = t_verif / (v_fin - v_ini) if t_verif else 0

    def sub(t: float) -> tuple[int, float]:
        i = max(k for k, (ti, _) in enumerate(subtitulos) if ti <= t)
        ini = subtitulos[i][0]
        fin = subtitulos[i + 1][0] if i + 1 < len(subtitulos) else DURACION
        alfa = min(1.0, (fin - t) / 0.25) if i == 0 else min(1.0, (t - ini) / 0.25, (fin - t) / 0.25)
        return i, round(max(0.0, alfa), 2)

    def clave_a(t: float) -> int:
        """Número de mariposas hechas en el instante t."""
        frac = (t - a_ini) / (a_fin - a_ini)
        return max(0, min(len(mar.lista), int(frac * len(mar.lista)) + (1 if frac > 0 else 0)))

    def clave_b(t: float) -> tuple[float, float]:
        p = round(kit.suavizar((t - g_ini) / (g_fin - g_ini)), 3)
        vf = round(max(0.0, min(1.0, (t - v_ini) / (v_fin - v_ini))), 3) if t >= v_ini - 0.2 else -1.0
        return p, vf

    cache_a: dict[int, Image.Image] = {}
    cache_b: dict[tuple, Image.Image] = {}

    def img_a(hechas: int) -> Image.Image:
        if hechas not in cache_a:
            cache_a[hechas] = mar.dibujar(hechas)
        return cache_a[hechas]

    def img_b(clave: tuple[float, float]) -> Image.Image:
        if clave not in cache_b:
            p, vf = clave
            img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
            img.paste(graf.dibujar(p), (0, 0))
            if vf >= 0:
                tira_verificacion(img, d, vf)
            cache_b[clave] = img
        return cache_b[clave]

    lwe_png = kit.ASSETS / "fase2_lwe.png"
    if not lwe_png.exists():
        from cryptoserac.math import lwe

        lwe.imagen(lwe_png)
    lwe_img = Image.open(lwe_png).convert("RGB")
    k = min(ANCHO / lwe_img.width, ALTO / lwe_img.height)
    lwe_img = lwe_img.resize((round(lwe_img.width * k), round(lwe_img.height * k)), Image.LANCZOS)
    img_c = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
    img_c.paste(lwe_img, ((ANCHO - lwe_img.width) // 2, (ALTO - lwe_img.height) // 2))

    def estado_panel(t: float) -> tuple:
        if t >= T_C:
            return ("y", round(min(1.0, (t - T_C) / CRUCE), 2))  # fundido B -> C y luego C fija
        if t < T_B:
            return ("a", clave_a(t))
        if t < T_B + CRUCE:  # fundido cruzado A -> B
            return ("x", round((t - T_B) / CRUCE, 2), clave_b(t))
        return ("b", clave_b(t))

    def panel(estado: tuple) -> Image.Image:
        if estado[0] == "a":
            return img_a(estado[1])
        if estado[0] == "x":
            return Image.blend(img_a(len(mar.lista)), img_b(estado[2]), estado[1])
        if estado[0] == "y":
            return img_c if estado[1] >= 1 else Image.blend(img_b(clave_b(T_C - 0.01)), img_c, estado[1])
        return img_b(estado[1])

    n_frames = int(DURACION * kit.FPS)
    with kit.Clip(salida) as clip:
        for i in range(n_frames):
            t = i / kit.FPS
            estado = estado_panel(t)
            s_idx, s_alfa = sub(t)
            fade = round(min(1.0, t / 0.4, (DURACION - t) / 0.4), 2)
            con_insignia = v_ini - 0.2 <= t < v_fin + 0.6 and factor >= 1.5
            clave = (estado, s_idx, s_alfa, fade, con_insignia)

            def dibujar(estado=estado, s_idx=s_idx, s_alfa=s_alfa, fade=fade, con_insignia=con_insignia):
                img = base.copy()
                img.paste(panel(estado), ORIGEN)
                if con_insignia:
                    kit.insignia(img, f"x{factor:.0f}",
                                 f"{_es(d['verificacion']['pares'], 0)} pares · {_es(t_verif)} s reales")
                kit.subtitulo(img, subtitulos[s_idx][1], s_alfa)
                return kit.fundido(img, fade)

            clip.add_cache(clave, dibujar)
    graf.cerrar()
    return salida


if __name__ == "__main__":
    print(construir())
