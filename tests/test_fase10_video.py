"""Tests de la Fase 10: vídeo final (piezas, duración, formato, GIF y miniatura)."""

from __future__ import annotations

import subprocess

import pytest
from PIL import Image

from demo import build_video as bv
from demo import kit


def test_fotogramas_intro_y_cierre():
    for t in (0.0, 1.5, 3.0, 4.9):
        im = bv.fotograma_intro(t)
        assert im.size == (kit.W, kit.H)
    cierre = bv.fotograma_cierre(2.5, {"github": None})
    assert cierre.size == (kit.W, kit.H)


def test_resultados_salen_de_los_datos_reales():
    res = bv.resultados()
    assert 4 <= len(res) <= 6           # caben en la rejilla de 3 x 2 del cierre
    textos = " ".join(t for _, t in res)
    assert "NIST" in textos and "ProVerif" in textos


def test_duracion_prevista_en_rango():
    assert bv.DURACION_MIN <= bv.duracion_prevista() <= bv.DURACION_MAX


def test_entran_las_fases_2_a_9_con_unos_10_s_cada_una():
    assert bv.FASES_VIDEO == tuple(range(2, 10))
    for n, (a, z) in bv.ventanas().items():
        assert 0 <= a < z, n
        assert 9.5 <= z - a <= 15, f"fase {n}: {z - a:.1f} s"


def test_las_ventanas_cortan_donde_empieza_un_subtitulo():
    """Un corte a mitad de frase quedaría feo: cada borde coincide con el inicio de un subtítulo o del clip."""
    import importlib
    import inspect

    for n, (a, z) in bv.ventanas().items():
        m = importlib.import_module(f"demo.scenes.fase_{n}")
        fuente = inspect.getsource(m)
        constantes = {v for k, v in vars(m).items() if k.startswith("T_") and isinstance(v, float)}
        literales = {float(x) for x in __import__("re").findall(r"\((\d+\.\d+), [f\"]", fuente)}
        validos = constantes | literales | {0.0, m.DURACION}
        assert a in validos and z in validos, n


def test_cierre_con_3_cifras_y_timeline_con_los_datos_de_la_fase_1():
    cifras = bv.cifras_clave()
    assert len(cifras) == 3 and cifras[0][0] == "240/240"
    from cryptoserac.investigacion.datos import EVENTOS

    assert f"{sum(e.estado == 'hecho' for e in EVENTOS)} hechos" in bv.texto_timeline()
    assert bv.fotograma_timeline(3.0).size == (kit.W, kit.H)


def test_el_gif_apunta_al_momento_correcto_tras_el_recorte():
    dur = {"intro": 5.0, "timeline": 6.0, **{f"fase_{n}": z - a for n, (a, z) in bv.ventanas().items()},
           "cierre": 5.0}
    a2 = bv.ventanas()[2][0]
    assert bv.inicio_en_final(dur, "fase_2", a2 + 1.0) == pytest.approx(12.0)
    for pieza, t, d in bv.TRAMOS_GIF:
        if pieza.startswith("fase_"):
            a, z = bv.ventanas()[int(pieza[5:])]
            assert a <= t and t + d <= z, pieza


def test_infografia_y_diagrama(tmp_path):
    from demo import infografia

    assert len(infografia.nodos()) == 11
    assert Image.open(infografia.generar(tmp_path / "i.png")).size == (infografia.W, infografia.H)
    assert Image.open(bv.diagrama_montaje(tmp_path / "m.png")).size == (1800, 860)


def test_miniatura(tmp_path, monkeypatch):
    monkeypatch.setattr(bv, "MINIATURA", tmp_path / "m.png")
    assert Image.open(bv.hacer_miniatura()).size == (1280, 720)


@pytest.mark.skipif(not bv.FINAL.exists(), reason="aún no se ha montado el vídeo (run.py --fase 10)")
def test_video_final_cumple_la_especificacion():
    assert bv.DURACION_MIN <= kit.duracion_mp4(bv.FINAL) <= bv.DURACION_MAX
    info = subprocess.run([bv._ffmpeg(), "-i", str(bv.FINAL)], capture_output=True, text=True).stderr
    video = next(ln for ln in info.splitlines() if "Video:" in ln)
    assert "h264" in video and "1920x1080" in video and "30 fps" in video and "yuv420p" in video
    assert "Audio:" not in info
    g = Image.open(bv.GIF)
    assert 9.5 <= g.n_frames / 12 <= 10.5          # ~10 s a 12 fps
    assert abs(kit.duracion_mp4(bv.FINAL) - bv.duracion_prevista()) < 0.5
    assert bv.GIF.stat().st_size < 10 * 1024**2
