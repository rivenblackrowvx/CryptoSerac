"""Tests de la Fase 9: benchmarks y dashboard estático."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from benchmarks import comparativa

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def bench():
    return comparativa.ejecutar_benchmarks(rapido=True, avisar=lambda _m: None)


def test_benchmarks_tienen_todos_los_algoritmos(bench):
    nombres = [f["algoritmo"] for f in bench["filas"]]
    for n in ("ML-KEM-512 (nuestro)", "ML-KEM-768 (nuestro)", "ML-KEM-1024 (nuestro)", "ML-KEM-768 (OpenSSL)",
              "ML-KEM-1024 (OpenSSL)", "RSA-2048", "RSA-3072", "X25519", "P-384", "X25519MLKEM768"):
        assert n in nombres
    for f in bench["filas"]:
        assert set(f["tiempos"]) == set(bench["operaciones"])
        assert all(t > 0 for t in f["tiempos"].values())


def test_tamanos_coinciden_con_los_estandares(bench):
    t = {f["algoritmo"]: f["tamanos"] for f in bench["filas"]}
    assert t["ML-KEM-768 (nuestro)"] == {"publica": 1184, "privada": 2400, "mensaje": 1088}
    assert t["X25519"] == {"publica": 32, "privada": 32, "mensaje": 32}
    assert t["RSA-2048"]["mensaje"] == 256 and t["RSA-3072"]["mensaje"] == 384
    assert t["P-384"] == {"publica": 97, "privada": 48, "mensaje": 97}          # punto sin comprimir: 1 + 2·48
    assert t["ML-KEM-768 (OpenSSL)"] == {"publica": 1184, "privada": 64, "mensaje": 1088}   # privada = semilla
    assert t["X25519MLKEM768"]["publica"] == 1184 + 32 and t["X25519MLKEM768"]["mensaje"] == 1088 + 32


def test_solo_mlkem_aguanta_a_shor(bench):
    for f in bench["filas"]:
        assert f["cuantico"] == ("ML-KEM" in f["algoritmo"] or "MLKEM" in f["algoritmo"])


def test_nuestro_mlkem_habla_con_openssl(bench):
    io = bench["interoperabilidad"]
    assert io["nuestro_a_openssl"] == io["openssl_a_nuestro"] == io["casos"] > 0
    assert bench["openssl"].startswith("OpenSSL")


def test_en_c_mlkem_no_es_mas_lento_que_p384(bench):
    """El mensaje de la fase ("migrar cuesta bytes, no CPU") tiene que salir de los datos, con margen de sobra."""
    t = {f["algoritmo"]: f["tiempos"] for f in bench["filas"]}
    e = "Encaps / cifrar"
    assert t["ML-KEM-768 (OpenSSL)"][e] < t["P-384"][e]


def _js_mosca() -> str:
    js = (RAIZ / "benchmarks" / "mosca.js").read_text(encoding="utf-8")
    return js[js.index("// MOSCA-INICIO"):js.index("// MOSCA-FIN")]


@pytest.mark.skipif(shutil.which("node") is None, reason="sin node")
def test_mosca_js_igual_que_python():
    """Una fórmula, dos lenguajes: el JS del dashboard y datos.mosca() dan lo mismo."""
    import itertools
    import json

    from cryptoserac.investigacion.datos import mosca

    casos = list(itertools.product((0.1, 5, 25, 50), (0, 2, 5, 15), (1, 4, 9, 14, 24)))
    programa = _js_mosca() + f"console.log(JSON.stringify({json.dumps(casos)}.map(([x,y,z]) => "
    programa += "[moscaMargen(x,y,z), moscaTramos(x,y,2026,2026+z)])));"
    r = subprocess.run(["node", "-e", programa], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    for (x, y, z), (margen, tramos) in zip(casos, json.loads(r.stdout), strict=True):
        assert margen == pytest.approx(mosca(x, y, z)[0])
        assert tramos["migrar"] + tramos["seguro"] + tramos["expuesto"] == pytest.approx(x + y)
        assert (tramos["expuesto"] > 0) == (mosca(x, y, z)[1] and x > 0)


def test_estados_del_clip_cuentan_lo_que_dicen():
    """El clip dice "a tiempo con el Q-Day en A, tarde en B": que sea verdad con la fórmula."""
    from benchmarks.dashboard import MOSCA_ESTADOS
    from cryptoserac.investigacion.datos import mosca

    (_, a), (_, b) = MOSCA_ESTADOS
    va, vb = (dict(p.split("=") for p in q.lstrip("?").split("&")) for q in (a, b))
    assert not mosca(float(va["x"]), float(va["y"]), int(va["z"]) - 2026)[1]
    assert mosca(float(vb["x"]), float(vb["y"]), int(vb["z"]) - 2026)[1]


def test_secciones_en_captura():
    """Página sintética: 3 secciones y un recuadro interior (que NO debe contar como sección)."""
    from PIL import Image, ImageDraw

    from benchmarks.dashboard import secciones_en_captura
    from cryptoserac import branding as b

    im = Image.new("RGB", (1280, 900), b.NOCHE)
    d = ImageDraw.Draw(im)
    for y0 in (50, 350, 650):
        d.rounded_rectangle((82, y0, 1198, y0 + 220), radius=16, fill=b.ABISMO, outline=b.GRIETA)
    d.rectangle((109, 100, 1170, 180), fill=b.NOCHE, outline=b.GRIETA)       # ficha con fondo NOCHE
    assert secciones_en_captura(im) == [50, 350, 650]


def test_paradas_del_clip():
    from demo.scenes import fase_9 as f

    tops = [400, 1900, 3300, 4500, 6500, 9300, 11500, 13400, 15000]
    puntos = f.paradas(tops, 16800, 0.97, 730)
    ts = [t for t, _ in puntos]
    assert ts == sorted(ts) and ts[0] == 0 and ts[-1] == f.DURACION
    assert all(0 <= y <= (16800 - 730 / 0.97) * 0.97 + 1 for _, y in puntos)


def test_mediana_ms():
    assert 0 <= comparativa.mediana_ms(lambda: sum(range(100)), 5) < 50


def test_run_fase9_rapido_y_dashboard(tmp_path):
    """La fase entera en carpetas temporales: no toca demo/assets ni web/ de verdad."""
    assets = tmp_path / "assets"
    assets.mkdir()
    for f in (RAIZ / "demo" / "assets").glob("fase[1-8].json"):   # datos de las fases anteriores
        shutil.copy(f, assets)
    for f in (RAIZ / "demo" / "assets").glob("fase[2-8]_*.png"):  # imágenes que el dashboard enseña
        shutil.copy(f, assets)
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(assets), "CRYPTOSERAC_WEB": str(tmp_path / "web"),
           "COLUMNS": "200"}
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--fase", "9", "--rapido"], capture_output=True,
                       text=True, cwd=RAIZ, timeout=600, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    html = (tmp_path / "web" / "index.html").read_text(encoding="utf-8")
    assert (tmp_path / "web" / "assets" / "plotly.min.js").exists()
    assert "Don't roll your own crypto" in html and "assets/plotly.min.js" in html
    for ident in ("f1", "f2", "f8", "f9"):
        assert f"<section id='{ident}'>" in html
    assert (tmp_path / "web" / "assets" / "mosca.js").exists() and "id='mosca-config'" in html
    for img in re.findall(r"src='(img/[^']+)'", html):                 # ninguna imagen rota
        assert (tmp_path / "web" / img).exists(), img
    # Ninguna gráfica puede compartir id con una sección (si no, Plotly dibuja dentro de la sección).
    secciones = set(re.findall(r"<section id='([^']+)'", html))
    graficas = set(re.findall(r'id="(grafica-[^"]+)"', html))
    assert graficas and not secciones & graficas
    assert "http://" not in html.split("<main>")[1].split("</main>")[0].replace("http://www.w3.org", "")
