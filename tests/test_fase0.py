"""Tests de la Fase 0 (v2): estructura, scripts de soporte, run.py, identidad visual y regla de estilo."""

from __future__ import annotations

import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cryptoserac import branding, estilo, identidad
from cryptoserac.entorno import arbol, imagen_arbol, tarjeta_hardware
from cryptoserac.fases import FASES, cargar, fase
from scripts import check_hardware as hw
from scripts import check_storage as st

RAIZ = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Estructura
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("ruta", [
    "run.py", "requirements.txt", "README.md", "pyproject.toml",
    "scripts/check_storage.py", "scripts/check_hardware.py",
    "cryptoserac/math", "cryptoserac/mlkem", "cryptoserac/classic_attacks",
    "cryptoserac/sidechannel", "cryptoserac/hybrid", "cryptoserac/formal",
    "benchmarks", "web", "demo/clips", "demo/assets", "docs", "tests",
    ".github/workflows/ci.yml",
    # v2
    "cryptoserac/scanner", "research/README.md", "research/notes", "research/diagrams",
    "assets/logo.svg", "assets/banner.svg", "assets/banner.png", "assets/paleta.svg", "assets/paleta.json",
    "docs/fase_0.md", "research/notes/fase_0.md", "demo/clips/fase_0.mp4",
])
def test_estructura_existe(ruta):
    assert (RAIZ / ruta).exists(), f"falta {ruta}"


def test_requirements_solo_librerias_permitidas():
    """Nos ceñimos a la lista de librerías pactada (más ruff para el lint)."""
    permitidas = {"numpy", "scipy", "matplotlib", "cryptography", "cffi", "qiskit", "qiskit-aer",
                  "pytest", "hypothesis", "rich", "plotly", "pillow", "imageio-ffmpeg", "kyber-py",
                  "dilithium-py", "ruff"}
    nombres = set()
    for ln in (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines():
        ln = ln.split("#")[0].strip()
        if ln:
            nombres.add(ln.split(">")[0].split("=")[0].split("<")[0].strip().lower())
    assert nombres <= permitidas, f"librerías no permitidas: {nombres - permitidas}"


# ---------------------------------------------------------------------------
# check_storage
# ---------------------------------------------------------------------------
def _fichero(ruta: Path, n: int) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(b"x" * n)
    return ruta


def test_medir_suma_tamanos(tmp_path):
    _fichero(tmp_path / "a.bin", 1000)
    _fichero(tmp_path / "sub" / "b.bin", 2500)
    m = st.medir(tmp_path)
    assert m.bytes == 3500
    assert m.ficheros == 2


def test_medir_no_sigue_symlinks_ni_duplica_hardlinks(tmp_path):
    fuera = _fichero(tmp_path / "fuera" / "enorme.bin", 10_000)
    proyecto = tmp_path / "proyecto"
    real = _fichero(proyecto / "real.bin", 100)
    (proyecto / "enlace").symlink_to(fuera.parent, target_is_directory=True)
    os.link(real, proyecto / "duro.bin")
    m = st.medir(proyecto)
    assert m.bytes == 100  # ni el symlink (10 000) ni el hardlink (otros 100)


def test_medir_excluye_carpetas(tmp_path):
    _fichero(tmp_path / "pesado" / "x.bin", 5000)
    _fichero(tmp_path / "ligero.bin", 10)
    assert st.medir(tmp_path, excluir={tmp_path / "pesado"}).bytes == 10


def test_informe_no_cuenta_dos_veces(tmp_path):
    _fichero(tmp_path / ".venv" / "lib.bin", 700)
    _fichero(tmp_path / "demo" / "clip.mp4", 300)
    _fichero(tmp_path / "run.py", 5)
    datos = st.informe(tmp_path)
    assert datos["total"] == 1005
    assert datos["partes"][".venv"].bytes == 700


def test_check_storage_falla_si_se_pasa(tmp_path, capsys):
    _fichero(tmp_path / "datos.bin", 2 * 1024**2)  # 2 MB
    assert st.main(["--raiz", str(tmp_path), "--limite-gb", "0.001"]) == 1  # límite ~1 MB
    assert st.main(["--raiz", str(tmp_path), "--limite-gb", "1"]) == 0
    assert "Almacenamiento" in capsys.readouterr().out


def test_fmt_gb_usa_coma_decimal():
    assert st.fmt_gb(1.5 * 1024**3) == "1,5 GB"
    assert st.fmt_gb(512 * 1024**2) == "512,0 MB"


def test_proyecto_real_cabe_en_el_limite():
    assert st.informe(RAIZ)["total"] < st.LIMITE_GB * st.GB


# ---------------------------------------------------------------------------
# check_hardware
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("texto, esperado", [
    ("0-3", [0, 1, 2, 3]),
    ("0-3,8,10-11", [0, 1, 2, 3, 8, 10, 11]),
    ("5", [5]),
    ("", []),
    (None, []),
])
def test_parse_lista_cpus(texto, esperado):
    assert hw.parse_lista_cpus(texto) == esperado


@pytest.mark.parametrize("cpus", [[0, 1, 2, 3], [0, 1, 2, 3, 8, 10, 11], [5], [0, 2, 4]])
def test_fmt_cpus_es_inversa_de_parse(cpus):
    assert hw.parse_lista_cpus(hw.fmt_cpus(cpus)) == cpus


@pytest.mark.parametrize("virt, flags, dmi, cont, estado, contiene", [
    ("none", {"fpu"}, "LENOVO 21XX", False, "ok", "bare metal"),
    ("kvm", set(), "", False, "falta", "kvm"),
    (None, {"hypervisor"}, "", False, "falta", "hypervisor"),
    (None, set(), "QEMU Standard PC", False, "falta", "DMI"),
    ("none", set(), "", True, "falta", "contenedor"),
])
def test_clasificar_entorno(virt, flags, dmi, cont, estado, contiene):
    texto, e = hw.clasificar_entorno(virt, flags, dmi, cont)
    assert e == estado and contiene in texto


def test_evaluar_avisa_sin_cambiar_nada():
    """Con un sistema 'ruidoso' de mentira, debe recomendar los ajustes de la Fase 5."""
    datos = {
        "cpu_modelo": "CPU de prueba", "nucleos_fisicos": 4, "nucleos_logicos": 8,
        "p_cores": [0, 1, 2, 3], "e_cores": [4, 5, 6, 7], "p_fisicos": 2, "e_fisicos": 4,
        "smt_activo": True, "ram_total": 16 * 1024**3, "ram_disponible": 8 * 1024**3,
        "disco_libre": 100 * 1024**3, "governors": ["powersave"], "driver_frecuencia": "intel_pstate",
        "epp": "balance_power", "turbo": True, "entorno": "bare metal", "entorno_estado": "ok",
        "isolcpus": [], "nohz_full": None, "constant_tsc": True, "nonstop_tsc": True, "rdtscp": True,
        "en_bateria": True, "carga_1min": 0.2, "python": "3.12.0", "kernel": "6.0", "distro": "Test",
        "herramientas": {"gcc": False, "cc": False, "proverif": False, "ffmpeg": True,
                         "git": True, "taskset": True, "cpupower": False},
    }
    checks = {c.nombre: c for c in hw.evaluar(datos)}
    assert checks["Governor"].estado == "aviso" and "performance" in checks["Governor"].consejo
    assert checks["Turbo boost"].estado == "aviso" and "no_turbo" in checks["Turbo boost"].consejo
    assert checks["CPU híbrida"].estado == "aviso" and "taskset" in checks["CPU híbrida"].consejo
    assert checks["Alimentación"].estado == "aviso"
    assert checks["gcc"].estado == "falta"
    texto = "\n".join(hw.lineas_texto(list(checks.values())))
    assert "⚠ Governor" in texto


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="lee /proc y /sys de Linux")
def test_recoger_en_esta_maquina():
    d = hw.recoger()
    assert d["nucleos_logicos"] >= 1
    assert d["ram_total"] > 0
    assert d["entorno_estado"] in {"ok", "falta"}
    assert hw.evaluar(d)


# ---------------------------------------------------------------------------
# run.py y registro de fases
# ---------------------------------------------------------------------------
def _run(*args: str, assets: Path | None = None) -> subprocess.CompletedProcess:
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(assets)} if assets else None
    return subprocess.run([sys.executable, str(RAIZ / "run.py"), *args],
                          capture_output=True, text=True, cwd=RAIZ, timeout=300, env=env)


def test_run_help():
    r = _run("--help")
    assert r.returncode == 0 and "--fase" in r.stdout and "--demo" in r.stdout


def test_run_sin_argumentos_da_error():
    assert _run().returncode == 2


def test_run_fase_fuera_de_rango():
    assert _run("--fase", "12").returncode == 2


def test_run_lista():
    r = _run("--lista")
    from cryptoserac.fases import FASES

    assert r.returncode == 0 and "Entorno" in r.stdout
    assert all(f.estado in r.stdout for f in FASES)        # cada estado que existe se enseña


def test_run_fase0(tmp_path):
    r = _run("--fase", "0", assets=tmp_path)  # a una carpeta temporal: no pisamos demo/assets
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Almacenamiento" in r.stdout
    assert (tmp_path / "fase0_hardware.txt").exists()
    assert (tmp_path / "fase0_hardware.png").exists() and (tmp_path / "fase0_arbol.png").exists()
    # la identidad va a la carpeta temporal: un test nunca escribe en assets/ del repo
    assert (tmp_path / "identidad" / "logo.svg").exists() and (tmp_path / "identidad" / "banner.svg").exists()


def test_registro_de_fases():
    assert [f.numero for f in FASES] == list(range(11))
    assert fase(0).ejecutar and callable(cargar(fase(0).ejecutar))
    assert all(f.estado in {"v2", "heredada", "pendiente"} for f in FASES)
    assert all(bool(f.ejecutar) == (f.estado != "pendiente") for f in FASES)
    with pytest.raises(KeyError):
        fase(11)


def test_arbol_ignora_venv_y_caches():
    texto = "\n".join(arbol())
    assert ".venv" not in texto and "__pycache__" not in texto
    assert "herramientas" not in texto and "tmp/" not in texto  # ignorados por git: no se enseñan
    assert "run.py" in texto and "cryptoserac/" in texto
    assert "research/" in texto and "scanner/" in texto and "assets/" in texto


def test_imagen_arbol_cabe_todo():
    lineas = arbol()
    img = imagen_arbol(lineas)
    assert img.width > 400 and img.height > 29 * len(lineas)


# ---------------------------------------------------------------------------
# Identidad visual
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("con_texto", [False, True])
def test_logo_svg_es_xml_valido(con_texto):
    raiz = ET.fromstring(branding.logo_svg(con_texto=con_texto))
    assert raiz.tag.endswith("svg")
    assert len(raiz.findall(".//{http://www.w3.org/2000/svg}polygon")) > 3


def test_logo_png_tamano_y_transparencia():
    img = branding.logo_imagen(128)
    assert img.size == (128, 128) and img.mode == "RGBA"
    assert img.getpixel((0, 0))[3] == 0           # esquina transparente
    assert img.getpixel((40, 75))[3] == 255       # cara izquierda: hielo opaco
    # (el centro exacto cae en la grieta, que es transparente a propósito)


def test_mezcla_colores():
    assert branding.mezcla("#000000", "#FFFFFF", 0.5) == "#808080"
    assert branding.rgb(branding.HIELO) == (0x5F, 0xB4, 0xE0)


# ---------------------------------------------------------------------------
# Kit de vídeo
# ---------------------------------------------------------------------------
def test_kit_avisa_de_glifos_que_faltan(capsys):
    """Si un texto usa un carácter que Noto Sans no tiene (saldría un cuadradito), el kit avisa."""
    from PIL import Image, ImageDraw

    from demo import kit

    if not kit.glifos_que_faltan("→"):
        pytest.skip("esta fuente sí tiene la flecha (o no está Noto Sans)")
    ImageDraw.Draw(Image.new("RGB", (10, 10))).text((0, 0), "prueba → única 1234", font=kit.fuente(12))
    assert "no tiene" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Tarjeta de hardware
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("hibrida", [True, False])
def test_tarjeta_hardware(hibrida):
    datos = {"cpu_modelo": "CPU de prueba", "nucleos_fisicos": 4, "nucleos_logicos": 8, "ram_total": 8 * 1024**3,
             "python": "3.12.0", "kernel": "6.0-1", "distro": "Test (X)", "entorno_estado": "falta",
             "p_cores": [0, 1, 2, 3] if hibrida else [], "e_cores": [4, 5, 6, 7] if hibrida else [],
             "p_fisicos": 2, "e_fisicos": 4}
    checks = [hw.Check("Entorno", "kvm", "falta"), hw.Check("Turbo boost", "activo", "aviso")]
    img = tarjeta_hardware(datos, checks, {"total": 3 * 1024**3}, 20, 18)
    assert img.size == (1600, 900)


# ---------------------------------------------------------------------------
# Identidad visual en assets/
# ---------------------------------------------------------------------------
def test_identidad_completa(tmp_path):
    rutas = identidad.guardar(tmp_path)
    nombres = {r.name for r in rutas}
    assert {"logo.svg", "logo.png", "banner.svg", "banner.png", "paleta.svg", "paleta.png", "paleta.json"} <= nombres
    for n in ("banner.svg", "paleta.svg", "logo_horizontal.svg"):
        ET.parse(tmp_path / n)  # XML válido
    from PIL import Image

    assert Image.open(tmp_path / "banner.png").size == identidad.BANNER
    assert Image.open(tmp_path / "paleta.png").size == identidad.PALETA_TAM


def test_banner_es_determinista():
    """La retícula con ruido usa una semilla fija: el banner no cambia entre ejecuciones (git no ve cambios)."""
    assert identidad.banner_elementos() == identidad.banner_elementos()
    puntos = [e for e in identidad.banner_elementos() if e.tipo == "dot"]
    assert len(puntos) > 50 and all(0 <= e.alfa <= 0.55 for e in puntos)


def test_paleta_json_coincide_con_branding():
    import json

    datos = json.loads((RAIZ / "assets" / "paleta.json").read_text(encoding="utf-8"))
    assert {n: c["hex"] for n, c in datos["colores"].items()} == branding.PALETA
    assert tuple(datos["series"]) == branding.SERIES


def test_banner_svg_lleva_el_logo_y_el_nombre():
    svg = identidad.a_svg(identidad.banner_elementos(), identidad.BANNER, "t")
    assert "Crypto" in svg and "Serac" in svg and "cs-izq-i" in svg


# ---------------------------------------------------------------------------
# Regla de estilo "imagen > texto"
# ---------------------------------------------------------------------------
def test_palabras_ignora_codigo_imagenes_y_urls():
    md = ("Hola mundo cifrado.\n\n```bash\npython run.py --fase 0 uno dos tres\n```\n"
          "![una imagen con muchas palabras](a/b.png) `codigo en linea` [enlace](https://x.y/z/w)\n"
          "| tabla | sí |\n<!-- comentario largo que no cuenta -->")
    assert estilo.palabras(md) == 6  # Hola mundo cifrado enlace tabla sí


def test_imagenes_cuenta_mermaid_e_img():
    md = "```mermaid\nflowchart LR\nA-->B\n```\n<img src=\"x.png\">\n![a](b.png)"
    assert estilo.imagenes(md) == 3
    assert estilo.imagenes("solo texto") == 0


def test_problemas_detecta_largo_sin_imagen_y_rotas(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("palabra " * 200 + "\n![rota](no_existe.png)", encoding="utf-8")
    texto = " | ".join(estilo.problemas(f))
    assert "200 palabras" in texto and "no existe la imagen" in texto
    f.write_text("corto, sin imagen", encoding="utf-8")
    assert any("sin imagen" in p for p in estilo.problemas(f))


# sources.md y glosario.md son listas de referencia generadas: no cuentan para el límite de 150 palabras.
_REFERENCIA = {"sources.md", "glosario.md"}


@pytest.mark.parametrize("md", sorted(p for p in (RAIZ / "research").rglob("*.md") if p.name not in _REFERENCIA),
                         ids=lambda p: p.relative_to(RAIZ).as_posix())
def test_research_cumple_el_estilo(md):
    assert estilo.problemas(md) == []


def test_docs_de_fases_v2_cumplen_el_estilo():
    for f in FASES:
        if f.estado == "v2":
            assert estilo.problemas(RAIZ / "docs" / f"fase_{f.numero}.md") == [], f.numero


def test_la_ficha_publicada_no_lleva_datos_de_mas():
    """RAM, disco, distro, kernel, batería, carga y herramientas no salen del equipo (decisión de privacidad)."""
    from cryptoserac import entorno
    from scripts import check_hardware

    datos = check_hardware.recoger()
    pub, checks = entorno.publicable(datos, check_hardware.evaluar(datos))
    for privado in ("ram_total", "ram_disponible", "disco_libre", "distro", "kernel", "en_bateria", "carga_1min",
                    "herramientas"):
        assert privado not in pub
    assert {c.nombre for c in checks} <= set(entorno.CHECKS_PUBLICOS)
    import json

    guardado = json.loads((RAIZ / "demo" / "assets" / "fase0_hardware.json").read_text(encoding="utf-8"))
    assert set(guardado["datos"]) <= set(entorno.DATOS_PUBLICOS)
