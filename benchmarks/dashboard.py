"""Construye el dashboard estático (web/index.html) con los datos REALES de todas las fases.

Es una sola página HTML + Plotly (en web/assets/plotly.min.js, sin depender de
internet). Se puede publicar tal cual en GitHub Pages: no hay servidor, no se
expone nada de tu máquina.

Reglas de diseño (las mismas que en las gráficas del vídeo):
  - paleta de series validada para daltonismo (branding.SERIES) y como mucho 3
    series por gráfica; el color sigue a la entidad, nunca al orden;
  - un solo eje Y por gráfica; ejes logarítmicos cuando los valores van de
    microsegundos a minutos;
  - cada gráfica tiene su tabla de datos (en un <details>) para quien no pueda
    o no quiera leer la gráfica;
  - el texto nunca va en el color de la serie.
"""

from __future__ import annotations

import html
import json
import os
import shutil
from pathlib import Path

from cryptoserac import branding as b
from cryptoserac.rutas import RAIZ, assets

WEB = Path(os.environ.get("CRYPTOSERAC_WEB", RAIZ / "web"))   # los tests lo redirigen a una carpeta temporal
C1, C2, C3 = b.SERIES


def _cargar(nombre: str) -> dict | None:
    ruta = assets() / nombre
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def _es(x: float, dec: int = 1) -> str:
    return f"{x:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


# ---------------------------------------------------------------------------
# Plotly con el estilo CryptoSerac
# ---------------------------------------------------------------------------
def _layout(titulo: str, eje_x: str, eje_y: str, log_x=False, log_y=False, alto=420) -> dict:
    eje = {"gridcolor": b.REJILLA, "zeroline": False, "linecolor": b.REJILLA, "tickcolor": b.REJILLA,
           "tickfont": {"color": b.ESCARCHA}, "title": {"font": {"color": b.ESCARCHA}}}
    return {
        "title": {"text": titulo, "font": {"color": b.NIEVE, "size": 18}, "x": 0, "xanchor": "left"},
        "paper_bgcolor": b.ABISMO, "plot_bgcolor": b.ABISMO, "height": alto,
        "font": {"family": "Noto Sans, Inter, system-ui, sans-serif", "color": b.NIEVE, "size": 13},
        "margin": {"l": 70, "r": 30, "t": 90, "b": 90}, "separators": ",.",
        # En ejes log solo marcamos potencias de 10 (dtick=1): las marcas intermedias "2, 5" ensucian.
        "xaxis": {**eje, "title": {**eje["title"], "text": eje_x}, "type": "log" if log_x else "-",
                  **({"dtick": 1} if log_x else {})},
        "yaxis": {**eje, "title": {**eje["title"], "text": eje_y}, "type": "log" if log_y else "-",
                  **({"dtick": 1} if log_y else {})},
        # Leyenda arriba a la derecha, junto al título: nunca choca con las etiquetas giradas del eje X.
        "legend": {"font": {"color": b.NIEVE}, "bgcolor": "rgba(0,0,0,0)", "orientation": "h",
                   "x": 1, "xanchor": "right", "y": 1.02, "yanchor": "bottom"},
        "hoverlabel": {"bgcolor": b.NOCHE, "bordercolor": b.GRIETA, "font": {"color": b.NIEVE}},
        "colorway": list(b.SERIES),
    }


def _figura(datos: list[dict], layout: dict, div: str) -> str:
    import plotly.graph_objects as go

    fig = go.Figure(data=datos, layout=layout)
    # Prefijo "grafica-": los ids de las secciones son f1..f7 y, si coincidieran, Plotly
    # dibujaría la gráfica DENTRO de la sección (getElementById devuelve el primero).
    return fig.to_html(full_html=False, include_plotlyjs=False, div_id=f"grafica-{div}",
                       config={"displaylogo": False, "responsive": True,
                               "modeBarButtonsToRemove": ["select2d", "lasso2d"]})


def _tabla(cabecera: list[str], filas: list[list], resumen: str = "Ver los datos en una tabla") -> str:
    th = "".join(f"<th>{html.escape(c)}</th>" for c in cabecera)
    tr = "".join("<tr>" + "".join(f"<td>{html.escape(str(x))}</td>" for x in f) + "</tr>" for f in filas)
    return f"<details><summary>{resumen}</summary><table><tr>{th}</tr>{tr}</table></details>"


def _linea(nombre, x, y, color, modo="lines+markers", **kw) -> dict:
    return {"type": "scatter", "mode": modo, "name": nombre, "x": x, "y": y,
            "line": {"color": color, "width": 2.5},
            "marker": {"color": color, "size": 9, "line": {"color": b.ABISMO, "width": 2}}, **kw}


# ---------------------------------------------------------------------------
# Secciones
# ---------------------------------------------------------------------------
def seccion_fase2(d: dict) -> str:
    f = d["crecimiento"]
    ns = [r["n"] for r in f]
    fig = _figura([
        _linea("Ingenua · O(n²)", ns, [r["t_ingenua_ms"] for r in f], C2,
               hovertemplate="n = %{x}<br>ingenua: %{y:.3f} ms<extra></extra>"),
        _linea("NTT · O(n·log n)", ns, [r["t_ntt_ms"] for r in f], C1,
               hovertemplate="n = %{x}<br>NTT: %{y:.3f} ms<extra></extra>"),
    ], {**(lay := _layout("Multiplicar dos polinomios: tiempo según n", "n (coeficientes)", "milisegundos",
                          True, True)), "xaxis": {**lay["xaxis"], "tickvals": ns, "ticktext": [str(n) for n in ns]}},
        "f2")
    m = d["mlkem"]
    return (f"<p>Con n = 256 (ML-KEM) la NTT es <b>×{_es(m['aceleracion'])}</b> más rápida "
            f"({_es(m['t_ingenua_ms'], 2)} ms → {_es(m['t_mul_ntt_ms'], 2)} ms) y hace {_es(m['mults_ntt'], 0)} "
            f"multiplicaciones en vez de {_es(m['mults_ingenua'], 0)}.</p>" + fig
            + _tabla(["n", "ingenua (ms)", "NTT (ms)", "veces más rápida"],
                     [[r["n"], _es(r["t_ingenua_ms"], 3), _es(r["t_ntt_ms"], 3),
                       _es(r["t_ingenua_ms"] / r["t_ntt_ms"])] for r in f]))


def seccion_fase3(d: dict) -> str:
    res = d["acvp"].get("resumen", {})
    ok = sum(v["ok"] for v in res.values())
    tot = sum(v["total"] for v in res.values())
    fz, ref = d["fuzzing"], d.get("kyber_py") or {}
    filas = [[f, f"{v['ok']}/{v['total']}"] for f, v in res.items()]
    return (f"<div class='fichas'><div class='ficha'><span>vectores NIST ACVP</span><b>{ok}/{tot}</b></div>"
            f"<div class='ficha'><span>idéntico a kyber-py</span>"
            f"<b>{ref.get('iguales', 0)}/{ref.get('casos', 0)}</b></div>"
            f"<div class='ficha'><span>ciphertexts corruptos → rechazo implícito</span>"
            f"<b>{fz['rechazos_implicitos']}/{fz['casos']}</b></div></div>"
            + _tabla(["prueba ACVP", "resultado"], filas, "Ver el detalle de los vectores del NIST"))


def seccion_fase4(d: dict) -> str:
    from statistics import median

    por: dict[int, list[float]] = {}
    for r in d["rsa"]:
        por.setdefault(r["bits"], []).append(r["segundos"])
    bits = sorted(por)
    fit = d["ajuste"]
    xs = [64, bits[-1] + 4]
    fig = _figura([
        _linea("cada intento", [r["bits"] for r in d["rsa"]], [r["segundos"] for r in d["rsa"]], C1, modo="markers",
               hovertemplate="RSA-%{x}: %{y:.3f} s<extra></extra>", showlegend=True),
        _linea("mediana", bits, [median(por[k]) for k in bits], C1, modo="lines",
               hovertemplate="RSA-%{x}: mediana %{y:.3f} s<extra></extra>"),
        {"type": "scatter", "mode": "lines", "name": f"tendencia ×{_es(fit['por_8_bits'])} cada 8 bits",
         "x": xs, "y": [2 ** (fit["a"] + fit["pendiente"] * x) for x in xs],
         "line": {"color": C2, "width": 2, "dash": "dash"}, "hoverinfo": "skip"},
    ], _layout("Romper RSA reducido con Pollard rho (12 procesos)", "bits de n", "segundos", False, True), "f3a")
    shor = next(s for s in d["shor"] if s["N"] == 21)
    cuentas = {int(k): v for k, v in shor["cuentas"].items()}
    fig2 = _figura([{"type": "bar", "name": "veces medido", "x": list(cuentas), "y": list(cuentas.values()),
                     "marker": {"color": C1}, "hovertemplate": "medido %{x}: %{y} veces<extra></extra>",
                     "width": 3}],
                   _layout(f"Shor (simulado) para N = 21: picos cada 512/{shor['r']}", "valor medido", "veces",
                           alto=340), "f3b")
    largo = [r for r in d["rsa"] if r["bits"] >= 120]
    return (f"<p>RSA-{largo[-1]['bits'] if largo else bits[-1]} roto en "
            f"<b>{_es((largo[-1]['segundos'] if largo else median(por[bits[-1]])) / 60)} min</b>. "
            f"Extrapolado a RSA-2048 con este método: ~10<sup>{fit['log10_anos_2048']:.0f}</sup> años… "
            f"salvo para Shor: <b>21 = {shor['factores'][0]} × {shor['factores'][1]}</b>.</p>"
            + fig + _tabla(["bits", "mediana (s)", "intentos"], [[k, _es(median(por[k]), 3), len(por[k])]
                                                                 for k in bits]) + fig2
            + (f"<p>Bloques de 16 bytes repetidos: imagen original {d['ecb']['repetidos_original']:.0%}, "
               f"AES-ECB {d['ecb']['repetidos_ecb']:.0%} y AES-GCM {d['ecb']['repetidos_gcm']:.0%}. Que ECB dé "
               "<b>lo mismo que el original</b> es justo la fuga: es determinista (mismo bloque en claro, mismo "
               "bloque cifrado), así que conserva qué bloques se repiten y la imagen se sigue viendo. "
               "Reutilizar el nonce en GCM: mensaje secreto recuperado entero.</p>").replace("%", " %"))


def seccion_fase5(d: dict) -> str:
    nombres = {"núcleo E · div": C2, "núcleo E · corregida": C1, "núcleo P · div": C3}
    curvas = [_linea(n, d["tvla"][n]["curva_n"], [max(abs(t), 0.06) for t in d["tvla"][n]["curva_t"]], c,
                     modo="lines", hovertemplate=f"{n}<br>%{{x}} medidas: |t| = %{{y:.1f}}<extra></extra>")
              for n, c in nombres.items() if n in d["tvla"]]
    lay = _layout("¿Hay fuga? Test t de Welch (víctima completa)", "número de medidas", "|t|", True, True)
    lay["shapes"] = [{"type": "line", "xref": "paper", "x0": 0, "x1": 1, "y0": 4.5, "y1": 4.5,
                      "line": {"color": b.ESCARCHA, "dash": "dash", "width": 1}}]
    lay["annotations"] = [{"xref": "paper", "x": 0.01, "y": 0.68, "yref": "y", "text": "umbral 4,5",
                           "showarrow": False, "font": {"color": b.ESCARCHA}}]
    fig = _figura(curvas, lay, "f4a")
    hu = d["huellas"]
    fig2 = _figura([_linea(n, hu[n]["bits"], [t - hu[n]["ticks"][0] for t in hu[n]["ticks"]], c,
                           line_shape="hvh", hovertemplate=f"{n}<br>%{{x}} bits: %{{y:+.0f}} ticks<extra></extra>")
                    for n, c in nombres.items() if n in hu],
                   _layout("La huella de la división (un coeficiente)", "bits del dividendo", "ticks extra",
                           alto=360), "f4b")
    at = d["ataque"]
    orden = [n for n in at]
    fig3 = _figura([{"type": "bar", "orientation": "h", "y": orden, "x": [100 * at[n]["aciertos"] / at[n]["total"]
                                                                         for n in orden],
                     "marker": {"color": C1}, "name": "coeficientes acertados",
                     "hovertemplate": "%{y}: %{x:.0f} %<extra></extra>"}],
                   {**_layout("Ataque: coeficientes de la clave recuperados", "% acertado", "", alto=320),
                    "shapes": [{"type": "line", "x0": 100 * at[orden[0]]["referencia_azar"],
                                "x1": 100 * at[orden[0]]["referencia_azar"], "yref": "paper", "y0": 0, "y1": 1,
                                "line": {"color": b.ESCARCHA, "dash": "dash", "width": 1}}],
                    "margin": {"l": 260, "r": 30, "t": 60, "b": 60}}, "f4c")
    return (fig + fig2 + fig3 + _tabla(["objetivo", "aciertos", "medidas"],
                                       [[n, f"{a['aciertos']}/{a['total']}", a["medidas"] + a["medidas_perfil"]]
                                        for n, a in at.items()])
            + "<p class='nota'>La línea discontinua es lo que acertaría quien diga siempre «0» (≈36 %).</p>")


def seccion_fase6(d: dict) -> str:
    """Perfiles de la Fase 6 v2: bytes del handshake y la matriz HNDL (escenario × perfil)."""
    s, perfiles = d["sesiones"], d["perfiles"]
    pids = [p for p in ("clasico", "A", "B", "C") if p in s]
    fig = _figura([{"type": "bar", "x": [perfiles[p]["nombre"] for p in pids],
                    "y": [s[p]["bytes_handshake"] for p in pids], "marker": {"color": C1}, "name": "bytes",
                    "hovertemplate": "%{x}: %{y} bytes<extra></extra>", "width": 0.45}],
                  _layout("Bytes del handshake por perfil (con firma ECDSA + ML-DSA-65)", "", "bytes", alto=340), "f6")
    filas = [[e["titulo"], *[("🔓 lo lee" if e["resultados"][p]["exito"] else "🔒 seguro") if p in e["resultados"]
                             else "—" for p in pids]] for e in d["escenarios"].values()]
    linea = d.get("una_linea")
    nota = (f"<p class='nota'>Crypto-agility: <code>{html.escape(linea['antes'])}</code> → "
            f"<code>{html.escape(linea['despues'])}</code> en config/crypto_profile.toml y la sesión vuelve a "
            "aguantar aunque caiga ML-KEM.</p>") if linea else ""
    return (_tabla(["escenario", *[perfiles[p]["nombre"] for p in pids]], filas,
                   "Matriz HNDL: ¿quién lee lo grabado?") + nota + fig)


def seccion_fase7(d: dict) -> str:
    filas = []
    for esc in d["escenarios"]:
        for f in esc["filas"]:
            filas.append(f"<tr><td>{html.escape(esc['titulo'])}</td><td>{f['propiedad']}</td>"
                         f"<td class='{'ok' if f['cumple'] else 'mal'}'>{'✓ se cumple' if f['cumple'] else '✗ ataque'}"
                         f"</td><td>{'✓' if f['como_esperabamos'] else '✗'}</td></tr>")
    return ("<table class='verif'><tr><th>escenario</th><th>propiedad</th><th>ProVerif</th><th>¿esperado?</th></tr>"
            + "".join(filas) + "</table><p class='nota'>Ataque encontrado en la versión sin firma:</p><ol>"
            + "".join(f"<li>{html.escape(p.split('. ', 1)[-1])}</li>" for p in d["traza_mitm_explicada"]
                      if p[:1].isdigit()) + "</ol>")


def seccion_fase8(d: dict) -> str:
    """Dos donuts (antes / después) con el semáforo del inventario y, debajo, lo rojo que había que arreglar."""
    colores = {"rojo": b.PELIGRO, "ambar": b.AVISO, "verde": b.OK}
    nombres = {"rojo": "rojo · arreglar ya", "ambar": "ámbar · planificar", "verde": "verde · bien"}
    datos = []
    for k, estado in enumerate(("antes", "despues")):
        r = d["estados"][estado]["resumen"]
        datos.append({"type": "pie", "hole": 0.62, "sort": False, "direction": "clockwise",
                      "labels": [nombres[s] for s in colores], "values": [r[s] for s in colores],
                      "marker": {"colors": list(colores.values()), "line": {"color": b.ABISMO, "width": 2}},
                      "domain": {"x": [0.02 + 0.5 * k, 0.48 + 0.5 * k], "y": [0, 0.86]},
                      "title": {"text": f"{'Antes' if estado == 'antes' else 'Después'}<br>"
                                        f"<b>{_es(r['pct_vulnerable'], 0)} %</b> vulnerable",
                                "font": {"color": b.NIEVE, "size": 16}},
                      "text": [r[s] or "" for s in colores], "textinfo": "text",       # sin un "0" flotando
                      "hovertemplate": "%{label}: %{value} hallazgos<extra></extra>"})
    leyenda = {"orientation": "h", "y": -0.05, "x": 0.5, "xanchor": "center"}
    fig = _figura(datos, {**_layout("Inventario de mi laboratorio: antes y después de endurecer", "", "", alto=440),
                          "showlegend": True, "legend": leyenda}, "f8")
    rojos = [h for h in d["estados"]["antes"]["hallazgos"] if h["semaforo"] == "rojo"]
    return fig + _tabla(["qué", "algoritmo", "por qué", "qué hacer"],
                        [[h["categoria"], h["algoritmo"], h["motivo"], h["recomendacion"]] for h in rojos],
                        f"Los {len(rojos)} hallazgos en rojo de antes")


def _imagen(nombre: str, pie: str) -> str:
    """Imagen estática de la fase (la misma del vídeo), copiada a web/img/. Si no existe, no se pone."""
    origen = assets() / nombre
    if not origen.exists():
        return ""
    (WEB / "img").mkdir(parents=True, exist_ok=True)
    shutil.copy(origen, WEB / "img" / nombre)
    return (f"<figure><img src='img/{nombre}' alt='{html.escape(pie)}'>"
            f"<figcaption>{html.escape(pie)}</figcaption></figure>")  # sin lazy: la captura del vídeo las necesita


# --- Fase 1: timeline de diciembre y calculadora de Mosca ------------------------------------------------
SIMBOLO_ESTADO = {"hecho": "circle", "interpretacion": "diamond", "rumor": "x"}
COLOR_ESTADO = {"hecho": b.OK, "interpretacion": b.AVISO, "rumor": b.PELIGRO}
NOMBRE_ESTADO = {"hecho": "hecho", "interpretacion": "interpretación", "rumor": "rumor"}  # el símbolo ya distingue
ANO = 2026

def _timeline() -> str:
    from cryptoserac.investigacion.datos import EVENTOS, FUENTES

    evs = list(EVENTOS)
    n = len(evs)
    trazas = []
    for estado in ("hecho", "interpretacion", "rumor"):
        sel = [(i, e) for i, e in enumerate(evs) if e.estado == estado]
        trazas.append({
            "type": "scatter", "mode": "markers+text", "name": NOMBRE_ESTADO[estado],
            "x": [e.fecha.isoformat() for _, e in sel], "y": [n - i for i, _ in sel],
            "text": [e.corto for _, e in sel], "textposition": "middle right",
            "textfont": {"color": b.NIEVE, "size": 13}, "cliponaxis": False,
            "marker": {"symbol": SIMBOLO_ESTADO[estado], "size": 13, "color": COLOR_ESTADO[estado],
                       "line": {"color": b.ABISMO, "width": 2}},
            "customdata": [[e.detalle, ", ".join(FUENTES[f].org for f in e.fuentes if f in FUENTES)] for _, e in sel],
            "hovertemplate": "%{x|%d/%m}: %{text}<br>%{customdata[0]}<br><i>fuentes: %{customdata[1]}</i>"
                             "<extra></extra>"})
    lay = _layout("Diciembre de 2026: lo que pasó, separado en hecho, interpretación y rumor", "", "",
                  alto=110 + 30 * n)
    lay["xaxis"].update({"type": "date", "range": ["2026-11-23", "2026-12-19"], "tickformat": "%d/%m",
                         "dtick": 86400000 * 2})
    lay["yaxis"].update({"visible": False, "range": [0.3, n + 0.7]})
    lay["legend"] = {"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0}
    lay["margin"] = {"l": 30, "r": 30, "t": 110, "b": 40}
    return _figura(trazas, lay, "f1-timeline")


def _mosca() -> str:
    from cryptoserac.investigacion.datos import EJEMPLOS_MOSCA, Z_ESCENARIOS, mosca

    lay = _layout("", "", "", alto=230)
    lay["margin"] = {"l": 30, "r": 30, "t": 34, "b": 70}
    lay["bargap"] = 0.4
    lay["yaxis"]["visible"] = False
    lay["barmode"] = "stack"
    lay["legend"] = {"orientation": "h", "y": -0.28, "x": 0}
    colores = {"migrar": b.mezcla(b.ESCARCHA, b.ABISMO, 0.45), "seguro": b.OK, "expuesto": b.PELIGRO}
    ejemplos = "".join(f"<button type='button' data-x='{x}' data-y='{y}'>{html.escape(n)}</button>"
                       for n, x, y in EJEMPLOS_MOSCA)
    escenarios = "".join(f"<button type='button' data-z='{ANO + z}'>Q-Day {ANO + z}</button>" for z in Z_ESCENARIOS)
    filas = []
    for nombre, x, y in EJEMPLOS_MOSCA:
        celdas = []
        for z in Z_ESCENARIOS:
            margen, tarde = mosca(x, y, z)
            celdas.append(f"{'vas tarde' if tarde else 'a tiempo'} ({_es(margen, 1)} años)")
        filas.append([nombre, _es(x, 1), y, *celdas])
    tabla = _tabla(["dato", "X (años secreto)", "Y (años migrar)", *[f"Q-Day {ANO + z}" for z in Z_ESCENARIOS]], filas,
                   "Ver la tabla de Mosca para los ejemplos")
    config = json.dumps({"ano": ANO, "layout": lay, "colores": colores}).replace("</", "<\\/")
    shutil.copy(Path(__file__).with_name("mosca.js"), WEB / "assets" / "mosca.js")
    return f"""<div id='mosca' class='mosca'>
<h3>Calculadora de Mosca: ¿llego a tiempo?</h3>
<p class='nota'>Si X (años que el dato tiene que seguir secreto) + Y (años que tardo en migrar) &gt; Z (años hasta el
Q-Day), voy tarde: lo que se graba hoy se leerá cuando aún importa. Mueve los deslizadores.</p>
<div class='controles'>
<label>X · años que tus datos deben seguir secretos
<input type='range' id='mosca-x' min='0' max='50' step='0.1' value='25'><output id='mosca-ox'></output></label>
<label>Y · años que tardas en migrar
<input type='range' id='mosca-y' min='0' max='15' step='0.5' value='5'><output id='mosca-oy'></output></label>
<label>Z · año del Q-Day (nadie lo sabe: elige escenario)
<input type='range' id='mosca-z' min='2027' max='2050' step='1' value='{ANO + Z_ESCENARIOS[1]}'>
<output id='mosca-oz'></output></label>
</div>
<div class='botones'>{ejemplos}<span class='sep'></span>{escenarios}</div>
<div id='grafica-mosca' class='plotly-graph-div'></div>
<p id='mosca-veredicto' class='veredicto'></p>
{tabla}
<script type='application/json' id='mosca-config'>{config}</script>
<script src='assets/mosca.js'></script>
</div>"""


def seccion_fase1(d: dict) -> str:
    from cryptoserac.investigacion.datos import RANKING

    por = d.get("por_estado", {})
    resumen = (f"<p>{sum(por.values())} eventos: {por.get('hecho', 0)} ✅ hechos, {por.get('interpretacion', 0)} 🟡 "
               f"interpretaciones y {por.get('rumor', 0)} ❌ rumores. Pasa el ratón por cada punto para ver el detalle "
               "y las fuentes.</p>") if por else ""
    sem = {"verde": "🟢", "ambar": "🟡", "rojo": "🔴"}
    ranking = _tabla(["", "algoritmo", "tipo", "bits clásicos", "bits cuánticos", "recomendación"],
                     [[sem[a.semaforo], a.nombre, a.tipo, a.bits_clasico, a.bits_cuantico or "0 (Shor)",
                       a.recomendacion] for a in RANKING],
                     "Ver el ranking de seguridad (el que usa el escáner de la Fase 8)")
    return resumen + _timeline() + ranking + _mosca()


# --- Fase 9: benchmarks --------------------------------------------------------------------------------
ORDEN_C = ("ML-KEM-768 (OpenSSL)", "ML-KEM-1024 (OpenSSL)", "X25519MLKEM768", "X25519", "P-384", "RSA-2048",
           "RSA-3072")


def _ordenar(filas: list[dict]) -> list[dict]:
    """Primero todo el Python (nuestro y kyber-py), luego todo el C: la frontera se ve en la gráfica."""
    py = [f for f in filas if f["lenguaje"] == "Python"]
    c = sorted((f for f in filas if f["lenguaje"] != "Python"),
               key=lambda f: ORDEN_C.index(f["algoritmo"]) if f["algoritmo"] in ORDEN_C else 99)
    return py + c


def _fichas_bench(d: dict) -> str:
    por = {f["algoritmo"]: f for f in d["filas"]}
    fichas = []
    q, x, p = por.get("ML-KEM-768 (OpenSSL)"), por.get("X25519"), por.get("P-384")
    if q and x and p:
        tq = q["tiempos"]["Encaps / cifrar"]
        fichas.append(("en C, encapsular con ML-KEM-768", f"{_es(1000 * tq, 0)} µs",
                       f"×{_es(x['tiempos']['Encaps / cifrar'] / tq)} más rápido que X25519 y "
                       f"×{_es(p['tiempos']['Encaps / cifrar'] / tq, 0)} que P-384", "buena"))
    h = por.get("X25519MLKEM768")
    if h and x:
        fichas.append(("lo que viaja: híbrido frente a X25519", f"{h['tamanos']['mensaje']:,} B".replace(",", "."),
                       f"×{h['tamanos']['mensaje'] // x['tamanos']['mensaje']} bytes: el coste real está aquí", "mala"))
    io = d.get("interoperabilidad")
    if io:
        fichas.append(("nuestro ML-KEM ↔ OpenSSL", f"{io['nuestro_a_openssl'] + io['openssl_a_nuestro']}/"
                       f"{2 * io['casos']}", "secretos iguales en los dos sentidos", "buena"))
    n, k = por.get("ML-KEM-768 (nuestro)"), por.get("ML-KEM-768 (kyber-py)")
    if n and k:
        ratio = sum(n["tiempos"].values()) / sum(k["tiempos"].values())
        fichas.append(("nuestro Python frente a kyber-py", f"×{_es(ratio, 2)}", "la comparación justa en Python", ""))
    return "<div class='fichas'>" + "".join(
        f"<div class='ficha {cl}'><span>{t}</span><b>{v}</b><small>{html.escape(s)}</small></div>"
        for t, v, s, cl in fichas) + "</div>"


def seccion_fase9(d: dict) -> str:
    filas = _ordenar(d["filas"])
    nombres = [f["algoritmo"] for f in filas]
    ops = d["operaciones"]
    n_py = sum(f["lenguaje"] == "Python" for f in filas)
    lay = {**_layout("Tiempo por operación (mediana, escala logarítmica)", "", "milisegundos", False, True, alto=500),
           "barmode": "group", "bargap": 0.25}
    lay["shapes"] = [{"type": "rect", "xref": "x", "yref": "paper", "x0": -0.5, "x1": n_py - 0.5, "y0": 0, "y1": 1,
                      "fillcolor": b.NOCHE, "opacity": 0.5, "line": {"width": 0}, "layer": "below"}]
    lay["annotations"] = [{"xref": "x", "yref": "paper", "x": x, "y": 0.99, "yanchor": "top", "showarrow": False,
                           "text": t, "font": {"color": b.ESCARCHA}}
                          for x, t in (((n_py - 1) / 2, "Python puro (educativo)"),
                                       (n_py + (len(filas) - n_py - 1) / 2, "C (OpenSSL)"))]
    fig = _figura([{"type": "bar", "name": op, "x": nombres, "y": [f["tiempos"][op] for f in filas],
                    "marker": {"color": c}, "hovertemplate": f"%{{x}}<br>{op}: %{{y:.4f}} ms<extra></extra>"}
                   for op, c in zip(ops, b.SERIES, strict=True)], lay, "f9a")
    # Tamaños: una fila por algoritmo (los bytes no dependen de quién lo implemente)
    unicos, vistos = [], set()
    for f in filas:
        base = f["algoritmo"].split(" (")[0]
        if base not in vistos:
            vistos.add(base)
            unicos.append({**f, "algoritmo": base})
    orden_t = ("X25519", "P-384", "RSA-2048", "RSA-3072", "ML-KEM-512", "ML-KEM-768", "ML-KEM-1024", "X25519MLKEM768")
    unicos.sort(key=lambda f: orden_t.index(f["algoritmo"]) if f["algoritmo"] in orden_t else 99)
    tam = [("publica", "clave pública"), ("mensaje", "lo que viaja (ct / cifrado)"), ("privada", "clave privada")]
    fig2 = _figura([{"type": "bar", "name": nombre, "x": [f["algoritmo"] for f in unicos],
                     "y": [f["tamanos"][k] for f in unicos], "marker": {"color": c},
                     "hovertemplate": f"%{{x}}<br>{nombre}: %{{y}} bytes<extra></extra>"}
                    for (k, nombre), c in zip(tam, b.SERIES, strict=True)],
                   {**_layout("Tamaños en bytes (escala logarítmica)", "", "bytes", False, True, alto=460),
                    "barmode": "group", "bargap": 0.25}, "f9b")
    return (_fichas_bench(d) + fig
            + _tabla(["algoritmo", "implementación", *ops],
                     [[f["algoritmo"], f["lenguaje"], *[_es(f["tiempos"][o], 4) for o in ops]] for f in filas])
            + "<p class='nota'>Nuestro ML-KEM es Python puro y educativo: lo justo es compararlo con kyber-py. "
              "Para comparar en C usamos el ML-KEM de OpenSSL (" + html.escape(d.get("openssl", "")) + "). "
              "En C, ML-KEM es tan rápido o más que las curvas: migrar cuesta bytes, no CPU.</p>" + fig2
            + _tabla(["algoritmo", "pública", "lo que viaja", "privada", "¿aguanta a Shor?"],
                     [[f["algoritmo"], f["tamanos"]["publica"], f["tamanos"]["mensaje"], f["tamanos"]["privada"],
                       "sí (que se sepa)" if f["cuantico"] else "no"] for f in unicos])
            + "<p class='nota'>La privada de ML-KEM sale con el tamaño expandido de FIPS 203 (2.400 B en el 768); "
              "OpenSSL guarda solo la semilla de 64 B, que FIPS 203 también permite.</p>")


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------
CSS = f"""
:root{{--noche:{b.NOCHE};--abismo:{b.ABISMO};--grieta:{b.GRIETA};--hielo:{b.HIELO};--escarcha:{b.ESCARCHA};
--nieve:{b.NIEVE};--ok:{b.OK};--mal:{b.PELIGRO}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--noche);color:var(--nieve);
font:16px/1.6 "Noto Sans",Inter,system-ui,sans-serif}}
header{{background:var(--abismo);border-bottom:2px solid var(--grieta);padding:28px 32px}}
header .logo svg{{height:84px;width:auto;max-width:100%}}
header p{{color:var(--escarcha);max-width:900px;margin:10px 0 0}}
.aviso{{background:#1a1420;border:1px solid var(--mal);border-radius:10px;padding:10px 14px;margin-top:14px;
max-width:900px;color:var(--nieve)}}
nav{{position:sticky;top:0;z-index:5;background:var(--noche);border-bottom:1px solid var(--grieta);padding:10px 32px;
display:flex;gap:16px;flex-wrap:wrap}}nav a{{color:var(--hielo);text-decoration:none;font-weight:600}}
main{{max-width:1180px;margin:0 auto;padding:24px 32px 80px}}
section{{background:var(--abismo);border:1px solid var(--grieta);border-radius:16px;padding:22px 26px;margin:22px 0}}
h2{{margin:0 0 4px;color:var(--nieve)}}h2 small{{color:var(--hielo);font-size:15px;margin-right:8px}}
.sub{{color:var(--escarcha);margin:0 0 14px}}
.fichas{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:12px 0}}
.ficha{{background:var(--noche);border:1px solid var(--grieta);border-radius:12px;padding:14px 16px}}
.ficha span{{display:block;color:var(--escarcha);font-size:14px}}.ficha b{{display:block;font-size:30px;margin-top:4px}}
.ficha small{{color:var(--escarcha)}}.ficha.mala{{border-color:var(--mal)}}.ficha.buena{{border-color:var(--ok)}}
table{{border-collapse:collapse;width:100%;margin:10px 0}}td,th{{border-bottom:1px solid var(--grieta);
padding:6px 10px;text-align:left}}th{{color:var(--escarcha);font-weight:600}}
td.ok{{color:var(--ok);font-weight:700}}td.mal{{color:var(--mal);font-weight:700}}
details{{margin:6px 0 14px}}summary{{cursor:pointer;color:var(--hielo)}}
.nota{{color:var(--escarcha);font-size:14px}}a{{color:var(--hielo)}}
.idea{{background:var(--noche);border-left:4px solid var(--hielo);border-radius:8px;padding:12px 16px;
margin:4px 0 16px}}
.idea p{{margin:4px 0}}.idea .pregunta{{color:var(--hielo);font-weight:700}}.idea .llevar{{color:var(--nieve)}}
footer{{text-align:center;color:var(--escarcha);padding:30px;font-size:14px}}
figure{{margin:16px 0}}figure img{{max-width:100%;height:auto;border-radius:10px;border:1px solid var(--grieta)}}
figcaption{{color:var(--escarcha);font-size:14px;margin-top:4px}}
.mosca{{background:var(--noche);border:1px solid var(--grieta);border-radius:12px;padding:16px 20px;margin:18px 0}}
.mosca h3{{margin:0 0 4px}}.controles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;
margin:12px 0}}.controles label{{display:block;color:var(--escarcha);font-size:14px}}
.controles input{{width:100%;accent-color:var(--hielo)}}.controles output{{color:var(--nieve);font-weight:700;
font-size:20px}}.botones{{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 8px}}.botones .sep{{width:14px}}
.botones button{{background:var(--abismo);color:var(--nieve);border:1px solid var(--grieta);border-radius:999px;
padding:5px 12px;cursor:pointer;font:inherit;font-size:14px}}.botones button:hover{{border-color:var(--hielo)}}
.veredicto{{font-size:17px;padding:10px 14px;border-radius:10px;border:1px solid var(--grieta)}}
.veredicto.tarde{{border-color:var(--mal)}}.veredicto.bien{{border-color:var(--ok)}}
"""


def _idea(n: int) -> str:
    """Recuadro "la pregunta · analogía · conclusión" (el mismo guion que el modo demo)."""
    from cryptoserac import guion

    p = guion.parada(n)
    if p is None:
        return ""
    return (f"<div class='idea'><p class='pregunta'>{guion.a_html(p.pregunta)}</p>"
            f"<p><b>Analogía:</b> {guion.a_html(p.en_cristiano)}</p>"
            f"<p class='llevar'>💡 {guion.a_html(p.conclusion)}</p></div>")


# Las imágenes estáticas de cada fase (las mismas del vídeo), debajo de sus gráficas interactivas.
IMAGENES: dict[str, tuple[tuple[str, str], ...]] = {
    "f2": (("fase2_lwe.png", "LWE: el secreto escondido bajo un poco de ruido"),),
    "f3": (("fase3_intercambio.png", "Un intercambio ML-KEM completo, byte a byte"),),
    "f4": (("fase4_ecc.png", "Curvas elípticas: lo que Shor rompe"),),
    "f5": (("fase5_clave.png", "La clave recuperada midiendo solo el tiempo"),
           ("fase5_modos.png", "El ataque según el estado de la CPU")),
    "f6": (("fase6_hndl.png", "Matriz HNDL: quién lee lo grabado según el perfil"),
           ("fase6_una_linea.png", "Crypto-agility: cambiar de perfil es una línea")),
    "f7": (("fase7_ataque_qday.png", "La traza de ProVerif: Shor falsifica ECDSA si el cliente no exige ML-DSA"),),
    "f8": (("fase8_cambios.png", "Lo que cambié en sshd_config y nginx para endurecer"),),
}


def construir(datos_fase9: dict | None = None) -> Path:
    WEB.mkdir(exist_ok=True)
    (WEB / "assets").mkdir(exist_ok=True)
    shutil.rmtree(WEB / "img", ignore_errors=True)          # sin imágenes viejas de otra versión
    import plotly

    shutil.copy(Path(plotly.__file__).parent / "package_data" / "plotly.min.js", WEB / "assets" / "plotly.min.js")
    d7 = datos_fase9 or _cargar("fase9.json")
    secciones = [
        ("f1", "Fase 1", "Diciembre de 2026 y la regla de Mosca", "Qué pasó, qué es rumor y si llegas a tiempo",
         seccion_fase1, _cargar("fase1.json")),
        ("f2", "Fase 2", "Las matemáticas: NTT", "Por qué ML-KEM es rápido", seccion_fase2, _cargar("fase2.json")),
        ("f3", "Fase 3", "ML-KEM (FIPS 203)", "Validado contra el NIST", seccion_fase3, _cargar("fase3.json")),
        ("f4", "Fase 4", "Por qué hay que migrar", "RSA reducido, Shor, ECB y nonces", seccion_fase4,
         _cargar("fase4.json")),
        ("f5", "Fase 5", "Ataque de tiempo (KyberSlash)", "La división que delata la clave", seccion_fase5,
         _cargar("fase5.json")),
        ("f6", "Fase 6", "Híbrido y harvest now, decrypt later", "Qué pasa el día del Q-Day", seccion_fase6,
         _cargar("fase6.json")),
        ("f7", "Fase 7", "Verificación formal (ProVerif)", "Lo que el diseño garantiza", seccion_fase7,
         _cargar("fase7.json")),
        ("f8", "Fase 8", "Inventario criptográfico (CBOM)", "Mis hosts, antes y después de endurecer",
         seccion_fase8, _cargar("fase8.json")),
        ("f9", "Fase 9", "Benchmarks", "ML-KEM frente a RSA, X25519 y P-384, en Python y en C", seccion_fase9, d7),
    ]
    cuerpo, nav = [], []
    for ident, fase, titulo, sub, fn, datos in secciones:
        if not datos:
            continue
        nav.append(f"<a href='#{ident}'>{fase}</a>")
        imagenes = "".join(_imagen(n, pie) for n, pie in IMAGENES.get(ident, ()))
        cuerpo.append(f"<section id='{ident}'><h2><small>{fase}</small>{html.escape(titulo)}</h2>"
                      f"<p class='sub'>{html.escape(sub)}</p>{_idea(int(fase.split()[-1]))}{fn(datos)}{imagenes}"
                      "</section>")
    logo = b.logo_svg(con_texto=True)
    pagina = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CryptoSerac · post-quantum cryptography lab</title>
<meta name="description"
 content="Laboratorio de criptografía post-cuántica: ML-KEM desde cero, ataque de tiempo, híbrido, ProVerif y CBOM.">
<script src="assets/plotly.min.js"></script><style>{CSS}</style></head><body>
<header><div class="logo">{logo}</div>
<p>Un <b>serac</b> es un bloque de hielo que parece sólido durante años y cae de golpe. Eso le pasará a RSA y a ECC el
día del Q-Day. Este laboratorio implementa ML-KEM (FIPS 203) desde cero, lo ataca por tiempo, lo combina con curvas en
un protocolo con crypto-agility, lo verifica formalmente e inventaría la criptografía de mis propios servidores.
Todos los datos son medidas reales del proyecto.</p>
<div class="aviso">⚠ Proyecto educativo. No usar esta implementación en producción.
<i>Don't roll your own crypto.</i></div>
</header><nav>{''.join(nav)}</nav><main>{''.join(cuerpo)}</main>
<footer>CryptoSerac · post-quantum cryptography lab · página estática generada con Python y Plotly</footer>
</body></html>"""
    (WEB / "index.html").write_text(pagina, encoding="utf-8")
    return WEB / "index.html"


RECORTE_MOSCA = 1000           # px por encima de la Fase 2 que se recortan para las capturas de la calculadora
MOSCA_ESTADOS = (("a", "?x=5&y=3&z=2035"), ("b", "?x=5&y=3&z=2030"))   # nóminas: a tiempo… si el Q-Day no se adelanta


def capturar(salida: Path, ancho: int = 1280, alto_max: int = 24000, consulta: str = "") -> Path | None:
    """Captura REAL de la página con Firefox sin ventana (perfil temporal: no toca el tuyo).

    `consulta` ("?x=…") fija el estado inicial de la calculadora de Mosca. Devuelve None si no hay Firefox.
    Recorta el fondo vacío del final.
    """
    import subprocess
    import tempfile

    from PIL import Image

    firefox = shutil.which("firefox")
    if firefox is None or not (WEB / "index.html").exists():
        return None
    with tempfile.TemporaryDirectory() as perfil:
        crudo = Path(perfil) / "captura.png"
        subprocess.run([firefox, "--headless", "--no-remote", "--profile", perfil,
                        f"--window-size={ancho},{alto_max}", "--screenshot", str(crudo),
                        (WEB / "index.html").as_uri() + consulta], capture_output=True, timeout=180)
        if not crudo.exists():
            return None
        im = Image.open(crudo).convert("RGB")
    import numpy as np

    a = np.asarray(im)
    filas = np.where((a != a[-1, -1]).any(axis=(1, 2)))[0]
    im.crop((0, 0, ancho, int(filas.max()) + 40 if len(filas) else im.height)).save(salida, optimize=True)
    return salida


def secciones_en_captura(im, x: int = 100) -> list[int]:
    """Altura (px) del borde superior de cada <section> en una captura.

    Se mira la columna x = 100: dentro del margen interior de las secciones (empiezan en x = 82, con esquinas de
    radio 16: antes de x = 98 el borde sale suavizado) y fuera de los
    recuadros que llevan dentro (fichas, ideas, la calculadora: empiezan en x ≈ 109). Un borde de sección es una
    fila del color GRIETA con el fondo de la página (NOCHE) encima y el de la sección (ABISMO) debajo.
    """
    import numpy as np

    col = np.asarray(im.convert("RGB"))[:, x, :].astype(int)
    cerca = lambda fila, color: np.abs(fila - np.array(b.rgb(color))).max() <= 8  # noqa: E731
    return [y for y in range(3, len(col) - 6) if cerca(col[y], b.GRIETA) and cerca(col[y - 3], b.NOCHE)
            and cerca(col[y + 5], b.ABISMO) and not cerca(col[y - 1], b.GRIETA)]


def capturas(carpeta: Path) -> bool:
    """La página entera (fase9_dashboard.png) y la calculadora de Mosca en dos estados (fase9_mosca_a/b.png)."""
    import tempfile

    from PIL import Image

    principal = capturar(carpeta / "fase9_dashboard.png")
    if principal is None:
        return False
    tops = secciones_en_captura(Image.open(principal))
    if len(tops) < 2:
        return False
    y1 = tops[1]                                                    # borde superior de la Fase 2
    with tempfile.TemporaryDirectory() as tmp:
        for nombre, consulta in MOSCA_ESTADOS:
            ruta = capturar(Path(tmp) / "m.png", consulta=consulta)
            if ruta is None:
                return False
            Image.open(ruta).crop((0, y1 - RECORTE_MOSCA, 1280, y1)).save(carpeta / f"fase9_mosca_{nombre}.png")
    # para la documentación: la sección de benchmarks (fichas + gráfica de tiempos), recortada
    im = Image.open(principal)
    im.crop((82, tops[-1], 1198, min(im.height, tops[-1] + 1070))).save(carpeta / "fase9_benchmarks.png",
                                                                          optimize=True)
    return True
