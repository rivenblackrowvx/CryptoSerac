"""Clip de la Fase 6: perfiles (crypto-agility), espía grabando, Q-Day y "cambio de una línea".

1. (0-4,4 s)     La misma conversación en cuatro sesiones (clásico, A, B, C); el espía lo graba todo.
2. (4,4-6 s)     Q-Day: el serac del logo se agrieta y cae.
3. (6-10 s)      Escenarios 1 y 2: la clásica se lee; A, B y C aguantan (matriz, fila 1).
4. (10-16,2 s)   Escenario 3: "cae ML-KEM". A cae; cambio UNA línea del TOML (A → C) y C aguanta.
5. (16,2-19 s)   La matriz completa: dos escenarios × cuatro perfiles.
Datos reales: demo/assets/fase6.json (lo genera `run.py --fase 6`).
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from demo import kit

DURACION = 19.0
T_QDAY, T_MATRIZ, T_LINEA, T_FINAL = 4.4, 6.0, 10.0, 16.2
CRUCE = 0.3
ANCHO, ALTO = kit.IZQ[2] - kit.IZQ[0] - 40, kit.IZQ[3] - kit.IZQ[1] - 40
ORIGEN = (kit.IZQ[0] + 20, kit.IZQ[1] + 20)
ORDEN = ("clasico", "A", "B", "C")
ETIQUETA = {"clasico": "Clásico", "A": "Perfil A", "B": "Perfil B", "C": "Perfil C"}
COLOR_ROTO, COLOR_SEGURO = b.PELIGRO, b.OK


def _datos() -> dict:
    ruta = kit.ASSETS / "fase6.json"
    if not ruta.exists():
        from cryptoserac.hybrid.demo import ejecutar

        ejecutar()
    return json.loads(ruta.read_text(encoding="utf-8"))


def _es(x: float, dec: int = 0) -> str:
    return f"{x:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def escena(d: dict) -> kit.Escena:
    hqc = f"liboqs {d['liboqs']} (HQC)" if d.get("liboqs") else "liboqs: no instalada"
    return kit.Escena(
        fase=6, nombre="Híbrido con crypto-agility + HNDL",
        sistemas=["Sockets TCP en 127.0.0.1: cliente, servidor y espía",
                  "cryptography: X25519, P-384, ECDSA, AES-GCM", f"Nuestro ML-KEM, dilithium-py y {hqc}"],
        tecnicas=["Perfiles A, B y C en un TOML", "Firma híbrida ECDSA P-384 + ML-DSA-65",
                  "Harvest now, decrypt later (simulado)"],
        ingenieria=["HKDF(ss clásico + ss PQC, transcript)", "El perfil va firmado: sin downgrade",
                    "Claves efímeras: secreto hacia delante"],
    )


def _colorear_chat(linea: str) -> kit.Segmentos:
    for pref, color in (("cliente›", b.HIELO), ("servidor›", b.SERIES[1])):
        if linea.startswith(pref):
            return [(pref, color), (linea[len(pref):], b.NIEVE)]
    return [(linea, b.ESCARCHA)]


def _candado(dr: ImageDraw.ImageDraw, xy: tuple[float, float], roto: bool, tam: int) -> None:
    kit.emoji(dr, xy, "🔓" if roto else "🔒", tam, COLOR_ROTO if roto else COLOR_SEGURO)


# ---------------------------------------------------------------------------
# 1 · Chat + espía
# ---------------------------------------------------------------------------
class ParteChat:
    ALTO_TERM = 380

    def __init__(self, d: dict) -> None:
        self.d = d
        self.perfiles = [p for p in ORDEN if p in d["sesiones"]]
        self.conv = d["sesiones"]["A"]["conversacion"]
        w = (ANCHO - 20) // 2
        self.t_cli = kit.Terminal(w, self.ALTO_TERM, titulo="cliente", tam=17, interlineado=25, colorear=_colorear_chat)
        self.t_srv = kit.Terminal(w, self.ALTO_TERM, titulo="servidor", tam=17, interlineado=25,
                                  colorear=_colorear_chat)
        self.hex = {p: bytes.fromhex(d["sesiones"][p]["primer_registro"]) for p in self.perfiles}

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        n = min(len(self.conv) * 2, int(max(0.0, t - 0.3) / 0.6) + 1) if t > 0.3 else 0
        lin_cli = [f"· perfil activo: {self.d['config']['activo']} (config/crypto_profile.toml)",
                   "· servidor: ECDSA P-384 + ML-DSA-65", ""]
        lin_srv = ["· escuchando en 127.0.0.1", f"· acepta: {', '.join(self.perfiles)}", ""]
        for k in range(n):
            m, r = self.conv[k // 2]
            linea = f"cliente› {m}" if k % 2 == 0 else f"servidor› {r}"
            lin_cli.append(linea)
            lin_srv.append(linea)
        img.paste(self.t_cli.dibujar(lin_cli, cursor=False), (0, 0))
        img.paste(self.t_srv.dibujar(lin_srv, cursor=False), (ANCHO - self.t_srv.ancho, 0))
        self._espia(ImageDraw.Draw(img), t, n)
        return img

    def _espia(self, dr: ImageDraw.ImageDraw, t: float, n: int) -> None:
        y0 = self.ALTO_TERM + 20
        kit.caja(dr, (0, y0, ANCHO, ALTO), fondo="#050E17")
        kit.emoji(dr, (22, y0 + 16), "👀", 30, b.HIELO)
        dr.text((66, y0 + 32), "Espía en medio: graba las cuatro sesiones", font=kit.fuente(23, "SemiBold"),
                fill=b.NIEVE, anchor="lm")
        if int(t * 2) % 2 == 0:
            dr.ellipse((ANCHO - 130, y0 + 22, ANCHO - 110, y0 + 42), fill=b.PELIGRO)
        dr.text((ANCHO - 100, y0 + 32), "REC", font=kit.fuente(22, "Bold"), fill=b.PELIGRO, anchor="lm")
        frac = max(0.05, min(1.0, n / (len(self.conv) * 2))) if n else 0.05
        alto_fila = (ALTO - y0 - 120) // len(self.perfiles)
        y = y0 + 66
        for p in self.perfiles:
            s = self.d["sesiones"][p]
            dr.text((24, y), f"{ETIQUETA[p]} · {self.d['perfiles'][p]['nombre']}", font=kit.fuente(19, "SemiBold"),
                    fill=b.ESCARCHA)
            dr.text((ANCHO - 24, y), f"{_es(s['bytes_grabados'] * frac)} bytes", font=kit.mono(18, "Bold"),
                    fill=b.ESCARCHA, anchor="ra")
            hexa = self.hex[p].hex()
            visibles = int(len(hexa) * frac)
            dr.text((24, y + 28), " ".join(hexa[i:i + 4] for i in range(0, min(visibles, 100), 4)),
                    font=kit.mono(16), fill=b.mezcla(b.ESCARCHA, b.ABISMO, 0.35))
            y += alto_fila
        dr.text((24, ALTO - 34), "Hoy no puede leer nada: todo va cifrado con AES-256-GCM. Lo guarda y espera.",
                font=kit.fuente(19), fill=b.ESCARCHA)


# ---------------------------------------------------------------------------
# 2 · Q-Day
# ---------------------------------------------------------------------------
class ParteQDay:
    """El serac (el logo) se agrieta y cae: llega el Q-Day."""

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.NOCHE)
        dr = ImageDraw.Draw(img)
        grieta = min(1.0, t / 0.5)
        caida = max(0.0, min(1.0, (t - 0.5) / 0.6))
        logo = b.logo_imagen(340, caida=caida, grieta=grieta)
        img.paste(logo, ((ANCHO - 340) // 2, 90), logo)
        dr.text((ANCHO / 2, 40), "Años después…", font=kit.fuente(26), fill=b.ESCARCHA, anchor="mm")
        dr.text((ANCHO / 2, 500), "Q-DAY", font=kit.fuente(78, "Bold"), fill=b.NIEVE, anchor="mm")
        dr.text((ANCHO / 2, 580), "Un ordenador cuántico ejecuta Shor: caen X25519 y P-384", font=kit.fuente(28),
                fill=b.ESCARCHA, anchor="mm")
        return img


# ---------------------------------------------------------------------------
# 3 y 5 · Matriz escenario × perfil
# ---------------------------------------------------------------------------
class ParteMatriz:
    """Filas = escenarios; columnas = perfiles. Cada celda: ¿el atacante lee lo grabado?"""

    def __init__(self, d: dict) -> None:
        self.d = d
        self.esc = list(d["escenarios"].items())

    def dibujar(self, celdas: float) -> Image.Image:
        """`celdas` = cuántas celdas se ven (por filas); admite fracciones para el fundido de la última."""
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), "¿Puede el atacante leer lo que grabó?", font=kit.fuente(32, "SemiBold"), fill=b.NIEVE)
        dr.text((0, 48), "La misma conversación grabada en cuatro sesiones · claves rotas simuladas con un oráculo",
                font=kit.fuente(20), fill=b.ESCARCHA)
        x0, y0, col0 = 0, 110, 300
        wc = (ANCHO - col0) // len(ORDEN)
        hc = (ALTO - y0 - 150 - 80) // len(self.esc)
        for j, p in enumerate(ORDEN):                                   # cabecera de columnas
            x = col0 + j * wc
            info = self.d["perfiles"][p]
            dr.text((x + wc / 2, y0 + 30), ETIQUETA[p], font=kit.fuente(26, "Bold"), fill=b.NIEVE, anchor="mm")
            for k, linea in enumerate(info["kems"]):
                dr.text((x + wc / 2, y0 + 72 + k * 28), linea, font=kit.fuente(19), fill=b.ESCARCHA, anchor="mm")
        y = y0 + 150
        n = 0
        for i, (_, e) in enumerate(self.esc):
            yi = y + i * hc
            kit.caja(dr, (x0, yi + 8, col0 - 16, yi + hc - 8), fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45))
            for k, trozo in enumerate(kit.envolver(e["titulo"], kit.fuente(21, "Medium"), col0 - 56)):
                dr.text((x0 + 20, yi + 34 + k * 30), trozo, font=kit.fuente(21, "Medium"), fill=b.NIEVE)
            rotos = "rotos: " + ", ".join(e["rotos"])
            for k, trozo in enumerate(kit.envolver(rotos, kit.fuente(16), col0 - 56)):
                dr.text((x0 + 20, yi + hc - 70 + k * 22), trozo, font=kit.fuente(16), fill=b.ESCARCHA)
            for j, p in enumerate(ORDEN):
                x = col0 + j * wc
                alfa = max(0.0, min(1.0, celdas - n))
                n += 1
                if alfa <= 0:
                    kit.caja(dr, (x + 8, yi + 8, x + wc - 8, yi + hc - 8), fondo=b.ABISMO, borde=b.GRIETA)
                    continue
                r = e["resultados"].get(p)
                if r is None:
                    kit.caja(dr, (x + 8, yi + 8, x + wc - 8, yi + hc - 8), fondo=b.ABISMO, borde=b.GRIETA)
                    dr.text((x + wc / 2, yi + hc / 2), "no disponible", font=kit.fuente(18), fill=b.ESCARCHA,
                            anchor="mm")
                    continue
                color = COLOR_ROTO if r["exito"] else COLOR_SEGURO
                kit.caja(dr, (x + 8, yi + 8, x + wc - 8, yi + hc - 8),
                         fondo=b.mezcla(b.ABISMO, color, 0.16 * alfa), borde=b.mezcla(b.GRIETA, color, alfa))
                if alfa > 0.5:
                    _candado(dr, (x + wc / 2 - 28, yi + hc / 2 - 62), r["exito"], 56)
                    dr.text((x + wc / 2, yi + hc / 2 + 30), "LO LEE" if r["exito"] else "SEGURO",
                            font=kit.fuente(26, "Bold"), fill=color, anchor="mm")
        if celdas >= n:
            dr.text((0, ALTO - 56), "Lo híbrido aguanta mientras quede UNA pieza en pie. Y si cae la PQC, se cambia "
                    "de perfil: crypto-agility.", font=kit.fuente(21, "Medium"), fill=b.ESCARCHA)
        return img


# ---------------------------------------------------------------------------
# 4 · El cambio de una línea
# ---------------------------------------------------------------------------
class ParteUnaLinea:
    T_A, T_BORRA, T_ESCRIBE, T_DIFF, T_C = 0.4, 1.9, 2.4, 2.9, 3.4
    DURA = T_FINAL - T_LINEA

    def __init__(self, d: dict) -> None:
        self.d = d
        self.u = d["una_linea"]
        e = d["escenarios"]["cae_mlkem"]["resultados"]
        self.r = {p: e[p] for p in ("A", "C") if p in e}

    def _editor(self, dr: ImageDraw.ImageDraw, t: float, rect: tuple[int, int, int, int]) -> None:
        x0, y0, x1, y1 = rect
        kit.caja(dr, rect, fondo="#050E17")
        dr.text((x0 + 22, y0 + 18), "config/crypto_profile.toml", font=kit.mono(19, "Bold"), fill=b.ESCARCHA)
        letra = "A"
        if t >= self.T_ESCRIBE:
            letra = "C"
        elif t >= self.T_BORRA:
            letra = ""
        p = self.d["perfiles"]
        lineas = [("# Para cambiar de algoritmo se cambia SOLO esta línea:", b.mezcla(b.ESCARCHA, b.ABISMO, 0.3)),
                  (f'activo = "{letra}"', b.NIEVE),
                  ("[perfiles.A]", b.HIELO), (f"kems = {json.dumps(p['A']['kems'])}", b.ESCARCHA),
                  ("[perfiles.C]", b.HIELO), (f"kems = {json.dumps(p['C']['kems'])}", b.ESCARCHA)]
        f = kit.mono(22)
        y = y0 + 60
        for k, (texto, color) in enumerate(lineas):
            if k == 1:
                foco = 1.0 if self.T_A + 0.8 <= t else max(0.0, (t - self.T_A) / 0.8)
                dr.rounded_rectangle((x0 + 12, y - 6, x1 - 12, y + 32), radius=6,
                                     fill=b.mezcla("#050E17", b.AVISO, 0.18 * foco))
                if self.T_A + 0.8 <= t < self.T_DIFF and int(t * 3) % 2 == 0:     # cursor parpadeando
                    xc = x0 + 24 + f.getlength('activo = "' + letra)
                    dr.line((xc, y - 2, xc, y + 28), fill=b.AVISO, width=3)
            dr.text((x0 + 24, y), texto, font=f, fill=color)
            y += 36
        if t >= self.T_DIFF:                      # el diff, a la derecha de los perfiles
            xd, yd = x0 + int((x1 - x0) * 0.6), y0 + 60 + 2 * 36
            dr.text((xd, yd), f"- {self.u['antes']}", font=kit.mono(22, "Bold"), fill=COLOR_ROTO)
            dr.text((xd, yd + 36), f"+ {self.u['despues']}", font=kit.mono(22, "Bold"), fill=COLOR_SEGURO)
            dr.text((xd, yd + 84), "1 línea cambiada", font=kit.fuente(20, "Medium"), fill=b.NIEVE)
            dr.text((xd, yd + 112), "0 líneas del protocolo", font=kit.fuente(20, "Medium"), fill=b.ESCARCHA)

    def _tarjeta(self, dr: ImageDraw.ImageDraw, rect, p: str, alfa: float) -> None:
        x0, y0, x1, y1 = rect
        r = self.r[p]
        color = COLOR_ROTO if r["exito"] else COLOR_SEGURO
        kit.caja(dr, rect, fondo=b.mezcla(b.ABISMO, b.NOCHE, 0.45), borde=b.mezcla(b.GRIETA, color, alfa))
        if alfa < 0.4:
            return
        dr.text((x0 + 24, y0 + 20), f"{ETIQUETA[p]} · {self.d['perfiles'][p]['nombre']}", font=kit.fuente(24, "Bold"),
                fill=b.NIEVE)
        _candado(dr, (x0 + 24, y0 + 64), r["exito"], 44)
        dr.text((x0 + 84, y0 + 88), "DESCIFRADO" if r["exito"] else "SEGURO", font=kit.fuente(36, "Bold"),
                fill=color, anchor="lm")
        y = y0 + 138
        for paso in r["pasos"][1:]:
            roto = paso.startswith("roto")
            marca = "✗" if roto else ("✓" if paso.startswith("en pie") else "·")
            col = COLOR_ROTO if roto else (COLOR_SEGURO if marca == "✓" else b.ESCARCHA)
            texto = paso.split(": ", 1)[1] if paso.startswith(("roto", "en pie")) else paso
            texto = texto.split(" y su clave")[0].split("; aquí")[0]
            dr.text((x0 + 26, y + 12), marca, font=kit.mono(20, "Bold"), fill=col, anchor="lm")
            for trozo in kit.envolver(texto, kit.fuente(18), x1 - x0 - 80)[:2]:
                dr.text((x0 + 56, y), trozo, font=kit.fuente(18), fill=b.NIEVE)
                y += 26
            y += 10

    def dibujar(self, t: float) -> Image.Image:
        img = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
        dr = ImageDraw.Draw(img)
        dr.text((0, 0), "Escenario 3: ¿y si mañana cae ML-KEM?", font=kit.fuente(32, "SemiBold"), fill=b.NIEVE)
        dr.text((0, 48), "Supuesto: además de Shor, un avance contra retículos rompe ML-KEM", font=kit.fuente(20),
                fill=b.ESCARCHA)
        alto_editor = 290
        self._editor(dr, t, (0, 96, ANCHO, 96 + alto_editor))
        w = (ANCHO - 24) // 2
        yt = 96 + alto_editor + 20
        self._tarjeta(dr, (0, yt, w, ALTO), "A", min(1.0, max(0.0, (t - self.T_A) / 0.4)))
        if t >= self.T_C:
            self._tarjeta(dr, (w + 24, yt, ANCHO, ALTO), "C", min(1.0, (t - self.T_C) / 0.4))
        else:
            kit.caja(dr, (w + 24, yt, ANCHO, ALTO), fondo=b.ABISMO, borde=b.GRIETA)
        return img


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_6.mp4"
    d = _datos()
    base = kit.marco(escena(d))
    chat, qd, matriz = ParteChat(d), ParteQDay(), ParteMatriz(d)
    linea = ParteUnaLinea(d) if d.get("una_linea") else None
    n_fila = len(ORDEN)
    a = d["escenarios"]["qday"]["resultados"]
    subtitulos = [
        (0.0, "Fase 6: la misma conversación en cuatro sesiones. El perfil sale de un fichero TOML."),
        (2.4, "Un espía en medio lo graba todo. Hoy no puede leer nada: va cifrado con AES-256-GCM."),
        (T_QDAY, "Años después llega el Q-Day: Shor rompe X25519 y P-384."),
        (T_MATRIZ, "La sesión clásica cae entera. A, B y C aguantan: Shor no sirve contra ML-KEM ni HQC."
         if not any(a[p]["exito"] for p in a if p != "clasico") else "Resultado del Q-Day."),
    ]
    if linea:
        subtitulos += [(T_LINEA, "Escenario 3: supongamos que cae también ML-KEM. El perfil A ya no aguanta."),
                       (T_LINEA + linea.T_BORRA,
                        "Cambio UNA línea del TOML: de A a C (P-384 + HQC, basado en códigos)."),
                       (T_LINEA + linea.T_C + 0.6, "La sesión nueva vuelve a aguantar. El protocolo no se ha tocado.")]
    subtitulos.append((T_FINAL if linea else T_LINEA, "Lo híbrido aguanta mientras quede una pieza en pie."))
    fin_total = DURACION if linea else T_LINEA + 3.0

    def sub(t: float) -> tuple[int, float]:
        i = max(k for k, (ti, _) in enumerate(subtitulos) if ti <= t)
        ini = subtitulos[i][0]
        fin_ = subtitulos[i + 1][0] if i + 1 < len(subtitulos) else fin_total
        alfa = min(1.0, (fin_ - t) / 0.25) if i == 0 else min(1.0, (t - ini) / 0.25, (fin_ - t) / 0.25)
        return i, round(max(0.0, alfa), 2)

    def panel(t: float) -> Image.Image:
        if t < T_QDAY:
            return chat.dibujar(t)
        if t < T_MATRIZ:
            img = qd.dibujar(t - T_QDAY)
            return Image.blend(chat.dibujar(T_QDAY - 0.01), img, (t - T_QDAY) / CRUCE) if t < T_QDAY + CRUCE else img
        if t < T_LINEA:
            celdas = min(n_fila, (t - T_MATRIZ - 0.4) / 0.45 + 1) if t > T_MATRIZ + 0.4 else 0
            img = matriz.dibujar(celdas)
            if t < T_MATRIZ + CRUCE:
                img = Image.blend(qd.dibujar(T_MATRIZ - T_QDAY - 0.01), img, (t - T_MATRIZ) / CRUCE)
            return img
        if linea and t < T_FINAL:
            img = linea.dibujar(t - T_LINEA)
            if t < T_LINEA + CRUCE:
                img = Image.blend(matriz.dibujar(n_fila), img, (t - T_LINEA) / CRUCE)
            return img
        t0 = T_FINAL if linea else T_LINEA
        celdas = n_fila + (min(n_fila, (t - t0 - 0.4) / 0.35 + 1) if t > t0 + 0.4 else 0)
        img = matriz.dibujar(celdas)
        if linea and t < t0 + CRUCE:
            img = Image.blend(linea.dibujar(linea.DURA - 0.01), img, (t - t0) / CRUCE)
        return img

    with kit.Clip(salida) as clip:
        for n in range(int(fin_total * kit.FPS)):
            t = n / kit.FPS
            s_idx, s_alfa = sub(t)
            img = base.copy()
            img.paste(panel(t), ORIGEN)
            kit.subtitulo(img, subtitulos[s_idx][1], s_alfa)
            clip.add(kit.fundido(img, min(1.0, t / 0.4, (fin_total - t) / 0.4)))
    return salida


if __name__ == "__main__":
    print(construir())
