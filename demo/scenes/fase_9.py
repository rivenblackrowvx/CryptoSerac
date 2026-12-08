"""Clip de la Fase 9: recorrido por el dashboard (capturas REALES de web/index.html con Firefox sin ventana).

Paradas: portada → timeline de diciembre → calculadora de Mosca (cambia de "a tiempo" a "vas tarde" al adelantar
el Q-Day: son dos capturas de verdad, ?z=2035 y ?z=2030) → inventario CBOM → benchmarks C contra C.
Las posiciones de cada sección se leen de la propia captura (benchmarks.dashboard.secciones_en_captura).
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from benchmarks.dashboard import MOSCA_ESTADOS, RECORTE_MOSCA, secciones_en_captura
from cryptoserac import branding as b
from cryptoserac.investigacion.datos import mosca
from demo import kit

DURACION = 12.0
ANCHO, ALTO = kit.IZQ[2] - kit.IZQ[0] - 40, kit.IZQ[3] - kit.IZQ[1] - 40
ORIGEN = (kit.IZQ[0] + 20, kit.IZQ[1] + 20)
BARRA = 48
T_TIMELINE, T_MOSCA, T_CAMBIO, T_CBOM, T_BENCH = 2.0, 4.0, 5.6, 8.2, 10.2   # llegada a cada parada
VIAJE = 0.9                                # segundos de desplazamiento entre parada y parada


def _datos() -> tuple[dict[str, Image.Image], dict]:
    if not (kit.ASSETS / "fase9_mosca_b.png").exists():
        from benchmarks.demo import ejecutar

        ejecutar()
    capturas = {n: Image.open(kit.ASSETS / f).convert("RGB")
                for n, f in (("pagina", "fase9_dashboard.png"), ("a", "fase9_mosca_a.png"),
                             ("b", "fase9_mosca_b.png"))}
    return capturas, json.loads((kit.ASSETS / "fase9.json").read_text(encoding="utf-8"))


def escena() -> kit.Escena:
    return kit.Escena(
        fase=9, nombre="Benchmarks y dashboard",
        sistemas=["HTML estático + Plotly (sin servidor)", "Capturas reales con Firefox sin ventana",
                  "ML-KEM de OpenSSL para comparar en C"],
        tecnicas=["Mediana con calentamiento", "Python contra Python, C contra C",
                  "Mosca interactivo: X + Y > Z"],
        ingenieria=["Interoperabilidad con OpenSSL", "Timeline con hecho / rumor",
                    "Publicable en GitHub Pages"],
    )


def _versiones(capturas: dict[str, Image.Image]) -> tuple[Image.Image, Image.Image, list[int]]:
    """La página con la calculadora en el estado A y en el B (mismo sitio, solo cambia ese trozo)."""
    pagina = capturas["pagina"]
    tops = secciones_en_captura(pagina)
    y1 = tops[1]
    out = []
    for k in ("a", "b"):
        p = pagina.copy()
        p.paste(capturas[k], (0, y1 - RECORTE_MOSCA))
        out.append(p)
    return out[0], out[1], tops


def paradas(tops: list[int], alto_pagina: int, escala: float, alto_vista: int) -> tuple[tuple[float, float], ...]:
    """(instante, y en px de la página ya escalada) de cada parada: avanza, se para, avanza..."""
    vista = alto_vista / escala                          # cuánto de la página original cabe en la ventana
    maximo = alto_pagina - vista
    destinos = ((T_TIMELINE, tops[0] - 20), (T_MOSCA, tops[1] - vista + 10), (T_CBOM, tops[7] - 20),
                (T_BENCH, tops[8] - 20))
    puntos = [(0.0, 0.0), (T_TIMELINE - VIAJE, 0.0)]
    for i, (t, y) in enumerate(destinos):
        y = max(0.0, min(maximo, y)) * escala
        puntos.append((t, y))
        siguiente = destinos[i + 1][0] - VIAJE if i + 1 < len(destinos) else DURACION
        puntos.append((siguiente, y))
    return tuple(puntos)


def _desplazamiento(t: float, puntos: tuple[tuple[float, float], ...]) -> float:
    for (t0, p0), (t1, p1) in zip(puntos, puntos[1:], strict=False):
        if t0 <= t <= t1:
            return p0 + (p1 - p0) * kit.suavizar((t - t0) / (t1 - t0)) if t1 > t0 else p1
    return puntos[-1][1]


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_9.mp4"
    capturas, d = _datos()
    pag_a, pag_b, tops = _versiones(capturas)
    escala = ANCHO / pag_a.width
    alto_esc = round(pag_a.height * escala)
    pag_a = pag_a.resize((ANCHO, alto_esc), Image.LANCZOS)
    pag_b = pag_b.resize((ANCHO, alto_esc), Image.LANCZOS)
    alto_vista = ALTO - BARRA
    puntos = paradas(tops, capturas["pagina"].height, escala, alto_vista)
    base = kit.marco(escena())

    filas = {f["algoritmo"]: f for f in d["filas"]}
    e = "Encaps / cifrar"
    q, x25 = filas["ML-KEM-768 (OpenSSL)"]["tiempos"][e], filas["X25519"]["tiempos"][e]
    est = [dict(p.split("=") for p in c.lstrip("?").split("&")) for _, c in MOSCA_ESTADOS]
    (xa, ya, za), (_, _, zb) = [(float(s["x"]), float(s["y"]), int(s["z"])) for s in est]
    margen_a, margen_b = mosca(xa, ya, za - 2026)[0], mosca(xa, ya, zb - 2026)[0]
    subtitulos = (
        (0.0, "Fase 9: un dashboard estático con los datos reales de todas las fases."),
        (T_TIMELINE, "La timeline de diciembre separa hechos, interpretaciones y rumores, con sus fuentes."),
        (T_MOSCA, f"Mosca: mis nóminas (X = {xa:.0f}, Y = {ya:.0f}) llegan a tiempo si el Q-Day es en {za}"
                  f" (margen {margen_a:+.0f})..."),
        (T_CAMBIO, f"...pero si se adelanta a {zb}, voy tarde: {-margen_b:.0f} años expuestos."),
        (T_CBOM - VIAJE, "Cada fase tiene su sección interactiva: aquí, el inventario CBOM antes y después."),
        (T_BENCH - VIAJE, f"C contra C: ML-KEM-768 encapsula en {1000 * q:.0f} µs, ×{x25 / q:.0f} más rápido "
                          "que X25519."),
    )

    def sub(t: float) -> tuple[int, float]:
        i = max(k for k, (ti, _) in enumerate(subtitulos) if ti <= t)
        ini = subtitulos[i][0]
        fin = subtitulos[i + 1][0] if i + 1 < len(subtitulos) else DURACION
        alfa = min(1.0, (fin - t) / 0.25) if i == 0 else min(1.0, (t - ini) / 0.25, (fin - t) / 0.25)
        return i, round(max(0.0, alfa), 2)

    marco = Image.new("RGB", (ANCHO, ALTO), b.ABISMO)
    dr = ImageDraw.Draw(marco)
    dr.rounded_rectangle((0, 0, ANCHO - 1, BARRA + 10), radius=12, fill=b.mezcla(b.ABISMO, b.NOCHE, 0.4))
    for i, c in enumerate((b.PELIGRO, b.AVISO, b.OK)):
        dr.ellipse((18 + i * 24, 17, 32 + i * 24, 31), fill=b.mezcla(c, b.ABISMO, 0.25))
    dr.rounded_rectangle((110, 9, ANCHO - 20, BARRA - 9), radius=14, fill=b.NOCHE)
    kit.emoji(dr, (124, 13), "🔒", 20, b.ESCARCHA)

    def url(t: float) -> str:
        return ("cryptoserac · web/index.html" + (f"?x={xa:.0f}&y={ya:.0f}&z={zb if t >= T_CAMBIO else za}"
                                                  if T_MOSCA - VIAJE <= t < T_CBOM - VIAJE else "")
                + "  (página estática para GitHub Pages)")

    with kit.Clip(salida) as clip:
        for n in range(int(DURACION * kit.FPS)):
            t = n / kit.FPS
            y = round(_desplazamiento(t, puntos))
            s_idx, s_alfa = sub(t)
            mezcla = round(min(1.0, max(0.0, (t - T_CAMBIO) / 0.4)), 2)      # A → B al adelantar el Q-Day
            fade = round(min(1.0, t / 0.4, (DURACION - t) / 0.4), 2)
            clave = (y, s_idx, s_alfa, mezcla, fade, url(t))

            def dibujar(y=y, s_idx=s_idx, s_alfa=s_alfa, mezcla=mezcla, fade=fade, t=t):
                caja = (0, y, ANCHO, y + alto_vista)
                vista = pag_a.crop(caja) if mezcla == 0 else pag_b.crop(caja) if mezcla == 1 else \
                    Image.blend(pag_a.crop(caja), pag_b.crop(caja), mezcla)
                panel = marco.copy()
                d2 = ImageDraw.Draw(panel)
                d2.text((156, BARRA / 2), url(t), font=kit.fuente(18), fill=b.ESCARCHA, anchor="lm")
                panel.paste(vista, (0, BARRA))
                x = ANCHO - 8                                                # barra de desplazamiento
                alto_barra = max(40, alto_vista * alto_vista // alto_esc)
                yb = BARRA + (alto_vista - alto_barra) * y / max(1, alto_esc - alto_vista)
                d2.rounded_rectangle((x - 4, yb, x + 2, yb + alto_barra), radius=3, fill=b.GRIETA)
                img = base.copy()
                img.paste(panel, ORIGEN)
                kit.subtitulo(img, subtitulos[s_idx][1], s_alfa)
                return kit.fundido(img, fade)

            clip.add_cache(clave, dibujar)
    return salida


if __name__ == "__main__":
    print(construir())
