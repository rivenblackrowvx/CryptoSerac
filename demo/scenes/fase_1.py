"""Clip de la Fase 1 (v2): el mapa creciendo, el ranking semáforo y la timeline de diciembre.

Los dibujos son LOS MISMOS de research/diagrams/ (diagramas.py), generados con
`n` elementos visibles: así el vídeo nunca se desincroniza de la investigación.

  0,0 - 4,6 s   mindmap: raíz → ramas → hojas con su color de estado
  4,6 - 8,4 s   ranking semáforo, fila a fila
  8,4 - 13 s    timeline de diciembre 2026, día a día, con barrido horizontal
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from cryptoserac.investigacion import datos
from cryptoserac.investigacion import diagramas as dg
from demo import kit

DURACION = 13.0
T_RANKING, T_TIMELINE = 4.6, 8.4
ESCALA_TL = 0.68   # timeline a un tamaño legible: no cabe entera, así que la recorro con un barrido
ALTO_TL = 1030     # recorte vertical de la timeline (sin la leyenda, que ya dicen las etiquetas)

SUBTITULOS = (
    (0.0, "Fase 1: antes de programar, investigo. Primero, el mapa de toda la criptografía."),
    (2.3, "Verde aguanta, amarillo cae con Shor o hay que vigilarlo, rojo está roto."),
    (T_RANKING, "Ranking: Shor deja RSA y ECC a cero bits; Grover solo parte la simétrica por la mitad."),
    (T_TIMELINE, "Diciembre de 2026: separo hechos, interpretaciones y rumores, cada uno con su fuente."),
    (10.8, "A 7 de diciembre, nadie ha roto RSA ni ECC en público. Pero toca migrar ya."),
)


def escena() -> kit.Escena:
    e = {k: sum(ev.estado == k for ev in datos.EVENTOS) for k in datos.ESTADOS}
    return kit.Escena(
        fase=1, nombre="Investigación",
        sistemas=[f"{len(datos.FUENTES)} fuentes con fecha y fiabilidad",
                  f"{e['hecho']} hechos · {e['interpretacion']} interpretaciones · {e['rumor']} rumores",
                  f"{len(datos.RANKING)} algoritmos en el semáforo"],
        tecnicas=["Separar hecho, interpretación y rumor", "Teorema de Mosca: X + Y > Z",
                  "Bits efectivos con Shor y Grover"],
        ingenieria=["Datos en un módulo Python (una fuente de verdad)", "Diagramas generados con código",
                    "Tests: cada hecho cita una fuente existente"],
    )


def _encajar(img: Image.Image, ancho: int, alto: int) -> Image.Image:
    k = min(ancho / img.width, alto / img.height)
    return img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)


def _progreso(t: float, ini: float, fin: float) -> float:
    return max(0.0, min(1.0, (t - ini) / (fin - ini)))


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_1.mp4"
    base = kit.marco(escena())
    x0, y0, x1, y1 = kit.IZQ
    pad, banda = 20, 70
    ancho, alto = x1 - x0 - 2 * pad, y1 - y0 - 2 * pad - banda

    # Cada paso de construcción se dibuja una sola vez y se reutiliza en todos los fotogramas.
    n_mapa, n_rank, n_tl = dg.elementos_mapa(), len(datos.RANKING), len(datos.EVENTOS)
    cache: dict[tuple[str, int], Image.Image] = {}

    def paso(tipo: str, n: int) -> Image.Image:
        if (tipo, n) not in cache:
            if tipo == "mapa":
                cache[tipo, n] = _encajar(dg.mapa(n), ancho, alto)
            elif tipo == "ranking":
                cache[tipo, n] = _encajar(dg.ranking(n), ancho, alto)
            else:
                tl = dg.timeline(n).crop((0, 0, 2600, ALTO_TL))
                cache[tipo, n] = tl.resize((round(tl.width * ESCALA_TL), round(tl.height * ESCALA_TL)),
                                           Image.LANCZOS)
        return cache[tipo, n]

    def subtitulo_en(t: float) -> tuple[int, float]:
        idx = max(i for i, (ti, _) in enumerate(SUBTITULOS) if ti <= t)
        inicio = SUBTITULOS[idx][0]
        fin = SUBTITULOS[idx + 1][0] if idx + 1 < len(SUBTITULOS) else DURACION
        alfa = min(1.0, (t - inicio) / 0.25, (fin - t) / 0.25) if idx else min(1.0, (fin - t) / 0.25)
        return idx, round(max(0.0, alfa), 2)

    def capa(tipo: str, n: int, desplaz: int, titulo: str) -> Image.Image:
        img = base.copy()
        d = ImageDraw.Draw(img)
        d.text((x0 + pad + 4, y0 + pad + 30), titulo, font=kit.fuente(28, "Bold"), fill=b.NIEVE, anchor="lm")
        dib = paso(tipo, n)
        if tipo == "timeline":
            dib = dib.crop((desplaz, 0, desplaz + ancho, min(dib.height, alto)))
        img.paste(dib, (x0 + pad + (ancho - dib.width) // 2, y0 + pad + banda + (alto - dib.height) // 2))
        return img

    # La cámara de la timeline sigue al último día visible (columnas de dg.timeline: x0=60, 8 días).
    dias = sorted({e.fecha for e in datos.EVENTOS})
    col = (2600 - 120) / len(dias)
    max_desplaz = round(2600 * ESCALA_TL) - ancho
    camara = 0.0

    n_frames = int(DURACION * kit.FPS)
    with kit.Clip(salida) as clip:
        for i in range(n_frames):
            t = i / kit.FPS
            sub_idx, sub_alfa = subtitulo_en(t)
            fade = round(min(1.0, t / 0.4, (DURACION - t) / 0.4), 2)
            desplaz = 0
            if t < T_RANKING:
                tipo, titulo = "mapa", "research/01 · Mapa de la criptografía"
                n = max(1, round(n_mapa * kit.suavizar(_progreso(t, 0.2, T_RANKING - 0.9))))
            elif t < T_TIMELINE:
                tipo, titulo = "ranking", "research/02 · Ranking semáforo"
                n = round(n_rank * _progreso(t, T_RANKING + 0.3, T_TIMELINE - 0.8))
            else:
                tipo, titulo = "timeline", "research/04 · Diciembre de 2026"
                p = _progreso(t, T_TIMELINE + 0.2, DURACION - 1.4)
                n = max(1, round(n_tl * p))
                ultimo = dias.index(datos.EVENTOS[n - 1].fecha)
                objetivo = min(max_desplaz, max(0.0, (60 + col * (ultimo + 1)) * ESCALA_TL - ancho + 30))
                camara += (objetivo - camara) * 0.12  # se acerca poco a poco: movimiento suave
                desplaz = round(camara)
            # Fundido cruzado de 0,3 s al cambiar de bloque.
            cambio = T_RANKING if tipo == "ranking" else T_TIMELINE if tipo == "timeline" else None
            mezcla = round(_progreso(t, cambio, cambio + 0.3), 2) if cambio else 1.0
            clave = (tipo, n, desplaz, sub_idx, sub_alfa, fade, mezcla)

            def dibujar(tipo=tipo, n=n, desplaz=desplaz, titulo=titulo, sub_idx=sub_idx, sub_alfa=sub_alfa,
                        fade=fade, mezcla=mezcla) -> Image.Image:
                img = capa(tipo, n, desplaz, titulo)
                if mezcla < 1:
                    previo = (capa("mapa", n_mapa, 0, "research/01 · Mapa de la criptografía") if tipo == "ranking"
                              else capa("ranking", n_rank, 0, "research/02 · Ranking semáforo"))
                    img = Image.blend(previo, img, mezcla)
                kit.subtitulo(img, SUBTITULOS[sub_idx][1], sub_alfa)
                return kit.fundido(img, fade)

            clip.add_cache(clave, dibujar)
    return salida


if __name__ == "__main__":
    print(construir())
