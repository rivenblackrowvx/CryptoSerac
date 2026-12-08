// CryptoSerac · calculadora de Mosca del dashboard (Fase 9). Sin dependencias salvo Plotly.
// Regla de Mosca: si X (años que el dato debe seguir secreto) + Y (años que tardo en migrar) > Z (años hasta el
// Q-Day), voy tarde. La misma fórmula está en Python (cryptoserac/investigacion/datos.py:mosca) y un test
// comprueba con node que las dos dan lo mismo.

// MOSCA-INICIO (funciones puras: las ejecuta el test)
function moscaMargen(x, y, z) { return z - (x + y); }

// Tramos de la barra, en años de calendario: migrando, secreto a salvo y secreto expuesto (tras el Q-Day).
function moscaTramos(x, y, ano, anoQ) {
  const finMigrar = ano + y, fin = finMigrar + x;
  return {
    migrar: y,
    seguro: Math.max(0, Math.min(fin, anoQ) - finMigrar),
    expuesto: Math.max(0, fin - Math.max(anoQ, finMigrar)),
    baseExpuesto: Math.max(anoQ, finMigrar),
  };
}
// MOSCA-FIN

(function () {
  if (typeof document === "undefined") return;           // en node (test) solo interesan las funciones
  const cfg = JSON.parse(document.getElementById("mosca-config").textContent);
  const ANO = cfg.ano, LAY = cfg.layout, COL = cfg.colores;
  const $ = (id) => document.getElementById(id);
  const ex = $("mosca-x"), ey = $("mosca-y"), ez = $("mosca-z");
  // ?x=25&y=5&z=2030 fija el estado inicial (lo usa la captura del vídeo)
  const q = new URLSearchParams(location.search);
  [[ex, "x"], [ey, "y"], [ez, "z"]].forEach(([el, k]) => { if (q.has(k)) el.value = q.get(k); });
  const fmt = (v) => (Math.round(v * 10) / 10).toString().replace(".", ",");
  const anos = (v) => fmt(v) + (Math.abs(Math.round(v * 10) / 10) === 1 ? " año" : " años");

  function barra(nombre, base, largo, color) {
    return {type: "bar", orientation: "h", name: nombre, y: ["tus datos"], base: [base], x: [largo],
            marker: {color: color, line: {color: LAY.paper_bgcolor, width: 2}},
            hovertemplate: nombre + ": %{x:.1f} años<extra></extra>"};
  }

  function pintar() {
    const x = +ex.value, y = +ey.value, anoQ = +ez.value, z = anoQ - ANO;
    const m = moscaMargen(x, y, z), t = moscaTramos(x, y, ANO, anoQ);
    $("mosca-ox").textContent = anos(x);
    $("mosca-oy").textContent = anos(y);
    $("mosca-oz").textContent = anoQ;
    const datos = [barra("migrando (Y)", ANO, t.migrar, COL.migrar),
                   barra("secreto y a salvo", ANO + t.migrar, t.seguro, COL.seguro),
                   barra("secreto pero EXPUESTO", t.baseExpuesto, t.expuesto, COL.expuesto)];
    const lay = Object.assign({}, LAY, {
      xaxis: Object.assign({}, LAY.xaxis, {range: [ANO - 0.5, Math.max(ANO + x + y, anoQ) + 2]}),
      shapes: [{type: "line", x0: anoQ, x1: anoQ, yref: "paper", y0: -0.05, y1: 1.05,
                line: {color: LAY.font.color, width: 2, dash: "dot"}}],
      annotations: [{x: anoQ, yref: "paper", y: 1.12, text: "Q-Day " + anoQ, showarrow: false,
                     font: {color: LAY.font.color}}],
    });
    Plotly.react("grafica-mosca", datos, lay, {displaylogo: false, responsive: true});
    const v = $("mosca-veredicto");
    v.className = "veredicto " + (m < 0 ? "tarde" : "bien");
    const cuenta = "Z − (X + Y) = " + fmt(z) + " − (" + fmt(x) + " + " + fmt(y) + ") = <b>" + anos(m) + "</b>";
    v.innerHTML = m < 0
      ? "⚠ <b>Vas tarde</b>: " + cuenta + ". Lo que cifres hoy se podrá leer durante " + anos(Math.min(-m, x)) +
        " de su vida útil."
      : "✓ <b>A tiempo</b>: " + cuenta + ". Empieza igual: migrar siempre tarda más de lo previsto.";
  }

  document.querySelectorAll("#mosca button[data-x]").forEach((bt) => {
    bt.onclick = () => { ex.value = bt.dataset.x; ey.value = bt.dataset.y; pintar(); };
  });
  document.querySelectorAll("#mosca button[data-z]").forEach((bt) => {
    bt.onclick = () => { ez.value = bt.dataset.z; pintar(); };
  });
  [ex, ey, ez].forEach((el) => el.addEventListener("input", pintar));
  pintar();
})();
