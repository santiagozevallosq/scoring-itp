/* Tablero del prototipo de scoring de alto crecimiento (datos simulados). */
const C = { navy: "#0E2A47", teal: "#00A19A", steel: "#5B7A99", amber: "#E0A100", gray: "#EEF2F5", mid: "#C9D3DD", muted: "#5B6B7A", text: "#1F2933" };
const BLOQUE_COLOR = { "Base": C.navy, "Estructural": C.steel, "Mercado": C.amber, "Vínculo ITP": C.teal };
const NIVELES = ["Alto", "Medio", "Bajo"];
const NIVEL_COLOR = { Alto: C.teal, Medio: C.steel, Bajo: C.mid };
const CFG = { displayModeBar: false, responsive: true, topojsonURL: "vendor/topojson/" };
const BASE_LAYOUT = { font: { family: "Arial, Helvetica, sans-serif", size: 12, color: C.text }, separators: ", ",
  paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", margin: { l: 50, r: 20, t: 10, b: 40 } };
const L = (o) => Object.assign({}, BASE_LAYOUT, o);

const S = { data: [], met: null, geo: null, filtered: [], sort: { key: "p", dir: -1 }, page: 0, sel: null, tab: "resumen" };
const $ = (id) => document.getElementById(id);
const pct = (x, d = 1) => (x == null || isNaN(x)) ? "–" : (x * 100).toFixed(d).replace(".", ",") + " %";
const dec = (x, d = 2) => (x == null || isNaN(x)) ? "–" : x.toFixed(d).replace(".", ",");
const miles = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
const deptoNombre = (d) => (S.met.meta.depto_nombre[d] || d);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function init() {
  const [cart, met, geo] = await Promise.all(["data/cartera.json", "data/metricas.json", "data/peru_departamentos.geojson"]
    .map((u) => fetch(u).then((r) => r.json())));
  S.met = met; S.geo = geo;
  const cols = cart.columnas;
  S.data = cart.filas.map((f) => Object.fromEntries(cols.map((c, i) => [c, f[i]])));
  buildFilters();
  bindTabs();
  initSim();
  initVal();
  applyFilters();
}

/* ---------------- Filtros ---------------- */
const FILTROS = [
  ["f-cohorte", "cohorte", (v) => v], ["f-macro", "macroregion", (v) => v], ["f-depto", "departamento", deptoNombreSafe],
  ["f-cadena", "cadena", (v) => v], ["f-cite", "cite", (v) => v], ["f-estrato", "estrato", (v) => v],
];
function deptoNombreSafe(v) { return deptoNombre(v); }
function buildFilters() {
  const ordEstr = ["Micro", "Pequeña", "Mediana"];
  for (const [id, key, lab] of FILTROS) {
    let vals = [...new Set(S.data.map((r) => r[key]))];
    vals.sort((a, b) => key === "estrato" ? ordEstr.indexOf(a) - ordEstr.indexOf(b) : String(lab(a)).localeCompare(String(lab(b)), "es"));
    $(id).innerHTML = `<option value="">Todos</option>` + vals.map((v) => `<option value="${esc(v)}">${esc(lab(v))}</option>`).join("");
    $(id).addEventListener("change", applyFilters);
  }
  $("f-nivel").innerHTML = `<option value="">Todos</option>` + NIVELES.map((n) => `<option>${n}</option>`).join("");
  $("f-nivel").addEventListener("change", applyFilters);
  $("f-modelo").addEventListener("change", applyFilters);
  $("btn-reset").addEventListener("click", () => {
    for (const [id] of FILTROS) $(id).value = ""; $("f-nivel").value = ""; applyFilters();
  });
}
function modelo() { return $("f-modelo").value; }
function score(r) { return r["p_" + modelo()]; }
function nivel(r) { return r["nivel_" + modelo()]; }
function applyFilters() {
  const f = FILTROS.map(([id, key]) => [key, $(id).value]).filter(([, v]) => v !== "");
  const nv = $("f-nivel").value;
  S.filtered = S.data.filter((r) => f.every(([k, v]) => String(r[k]) === v) && (!nv || nivel(r) === nv));
  $("f-count").textContent = `${miles(S.filtered.length)} de ${miles(S.data.length)} empresas`;
  S.page = 0;
  render();
}

/* ---------------- Pestañas ---------------- */
function bindTabs() {
  document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === b));
    S.tab = b.dataset.tab;
    document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === "tab-" + S.tab));
    $("sidebar").style.display = (S.tab === "resumen" || S.tab === "explorador") ? "" : "none";
    document.querySelector(".layout").style.gridTemplateColumns = $("sidebar").style.display === "none" ? "1fr" : "";
    render();
  }));
  $("map-metric").addEventListener("change", render);
}
function render() {
  if (S.tab === "resumen") renderResumen();
  if (S.tab === "explorador") renderExplorador();
  if (S.tab === "simulador") renderSim();
  if (S.tab === "validacion") renderVal();
  setTimeout(() => document.querySelectorAll(".panel.active .js-plotly-plot").forEach((g) => Plotly.Plots.resize(g)), 30);
}

/* ---------------- Resumen ---------------- */
function kpi(v, l, cls = "") { return `<div class="kpi ${cls}"><div class="v ${cls === "teal" ? "teal" : ""}">${v}</div><div class="l">${l}</div></div>`; }
function renderResumen() {
  const d = S.filtered, n = d.length;
  const alto = d.filter((r) => nivel(r) === "Alto").length;
  const ps = d.reduce((a, r) => a + score(r), 0);
  const exp = d.filter((r) => r.exportador === 1).length;
  $("kpis").innerHTML = kpi(miles(n), "empresas puntuadas (cohortes 2023–2025)", "dark")
    + kpi(miles(alto), `en nivel alto (${pct(n ? alto / n : 0)} de la selección)`, "teal")
    + kpi(pct(n ? ps / n : 0), "probabilidad media de alto crecimiento a tres años")
    + kpi("≈ " + miles(ps), "empresas de alto crecimiento esperadas en la selección")
    + kpi(pct(n ? exp / n : 0), "son exportadoras en su año de primera atención");

  // Mapa
  const met = $("map-metric").value;
  const g = {};
  d.forEach((r) => { const k = r.departamento; g[k] = g[k] || { n: 0, a: 0, p: 0 }; g[k].n++; g[k].p += score(r); if (nivel(r) === "Alto") g[k].a++; });
  const locs = Object.keys(g);
  const miss = S.geo.features.map((f) => f.properties.NOMBDEP).filter((k) => !g[k]);
  const z = locs.map((k) => met === "n" ? g[k].n : met === "pct" ? 100 * g[k].a / g[k].n : 100 * g[k].p / g[k].n);
  const text = locs.map((k) => `<b>${deptoNombre(k)}</b><br>${miles(g[k].n)} empresas<br>Nivel alto: ${pct(g[k].a / g[k].n)}<br>Prob. media: ${pct(g[k].p / g[k].n)}`);
  Plotly.react("map", [{
    type: "choropleth", geojson: S.geo, featureidkey: "properties.NOMBDEP", locations: locs, z, text, hoverinfo: "text",
    colorscale: [[0, "#E6F5F4"], [1, C.teal]], marker: { line: { color: "#fff", width: 0.8 } },
    colorbar: { thickness: 10, len: 0.7, ticksuffix: met === "n" ? "" : " %", outlinewidth: 0 },
  }, {
    type: "choropleth", geojson: S.geo, featureidkey: "properties.NOMBDEP",
    locations: miss, z: miss.map(() => 0), text: miss.map((k) => `${deptoNombre(k)}: sin empresas en la selección`), hoverinfo: "text",
    colorscale: [[0, C.gray], [1, C.gray]], showscale: false, marker: { line: { color: "#fff", width: 0.8 } },
  }], L({ geo: { fitbounds: "geojson", visible: false, bgcolor: "rgba(0,0,0,0)" }, margin: { l: 0, r: 0, t: 0, b: 0 } }), CFG);

  // Niveles por cadena
  const cad = {};
  d.forEach((r) => { cad[r.cadena] = cad[r.cadena] || { Alto: 0, Medio: 0, Bajo: 0, n: 0 }; cad[r.cadena][nivel(r)]++; cad[r.cadena].n++; });
  const cads = Object.keys(cad).sort((a, b) => cad[a].Alto / cad[a].n - cad[b].Alto / cad[b].n);
  Plotly.react("bar-cadena", NIVELES.map((nv) => ({
    type: "bar", orientation: "h", name: nv, y: cads, x: cads.map((c) => 100 * cad[c][nv] / cad[c].n),
    marker: { color: NIVEL_COLOR[nv] }, hovertemplate: `%{y}<br>${nv}: %{x:.1f} %<extra></extra>`,
    text: nv === "Alto" ? cads.map((c) => cad[c].Alto / cad[c].n >= 0.07 ? pct(cad[c].Alto / cad[c].n, 0) : "") : undefined, textposition: "inside",
    textangle: 0, insidetextfont: { color: "#fff" },
  })), L({ barmode: "stack", xaxis: { ticksuffix: " %", range: [0, 100], gridcolor: C.gray }, yaxis: { automargin: true },
    legend: { orientation: "h", y: -0.12, traceorder: "normal" }, margin: { l: 10, r: 10, t: 10, b: 40 } }), CFG);

  // CITE
  const ct = {};
  d.forEach((r) => { ct[r.cite] = ct[r.cite] || { a: 0, n: 0 }; ct[r.cite].n++; if (nivel(r) === "Alto") ct[r.cite].a++; });
  const cites = Object.keys(ct).filter((k) => ct[k].a > 0).sort((a, b) => ct[b].a - ct[a].a).slice(0, 12).reverse();
  Plotly.react("bar-cite", [{
    type: "bar", orientation: "h", y: cites, x: cites.map((c) => ct[c].a), marker: { color: C.navy },
    text: cites.map((c) => `${ct[c].a} de ${ct[c].n} (${pct(ct[c].a / ct[c].n, 0)})`), textposition: "outside", cliponaxis: false,
    hovertemplate: "%{y}<br>%{x} empresas en nivel alto<extra></extra>",
  }], L({ xaxis: { gridcolor: C.gray, title: { text: "Empresas en nivel alto" } }, yaxis: { automargin: true }, margin: { l: 10, r: 110, t: 10, b: 45 } }), CFG);
}

/* ---------------- Explorador ---------------- */
const TCOLS = [
  ["id", "ID"], ["cohorte", "Cohorte"], ["cite", "CITE"], ["cadena", "Cadena"],
  ["estrato", "Tamaño"], ["p", "Prob."], ["nivel", "Nivel"],
];
function val(r, k) { return k === "p" ? score(r) : k === "nivel" ? NIVELES.indexOf(nivel(r)) : r[k]; }
function renderExplorador() {
  const q = $("buscar").value.trim().toUpperCase();
  let d = q ? S.filtered.filter((r) => r.id.includes(q)) : S.filtered.slice();
  const { key, dir } = S.sort;
  d.sort((a, b) => { const x = val(a, key), y = val(b, key); return (x < y ? -1 : x > y ? 1 : 0) * dir * (key === "nivel" ? -1 : 1); });
  S.view = d;
  const per = 25, pages = Math.max(1, Math.ceil(d.length / per));
  S.page = Math.min(S.page, pages - 1);
  const rows = d.slice(S.page * per, S.page * per + per);
  document.querySelector("#tabla thead").innerHTML = "<tr>" + TCOLS.map(([k, l]) =>
    `<th data-k="${k}">${l}${S.sort.key === k ? (S.sort.dir === -1 ? " ▼" : " ▲") : ""}</th>`).join("") + "</tr>";
  document.querySelector("#tabla tbody").innerHTML = rows.map((r) => `<tr data-id="${r.id}" class="${S.sel === r.id ? "sel" : ""}">
    <td><b>${r.id}</b></td><td>${r.cohorte}</td><td>${esc(r.cite)}</td><td>${esc(r.cadena)}</td>
    <td>${r.estrato}</td><td>${pct(score(r))}</td><td><span class="pill ${nivel(r)}">${nivel(r)}</span></td></tr>`).join("")
    || `<tr><td colspan="7" class="note">No hay empresas con esos filtros.</td></tr>`;
  $("pager").innerHTML = `<span>${miles(d.length)} empresas · página ${S.page + 1} de ${pages}</span>
    <span><button ${S.page === 0 ? "disabled" : ""} id="pg-prev">Anterior</button> <button ${S.page >= pages - 1 ? "disabled" : ""} id="pg-next">Siguiente</button></span>`;
  if ($("pg-prev")) $("pg-prev").onclick = () => { S.page--; renderExplorador(); };
  if ($("pg-next")) $("pg-next").onclick = () => { S.page++; renderExplorador(); };
  document.querySelectorAll("#tabla th").forEach((th) => th.onclick = () => {
    const k = th.dataset.k; S.sort = { key: k, dir: S.sort.key === k ? -S.sort.dir : -1 }; renderExplorador();
  });
  document.querySelectorAll("#tabla tbody tr[data-id]").forEach((tr) => tr.onclick = () => { S.sel = tr.dataset.id; renderExplorador(); });
  renderFicha();
}
function renderFicha() {
  const r = S.data.find((x) => x.id === S.sel);
  if (!r) { $("ficha").innerHTML = `<div class="empty">Selecciona una empresa de la tabla para ver su ficha y por qué tiene ese puntaje.</div>`; return; }
  const base = S.met.meta.tasa_base_por_cohorte["2022"];
  const p = score(r);
  $("ficha").innerHTML = `
    <div class="card-head"><div class="id">${r.id}</div><span class="pill ${nivel(r)}">Nivel ${nivel(r).toLowerCase()}</span></div>
    <div class="note">Probabilidad estimada de alto crecimiento a tres años (modelo ${modelo()})</div>
    <div style="font-size:28px;font-weight:bold;color:${C.navy}">${pct(p)}</div>
    <div class="scorebar"><span style="width:${Math.min(100, p / 0.6 * 100)}%"></span></div>
    <div class="note">${dec(p / base, 1)} veces la tasa de referencia (${pct(base)})</div>
    <div class="attrs">
      <div><span>CITE</span>${esc(r.cite)}</div><div><span>Cadena</span>${esc(r.cadena)}</div>
      <div><span>Departamento</span>${deptoNombre(r.departamento)}</div><div><span>Cohorte</span>${r.cohorte}</div>
      <div><span>Tramo de ventas inicial</span>${r.tramo} UIT</div><div><span>Tamaño</span>${r.estrato}</div>
      <div><span>Antigüedad</span>${dec(r.antiguedad, 0)} años</div><div><span>Régimen</span>${esc(r.regimen)}</div>
      <div><span>Exportadora</span>${r.exportador ? "Sí" : "No"}</div><div><span>Servicios en el año 0</span>${r.n_servicios} (principal: ${esc(r.servicio)})</div>
    </div>
    <h3>¿Por qué este puntaje?</h3>
    <div id="shap" style="height:230px"></div>
    <div class="note">Contribución de cada dato al puntaje del modelo completo (valores SHAP). Verde suma, gris resta.${modelo() === "M0" ? " La explicación corresponde al modelo completo (M3)." : ""} Describe lo que usa el modelo para predecir, no causas del crecimiento.</div>`;
  const e = r.explicacion.slice().reverse();
  Plotly.react("shap", [{
    type: "bar", orientation: "h", y: e.map((x) => x[0]), x: e.map((x) => x[1]),
    marker: { color: e.map((x) => x[1] >= 0 ? C.teal : C.steel) },
    text: e.map((x) => (x[1] >= 0 ? "suma" : "resta")), textposition: "outside", cliponaxis: false,
    hovertemplate: "%{y}<br>Contribución: %{x:.3f}<extra></extra>",
  }], L({ xaxis: { zeroline: true, zerolinecolor: C.muted, gridcolor: C.gray, showticklabels: false }, yaxis: { automargin: true },
    margin: { l: 10, r: 50, t: 5, b: 10 } }), CFG);
}
$("buscar").addEventListener("input", () => { S.page = 0; renderExplorador(); });
$("btn-csv").addEventListener("click", () => {
  const head = ["ID", "Cohorte", "CITE", "Cadena", "Departamento", "Macrorregion", "Tamano", "Tramo inicial (UIT)", "Exportadora", "Servicios ano 0", "Probabilidad", "Nivel", "Modelo"];
  const rows = (S.view || S.filtered).map((r) => [r.id, r.cohorte, r.cite, r.cadena, deptoNombre(r.departamento), r.macroregion, r.estrato,
    r.tramo, r.exportador ? "Sí" : "No", r.n_servicios, String(score(r).toFixed(4)).replace(".", ","), nivel(r), modelo()]);
  const csv = "﻿" + [head, ...rows].map((x) => x.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(";")).join("\n")
    + "\n\"Datos simulados - prototipo académico\"";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  a.download = "cartera_score_simulada.csv"; a.click();
});

/* ---------------- Simulador ---------------- */
function curvaNombre(k) { const [f, s] = k.split("-"); return `${S.met.familias[f === "XGB" ? "XGB" : f]} · ${s}`; }
function initSim() {
  const keys = Object.keys(S.met.curvas);
  const ens = S.met.meta.ensamble;
  $("sim-modelo").innerHTML = keys.map((k) => `<option value="${k}" ${k === ens + "-M3" ? "selected" : ""}>${curvaNombre(k)}</option>`).join("");
  const n = S.met.curvas[keys[0]].length;
  $("sim-n").max = n;
  $("sim-n").addEventListener("input", renderSim);
  $("sim-modelo").addEventListener("change", renderSim);
}
function renderSim() {
  const k = $("sim-modelo").value, cur = S.met.curvas[k], n = cur.length, tot = cur[n - 1], base = tot / n;
  const N = Math.min(+$("sim-n").value, n);
  $("sim-n-label").textContent = miles(N);
  const cap = cur[N - 1], az = N * base;
  $("sim-kpis").innerHTML = kpi(miles(cap), `empresas de alto crecimiento dentro del grupo usando el score`, "teal")
    + kpi(miles(az), "las que se esperarían eligiendo al azar")
    + kpi(dec(cap / az, 1).replace(",0", "") + " ×", "veces más que al azar", "dark")
    + kpi(pct(cap / tot, 0), `de todas las empresas de alto crecimiento de la cohorte (${miles(tot)})`);
  const xs = Array.from({ length: n }, (_, i) => i + 1);
  const m0 = S.met.meta.ensamble + "-M0";
  const tr = [
    { x: xs, y: cur, name: curvaNombre(k), line: { color: C.teal, width: 3 } },
    { x: xs, y: xs.map((i) => i * base), name: "Al azar", line: { color: C.muted, dash: "dash", width: 2 } },
  ];
  if (k !== m0) tr.splice(1, 0, { x: xs, y: S.met.curvas[m0], name: curvaNombre(m0) + " (solo base)", line: { color: C.steel, width: 2 } });
  tr.push({ x: [N], y: [cap], mode: "markers", marker: { color: C.navy, size: 11 }, name: "Capacidad elegida", hovertemplate: "N = %{x}<br>%{y} capturadas<extra></extra>" });
  Plotly.react("sim-chart", tr.map((t) => Object.assign({ type: "scatter", mode: t.mode || "lines", hovertemplate: t.hovertemplate || "N = %{x}<br>%{y:.0f}<extra>%{fullData.name}</extra>" }, t)),
    L({ xaxis: { title: { text: "Número de empresas con seguimiento (ordenadas por score)" }, gridcolor: C.gray },
      yaxis: { title: { text: "Empresas de alto crecimiento capturadas" }, gridcolor: C.gray },
      shapes: [{ type: "line", x0: N, x1: N, y0: 0, y1: tot, line: { color: C.navy, width: 1, dash: "dot" } }],
      legend: { orientation: "h", y: -0.2 }, margin: { l: 60, r: 20, t: 10, b: 70 } }), CFG);
}

/* ---------------- Validación ---------------- */
function initVal() {
  const R = S.met.resultados;
  const orig = [...new Set(R.map((r) => r.origen))];
  $("v-origen").innerHTML = orig.map((o) => `<option ${o === 2022 ? "selected" : ""} value="${o}">Cierre de ${o}</option>`).join("");
  $("v-familia").innerHTML = Object.entries(S.met.familias).map(([k, v]) => `<option value="${k}" ${k === S.met.meta.ensamble ? "selected" : ""}>${v}</option>`).join("");
  $("v-spec").innerHTML = ["M0", "M1", "M2", "M3"].map((s) => `<option ${s === "M3" ? "selected" : ""}>${s}</option>`).join("");
  $("v-eq").innerHTML = Object.keys(S.met.equidad).map((k) => `<option>${k}</option>`).join("");
  ["v-origen", "v-familia", "v-spec", "v-eq"].forEach((id) => $(id).addEventListener("change", renderVal));
}
function renderVal() {
  const o = +$("v-origen").value, f = $("v-familia").value, s = $("v-spec").value;
  const R = S.met.resultados, r = R.find((x) => x.origen === o && x.familia === f && x.spec === s);
  $("v-kpis").innerHTML = kpi(dec(r.auc_pr), `AUC-PR (tasa base: ${pct(r.tasa_base)})`, "dark") + kpi(dec(r.auc_roc), "AUC-ROC")
    + kpi(dec(r.razon_decil, 1) + " ×", "alto crecimiento en el decil superior frente a la tasa base", "teal")
    + kpi(dec(r.pendiente), "pendiente de calibración (ideal: 1)") + kpi(dec(r.brier, 3), "puntuación de Brier")
    + kpi(miles(r.n), `empresas en la cohorte de prueba ${o}`);

  Plotly.react("v-deciles", [{
    type: "bar", x: r.deciles_obs.map((_, i) => `D${i + 1}`), y: r.deciles_obs.map((v) => v * 100),
    marker: { color: r.deciles_obs.map((_, i) => i === 0 ? C.teal : C.steel) }, text: r.deciles_obs.map((v) => pct(v, 0)), textposition: "outside", cliponaxis: false,
    hovertemplate: "%{x}: %{y:.1f} %<extra></extra>",
  }], L({ yaxis: { ticksuffix: " %", gridcolor: C.gray }, xaxis: { title: { text: "Decil del score (D1 = 10 % con mayor puntaje)" } },
    shapes: [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: r.tasa_base * 100, y1: r.tasa_base * 100, line: { color: C.amber, width: 2, dash: "dash" } }],
    annotations: [{ xref: "paper", x: 1, y: r.tasa_base * 100, text: "tasa base", showarrow: false, yshift: 10, xanchor: "right", font: { color: C.amber } }] }), CFG);

  const fams = Object.keys(S.met.familias), specs = ["M0", "M1", "M2", "M3"];
  const famColor = { LR: C.mid, RF: C.steel, XGB: C.navy };
  Plotly.react("v-bloques", fams.map((fm) => ({
    type: "bar", name: S.met.familias[fm], x: ["M0 Base", "M1 + Estructural", "M2 + Mercado", "M3 + Vínculo ITP"],
    y: specs.map((sp) => R.find((x) => x.origen === o && x.familia === fm && x.spec === sp).auc_pr),
    marker: { color: famColor[fm] }, hovertemplate: `${S.met.familias[fm]}<br>%{x}: %{y:.3f}<extra></extra>`,
  })), L({ barmode: "group", yaxis: { gridcolor: C.gray, title: { text: "AUC-PR" } }, legend: { orientation: "h", y: -0.18 },
    shapes: [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: r.tasa_base, y1: r.tasa_base, line: { color: C.amber, width: 2, dash: "dash" } }],
    margin: { l: 55, r: 10, t: 10, b: 60 } }), CFG);

  const mx = Math.max(...r.deciles_pred, ...r.deciles_obs) * 100 * 1.1;
  Plotly.react("v-calib", [
    { type: "scatter", mode: "lines", x: [0, mx], y: [0, mx], line: { color: C.mid, dash: "dash" }, name: "Calibración perfecta", hoverinfo: "skip" },
    { type: "scatter", mode: "markers+lines", x: r.deciles_pred.map((v) => v * 100), y: r.deciles_obs.map((v) => v * 100),
      marker: { color: C.teal, size: 9 }, line: { color: C.teal }, name: "Deciles del score", hovertemplate: "Estimada: %{x:.1f} %<br>Observada: %{y:.1f} %<extra></extra>" },
  ], L({ xaxis: { title: { text: "Probabilidad estimada (%)" }, gridcolor: C.gray, range: [0, mx] }, yaxis: { title: { text: "Observada (%)" }, gridcolor: C.gray, range: [0, mx] },
    legend: { orientation: "h", y: -0.25 }, margin: { l: 55, r: 10, t: 10, b: 75 } }), CFG);

  const imp = S.met.importancia.slice(0, 12).reverse();
  Plotly.react("v-imp", [{
    type: "bar", orientation: "h", y: imp.map((x) => x.variable), x: imp.map((x) => x.valor), marker: { color: imp.map((x) => BLOQUE_COLOR[x.bloque]) },
    text: imp.map((x) => x.bloque), textposition: "outside", cliponaxis: false, hovertemplate: "%{y}<br>%{text}: %{x:.3f}<extra></extra>",
  }], L({ xaxis: { gridcolor: C.gray, title: { text: "Contribución media absoluta (SHAP)" } }, yaxis: { automargin: true }, margin: { l: 10, r: 90, t: 10, b: 45 } }), CFG);

  const H = S.met.hipotesis;
  $("v-hyp").innerHTML = Object.entries(H).map(([k, h]) => `<div class="hyp"><div class="h">${k}</div><div class="t">${h.texto}</div>
    <div class="r">${k === "H4" ? `Razón en el decil superior: ${dec(h.razon, 1)} · pendiente: ${dec(h.pendiente)}`
      : `Diferencia en AUC-PR: ${dec(h.dif, 3)} (IC 95 %: ${dec(h.ic_bajo, 3)} a ${dec(h.ic_alto, 3)})`}</div>
    <span class="tag ${h.respaldada ? "ok" : "no"}">${h.respaldada ? "Respaldada" : "No se detectó diferencia suficiente"}</span></div>`).join("")
    + `<div class="hyp"><div class="h">Nota</div><div class="t">Con datos simulados el resultado de cada hipótesis es ilustrativo. Un «no respaldada» también es un hallazgo informativo.</div></div>`;

  const eq = S.met.equidad[$("v-eq").value];
  $("t-eq").innerHTML = `<thead><tr><th>Grupo</th><th>Empresas</th><th>Tasa base</th><th>AUC-ROC</th><th>% en nivel alto</th><th>Alto crec. en nivel alto</th></tr></thead><tbody>`
    + eq.map((g) => `<tr><td>${esc(g.grupo)}</td><td>${miles(g.n)}</td><td>${pct(g.tasa_base)}</td><td>${g.auc_roc == null ? "–" : dec(g.auc_roc)}</td><td>${pct(g.pct_alto)}</td><td>${pct(g.tasa_alto)}</td></tr>`).join("") + "</tbody>";
  $("t-def").innerHTML = `<thead><tr><th>Definición</th><th>Tasa base</th><th>AUC-PR</th><th>AUC-ROC</th><th>Decil sup. / base</th></tr></thead><tbody>`
    + S.met.definiciones.map((d) => `<tr><td>${esc(d.nombre)}</td><td>${pct(d.tasa_base)}</td><td>${dec(d.auc_pr)}</td><td>${dec(d.auc_roc)}</td><td>${dec(d.razon_decil, 1)} ×</td></tr>`).join("") + "</tbody>";
}

init().catch((e) => { document.querySelector("main").innerHTML = `<div class="card">No se pudieron cargar los datos: ${esc(e.message)}</div>`; console.error(e); });
