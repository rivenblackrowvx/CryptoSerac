"""Clip de la Fase 3: Alice y Bob intercambian una clave con ML-KEM-768 y los vectores del NIST.

Parte A (0-6,6 s): KeyGen -> ek viaja -> Encaps -> c viaja -> Decaps -> claves iguales.
Parte B (6,6-12 s): los 240 casos ACVP del NIST encendiéndose en verde, kyber-py y fuzzing.
Parte C (12-15 s, nueva en v2): el precio en bytes (demo/assets/fase3_tamanos.png), con P-384.
Todos los valores (hex, tamaños, tiempos, resultados) salen de demo/assets/fase3.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from demo import kit

DURACION = 15.0
T_B = 6.6
T_C = 12.0
CRUCE = 0.3
ANCHO, ALTO = kit.IZQ[2] - kit.IZQ[0] - 40, kit.IZQ[3] - kit.IZQ[1] - 40
ORIGEN = (kit.IZQ[0] + 20, kit.IZQ[1] + 20)

NOMBRES_ACVP = {
    "keyGen": "KeyGen", "encapsulation": "Encaps", "decapsulation": "Decaps",
    "decapsulationKeyCheck": "Comprobar dk", "encapsulationKeyCheck": "Comprobar ek",
}


def _datos() -> dict:
    ruta = kit.ASSETS / "fase3.json"
    if not ruta.exists():
        from cryptoserac.mlkem.demo import ejecutar

        ejecutar()
    return json.loads(ruta.read_text(encoding="utf-8"))


def _es(x: float, dec: int = 1) -> str:
    return f"{x:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _veces(d: dict) -> int:
    """Cuántas veces más bytes viajan con ML-KEM-768 que con X25519 (ek + c)."""
    f = {x["nombre"]: x["publica"] + x["cifrado"] for x in d["tamanos"]}
    return round(f["ML-KEM-768"] / f["X25519"])


def escena(d: dict) -> kit.Escena:
    a = d["acvp"].get("resumen", {})
    ok = sum(v["ok"] for v in a.values())
    tot = sum(v["total"] for v in a.values())
    ref = d.get("kyber_py") or {}
    return kit.Escena(
        fase=3, nombre="ML-KEM completo (FIPS 203)",
        sistemas=[f"Python {d['python']} + hashlib (SHA-3, SHAKE)", "Vectores oficiales NIST ACVP",
                  "kyber-py solo para comparar"],
        tecnicas=["KEM + transformada Fujisaki-Okamoto", "Rechazo implícito",
                  "Muestreo uniforme y binomial centrado", "Fuzzing con hypothesis"],
        ingenieria=["FIPS 203 al pie de la letra (Alg. 3-21)", "Comprobaciones de tipo, módulo y hash",
                    f"{ok}/{tot} vectores NIST · {ref.get('iguales', 0)}/{ref.get('casos', 0)} kyber-py"],
    )


# ---------------------------------------------------------------------------
# Parte A: Alice y Bob
# ---------------------------------------------------------------------------
class Intercambio:
    """Dibuja el estado del intercambio en el instante t (0 <= t < T_B)."""

    TARJ_W, TARJ_H = 400, 470
    Y_TARJ = 70

    def __init__(self, d: dict) -> None:
        self.i = d["intercambio"]
        self.fondo = self._fondo()

    def _fondo(self) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), f"{self.i['param']}: Alice y Bob acuerdan una clave en directo",
                font=kit.fuente(27, "SemiBold"), fill=b.NIEVE)
        for x0, nombre, icono in ((0, "Alice", "👩"), (ANCHO - self.TARJ_W, "Bob", "👨")):
            kit.caja(dr, (x0, self.Y_TARJ, x0 + self.TARJ_W, self.Y_TARJ + self.TARJ_H),
                     fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45))
            kit.emoji(dr, (x0 + 22, self.Y_TARJ + 18), icono, 36, b.HIELO)
            dr.text((x0 + 72, self.Y_TARJ + 38), nombre, font=kit.fuente(32, "Bold"), fill=b.NIEVE, anchor="lm")
        # Canal público entre las dos tarjetas
        cx0, cx1 = self.TARJ_W + 20, ANCHO - self.TARJ_W - 20
        y = self.Y_TARJ + 200
        for x in range(int(cx0), int(cx1), 22):
            dr.line((x, y, min(x + 12, cx1), y), fill=b.mezcla(b.GRIETA, b.ESCARCHA, 0.3), width=3)
        dr.text(((cx0 + cx1) / 2, y + 120), "canal público (internet)", font=kit.fuente(20, "Medium"),
                fill=b.ESCARCHA, anchor="mm")
        kit.emoji(dr, ((cx0 + cx1) / 2 - 16, y + 150), "👀", 30, b.mezcla(b.ESCARCHA, b.ABISMO, 0.3))
        dr.text(((cx0 + cx1) / 2, y + 200), "cualquiera puede verlo", font=kit.fuente(18),
                fill=b.mezcla(b.ESCARCHA, b.ABISMO, 0.25), anchor="mm")
        return img

    def _linea(self, dr, x0, y, etiqueta, valor, color=b.NIEVE, mono=True):
        dr.text((x0 + 24, y), etiqueta, font=kit.fuente(20, "Medium"), fill=b.ESCARCHA)
        dr.text((x0 + 24, y + 28), valor, font=kit.mono(19) if mono else kit.fuente(21), fill=color)

    def _paquete(self, dr, t, t0, t1, texto, icono, hacia_derecha):
        """Un 'paquete' que cruza el canal entre t0 y t1."""
        if not t0 <= t <= t1 + 0.15:
            return
        p = kit.suavizar((t - t0) / (t1 - t0))
        cx0, cx1 = self.TARJ_W + 70, ANCHO - self.TARJ_W - 70
        x = cx0 + (cx1 - cx0) * (p if hacia_derecha else 1 - p)
        y = self.Y_TARJ + 200
        f = kit.fuente(21, "Bold")
        ancho = 56 + dr.textlength(texto, font=f) + 18
        dr.rounded_rectangle((x - ancho / 2, y - 26, x + ancho / 2, y + 26), radius=26, fill=b.HIELO)
        kit.emoji(dr, (x - ancho / 2 + 14, y - 15), icono, 28, b.NOCHE)
        dr.text((x - ancho / 2 + 52, y), texto, font=f, fill=b.NOCHE, anchor="lm")

    def dibujar(self, t: float) -> Image.Image:
        i = self.i
        img = self.fondo.copy()
        dr = ImageDraw.Draw(img)
        xa, xb = 0, ANCHO - self.TARJ_W
        y = self.Y_TARJ + 90
        ms = lambda v: f"{_es(v)} ms"  # noqa: E731

        # Alice: KeyGen
        if t >= 0.4:
            dr.text((xa + 24, y), "KeyGen()", font=kit.mono(23, "Bold"), fill=b.HIELO)
            dr.text((xa + self.TARJ_W - 24, y + 4), ms(i["t_keygen_ms"]), font=kit.fuente(18),
                    fill=b.ESCARCHA, anchor="ra")
        if t >= 0.8:
            self._linea(dr, xa, y + 46, f"ek · {i['ek_bytes']} B · pública", i["ek_hex"][:24] + "…")
        if t >= 1.1:
            kit.emoji(dr, (xa + self.TARJ_W - 50, y + 118), "🔒", 24, b.HIELO)
            self._linea(dr, xa, y + 112, f"dk · {i['dk_bytes']} B · secreta", i["dk_hex"][:24] + "…")
        # Bob: Encaps
        if t >= 2.6:
            dr.text((xb + 24, y), "Encaps(ek)", font=kit.mono(23, "Bold"), fill=b.HIELO)
            dr.text((xb + self.TARJ_W - 24, y + 4), ms(i["t_encaps_ms"]), font=kit.fuente(18),
                    fill=b.ESCARCHA, anchor="ra")
        if t >= 3.0:
            self._linea(dr, xb, y + 46, "K · 32 B · secreto compartido", i["k_bob"][:24] + "…", b.NIEVE)
        if t >= 3.3:
            self._linea(dr, xb, y + 112, f"c · {i['c_bytes']} B · el «sobre»", i["c_hex"][:24] + "…")
        # Alice: Decaps
        if t >= 4.7:
            dr.text((xa + 24, y + 200), "Decaps(dk, c)", font=kit.mono(23, "Bold"), fill=b.HIELO)
            dr.text((xa + self.TARJ_W - 24, y + 204), ms(i["t_decaps_ms"]), font=kit.fuente(18),
                    fill=b.ESCARCHA, anchor="ra")
        if t >= 5.0:
            self._linea(dr, xa, y + 246, "K' · 32 B", i["k_alice"][:24] + "…", b.NIEVE)

        self._paquete(dr, t, 1.6, 2.5, f"ek · {i['ek_bytes']} B", "🔑", hacia_derecha=True)
        self._paquete(dr, t, 3.6, 4.5, f"c · {i['c_bytes']} B", "✉", hacia_derecha=False)

        # Veredicto
        if t >= 5.4:
            alfa = min(1.0, (t - 5.4) / 0.3)
            y0 = self.Y_TARJ + self.TARJ_H + 30
            borde = b.mezcla(b.ABISMO, b.OK, alfa)
            kit.caja(dr, (0, y0, ANCHO, y0 + 170), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45), borde=borde)
            ok = i["iguales"]
            color = b.mezcla(b.ABISMO, b.OK if ok else b.PELIGRO, alfa)
            dr.text((28, y0 + 42), "✓" if ok else "✗", font=kit.mono(46, "Bold"), fill=color, anchor="lm")
            dr.text((84, y0 + 42), "Claves iguales" if ok else "Las claves NO coinciden",
                    font=kit.fuente(36, "Bold"), fill=b.mezcla(b.ABISMO, b.NIEVE, alfa), anchor="lm")
            tenue = b.mezcla(b.ABISMO, b.ESCARCHA, alfa)
            fuerte = b.mezcla(b.ABISMO, b.NIEVE, alfa)
            dr.text((32, y0 + 96), "K  (Bob)  ", font=kit.mono(21), fill=tenue)
            dr.text((200, y0 + 96), i["k_bob"], font=kit.mono(21), fill=fuerte)
            dr.text((32, y0 + 130), "K' (Alice)", font=kit.mono(21), fill=tenue)
            dr.text((200, y0 + 130), i["k_alice"], font=kit.mono(21), fill=fuerte)
        return img


# ---------------------------------------------------------------------------
# Parte B: vectores ACVP, kyber-py y fuzzing
# ---------------------------------------------------------------------------
class Vectores:
    X_BARRAS = 210
    BAR_W, HUECO, HUECO_GRUPO = 9, 3, 14  # 75 barras + contador caben en el panel
    Y0, FILA_H, BAR_H = 120, 66, 34

    def __init__(self, d: dict) -> None:
        self.d = d
        self.casos = d["acvp"].get("casos", [])
        # Posición de cada caso: fila por función, columnas agrupadas por juego de parámetros.
        self.filas = list(dict.fromkeys(c["f"] for c in self.casos))
        self.pos = []
        contador: dict[tuple[str, str], int] = {}
        grupos: dict[str, list[str]] = {}
        for c in self.casos:
            grupos.setdefault(c["f"], [])
            if c["p"] not in grupos[c["f"]]:
                grupos[c["f"]].append(c["p"])
        ancho_grupo = {f: max(sum(1 for c in self.casos if c["f"] == f and c["p"] == p) for p in ps)
                       for f, ps in grupos.items()}
        for c in self.casos:
            k = contador.get((c["f"], c["p"]), 0)
            contador[(c["f"], c["p"])] = k + 1
            g = grupos[c["f"]].index(c["p"])
            col = g * ancho_grupo[c["f"]] + k
            x = self.X_BARRAS + col * (self.BAR_W + self.HUECO) + g * self.HUECO_GRUPO
            y = self.Y0 + self.filas.index(c["f"]) * self.FILA_H
            self.pos.append((x, y))
        self.fondo = self._fondo()

    def _fondo(self) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        n = len(self.casos)
        dr.text((0, 0), f"Vectores oficiales del NIST (ACVP) · {n} casos", font=kit.fuente(27, "SemiBold"),
                fill=b.NIEVE)
        dr.text((0, 40), "Cada barra es un caso: entradas del NIST, salida que debe salir byte a byte",
                font=kit.fuente(20), fill=b.ESCARCHA)
        # Etiquetas de juegos de parámetros sobre la primera fila
        for p, nombre in enumerate(("ML-KEM-512", "ML-KEM-768", "ML-KEM-1024")):
            x = self.X_BARRAS + p * (25 * (self.BAR_W + self.HUECO) + self.HUECO_GRUPO)
            dr.text((x, self.Y0 - 30), nombre, font=kit.fuente(17, "Medium"), fill=b.ESCARCHA)
        for f in self.filas:
            y = self.Y0 + self.filas.index(f) * self.FILA_H
            dr.text((0, y + self.BAR_H / 2), NOMBRES_ACVP.get(f, f), font=kit.fuente(22, "Medium"),
                    fill=b.NIEVE, anchor="lm")
        for x, y in self.pos:
            dr.rounded_rectangle((x, y, x + self.BAR_W, y + self.BAR_H), radius=3, fill=b.GRIETA)
        return img

    def dibujar(self, hechos: int, extra: float) -> Image.Image:
        """hechos: casos ya comprobados; extra: 0..1 aparición de kyber-py/fuzzing."""
        img = self.fondo.copy()
        dr = ImageDraw.Draw(img)
        for c, (x, y) in list(zip(self.casos, self.pos, strict=True))[:hechos]:
            dr.rounded_rectangle((x, y, x + self.BAR_W, y + self.BAR_H), radius=3,
                                 fill=b.OK if c["ok"] else b.PELIGRO)
        # Contador por fila
        for f in self.filas:
            y = self.Y0 + self.filas.index(f) * self.FILA_H
            hechos_f = [c for c in self.casos[:hechos] if c["f"] == f]
            total_f = sum(1 for c in self.casos if c["f"] == f)
            ok_f = sum(c["ok"] for c in hechos_f)
            listo = len(hechos_f) == total_f
            dr.text((ANCHO, y + self.BAR_H / 2), f"{ok_f}/{total_f}", font=kit.mono(20, "Bold"),
                    fill=b.OK if listo and ok_f == total_f else b.ESCARCHA, anchor="rm")
        if extra > 0:
            self._extras(dr, extra)
        return img

    def _extras(self, dr: ImageDraw.ImageDraw, alfa: float) -> None:
        d = self.d
        y0 = self.Y0 + len(self.filas) * self.FILA_H + 24
        ref, fz, rech = d.get("kyber_py") or {}, d["fuzzing"], d["rechazo"]
        lineas = [
            (fz["rechazos_implicitos"] == fz["casos"] and fz["excepciones"] == 0,
             f"Fuzzing: {_es(fz['casos'], 0)} ciphertexts corruptos, {_es(fz['rechazos_implicitos'], 0)} "
             f"rechazos implícitos · {fz['excepciones']} fallos"),
            (ref.get("iguales") == ref.get("casos"),
             f"kyber-py: {ref.get('iguales', 0)}/{ref.get('casos', 0)} casos idénticos bit a bit"),
        ]
        kit.caja(dr, (0, y0, ANCHO, y0 + 260), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45),
                 borde=b.mezcla(b.ABISMO, b.GRIETA, alfa))
        for n, (ok, texto) in enumerate(lineas):
            a = max(0.0, min(1.0, alfa * 2 - n * 0.6))
            y = y0 + 40 + n * 50
            dr.text((28, y), "✓" if ok else "✗", font=kit.mono(28, "Bold"),
                    fill=b.mezcla(b.ABISMO, b.OK if ok else b.PELIGRO, a), anchor="lm")
            dr.text((70, y), texto, font=kit.fuente(24, "Medium"), fill=b.mezcla(b.ABISMO, b.NIEVE, a), anchor="lm")
        a = max(0.0, min(1.0, alfa * 2 - 1.0))
        tenue = b.mezcla(b.ABISMO, b.ESCARCHA, a)
        dr.text((28, y0 + 150), "Ejemplo: 1 bit cambiado en c", font=kit.fuente(21), fill=tenue)
        dr.text((28, y0 + 186), "K de Bob   " + d["intercambio"]["k_bob"][:40] + "…", font=kit.mono(19),
                fill=b.mezcla(b.ABISMO, b.NIEVE, a))
        dr.text((28, y0 + 216), "K'' Alice  " + rech["k_mallory"][:40] + "…   (≠, sin error)",
                font=kit.mono(19), fill=b.mezcla(b.ABISMO, b.NIEVE, a))


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_3.mp4"
    d = _datos()
    base = kit.marco(escena(d))
    inter = Intercambio(d)
    vect = Vectores(d)
    n_casos = len(vect.casos)
    seg_acvp = d["acvp"].get("segundos", 0.0)

    subtitulos = (
        (0.0, "Fase 3: ML-KEM. Alice genera dos claves: una pública (ek) y una secreta (dk)."),
        (1.7, "La pública viaja por internet. Bob la usa para «encapsular» un secreto K."),
        (3.6, "Bob devuelve el «sobre» c. Solo la clave secreta de Alice puede abrirlo."),
        (5.3, "Alice obtiene la misma K: ya comparten un secreto de 32 bytes."),
        (T_B, f"Validamos con los {n_casos} vectores oficiales del NIST: todos en verde."),
        (9.6, "Si alguien manipula el sobre, no hay error: sale una clave falsa (rechazo implícito)."),
        (T_C, f"El precio: ML-KEM-768 envía ×{_veces(d)} más bytes que X25519, pero cabe en un paquete."),
    )
    v_ini, v_fin, e_ini = T_B + 0.4, 9.2, 9.5
    lento = seg_acvp / (v_fin - v_ini) if seg_acvp else 0  # < 1: lo enseñamos más despacio que en la realidad

    def sub(t: float) -> tuple[int, float]:
        i = max(k for k, (ti, _) in enumerate(subtitulos) if ti <= t)
        ini = subtitulos[i][0]
        fin = subtitulos[i + 1][0] if i + 1 < len(subtitulos) else DURACION
        alfa = min(1.0, (fin - t) / 0.25) if i == 0 else min(1.0, (t - ini) / 0.25, (fin - t) / 0.25)
        return i, round(max(0.0, alfa), 2)

    tam_png = kit.ASSETS / "fase3_tamanos.png"
    if not tam_png.exists():
        from cryptoserac.mlkem.graficas import tamanos

        tamanos(d["tamanos"], tam_png)
    graf = Image.open(tam_png).convert("RGB")
    k = min(ANCHO / graf.width, ALTO / graf.height)
    graf = graf.resize((round(graf.width * k), round(graf.height * k)), Image.LANCZOS)
    img_c = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
    img_c.paste(graf, ((ANCHO - graf.width) // 2, (ALTO - graf.height) // 2))
    fin_b = ("b", n_casos, 1.0)

    def estado(t: float) -> tuple:
        if t >= T_C:
            return ("c", round(min(1.0, (t - T_C) / CRUCE), 2))
        if t < T_B:
            return ("a", round(t * kit.FPS))  # la parte A cambia casi en cada fotograma
        hechos = max(0, min(n_casos, round(n_casos * (t - v_ini) / (v_fin - v_ini))))
        extra = round(max(0.0, min(1.0, (t - e_ini) / 1.2)), 2)
        clave_b = ("b", hechos, extra)
        if t < T_B + CRUCE:
            return ("x", round((t - T_B) / CRUCE, 2), clave_b)
        return clave_b

    cache: dict = {}

    def panel(e: tuple) -> Image.Image:
        if e in cache:
            return cache[e]
        if e[0] == "c":
            img = img_c if e[1] >= 1 else Image.blend(panel(fin_b), img_c, e[1])
        elif e[0] == "a":
            img = inter.dibujar(e[1] / kit.FPS)
        elif e[0] == "b":
            img = vect.dibujar(e[1], e[2])
        else:
            img = Image.blend(inter.dibujar(T_B - 0.01), panel(e[2]), e[1])
        if e[0] != "a":
            cache[e] = img
        return img

    with kit.Clip(salida) as clip:
        for n in range(int(DURACION * kit.FPS)):
            t = n / kit.FPS
            e = estado(t)
            s_idx, s_alfa = sub(t)
            fade = round(min(1.0, t / 0.4, (DURACION - t) / 0.4), 2)
            con_insignia = v_ini - 0.2 <= t < v_fin + 0.5 and 0 < lento < 1
            clave = (e, s_idx, s_alfa, fade, con_insignia)

            def dibujar(e=e, s_idx=s_idx, s_alfa=s_alfa, fade=fade, con_insignia=con_insignia):
                img = base.copy()
                img.paste(panel(e), ORIGEN)
                if con_insignia:
                    kit.insignia(img, f"x{_es(lento)}", f"{n_casos} casos en {_es(seg_acvp)} s reales",
                                 texto="cámara lenta", icono="🐢")
                kit.subtitulo(img, subtitulos[s_idx][1], s_alfa)
                return kit.fundido(img, fade)

            clip.add_cache(clave, dibujar)
    return salida


if __name__ == "__main__":
    print(construir())
