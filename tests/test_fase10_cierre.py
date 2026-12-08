"""Tests de la Fase 10: modo demo guiado, revisión final, licencia y documentación."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from cryptoserac import cierre, guion, tour
from cryptoserac.fases import fase
from cryptoserac.rutas import RAIZ

# ---------------------------------------------------------------------------
# Guion del modo demo
# ---------------------------------------------------------------------------
RECORRIDO = [2, 3, 4, 5, 6, 7, 8, 9]  # fases de contenido (numeración v2)


def test_guion_cubre_las_fases_de_contenido():
    assert [p.fase for p in guion.PARADAS] == RECORRIDO
    for p in guion.PARADAS:
        assert p.pregunta.endswith("?") and p.concepto and p.en_cristiano and p.conclusion
        assert len(p.fijate) >= 2
        assert fase(p.fase).ejecutar, "cada parada tiene que poder ejecutarse"


def test_guion_marcado_a_html_y_texto():
    assert guion.a_html("un [bold]serac[/] <cae>") == "un <b>serac</b> &lt;cae&gt;"
    assert guion.a_texto("[dim]hola[/] [bold]mundo[/]") == "hola mundo"
    assert guion.parada(1) is None and guion.parada(5).fase == 5


def test_dashboard_lleva_el_recuadro_de_conceptos():
    from benchmarks.dashboard import _idea

    assert all("Analogía" in _idea(n) for n in RECORRIDO)
    assert _idea(1) == ""


# ---------------------------------------------------------------------------
# Modo demo: no pisa los datos reales
# ---------------------------------------------------------------------------
def _huella(carpeta: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(carpeta.glob("*.json"))}


def test_caja_de_arena_restaura_el_entorno():
    antes = os.environ.get("CRYPTOSERAC_ASSETS")
    with tour.caja_de_arena() as tmp:
        assert os.environ["CRYPTOSERAC_ASSETS"] == str(tmp / "assets")
        assert (tmp / "assets").is_dir()
    assert os.environ.get("CRYPTOSERAC_ASSETS") == antes
    assert not tmp.exists(), "la copia temporal se borra al acabar"


def test_recorrido_de_una_fase_con_pausas_no_toca_demo_assets():
    reales = RAIZ / "demo" / "assets"
    antes = _huella(reales)
    pausas: list[str] = []
    codigo = tour.recorrido([6], pausa=True, esperar=pausas.append)
    assert codigo == 0
    assert len(pausas) == 3  # empezar · ejecutar la fase · continuar
    assert _huella(reales) == antes


def test_run_demo_rechaza_fases_fuera_del_recorrido():
    r = subprocess.run([sys.executable, "run.py", "--demo", "--fase", "10"], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 2 and "cubre las fases 2, 3" in r.stderr


# ---------------------------------------------------------------------------
# Revisión final
# ---------------------------------------------------------------------------
def test_detecta_secretos_y_datos_personales(tmp_path):
    malo = tmp_path / "config.txt"
    cabecera = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"   # partida para no "filtrar" una en este test
    malo.write_text(f"{cabecera}\nabc\nruta={Path.home()}/secreto\ntoken=AKIA{'A' * 16}\n", encoding="utf-8")
    limpio = tmp_path / "limpio.txt"
    limpio.write_text("Nada que ver aquí: ML-KEM-768, q = 3329.\n", encoding="utf-8")
    env = tmp_path / ".env"
    env.write_text("X=1\n", encoding="utf-8")
    hallazgos = cierre.buscar_secretos([malo, limpio, env])
    texto = "\n".join(hallazgos)
    assert "clave privada" in texto and "ruta personal" in texto and "AWS" in texto
    assert ".env" in texto and "limpio.txt" not in texto


def test_publicables_no_incluye_entorno_ni_herramientas():
    rels = {p.relative_to(RAIZ).parts[0] for p in cierre.publicables()}
    assert ".venv" not in rels and "herramientas" not in rels and ".git" not in rels
    assert {"run.py", "README.md", "LICENSE", "cryptoserac", "docs"} <= rels


def test_repositorio_sin_secretos():
    assert cierre.buscar_secretos(cierre.publicables()) == []


def test_licencia_mit():
    texto = (RAIZ / "LICENSE").read_text(encoding="utf-8")
    assert texto.startswith("MIT License") and "Copyright (c) 2026" in texto


def test_readme_y_docs_finales():
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    # El README sigue el orden del prompt (📸): banner, GIF, frase, infografía, ranking + timeline, ahora vs Q-Day,
    # quickstart, tabla de fases y aviso ético.
    orden = ("assets/banner.png", "demo/cryptoserac.gif", "investigación personal", "## Por qué lo hice",
             "demo/infografia.png", "```mermaid", "demo/assets/fase10_cierre.png",
             "diagrams/ranking.png", "diagrams/timeline_dic2026.png", "diagrams/roadmap.png", "docs/fase_10.md",
             "Proyecto educativo. No usar en producción. Don't roll your own crypto.",
             "research/sources.md")
    posiciones = [readme.index(x) for x in orden]
    assert posiciones == sorted(posiciones)
    assert "serac" in readme and "Mejoras futuras" in readme
    for n in range(11):
        assert f"docs/fase_{n}.md" in readme
    for n in cierre.fases_listas():
        assert cierre.doc_en_regla(n, RAIZ / "docs" / f"fase_{n}.md"), f"fase_{n}.md"
    linkedin = (RAIZ / "docs" / "linkedin.md").read_text(encoding="utf-8")
    es, en = linkedin.split("## 🇬🇧 English")
    for parte in (es, en):
        assert 3 <= len(re.findall(r"(?<![\w#])#\w+", parte)) <= 5, "entre 3 y 5 hashtags por post"
        assert "diciembre de 2026" in parte.lower() or "december 2026" in parte.lower()
        assert "240/240" in parte and ("investigación" in parte.lower() or "research" in parte.lower())


def test_la_documentacion_no_lleva_pasos_de_ejecucion():
    """Decisión de publicación: los .md explican qué se hace y qué sale, no cómo ejecutarlo."""
    mds = [RAIZ / "README.md", *(RAIZ / "docs").glob("*.md"), *(RAIZ / "research").rglob("*.md")]
    for md in mds:
        sin_comentarios = re.sub(r"<!--.*?-->", "", md.read_text(encoding="utf-8"), flags=re.S)
        assert "```bash" not in sin_comentarios and "run.py --" not in sin_comentarios, md.name
        assert "en cristiano" not in sin_comentarios.lower(), md.name


@pytest.mark.parametrize("md", ["README.md", "docs/mejoras.md", "docs/conceptos.md"])
def test_documentos_finales_cumplen_el_estilo(md):
    from cryptoserac import estilo

    # El README es la portada: además de las imágenes lleva la motivación, la arquitectura y lo aprendido,
    # así que tiene más margen que el resto (sigue siendo sobre todo imágenes).
    limite = 300 if md == "README.md" else estilo.LIMITE_PALABRAS
    assert estilo.problemas(RAIZ / md, limite) == []


def test_readme_cuenta_la_motivacion_personal():
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    for idea in ("Ingeniería Informática", "ordenadores cuánticos", "bitcoin", "grandes empresas"):
        assert idea in readme


@pytest.mark.slow
def test_revision_rapida_en_verde():
    checks = cierre.revisar(rapido=True)
    fallos = [f"{c.nombre}: {c.detalle}" for c in checks if not c.ok]
    assert not fallos, fallos


def test_sala_deja_solo_el_ultimo_fotograma_de_las_barras():
    from demo.sala import emular_terminal

    crudo = ("antes\n\x1b[?25lbarra 0/2\n\x1b[2Kbarra 1/2\n\x1b[2Kbarra 2/2\n\x1b[?25h\n\x1b[1A\x1b[2Kdespués\n"
             "\x1b[?25l⠋ Midiendo…\n\x1b[2K⠙ Midiendo…\n\x1b[?25h\n\x1b[1A\x1b[2Kfin\n")
    assert emular_terminal(crudo) == "antes\nbarra 2/2\ndespués\nfin\n"
