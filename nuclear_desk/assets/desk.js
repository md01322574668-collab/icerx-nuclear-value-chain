"use strict";

const byId = id => document.getElementById(id);
const set = (id, value) => { byId(id).textContent = value; };
const svgNS = "http://www.w3.org/2000/svg";
const numbers = new Intl.NumberFormat("en-US", { maximumFractionDigits: 3 });
const fields = [
  "period", "months_in_period", "nuclear_twh", "total_twh",
  "nuclear_share_pct", "nuclear_yoy_pct", "share_yoy_percentage_points",
];
const modes = {
  "frozen": "Bundled EIA edition",
  "live": "Retrieved from EIA",
  "cache": "Recent EIA cache",
  "stale-cache": "Stale cache · EIA unavailable",
};
const periods = {
  "monthly": "Monthly",
  "annual": "Calendar year",
  "ytd": "Same-month YTD",
  "rolling12": "Rolling 12 months",
};
let serial = 0;
let controller;
let report;

function format(value, suffix = "") {
  return value == null ? "—" : numbers.format(value) + suffix;
}
function syncFields() {
  byId("cutoff-field").hidden = byId("grain").value !== "ytd";
  set("edition-hint", byId("edition").value === "frozen"
    ? "The bundled edition never contacts EIA."
    : "EIA is contacted when needed. Results show whether the data came from cache.");
}
function appendSvg(parent, tag, attrs = {}, label = "") {
  const e = document.createElementNS(svgNS, tag);
  for (const [name, value] of Object.entries(attrs)) e.setAttribute(name, String(value));
  if (label) e.textContent = label;
  parent.append(e);
  return e;
}

function periodIndex(period, grain) {
  const [year, month] = period.split("-").map(Number);
  return grain === "annual" || grain === "ytd" ? year : year * 12 + month;
}

function drawChart() {
  const chart = byId("chart");
  chart.replaceChildren();
  if (!report || report.observations.length < 2) {
    chart.textContent = "At least two complete periods are needed for a trend chart.";
    return;
  }
  const name = byId("metric").value;
  const unit = name === "nuclear_twh" ? " TWh" : "%";
  const rows = report.observations;
  const values = rows.map(row => row[name]);
  const ceiling = Math.max(1, ...values) * 1.12;
  const width = 600;
  const height = 198;
  const margin = { left: 70, top: 15, right: 16, bottom: 29 };
  const plotWidth = width - margin.left - margin.right;
  const plotHeight = height - margin.top - margin.bottom;
  const coords = rows.map(row => periodIndex(row.period, report.grain));
  const x = i => margin.left + (coords[i] - coords[0]) / (coords.at(-1) - coords[0]) * plotWidth;
  const y = value => margin.top + (1 - value / ceiling) * plotHeight;
  const svg = appendSvg(chart, "svg", {
    viewBox: `0 0 ${width} ${height}`, role: "img", "aria-labelledby": "plot-title plot-description",
  });
  const label = name === "nuclear_twh" ? "Nuclear output" : "Nuclear share";
  set("chart-caption", label + " over time");
  appendSvg(svg, "title", { id: "plot-title" }, label + " across complete periods");
  appendSvg(svg, "desc", { id: "plot-description" },
    `From ${rows[0].period} to ${rows.at(-1).period}. The axis starts at zero. Missing periods break the line. Exact values are in the following table.`);
  for (let i = 0; i < 4; i++) {
    const value = ceiling * i / 3;
    const line = y(value);
    appendSvg(svg, "line", { x1: margin.left, x2: width - margin.right, y1: line, y2: line, class: "axis" });
    appendSvg(svg, "text", { x: margin.left - 7, y: line + 4, "text-anchor": "end", class: "plot-label" },
      format(Math.round(value * 10) / 10, unit));
  }
  let d = "";
  values.forEach((value, i) => {
    const continuous = i > 0 && coords[i] === coords[i - 1] + 1;
    d += `${continuous ? "L" : "M"} ${x(i)} ${y(value)} `;
  });
  appendSvg(svg, "path", { d, class: "plot-line" });
  values.forEach((value, i) => {
    const dot = appendSvg(svg, "circle", { cx: x(i), cy: y(value), r: 3.2, class: "plot-point" });
    appendSvg(dot, "title", {}, rows[i].period + " · " + format(value, unit));
  });
  [0, rows.length - 1].forEach(i => appendSvg(svg, "text", {
    x: x(i), y: height - 6, "text-anchor": i === 0 ? "start" : "end", class: "plot-label",
  }, rows[i].period));
}

function render(result) {
  report = result;
  const rows = result.observations;
  const source = result.source;
  const latest = rows.at(-1);
  const mode = modes[source.mode] ?? source.mode;
  const badge = byId("badge");
  badge.dataset.mode = source.mode;
  badge.textContent = mode;
  const latestLabel = latest ? " · latest shown: " + latest.period : "";
  const upstreamWarning = source.mode === "stale-cache" ? " Upstream unavailable. These results use a previously retrieved edition." : "";
  set("status", `${periods[result.grain]} · ${rows.length} complete period(s)${latestLabel}.${upstreamWarning}`);
  set("src-mode", mode);
  set("src-range", `${source.earliest_joined_month} – ${source.latest_joined_month} (${source.joined_months} months)`);
  set("src-date", source.fetched_at ?? "Not available");
  set("src-modified", source.upstream_last_modified ?? "Not supplied by EIA");
  set("src-hash", source.sha256);
  set("hash-label", result.bundle ? "Bundled subset CSV · SHA-256" : "Upstream response CSV · SHA-256");
  byId("upstream-digest").hidden = !result.bundle;
  set("src-upstream-hash", result.bundle?.upstream_sha256 ?? "—");
  set("nuclear", format(latest?.nuclear_twh, " TWh"));
  set("share", format(latest?.nuclear_share_pct, "%"));
  set("yoy", format(latest?.nuclear_yoy_pct, "%"));
  const table = byId("rows");
  table.replaceChildren();
  if (!rows.length) {
    const row = table.insertRow();
    const cell = row.insertCell();
    cell.colSpan = fields.length;
    cell.textContent = "No complete observations match. Try a shorter window or an earlier YTD cutoff.";
  }
  for (const item of rows) {
    const row = table.insertRow();
    for (const key of fields) {
      const cell = document.createElement(key === "period" ? "th" : "td");
      if (key === "period") cell.scope = "row";
      cell.textContent = key === "period" ? item.period : format(item[key]);
      row.append(cell);
    }
  }
  byId("results-content").hidden = false;
  drawChart();
}

async function refresh(e) {
  e?.preventDefault();
  const selection = byId("edition").value;
  const grain = byId("grain").value;
  const query = new URLSearchParams({ grain, limit: byId("limit").value });
  const cutoff = byId("cutoff").value;
  if (grain === "ytd" && cutoff) query.set("through_month", cutoff);
  const current = ++serial;
  if (controller) controller.abort();
  controller = new AbortController();
  byId("error").hidden = true;
  set("status", "Loading requested edition…");
  const resource = selection === "upstream" ? "/v1/generation" : "/v1/frozen/generation";
  try {
    const response = await fetch(resource + "?" + query, { signal: controller.signal });
    if (!response.ok) throw new Error("Request failed");
    const body = await response.json();
    if (serial === current) render(body);
  } catch (error) {
    if (error.name === "AbortError" || serial !== current) return;
    const hint = selection === "upstream"
      ? "Latest EIA data are unavailable. To continue offline, select the bundled edition and update."
      : "The bundled edition could not be loaded. Check that the package includes its data.";
    set("error", hint);
    byId("error").hidden = false;
    set("status", report ? "Showing the last successful comparison below." : "No report loaded.");
  }
}

function download(name, body, type) {
  const url = URL.createObjectURL(new Blob([body], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

byId("grain").addEventListener("change", syncFields);
byId("edition").addEventListener("change", syncFields);
byId("metric").addEventListener("change", drawChart);
byId("query").addEventListener("submit", refresh);
byId("csv").addEventListener("click", () => {
  if (!report) return;
  const lines = [fields.join(","), ...report.observations.map(row => fields.map(k => row[k] ?? "").join(","))];
  download(`icerx-nuclear-${report.source.mode}-${report.grain}.csv`, lines.join("\n") + "\n", "text/csv;charset=utf-8");
});
byId("json").addEventListener("click", () => {
  if (report) download(`icerx-nuclear-${report.source.mode}-${report.grain}.json`,
    JSON.stringify(report, null, 2) + "\n", "application/json");
});
syncFields();
void refresh();
