"""Fase 1 · Investigación: datos coherentes, diagramas, documentos y run.py --fase 1."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import date

import pytest

from cryptoserac.fases import fase
from cryptoserac.investigacion import datos, demo, diagramas
from cryptoserac.rutas import RAIZ

RESEARCH = RAIZ / "research"


# ---------------------------------------------------------------------------
# Datos: cada afirmación tiene fuente, fecha y estado
# ---------------------------------------------------------------------------
def test_eventos_citan_fuentes_que_existen():
    for e in datos.EVENTOS:
        assert e.fuentes, e.corto
        assert all(f in datos.FUENTES for f in e.fuentes), e.corto
        assert e.estado in datos.ESTADOS


def test_eventos_ordenados_y_en_la_ventana_de_la_crisis():
    fechas = [e.fecha for e in datos.EVENTOS]
    assert fechas == sorted(fechas)
    assert all(date(2026, 11, 25) <= f <= datos.CONSULTA for f in fechas)


def test_hay_hechos_interpretaciones_y_rumores():
    estados = {e.estado for e in datos.EVENTOS}
    assert estados == {"hecho", "interpretacion", "rumor"}


def test_los_rumores_no_se_presentan_como_hechos():
    # Lo de "P-256 está roto" es un rumor (Schneier) o una interpretación (Valsorda), nunca un hecho.
    for e in datos.EVENTOS:
        if "roto" in e.corto.lower() or "rotas" in e.corto.lower():
            assert e.estado != "hecho", e.corto


def test_correcciones_de_la_tabla_inicial():
    declaracion = next(e for e in datos.EVENTOS if "9 empresas" in e.corto)
    assert declaracion.fecha == date(2026, 12, 2)  # no el 3 de diciembre
    joyce = next(e for e in datos.EVENTOS if "Joyce" in e.corto)
    assert joyce.estado == "hecho"


def test_fuentes_validas():
    for clave, f in datos.FUENTES.items():
        assert f.fiabilidad in datos.FIABILIDAD, clave
        assert f.fecha is None or f.fecha <= datos.CONSULTA, clave
        assert f.url is None or f.url.startswith("https://"), clave


def test_ranking_coherente_con_shor_y_grover():
    for a in datos.RANKING:
        assert a.semaforo in datos.SEMAFORO
        assert all(f in datos.FUENTES for f in a.fuentes), a.clave
        if a.ataque_cuantico == "Shor":
            assert a.bits_cuantico == 0, a.clave
        if a.ataque_cuantico == "Grover":
            assert a.bits_cuantico == a.bits_clasico // 2, a.clave


def test_ranking_cubre_lo_que_pide_el_enunciado():
    claves = {a.clave for a in datos.RANKING}
    assert {"aes128", "aes256", "rsa2048", "rsa3072", "p256", "p384", "x25519", "mlkem768", "mlkem1024",
            "mldsa65", "slhdsa", "hqc"} <= claves
    assert datos.algoritmo("p256").semaforo == "rojo"
    assert datos.algoritmo("mlkem768").semaforo == "verde"


@pytest.mark.parametrize(("x", "y", "z", "tarde"), [(25, 5, 9, True), (1, 1, 9, False), (4, 5, 9, False),
                                                     (5, 5, 9, True)])
def test_mosca(x, y, z, tarde):
    margen, voy_tarde = datos.mosca(x, y, z)
    assert voy_tarde is tarde and margen == z - (x + y)


def test_mosca_rechaza_negativos():
    with pytest.raises(ValueError):
        datos.mosca(-1, 2, 3)


def test_mapa_y_glosario():
    assert dg_total() == 1 + len(datos.MAPA) + sum(len(h) for h in datos.MAPA.values())
    assert all(n in diagramas.COLOR_NIVEL for hojas in datos.MAPA.values() for _, n in hojas)
    assert set(diagramas.IZQUIERDA) | set(diagramas.DERECHA) == set(datos.MAPA)
    for termino in ("HNDL", "ML-KEM", "Mosca", "CBOM"):
        assert any(termino in t for t in datos.GLOSARIO), termino


def dg_total() -> int:
    return diagramas.elementos_mapa()


# ---------------------------------------------------------------------------
# Diagramas: se construyen paso a paso (lo usa el clip)
# ---------------------------------------------------------------------------
def test_diagramas_crecen_con_n():
    vacio, lleno = diagramas.mapa(1), diagramas.mapa()
    assert vacio.size == lleno.size == diagramas.MAPA_TAM
    assert vacio.tobytes() != lleno.tobytes()
    assert diagramas.ranking(0).size == diagramas.ranking().size
    assert diagramas.timeline(1).tobytes() != diagramas.timeline().tobytes()


def test_sin_emoji_en_las_imagenes():
    assert diagramas.sin_emoji("🟡 bajo sospecha") == "bajo sospecha"


def test_checklist_imprimible_es_a4_blanco():
    img = diagramas.checklist()
    assert img.size == (1240, 1754)
    assert img.getpixel((5, 5)) == (255, 255, 255)


# ---------------------------------------------------------------------------
# Documentos de research/
# ---------------------------------------------------------------------------
def test_sources_y_glosario_generados_al_dia():
    assert (RESEARCH / "sources.md").read_text(encoding="utf-8") == demo.sources_md() + "\n"
    assert (RESEARCH / "glosario.md").read_text(encoding="utf-8") == demo.glosario_md()


def test_sources_tiene_fecha_y_fiabilidad():
    texto = demo.sources_md()
    for fiab in datos.FIABILIDAD:
        assert "## " in texto and fiab.capitalize() in texto
    assert texto.count("`") >= 2 * len(datos.FUENTES)


def test_documentos_de_research_existen_con_su_contenido():
    esperado = {
        "01_mapa_criptografia.md": ["mindmap", "familia_lwe.png"],
        "02_ranking_seguridad.md": ["ranking.png", "bits_seguridad.png"],
        "03_amenaza_cuantica.md": ["shor_grover.png", "hndl.png", "mosca.png"],
        "04_diciembre_2026.md": ["timeline_dic2026.png", "afectado.png", "🧠 Lo que aprendí"],
        "05_roadmap_ahora_vs_qday.md": ["roadmap.png", "gantt", "checklist_blue_team.pdf"],
        "06_reflexiones.md": ["**Mi opinión:**", "dilema.png"],
    }
    for nombre, trozos in esperado.items():
        texto = (RESEARCH / nombre).read_text(encoding="utf-8")
        for t in trozos:
            assert t in texto, (nombre, t)


def test_reflexiones_llevan_mi_opinion():
    texto = (RESEARCH / "06_reflexiones.md").read_text(encoding="utf-8")
    assert texto.count("**Mi opinión:**") == 4 and "🖊️" not in texto


def test_comprobar_sin_fallos():
    assert demo.comprobar() == []


def test_doc_de_la_fase():
    from cryptoserac import cierre

    assert fase(1).estado == "v2"
    assert cierre.doc_en_regla(1, RAIZ / "docs" / "fase_1.md")


# ---------------------------------------------------------------------------
# run.py --fase 1 (redirigido: no toca research/ ni demo/assets del repo)
# ---------------------------------------------------------------------------
@pytest.mark.slow
def test_run_fase1(tmp_path):
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(tmp_path)}
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--fase", "1"], capture_output=True, text=True,
                       cwd=RAIZ, timeout=300, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    resumen = json.loads((tmp_path / "fase1.json").read_text(encoding="utf-8"))
    assert resumen["fallos"] == [] and resumen["fuentes"] == len(datos.FUENTES)
    assert (tmp_path / "research" / "diagrams" / "checklist_blue_team.pdf").exists()
    assert re.search(r"\d+ hechos", r.stdout)


def test_clip_existe():
    clip = RAIZ / "demo" / "clips" / "fase_1.mp4"
    assert clip.exists() and clip.stat().st_size > 100_000
