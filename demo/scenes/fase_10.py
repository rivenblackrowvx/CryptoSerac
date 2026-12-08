"""Clip de la Fase 10: la revisión final antes de publicar y lo que me llevo.

Izquierda: `python run.py --fase 10` con la lista de comprobación REAL guardada en
demo/assets/fase10.json (tests, lint, almacenamiento, secretos, licencia, docs y vídeos).
Derecha: las ideas clave del proyecto (las mismas del cierre del modo demo).
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from cryptoserac import guion
from demo import kit

DURACION = 12.0

SUBTITULOS = (
    (0.0, "Fase 10: monto el vídeo final y reviso el proyecto como lo haría un equipo de seguridad."),
    (3.4, "Busco claves, tokens y datos personales en todo lo que se subiría a GitHub."),
    (6.8, "Tests, licencia MIT, docs con imagen y vídeos: todo en verde y en menos de 20 GB."),
    (9.6, "Lo que me llevo: inventariar, migrar a híbrido ya e implementar bien."),
)


def _checks() -> list[str]:
    ruta = kit.ASSETS / "fase10.json"
    if not ruta.exists():
        from cryptoserac.cierre import ejecutar

        ejecutar()
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return [f"{'✓' if c['ok'] else '✗'} {c['nombre']}: {c['detalle']}" for c in datos["checks"]]


def _ideas() -> list[str]:
    lineas = []
    for ln in guion.a_texto(guion.CIERRE).splitlines()[1:]:
        ln = ln.strip()
        if ln.startswith("•"):
            lineas += ["· " + ln[1:].strip(), ""]
    return lineas[:-1]


def escena() -> kit.Escena:
    return kit.Escena(
        fase=10, nombre="Cierre y publicación",
        sistemas=["git · GitHub Actions (CI)", "pytest · ruff", "ffmpeg (montaje por ventanas)",
                  "GitHub Pages (dashboard estático)"],
        tecnicas=["Búsqueda de secretos (estilo gitleaks)", "Revisión de datos personales",
                  "Lista de comprobación automática"],
        ingenieria=["Licencia MIT", "Docs: máx. 150 palabras + imagen", "Modo demo guiado: run.py --demo",
                    "Todo reproducible con un comando"],
    )


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_10.mp4"
    checks, ideas = _checks(), _ideas()
    base = kit.marco(escena())

    x0, y0, x1, y1 = kit.IZQ
    pad, hueco, ancho_term = 20, 20, 720
    alto = y1 - y0 - 2 * pad
    term = kit.Terminal(ancho=ancho_term, alto=alto, tam=17, interlineado=25)
    ventana = kit.Terminal(ancho=(x1 - x0) - 2 * pad - ancho_term - hueco, alto=alto, tam=18, interlineado=27,
                           titulo="lo que me llevo")

    guion_term = (kit.Guion().pausa(0.3)
                  .comando("python run.py --fase 10", 0.9)
                  .salida(checks, cada=0.55)
                  .pausa(0.3)
                  .salida(["", "✓ Todo listo para publicar."], cada=0.2))
    ideas_ini, ideas_cada = 6.6, 0.32

    def subtitulo_en(t: float) -> tuple[int, float]:
        idx = max(i for i, (ti, _) in enumerate(SUBTITULOS) if ti <= t)
        inicio = SUBTITULOS[idx][0]
        fin = SUBTITULOS[idx + 1][0] if idx + 1 < len(SUBTITULOS) else DURACION
        alfa = min(1.0, (t - inicio) / 0.25, (fin - t) / 0.25) if idx else min(1.0, (fin - t) / 0.25)
        return idx, round(max(0.0, alfa), 2)

    with kit.Clip(salida) as clip:
        for i in range(int(DURACION * kit.FPS)):
            t = i / kit.FPS
            lineas, tecleando = guion_term.estado(t)
            n_ideas = max(0, min(len(ideas), int((t - ideas_ini) / ideas_cada) + 1)) if t >= ideas_ini else 0
            parpadeo = tecleando or int(t * 2) % 2 == 0
            sub_idx, sub_alfa = subtitulo_en(t)
            fade = round(min(1.0, t / 0.4, (DURACION - t) / 0.4), 2)
            clave = (len(lineas), lineas[-1] if lineas else "", n_ideas, parpadeo, sub_idx, sub_alfa, fade)

            def dibujar(lineas=lineas, n_ideas=n_ideas, parpadeo=parpadeo, sub_idx=sub_idx,
                        sub_alfa=sub_alfa, fade=fade) -> Image.Image:
                img = base.copy()
                img.paste(term.dibujar(lineas, cursor=parpadeo), (x0 + pad, y0 + pad))
                if n_ideas:
                    img.paste(ventana.dibujar(ideas[:n_ideas], cursor=False), (x0 + pad + ancho_term + hueco, y0 + pad))
                kit.subtitulo(img, SUBTITULOS[sub_idx][1], sub_alfa)
                return kit.fundido(img, fade)

            clip.add_cache(clave, dibujar)
    return salida


if __name__ == "__main__":
    print(construir())
