"""Clip de la Fase 0 (v2): terminal + árbol, tarjeta de hardware e identidad visual.

Todo lo que sale en pantalla son salidas e imágenes REALES guardadas por
`python run.py --fase 0` (demo/assets/ y assets/). Si no existen, la ejecutamos.

  0,0 - 7,2 s   terminal (hardware + disco) y el árbol del proyecto apareciendo
  7,2 - 9,6 s   la tarjeta de hardware (fase0_hardware.png)
  9,6 - 12 s    identidad visual: banner + paleta (assets/)

La fase real tarda <1 s y aquí la enseñamos en ~7 s: la insignia dice "cámara lenta".
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from cryptoserac import branding as b
from demo import kit

DURACION = 12.0
T_TARJETA, T_IDENTIDAD = 7.2, 9.6


def _es(x: float, dec: int = 1) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def _assets() -> tuple[list[str], list[str], list[str], dict]:
    nombres = ("fase0_hardware.txt", "fase0_almacenamiento.txt", "fase0_arbol.txt", "fase0_hardware.json",
               "fase0_hardware.png")
    if not all((kit.ASSETS / n).exists() for n in nombres) or not (kit.RAIZ / "assets" / "banner.png").exists():
        from cryptoserac.entorno import ejecutar

        ejecutar()
    leer = lambda n: (kit.ASSETS / n).read_text(encoding="utf-8").splitlines()  # noqa: E731
    return (leer(nombres[0]), leer(nombres[1]), leer(nombres[2]),
            json.loads((kit.ASSETS / nombres[3]).read_text(encoding="utf-8")))


def subtitulos(hw: dict) -> tuple[tuple[float, str], ...]:
    d = hw["datos"]
    gb = hw.get("almacenamiento_bytes", 0) / 1024**3
    cpu = (f"CPU híbrida: {d['p_fisicos']} núcleos P y {d['e_fisicos']} E" if d.get("p_cores") and d.get("e_cores")
           else f"{d['nucleos_fisicos']} núcleos")
    return (
        (0.0, "Fase 0: preparo el laboratorio antes de tocar nada de criptografía."),
        (2.6, "Máquina real (bare metal): en una VM los tiempos de CPU no son fiables."),
        (5.0, "Solo leo el sistema: governor, turbo y núcleos se tocarán en la Fase 5, con permiso."),
        (T_TARJETA, f"Tarjeta de hardware: {cpu}, y {_es(gb, 2)} GB usados de 20."),
        (T_IDENTIDAD, "Logo, banner y paleta glaciar salen del código. 11 fases, CI con ruff y pytest."),
    )


def escena(hw: dict) -> kit.Escena:
    """Panel derecho construido con los datos reales de la máquina."""
    d = hw["datos"]
    nucleos = (f"{d['p_fisicos']}P + {d['e_fisicos']}E núcleos" if d.get("p_cores") and d.get("e_cores")
               else f"{d['nucleos_fisicos']} núcleos")
    entorno = "Linux bare metal" if d["entorno_estado"] == "ok" else d["entorno"]
    return kit.Escena(
        fase=0, nombre="Entorno",
        sistemas=[f"Python {d['python']} · Linux", f"{d['cpu_modelo']} · {nucleos}", entorno,
                  "GitHub Actions (CI)"],
        tecnicas=["Detección de VM: CPUID, DMI y systemd", "Lectura de /proc y /sys sin tocar nada",
                  "Medición de disco sin seguir enlaces"],
        ingenieria=["Un único punto de entrada: run.py", "CI con ruff + pytest", "Presupuesto de 20 GB (falla a 18)",
                    "Identidad visual generada con código"],
    )


def _encajar(img: Image.Image, ancho: int, alto: int) -> Image.Image:
    k = min(ancho / img.width, alto / img.height)
    return img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)


def construir(salida: Path | None = None) -> Path:
    salida = salida or kit.CLIPS / "fase_0.mp4"
    hw_lineas, alm_lineas, arbol_lineas, hw = _assets()
    subs = subtitulos(hw)
    base = kit.marco(escena(hw))

    x0, y0, x1, y1 = kit.IZQ
    pad, hueco = 20, 20
    ancho_izq, alto_izq = x1 - x0, y1 - y0
    banda = 92  # franja de arriba libre para la insignia (no tapa ninguna ventana)
    alto = alto_izq - 2 * pad - banda
    ancho_term = 600
    term = kit.Terminal(ancho=ancho_term, alto=alto, tam=17, interlineado=24)
    ventana_arbol = kit.Terminal(ancho=ancho_izq - 2 * pad - ancho_term - hueco, alto=alto, tam=15,
                                 interlineado=min(24, (alto - 80) // max(1, len(arbol_lineas))),
                                 titulo="árbol del proyecto", colorear=kit.colorear_arbol)

    guion = (kit.Guion().pausa(0.3)
             .comando("python run.py --fase 0", 0.8)
             .salida(hw_lineas, cada=0.12)
             .pausa(0.2)
             .comando("python scripts/check_storage.py", 0.6)
             .salida(alm_lineas, cada=0.1))
    arbol_ini = 3.4
    arbol_cada = (T_TARJETA - 0.6 - arbol_ini) / max(1, len(arbol_lineas))
    real = hw.get("segundos", 0.8) or 0.8
    lento = real / (T_TARJETA - 0.3)  # < 1: más lento que la realidad

    # Imágenes reales de la fase, escaladas al panel izquierdo.
    tarjeta = _encajar(Image.open(kit.ASSETS / "fase0_hardware.png").convert("RGB"),
                       ancho_izq - 2 * pad, alto_izq - 2 * pad)
    banner = _encajar(Image.open(kit.RAIZ / "assets" / "banner.png").convert("RGBA"), ancho_izq - 2 * pad, 300)
    paleta = _encajar(Image.open(kit.RAIZ / "assets" / "paleta.png").convert("RGBA"),
                      ancho_izq - 2 * pad, alto_izq - 2 * pad - banner.height - hueco)

    def subtitulo_en(t: float) -> tuple[int, float]:
        idx = max(i for i, (ti, _) in enumerate(subs) if ti <= t)
        inicio = subs[idx][0]
        fin = subs[idx + 1][0] if idx + 1 < len(subs) else DURACION
        alfa = min(1.0, (t - inicio) / 0.25, (fin - t) / 0.25) if idx else min(1.0, (fin - t) / 0.25)
        return idx, round(max(0.0, alfa), 2)

    def capa_terminal(lineas, n_arbol, parpadeo) -> Image.Image:
        img = base.copy()
        img.paste(term.dibujar(lineas, cursor=parpadeo), (x0 + pad, y0 + pad + banda))
        if n_arbol:
            img.paste(ventana_arbol.dibujar(arbol_lineas[:n_arbol], cursor=False),
                      (x0 + pad + ancho_term + hueco, y0 + pad + banda))
        d = ImageDraw.Draw(img)
        d.text((x0 + pad + 4, y0 + pad + 30), "Salida real de la Fase 0", font=kit.fuente(28, "Bold"),
               fill=b.NIEVE, anchor="lm")
        kit.insignia(img, f"x{_es(lento)}", f"la fase real tarda {_es(real)} s", texto="cámara lenta", icono="🐢")
        return img

    def capa_tarjeta() -> Image.Image:
        img = base.copy()
        img.paste(tarjeta, (x0 + (ancho_izq - tarjeta.width) // 2, y0 + (alto_izq - tarjeta.height) // 2))
        return img

    def capa_identidad() -> Image.Image:
        img = base.copy().convert("RGBA")
        alto_total = banner.height + hueco + paleta.height
        yb = y0 + (alto_izq - alto_total) // 2
        img.alpha_composite(banner, (x0 + (ancho_izq - banner.width) // 2, yb))
        img.alpha_composite(paleta, (x0 + (ancho_izq - paleta.width) // 2, yb + banner.height + hueco))
        return img.convert("RGB")

    n_frames = int(DURACION * kit.FPS)
    with kit.Clip(salida) as clip:
        for i in range(n_frames):
            t = i / kit.FPS
            sub_idx, sub_alfa = subtitulo_en(t)
            fade = round(min(1.0, t / 0.4, (DURACION - t) / 0.4), 2)
            if t < T_TARJETA:
                lineas, tecleando = guion.estado(t)
                n_arbol = (max(0, min(len(arbol_lineas), int((t - arbol_ini) / arbol_cada) + 1))
                           if t >= arbol_ini else 0)
                parpadeo = tecleando or int(t * 2) % 2 == 0
                # Fundido de salida de la terminal en los últimos 0,3 s antes de la tarjeta.
                mezcla = round(max(0.0, min(1.0, (t - (T_TARJETA - 0.3)) / 0.3)), 2)
                clave = ("term", len(lineas), lineas[-1] if lineas else "", n_arbol, parpadeo, sub_idx, sub_alfa,
                         fade, mezcla)

                def dibujar(lineas=lineas, n_arbol=n_arbol, parpadeo=parpadeo, sub_idx=sub_idx,
                            sub_alfa=sub_alfa, fade=fade, mezcla=mezcla) -> Image.Image:
                    img = capa_terminal(lineas, n_arbol, parpadeo)
                    if mezcla:
                        img = Image.blend(img, capa_tarjeta(), mezcla)
                    kit.subtitulo(img, subs[sub_idx][1], sub_alfa)
                    return kit.fundido(img, fade)
            else:
                fase_id = "tarjeta" if t < T_IDENTIDAD else "identidad"
                # Fundido cruzado tarjeta -> identidad en 0,3 s.
                mezcla = round(max(0.0, min(1.0, (t - T_IDENTIDAD) / 0.3)), 2) if fase_id == "identidad" else 0.0
                clave = (fase_id, sub_idx, sub_alfa, fade, mezcla)

                def dibujar(sub_idx=sub_idx, sub_alfa=sub_alfa, fade=fade, mezcla=mezcla,
                            fase_id=fase_id) -> Image.Image:
                    img = capa_tarjeta()
                    if fase_id == "identidad":
                        img = Image.blend(img, capa_identidad(), mezcla) if mezcla < 1 else capa_identidad()
                    kit.subtitulo(img, subs[sub_idx][1], sub_alfa)
                    return kit.fundido(img, fade)

            clip.add_cache(clave, dibujar)
    return salida


if __name__ == "__main__":
    print(construir())
