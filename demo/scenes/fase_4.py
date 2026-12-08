"""Clip de la Fase 4: por qué hay que migrar.

1. (0-4,2 s)     RSA-128 roto con Pollard rho (muy acelerado) + gráfica de tiempos por tamaño.
2. (4,2-7,2 s)   ECC de juguete con BSGS (nuevo en v2): la ley √n y P-256 vs P-384.
3. (7,2-10,6 s)  Shor en el simulador: el circuito real para N = 21 y su histograma.
4. (10,6-13,6 s) AES-ECB: nuestra imagen se sigue viendo; con AES-GCM, ruido.
5. (13,6-17 s)   Mismo nonce dos veces: recuperamos el mensaje secreto.
6. (17-19,5 s)   Collage "4 formas de romper criptografía mal usada" (nuevo en v2).
Datos reales: demo/assets/fase4.json (+ fase4_rsa_largo.json) e imágenes fase4_*.png.
"""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from demo import kit

DURACION = 19.5
T_ECC, T_SHOR, T_ECB, T_NONCE, T_COLLAGE = 4.2, 7.2, 10.6, 13.6, 17.0
CRUCE = 0.3
ANCHO, ALTO = kit.IZQ[2] - kit.IZQ[0] - 40, kit.IZQ[3] - kit.IZQ[1] - 40
ORIGEN = (kit.IZQ[0] + 20, kit.IZQ[1] + 20)


def _datos() -> dict:
    ruta = kit.ASSETS / "fase4.json"
    if not ruta.exists():
        from cryptoserac.classic_attacks.demo import ejecutar

        ejecutar()
    return json.loads(ruta.read_text(encoding="utf-8"))


def _es(x: float, dec: int = 1) -> str:
    return f"{x:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _mmss(s: float) -> str:
    return f"{int(s // 60):02d}:{int(s % 60):02d}"


def escena(d: dict) -> kit.Escena:
    import qiskit

    return kit.Escena(
        fase=4, nombre="Por qué hay que migrar",
        sistemas=[f"Python {d['python']} · {d['procesos']} procesos en paralelo",
                  f"Qiskit {qiskit.__version__} + Aer (simulador)", "cryptography: AES-ECB y AES-GCM"],
        tecnicas=["Pollard rho (variante de Brent)", "ECC: baby-step giant-step (raíz de n)",
                  "Shor: estimación de fase + QFT⁻¹",
                  "Detección de ECB por bloques repetidos", "Nonce repetido: C1 xor C2 = P1 xor P2"],
        ingenieria=["Carrera de caminatas con parada compartida", "Ajuste del coste: ×4 cada 8 bits",
                    "RGBA: 1 bloque AES = 4 píxeles"],
    )


# ---------------------------------------------------------------------------
# 1 · RSA
# ---------------------------------------------------------------------------
class ParteRSA:
    ANCHO_TERM = 560
    Y_GRAF = 100

    def __init__(self, d: dict) -> None:
        from cryptoserac.classic_attacks.graficas import GraficaRSA

        self.d = d
        self.reto = max(d["rsa"], key=lambda r: (r["bits"], -r["segundos"]))  # el mayor tamaño roto
        # Hueco arriba para la insignia "acelerado": la gráfica empieza más abajo y en modo compacto
        self.graf = GraficaRSA(d["rsa"], tam_px=(ANCHO - self.ANCHO_TERM - 20, ALTO - self.Y_GRAF),
                               procesos=d["procesos"], compacta=True)
        self.term = kit.Terminal(ancho=self.ANCHO_TERM, alto=ALTO, tam=17, interlineado=25)

    def lineas(self, t: float) -> list[str]:
        r = self.reto
        n = r["n"].removeprefix("0x")
        p, q = r["p"].removeprefix("0x"), r["q"].removeprefix("0x")
        lin = [kit.PROMPT + "python run.py --fase 4 --largo", "",
               f"· RSA-{r['bits']}: n = {n[:12]}…{n[-6:]}",
               f"· {r['caminatas']} caminatas de Pollard rho a la vez", ""]
        frac = min(1.0, max(0.0, (t - 0.5) / 2.4))
        seg = r["segundos"] * kit.suavizar(frac)
        it = r["iteraciones_totales"] * kit.suavizar(frac)
        lin.append(f"  tiempo real  {_mmss(seg)}")
        lin.append(f"  iteraciones  {it / 1e9:.2f}·10⁹".replace(".", ","))
        if frac >= 1:
            lin += ["", f"✓ p = {p[:14]}…", f"✓ q = {q[:14]}…", "· d = e^-1 mod (p−1)(q−1)",
                    f"✓ mensaje descifrado: {r['descifrado']!r}"]
        return lin

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        img.paste(self.term.dibujar(self.lineas(t), cursor=int(t * 2) % 2 == 0), (0, 0))
        p = kit.suavizar((t - 0.4) / 3.2)
        img.paste(self.graf.dibujar(p), (self.ANCHO_TERM + 20, self.Y_GRAF))
        return img


# ---------------------------------------------------------------------------
# 2 · Shor
# ---------------------------------------------------------------------------
def dibujar_circuito(r: dict, ancho: int, alto: int) -> Image.Image:
    """Esquema del circuito REAL: n qúbits de conteo, registro de trabajo, multiplicadores a^(2^j) y QFT⁻¹."""
    img = Image.new("RGB", (ancho, alto), b.ABISMO)
    d = ImageDraw.Draw(img)
    n = r["n_conteo"]
    y0, dy = 54, (alto - 120) / n
    ys = [y0 + i * dy for i in range(n)]
    y_trab = alto - 36
    x_ini, x_h = 92, 140
    x_ctrl0, paso = 200, 66
    x_qft = x_ctrl0 + n * paso + 10
    x_med = x_qft + 120
    x_fin = ancho - 20
    tenue = b.mezcla(b.GRIETA, b.ESCARCHA, 0.35)
    d.text((0, 6), f"Circuito de Shor para N = {r['N']} (a = {r['a']}): {r['qubits']} qúbits",
           font=kit.fuente(23, "SemiBold"), fill=b.NIEVE)
    for i, y in enumerate(ys):
        d.text((x_ini - 12, y), f"q{i} |0⟩", font=kit.mono(15), fill=b.ESCARCHA, anchor="rm")
        d.line((x_ini, y, x_fin - 40, y), fill=tenue, width=2)
    d.text((x_ini - 12, y_trab), f"|1⟩ ×{r['n_trabajo']}", font=kit.mono(15), fill=b.ESCARCHA, anchor="rm")
    for off in (-3, 3):
        d.line((x_ini, y_trab + off, x_med - 30, y_trab + off), fill=tenue, width=2)
    # Hadamard en cada qúbit de conteo
    for y in ys:
        d.rounded_rectangle((x_h - 16, y - 14, x_h + 16, y + 14), radius=4, fill=b.PROFUNDO, outline=b.HIELO)
        d.text((x_h, y), "H", font=kit.fuente(17, "Bold"), fill=b.NIEVE, anchor="mm")
    # Multiplicaciones controladas: el qúbit j controla "×a^(2^j) mod N"
    for j, mult in enumerate(r["multiplicadores"]):
        x = x_ctrl0 + j * paso + paso / 2
        d.line((x, ys[j], x, y_trab - 16), fill=b.HIELO, width=2)
        d.ellipse((x - 6, ys[j] - 6, x + 6, ys[j] + 6), fill=b.HIELO)
        d.rounded_rectangle((x - 27, y_trab - 18, x + 27, y_trab + 18), radius=5, fill=b.PROFUNDO, outline=b.HIELO)
        d.text((x, y_trab), f"×{mult}", font=kit.mono(16, "Bold"), fill=b.NIEVE, anchor="mm")
    # QFT inversa
    d.rounded_rectangle((x_qft, ys[0] - 18, x_qft + 92, ys[-1] + 18), radius=8, fill=b.PROFUNDO, outline=b.HIELO)
    d.text((x_qft + 46, (ys[0] + ys[-1]) / 2), "QFT⁻¹", font=kit.fuente(20, "Bold"), fill=b.NIEVE, anchor="mm")
    # Medidores
    for y in ys:
        d.rounded_rectangle((x_med - 18, y - 14, x_med + 18, y + 14), radius=4, fill=b.ABISMO, outline=b.HIELO)
        d.arc((x_med - 11, y - 6, x_med + 11, y + 14), 200, 340, fill=b.HIELO, width=2)
        d.line((x_med, y + 6, x_med + 8, y - 8), fill=b.HIELO, width=2)
    d.text((x_med + 30, (ys[0] + ys[-1]) / 2), "medir", font=kit.fuente(17), fill=b.ESCARCHA, anchor="lm")
    d.text((x_ctrl0 + n * paso / 2, y_trab + 30), f"multiplicar por a^(2^j) mod {r['N']}",
           font=kit.fuente(15), fill=b.ESCARCHA, anchor="mm")
    return img


class ParteShor:
    def __init__(self, d: dict) -> None:
        from cryptoserac.classic_attacks.graficas import figura_shor

        self.r = next(s for s in d["shor"] if s["N"] == 21)
        self.r15 = next((s for s in d["shor"] if s["N"] == 15), None)
        r = {**self.r, "cuentas": {int(k): v for k, v in self.r["cuentas"].items()}}
        self.circ = dibujar_circuito(r, ANCHO, 430)
        self.hist = figura_shor(r, (640, 340))

    def dibujar(self, t: float) -> Image.Image:
        """t relativo al inicio de la parte."""
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        img.paste(self.circ, (0, 0))
        d = ImageDraw.Draw(img)
        if t >= 0.8:
            img.paste(self.hist, (0, ALTO - 340))
        if t >= 1.6:
            r = self.r
            x0, y0 = 670, ALTO - 330
            kit.caja(d, (x0, y0, ANCHO, ALTO), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45))
            d.text((x0 + 26, y0 + 26), "Post-proceso clásico", font=kit.fuente(22, "SemiBold"), fill=b.NIEVE)
            m, total = r["medida_util"], 2 ** r["n_conteo"]
            # La medida REAL que dio el periodo, escrita como s/r (p. ej. 256/512 = 3/6 -> r = 6)
            s_r = round(Fraction(m, total) * r["r"])
            d.text((x0 + 26, y0 + 70), f"{m} / {total} ≈ {s_r}/{r['r']}  →  r = {r['r']}",
                   font=kit.mono(20), fill=b.ESCARCHA)
            x = pow(r["a"], r["r"] // 2, r["N"])
            d.text((x0 + 26, y0 + 106), f"gcd({r['a']}^{r['r'] // 2} ± 1, {r['N']}) = gcd({x}±1, {r['N']})",
                   font=kit.mono(20), fill=b.ESCARCHA)
            d.text((x0 + 26, y0 + 160), f"{r['N']} = {r['factores'][0]} × {r['factores'][1]}",
                   font=kit.fuente(46, "Bold"), fill=b.NIEVE)
            if self.r15:
                d.text((x0 + 26, y0 + 230), f"y también 15 = {self.r15['factores'][0]} × {self.r15['factores'][1]}",
                       font=kit.fuente(22), fill=b.ESCARCHA)
            d.text((x0 + 26, y0 + 270), f"{r['shots']} disparos simulados en {_es(r['segundos'])} s",
                   font=kit.fuente(19), fill=b.mezcla(b.ESCARCHA, b.ABISMO, 0.3))
        return img


# ---------------------------------------------------------------------------
# 3 · ECB
# ---------------------------------------------------------------------------
class ParteECB:
    LADO = 380

    def __init__(self, d: dict) -> None:
        self.e = d["ecb"]
        self.imgs = [Image.open(kit.ASSETS / f"fase4_ecb_{k}.png").convert("RGB").resize((self.LADO, self.LADO))
                     for k in ("original", "ecb", "gcm")]

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        d = ImageDraw.Draw(img)
        d.text((0, 0), "La misma imagen y la misma clave AES-128, en dos modos", font=kit.fuente(27, "SemiBold"),
               fill=b.NIEVE)
        hueco = (ANCHO - 3 * self.LADO) / 2
        titulos = (("Original", b.NIEVE, None), ("AES-ECB", b.PELIGRO, "✗"), ("AES-GCM", b.OK, "✓"))
        rep = (self.e["repetidos_original"], self.e["repetidos_ecb"], self.e["repetidos_gcm"])
        for i, (im, (tit, color, icono), rr) in enumerate(zip(self.imgs, titulos, rep, strict=True)):
            if t < i * 0.7:
                continue
            x = round(i * (self.LADO + hueco))
            y = 110
            d.text((x, y - 38), tit, font=kit.fuente(26, "Bold"), fill=b.NIEVE)
            if icono:
                d.text((x + self.LADO, y - 38), icono, font=kit.mono(28, "Bold"), fill=color, anchor="ra")
            img.paste(im, (x, y))
            d.rectangle((x - 1, y - 1, x + self.LADO, y + self.LADO), outline=b.GRIETA, width=2)
            # Debajo de cada imagen: el porcentaje y QUÉ significa. Que ECB dé lo mismo que el original no es un
            # error: es exactamente la fuga (ECB conserva qué bloques son iguales).
            pct = f"{rr:.0%}".replace("%", " %")
            notas = (("bloques repetidos en claro:", pct, b.ESCARCHA),
                     ("repetidos tras cifrar:", f"{pct} (¡igual que el original!)", b.PELIGRO),
                     ("repetidos tras cifrar:", f"{pct} (no queda rastro)", b.OK))
            etiqueta, valor, color_valor = notas[i]
            d.text((x, y + self.LADO + 14), etiqueta, font=kit.fuente(20), fill=b.ESCARCHA)
            d.text((x, y + self.LADO + 42), valor, font=kit.fuente(23, "SemiBold"), fill=color_valor)
        if t >= 1.8:
            d.text((0, ALTO - 78), "ECB es determinista: el mismo bloque de 16 bytes en claro da siempre el mismo "
                   "bloque cifrado. Por eso conserva", font=kit.fuente(22), fill=b.ESCARCHA)
            d.text((0, ALTO - 46), "exactamente los bloques repetidos del original, y se ve la figura. GCM mezcla un "
                   "contador en cada bloque: 0 %.", font=kit.fuente(22), fill=b.ESCARCHA)
        return img


# ---------------------------------------------------------------------------
# 4 · Nonce
# ---------------------------------------------------------------------------
class ParteNonce:
    def __init__(self, d: dict) -> None:
        self.n = {k: bytes.fromhex(v) if isinstance(v, str) else v for k, v in d["nonce"].items()}

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        d = ImageDraw.Draw(img)
        n = self.n
        d.text((0, 0), "AES-256-GCM cifrando dos mensajes con el MISMO nonce", font=kit.fuente(27, "SemiBold"),
               fill=b.NIEVE)
        f, fb = kit.mono(20), kit.mono(20, "Bold")
        hexa = lambda x: " ".join(x[i:i + 2].hex() for i in range(0, 28, 2)) + " …"  # noqa: E731
        filas = [
            (0.0, "C1", hexa(n["c1"]), b.ESCARCHA, "lo que ve el atacante"),
            (0.3, "C2", hexa(n["c2"]), b.ESCARCHA, "lo que ve el atacante"),
            (0.8, "C1 ⊕ C2", hexa(n["xor_c"]), b.NIEVE, "= P1 xor P2 (el keystream se anula)"),
        ]
        y = 80
        for t0, et, val, color, nota in filas:
            if t >= t0:
                d.text((0, y), et, font=fb, fill=b.HIELO)
                d.text((150, y), val, font=f, fill=color)
                d.text((150, y + 30), nota, font=kit.fuente(17), fill=b.mezcla(b.ESCARCHA, b.ABISMO, 0.3))
            y += 76
        if t >= 1.3:
            d.text((0, y), "P1", font=fb, fill=b.HIELO)
            d.text((150, y), n["p1"].decode()[:52] + "…", font=f, fill=b.ESCARCHA)
            d.text((150, y + 30), "mensaje conocido o predecible (una plantilla, un aviso…)", font=kit.fuente(17),
                   fill=b.mezcla(b.ESCARCHA, b.ABISMO, 0.3))
        y += 90
        if t >= 1.7:
            kit.caja(d, (0, y - 14, ANCHO, y + 150), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45),
                     borde=b.mezcla(b.ABISMO, b.PELIGRO, 0.8))
            texto = n["recuperado"].decode()
            visibles = int(len(texto) * min(1.0, (t - 1.7) / 1.0))
            d.text((24, y + 14), "P2 = C1 ⊕ C2 ⊕ P1", font=fb, fill=b.HIELO)
            d.text((24, y + 56), texto[:visibles], font=kit.mono(23, "Bold"), fill=b.NIEVE)
            if visibles == len(texto):
                d.text((24, y + 106), "✗", font=kit.mono(26, "Bold"), fill=b.PELIGRO)
                d.text((60, y + 106), "mensaje secreto leído sin conocer la clave", font=kit.fuente(22, "Medium"),
                       fill=b.NIEVE)
        return img


class ParteImagen:
    """Una imagen real de demo/assets encajada en el panel (gráfica de ECC y collage)."""

    def __init__(self, nombre: str) -> None:
        img = Image.open(kit.ASSETS / nombre).convert("RGB")
        k = min(ANCHO / img.width, ALTO / img.height)
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
        self.img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        self.img.paste(img, ((ANCHO - img.width) // 2, (ALTO - img.height) // 2))

    def dibujar(self, _t: float) -> Image.Image:
        return self.img


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_4.mp4"
    d = _datos()
    base = kit.marco(escena(d))
    rsa, sh, ec, no = ParteRSA(d), ParteShor(d), ParteECB(d), ParteNonce(d)
    reto = rsa.reto
    fit = d["ajuste"]
    factor = reto["segundos"] / 2.4
    ecc_med = d["ecc_ajuste"]["medianas"]
    ecc_40 = ecc_med[max(ecc_med, key=int)]

    subtitulos = (
        (0.0, f"Fase 4: RSA de {reto['bits']} bits cae en {_es(reto['segundos'] / 60)} min con un portátil."),
        (2.2, f"Cada 8 bits más, ×{_es(fit['por_8_bits'])} de tiempo. Por eso RSA usa 2048 bits."),
        (T_ECC, f"Con curvas pasa igual: 40 bits caen en {_es(ecc_40)} s. P-256 pediría ~10^"
                f"{d['ecc_ajuste']['log10_anos_p256']:.0f} años."),
        (T_SHOR, "Pero un ordenador cuántico cambia las reglas: Shor encuentra el periodo."),
        (T_SHOR + 1.7, "En un simulador, Shor factoriza 21 = 3 × 7. A gran escala caerían RSA-2048 y ECC."),
        (T_ECB, "Y hay errores de uso clásicos: con AES-ECB, la imagen cifrada se sigue viendo."),
        (T_NONCE, "Reutilizar el nonce en AES-GCM deja leer un mensaje secreto sin la clave."),
        (T_COLLAGE, "Cuatro formas de romperla sin tocar el algoritmo: solo usándola mal."),
    )

    def sub(t: float) -> tuple[int, float]:
        i = max(k for k, (ti, _) in enumerate(subtitulos) if ti <= t)
        ini = subtitulos[i][0]
        fin = subtitulos[i + 1][0] if i + 1 < len(subtitulos) else DURACION
        alfa = min(1.0, (fin - t) / 0.25) if i == 0 else min(1.0, (t - ini) / 0.25, (fin - t) / 0.25)
        return i, round(max(0.0, alfa), 2)

    partes = ((0.0, rsa), (T_ECC, ParteImagen("fase4_ecc.png")), (T_SHOR, sh), (T_ECB, ec), (T_NONCE, no),
              (T_COLLAGE, ParteImagen("fase4_collage.png")))

    def panel_en(t: float) -> Image.Image:
        k = max(i for i, (ti, _) in enumerate(partes) if ti <= t)
        t0, parte = partes[k]
        img = parte.dibujar(t - t0) if parte is not rsa else rsa.dibujar(t)
        if k and t < t0 + CRUCE:  # fundido cruzado con la parte anterior
            tp, prev = partes[k - 1]
            img_prev = prev.dibujar(t0 - tp - 0.01) if prev is not rsa else rsa.dibujar(t0 - 0.01)
            img = Image.blend(img_prev, img, (t - t0) / CRUCE)
        return img

    with kit.Clip(salida) as clip:
        for n_f in range(int(DURACION * kit.FPS)):
            t = n_f / kit.FPS
            s_idx, s_alfa = sub(t)
            fade = min(1.0, t / 0.4, (DURACION - t) / 0.4)
            img = base.copy()
            img.paste(panel_en(t), ORIGEN)
            if 0.3 <= t < T_ECC - 0.2:
                kit.insignia(img, f"x{factor:.0f}", f"RSA-{reto['bits']}: {_es(reto['segundos'] / 60)} min reales")
            kit.subtitulo(img, subtitulos[s_idx][1], s_alfa)
            clip.add(kit.fundido(img, fade))
    rsa.graf.cerrar()
    return salida


if __name__ == "__main__":
    print(construir())
