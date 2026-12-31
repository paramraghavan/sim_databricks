"use strict";
// ---------------------------------------------------------------- helpers
const $ = s => document.querySelector(s), main = $("#main");
let USER = localStorage.labUser || "you", cleanups = [], renderNo = 0;

function h(tag, attrs, ...kids) {
  const [name, ...cls] = tag.split("."), el = document.createElement(name || "div");
  if (cls.length) el.className = cls.join(" ");
  if (attrs && (attrs.nodeType || Array.isArray(attrs) || typeof attrs !== "object")) { kids.unshift(attrs); attrs = null; }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== "list" && k !== "for") el[k] = v; else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(9).filter(k => k != null && k !== false));
  return el;
}
async function api(path, data, raw) {
  const o = {headers: {"X-Lab": "1", "X-Lab-User": USER}};
  if (data !== undefined) { o.method = "POST"; if (raw) o.body = data; else { o.body = JSON.stringify(data); o.headers["Content-Type"] = "application/json"; } }
  let r;
  try { r = await fetch("/api/" + path, o); } catch { throw new Error("The lab isn't answering. Is it still running in the terminal?"); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
let toastT;
function toast(t) { const e = $("#toast"); e.textContent = t; e.classList.add("on"); clearTimeout(toastT); toastT = setTimeout(() => e.classList.remove("on"), 4500); }
const guard = fn => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message); } };
const btn = (t, fn, cls = "", extra = {}) => h("button" + (cls && "." + cls), {type: "button", onclick: guard(fn), ...extra}, t);
const go = p => { if (location.hash === "#/" + p) route(); else location.hash = "#/" + p; };
const enc = encodeURIComponent;
function poll(fn, ms) { let dead = false; const run = async () => { if (dead) return; try { if (await fn() === false) return; } catch (e) { console.warn(e); } if (!dead) setTimeout(run, ms); }; setTimeout(run, ms); const stop = () => dead = true; cleanups.push(stop); return stop; }
function sure(b, text) { if (b.dataset.sure) return true; const old = b.textContent; b.dataset.sure = 1; b.textContent = text; setTimeout(() => { delete b.dataset.sure; b.textContent = old; }, 3500); return false; }
const del = (kind, id, back) => btn("Delete", async e => { if (!sure(e.target, "Delete for good?")) return; await api(`delete/${kind}/${id}`, {}); go(back); }, "danger");
const STATES = {SUCCEEDED: ["ok", "✓ Succeeded"], COMPLETED: ["ok", "✓ Completed"], FINISHED: ["ok", "✓ Finished"], done: ["ok", "✓"], FAILED: ["bad", "✕ Failed"], error: ["bad", "✕ Failed"], RUNNING: ["run", "● Running"], running: ["run", "● Running"], queued: ["wait", "Waiting"], PENDING: ["wait", "Waiting"], WAITING: ["wait", "Waiting"], UPSTREAM_FAILED: ["wait", "Skipped: an earlier task failed"], CANCELLED: ["wait", "Cancelled"]};
const state = s => { const [c, t] = STATES[s] || ["wait", s || ""]; return h("span.st." + c, t); };
const table = (heads, rows, empty) => rows.length ? h("table.t", h("thead", h("tr", heads.map(x => h("th", x)))), h("tbody", rows.map(r => h("tr", r.map(c => h("td", c)))))) : h("p.sub", empty || "Nothing here yet.");
const hashParts = () => (location.hash.slice(2) || "learn").split("/").map(decodeURIComponent);
const helpLink = () => { const k = hashParts()[0]; return NOTES && (NOTES[k] || NOTES[(MORE[k] || [])[1]]) && btn("What is this page?", () => { notesTab = "page"; localStorage.labNotes = "1"; route.notes(); }, "link", {title: "Opens the notes on the right: the idea, what is different in real Databricks, and where things are on this computer"}); };
function head(title, sub, ...right) { return h("div.head", h("div", typeof title === "string" ? h("h1", title) : title, sub && h("div.sub", sub), helpLink()), h("div.row", right)); }
async function copy(text, near) {
  try { await navigator.clipboard.writeText(text); } catch { getSelection().selectAllChildren(near); if (!document.execCommand("copy")) return toast("The path is selected. Copy it with Cmd+C or Ctrl+C."); }
  toast("Copied");
}
function place(path) {                // a real folder or file of this computer
  const code = h("code", path);
  return h("div.place", code, h("div.row", btn("Copy path", () => copy(path, code), "link"), PLACES.here && btn("Show folder", async () => { await api("reveal", {path}); toast("Opened in the file manager of this computer"); }, "link")));
}
const lessonLink = x => h("a", {href: "#/learn/" + x.id, title: x.title}, x.n ? "Lesson " + x.n : x.title);
const fromLink = q => q.href ? h("a", {href: "#/" + q.href}, q.from) : q.from;
const whoMade = m => !m ? h("span.sub", "Not known: it isn't in the query history any more.") : [m.from && [fromLink(m), m.at && `, ${m.at.slice(0, 16)}. `, h("span.sub", m.why)], !m.from && m.lesson && [lessonLink(m.lesson), " makes it."]];
const whereIs = rows => h("dl.whereis", rows.filter(Boolean).map(([a, b]) => [h("dt", a), h("dd", b)]));
function tabs(items, start) {
  const bar = h("div.tabs", {role: "tablist"}), body = h("div");
  const show = i => { [...bar.children].forEach((b, k) => { b.classList.toggle("on", k === i); b.setAttribute("aria-selected", k === i); }); body.replaceChildren(items[i][1]()); };
  items.forEach(([n], i) => bar.append(h("button", {type: "button", role: "tab", onclick: () => show(i)}, n)));
  show(start || 0); return h("div", bar, body);
}
function editor(host, value, lang, keys = {}) {
  const cm = CodeMirror(host, {value, mode: lang === "sql" ? "text/x-lab-sql" : "python", lineNumbers: true, indentUnit: lang === "sql" ? 2 : 4, viewportMargin: Infinity,
    extraKeys: {Tab: c => c.somethingSelected() ? c.indentSelection("add") : c.replaceSelection(" ".repeat(c.getOption("indentUnit"))), Esc: c => c.getInputField().blur(), ...keys}});
  cm.getInputField().setAttribute("aria-label", "Code");
  requestAnimationFrame(() => cm.refresh());
  return cm;
}
const words = s => Object.fromEntries(s.split(" ").map(w => [w, true]));
CodeMirror.defineMIME("text/x-lab-sql", {name: "sql", keywords: words("select from where group by order having limit join left right inner outer full cross semi anti on using as and or not in is null like ilike between case when then else end create replace table view schema catalog volume if exists insert into overwrite values update set delete merge matched drop alter add column columns constraint check copy fileformat format_options copy_options grant revoke show grants to describe history detail extended version timestamp of restore optimize vacuum zorder cluster use distinct union all with over partition rows range unbounded preceding following current row asc desc nulls first last lateral explode pivot for temp temporary streaming materialized refresh flow auto cdc keys sequence stored scd type expect violation stream mask function return returns shallow deep clone tblproperties rename except qualify comment true false"),
  builtin: words("int bigint string double decimal date boolean float array struct map binary smallint tinyint"), atoms: words("true false null"), operatorChars: /^[*+\-%<>!=&|^\/]/, support: words("ODBCdotTable doubleQuote backslashStringEscapes commentHash"), hooks: {"`": s => { while (!s.eol()) if (s.next() === "`") break; return "variable-2"; }}});

function markdown(text) {           // a small part of Markdown, built as elements
  const out = h("div"); let list = null;
  const inline = (el, s) => { for (const m of s.matchAll(/`([^`]+)`|\*\*([^*]+)\*\*|\*([^*]+)\*|\[([^\]]+)\]\((https?:[^)\s]+|#\/[^)\s]+|\/[^)\s]+)\)|[^`*[]+|[`*[]/g)) el.append(m[1] ? h("code", m[1]) : m[2] ? h("b", m[2]) : m[3] ? h("i", m[3]) : m[4] ? h("a", m[5][0] === "#" ? {href: m[5]} : {href: m[5], target: "_blank", rel: "noopener"}, m[4]) : m[0]); return el; };
  const parts = text.split(/```\w*\n([\s\S]*?)```/);
  parts.forEach((p, i) => {
    if (i % 2) { out.append(h("pre.code", p)); return; }
    let para = [];
    const flush = () => { if (para.length) out.append(inline(h("p"), para.join(" "))); para = []; };
    let grid = null;
    for (const line of p.split("\n")) {
      let m;
      if (/^\|.*\|\s*$/.test(line)) {
        flush(); list = null;
        const cells = line.trim().slice(1, -1).split("|").map(s => s.trim());
        if (!grid) out.append(h("div.scroll", h("table.t", h("thead", h("tr", cells.map(c => inline(h("th"), c)))), grid = h("tbody"))));
        else if (!cells.every(c => /^:?-+:?$/.test(c))) grid.append(h("tr", cells.map(c => inline(h("td"), c))));
        continue;
      }
      grid = null;
      if (m = line.match(/^!\[([^\]]*)\]\((\/static\/[^)\s]+)\)\s*$/)) { flush(); list = null; out.append(h("a", {href: m[2], target: "_blank", rel: "noopener", title: "Open the picture in its own tab"}, h("img.diagram", {src: m[2], alt: m[1]}))); }
      else if (m = line.match(/^(#{1,4})\s+(.*)/)) { flush(); list = null; out.append(inline(h("h" + Math.min(m[1].length, 3)), m[2])); }
      else if (m = line.match(/^\s*(?:[-*]|(\d+)\.)\s+(.*)/)) { flush(); if (!list) out.append(list = h(m[1] ? "ol" : "ul")); list.append(inline(h("li"), m[2])); }
      else if (!line.trim()) { flush(); list = null; } else para.push(line);
    }
    flush();
  });
  return out;
}
const inlineCode = s => [...s.matchAll(/`([^`]+)`|[^`]+/g)].map(m => m[1] ? h("code", m[1]) : m[0]);

// ---------------------------------------------------------------- results and charts
const NUM = /^(tinyint|smallint|int|bigint|float|double|decimal)/;
const show = v => v === null ? h("span.null", "NULL") : typeof v === "boolean" ? String(v) : String(v);
function grid(r) {
  let sort = null; const box = h("div.grid", {tabIndex: 0});
  const draw = () => {
    let rows = r.rows;
    if (sort) { const [i, up] = sort, num = NUM.test(r.columns[i].type); rows = [...rows].sort((a, b) => { a = a[i]; b = b[i]; if (a === null || b === null) return (a === null) - (b === null); const d = num ? a - b : String(a).localeCompare(String(b)); return up ? d : -d; }); }
    box.replaceChildren(h("table", h("thead", h("tr", r.columns.map((c, i) => h("th" + (NUM.test(c.type) ? ".num" : ""), h("button", {type: "button", title: "Sort", onclick: () => { sort = sort && sort[0] === i ? (sort[1] ? [i, false] : null) : [i, true]; draw(); }}, c.name + (sort && sort[0] === i ? (sort[1] ? " ▲" : " ▼") : "")), h("small", c.type.length > 30 ? c.type.slice(0, 28) + "…" : c.type))))),
      h("tbody", rows.map(x => h("tr", x.map((v, i) => h("td" + (NUM.test(r.columns[i].type) ? ".num" : ""), {title: v === null ? "" : String(v)}, show(v))))))));
  };
  draw(); return box;
}
const count = r => `${r.count}${r.more ? "+" : ""} row${r.count === 1 && !r.more ? "" : "s"}${r.more ? ", only the first ones are shown" : ""}`;
function result(r) {
  if (!r.columns.length || (r.columns[0].name === "result" && r.rows.length === 1 && r.rows[0][0] === "OK")) return h("p.meta", "OK");
  const body = h("div", grid(r)), foot = h("p.meta", count(r) + (r.ms != null ? `, ${(r.ms / 1000).toFixed(1)} s` : ""));
  const nums = r.columns.filter(c => NUM.test(c.type));
  if (r.rows.length < 2 || !nums.length || r.columns.length < 2) return h("div", body, foot);
  let on = false;
  const b = btn("Chart", () => {
    on = !on; b.textContent = on ? "Table" : "Chart";
    if (!on) return body.replaceChildren(grid(r));
    const x = h("select", r.columns.map(c => h("option", c.name))), y = h("select", nums.map(c => h("option", c.name))), t = h("select", ["Bar", "Line"].map(o => h("option", o))), place = h("div");
    y.value = (nums.find(c => c.name !== r.columns[0].name) || nums[0]).name;
    const draw = () => place.replaceChildren(chart(r, {type: t.value.toLowerCase(), x: x.value, y: y.value}));
    [x, y, t].forEach(s => s.onchange = draw);
    body.replaceChildren(h("div.row", h("label", "Type ", t), h("label", "X ", x), h("label", "Y ", y)), place); draw();
  }, "link");
  return h("div", body, h("div.row", foot, b));
}
const short = n => Math.abs(n) >= 1e6 ? +(n / 1e6).toFixed(1) + "M" : Math.abs(n) >= 1e4 ? +(n / 1e3).toFixed(1) + "K" : (+(+n).toFixed(2)).toLocaleString("en-US");
function chart(r, o) {
  const xi = r.columns.findIndex(c => c.name === o.x), yi = r.columns.findIndex(c => c.name === o.y);
  if (o.type === "counter") { const v = r.rows[0] && r.rows[0][yi < 0 ? 0 : yi]; return h("div", h("div.big", v == null ? "No value" : isNaN(v) ? String(v) : (+v).toLocaleString("en-US")), h("div.sub", o.y || r.columns[0].name)); }
  if (o.type === "table") return grid(r);
  if (xi < 0 || yi < 0) return h("p.sub", "Choose a column for X and a number for Y.");
  let data = r.rows.map(q => [q[xi] === null ? "NULL" : String(q[xi]), q[yi] === null ? null : +q[yi]]).filter(d => d[1] !== null && !isNaN(d[1]));
  if (!data.length) return h("p.sub", "There are no numbers to draw.");
  if (o.type === "line" || /date|timestamp/.test(r.columns[xi].type)) data.sort((a, b) => NUM.test(r.columns[xi].type) ? a[0] - b[0] : a[0].localeCompare(b[0]));
  const cut = data.length > 60 && o.type !== "line" ? data.length : 0; if (cut) data = data.slice(0, 60);
  const W = 640, H = 270, L = 56, R = 16, T = 20, B = 44, S = "http://www.w3.org/2000/svg";
  const s = (t, a, txt) => { const e = document.createElementNS(S, t); for (const k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; return e; };
  let lo = Math.min(0, ...data.map(d => d[1])), hi = Math.max(0, ...data.map(d => d[1])); if (hi === lo) hi = 1;
  const raw = (hi - lo) / 4, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map(k => k * mag).find(k => k >= raw);
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  const y = v => T + (H - T - B) * (hi - v) / (hi - lo), band = (W - L - R) / data.length, x = i => L + band * (i + .5);
  const svg = s("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${o.y} by ${o.x}`}), wrap = h("div.chart", svg), tip = h("div.tip", {hidden: true});
  for (let v = lo; v <= hi + step / 2; v += step) svg.append(s("line", {x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: Math.abs(v) < step / 1e6 ? "#b9c0c7" : "#ebeef1"}), s("text", {x: L - 8, y: y(v) + 4, "text-anchor": "end"}, short(v)));
  const longest = Math.max(...data.map(d => d[0].length)), every = Math.max(1, Math.ceil(Math.min(longest, 12) * 7 / band)), max = data.reduce((a, d, i) => d[1] > data[a][1] ? i : a, 0);
  const marks = s("g", {}); svg.append(marks);
  if (o.type === "line") marks.append(s("polyline", {points: data.map((d, i) => `${x(i)},${y(d[1])}`).join(" "), fill: "none", stroke: "#257de0", "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round"}));
  data.forEach((d, i) => {
    const X = x(i), Y = y(d[1]), Z = y(0);
    if (o.type === "line") { if (data.length <= 40 || i === data.length - 1) marks.append(s("circle", {cx: X, cy: Y, r: 4, fill: "#257de0", stroke: "#fff", "stroke-width": 2})); }
    else { const w = Math.max(1, Math.min(24, band - 2)), k = Math.min(4, w / 2, Math.abs(Z - Y)), up = Y <= Z ? 1 : -1; marks.append(s("path", {fill: "#257de0", d: `M${X - w / 2},${Z}V${Y + up * k}Q${X - w / 2},${Y} ${X - w / 2 + k},${Y}H${X + w / 2 - k}Q${X + w / 2},${Y} ${X + w / 2},${Y + up * k}V${Z}Z`})); }
    if (o.type === "line" ? i === data.length - 1 || i === max : data.length <= 12) svg.append(s("text", {class: "v", x: X, y: (d[1] < 0 && o.type !== "line" ? Y + 15 : Y - 7), "text-anchor": o.type === "line" && i === data.length - 1 && data.length > 3 ? "end" : "middle"}, short(d[1])));
    if (i % every === 0) svg.append(s("text", {x: X, y: H - B + 18, "text-anchor": "middle"}, d[0].length > 12 ? d[0].slice(0, 11) + "…" : d[0]));
    const hit = s("rect", {x: L + band * i, y: T, width: band, height: H - T - B, fill: "transparent"});
    hit.addEventListener("pointerenter", () => { tip.hidden = false; tip.textContent = `${d[0]}: ${d[1].toLocaleString("en-US")}`; tip.style.left = Math.min(88, Math.max(12, X / W * 100)) + "%"; tip.style.top = Math.max(12, Y / H * 100) + "%"; });
    hit.addEventListener("pointerleave", () => tip.hidden = true); svg.append(hit);
  });
  svg.append(s("text", {x: (L + W - R) / 2, y: H - 6, "text-anchor": "middle"}, `${o.y} by ${o.x}`)); wrap.append(tip);
  return cut ? h("div", wrap, h("p.meta", `The first 60 of ${cut} values are shown.`)) : wrap;
}
function outputs(list) {
  return list.map(o => o.type === "text" ? h("pre.out", o.text) : o.type === "table" ? result(o) : o.type === "error" ? h("div.err", {role: "alert"}, o.text, o.trace ? "\n\n" + o.trace : "") :
    o.type === "html" ? h("iframe.html", {sandbox: "allow-scripts", srcdoc: o.html, title: "HTML output"}) : o.type === "pipeline" ? dag(o.tables) : o.type === "cell" ? h("div", h("pre.code", o.source), outputs(o.outputs)) : null);
}

// ---------------------------------------------------------------- Learn
const mark = x => h("span.tick", {"aria-label": x.done ? "Done" : "Not done"}, x.done ? "✓" : x.n ? h("span.no", x.n) : "");
const group = xs => { const by = {}; xs.forEach(x => (by[x.track] ||= []).push(x)); return Object.entries(by); };
const pageOf = n => h("span.page", n);
function files(x, small) {
  const put = n => btn("Put it there for me", async () => { const r = await api(`lessons/${x.id}/file/${n}`, {}); toast("Saved as " + r.path); });
  if (small && x.files.length) return [h("h3", "Practice files"), x.files.map((f, n) => h("p", h("code", f.name), h("br"), put(n)))];
  return x.files.length ? [h("h3", "Practice files"), table(["File", "Goes to", ""], x.files.map((f, n) => [f.name, "/Volumes/" + f.to.replaceAll(".", "/"), h("div.row", h("a", {href: `/api/lessons/${x.id}/file/${n}`}, "Download"), put(n))]))] : null;
}
function jumpTo(at) {                // from the search: open the right part, and go there
  const [part, title] = at.split("~");
  setTimeout(() => { const box = $("#part-" + part); if (!box) return; const e = [...box.querySelectorAll("summary, h3, li > b")].find(s => s.textContent === title) || box; if (e.tagName === "SUMMARY") e.parentElement.open = true; e.scrollIntoView({block: "start"}); }, 50);
}
async function learn(id, at) {
  const L = await api("lessons");
  if (!id) {
    const path = L.filter(x => x.n), rest = L.filter(x => !x.n), done = path.filter(x => x.done).length, next = path.find(x => !x.done);
    const row = x => h("a.lesson", {href: "#/learn/" + x.id}, mark(x), h("span", h("b", x.title), h("div.sub", x.goal)), h("span.sub.side-info", (x.pages || []).map(pageOf), x.mins + " min"));
    return [head("Learn", `You know Python, PySpark, or SQL. These ${path.length} lessons show you the rest of Databricks: one small project, from a file to production. About ${Math.round(path.reduce((s, x) => s + x.mins, 0) / 60)} hours in all. Real Databricks has no page Learn. All the other pages on the left are there, too.`),
      h("div.row.next", next ? h("a.start", {href: "#/learn/" + next.id}, `${done ? "Go on" : "Start"} with lesson ${next.n}: ${next.title}`) : h("span.st.ok", "✓ You have finished the path."), h("span.sub", `${done} of ${path.length} lessons done`)),
      h("details.map", {open: !done}, h("summary", "The whole project in one picture"), h("a", {href: "/static/img/path.svg", target: "_blank", rel: "noopener", title: "Open the picture in its own tab"}, h("img.diagram", {src: "/static/img/path.svg", alt: "The whole project from top to bottom: a file in a volume, Bronze, Silver, Gold, and a dashboard. For each one: what happens, how it is loaded (incremental load, full load, SCD1 or SCD2), the lesson, and the page to open."}))),
      h("div.path", group(path).map(([t, xs]) => [h("h2", t), h("div", xs.map(row))])),
      h("h2.later", "More lessons, for when you need them"), h("p.sub", "You don't need these to begin. Open a group, or write your question in the search box at the top."),
      group(rest).map(([t, xs]) => h("details.more", h("summary", t, h("span.sub", ` ${xs.length} lessons`)), h("div", xs.map(row))))];
  }
  const x = L.find(l => l.id === id); if (!x) throw new Error("This lesson doesn't exist.");
  const T = await api(`lessons/${id}/teach`) || {known: "", idea: "", steps: [], more: [], code: [], try: [], questions: []};
  localStorage.labLesson = id; notesTab = "lesson";
  const i = L.indexOf(x), res = h("div"), open = () => api(`lessons/${id}/open`, {});
  const where = {ingest: ["Open Ingest data", "ingest"], dashboards: ["Open Dashboards", "dashboards"], jobs: ["Open Jobs", "jobs"], pipelines: ["Open Pipelines", "pipelines"]}[x.go];
  const names = {notebook: "Open the notebook", query: "Open the query", pipeline: "Create the pipeline"};
  const first = x.needs && L.find(l => l.id === x.needs.lesson), state = h("div");
  if (x.needs) api(`lessons/${id}/missing`).then(({missing: m}) => m && state.replaceChildren(m.length ? h("span.st.bad", "✕ Not there yet: " + m.join(", ")) : h("span.st.ok", "✓ Everything is there. You can start.")));
  const part = (key, title, ...kids) => h("section.part", {id: "part-" + key}, h("h2", title), kids);
  const more = (key, title, intro, xs) => xs.length ? part(key, title, h("p.sub", intro), xs.map(q => h("details.more", h("summary", q.title), markdown(q.text)))) : null;
  const jump = [["idea", "The idea", T.idea], ["do", "Do it", true], ["check", "Check your work", true], ["code", "Read the code", T.code.length], ["try", "Try it yourself", T.try.length], ["ask", "Test yourself", T.questions.length], ["more", "More about it", T.more.length]].filter(p => p[2]);
  return [h("p", h("a", {href: "#/learn"}, "Learn"), " / ", x.track), head((x.n ? `${x.n} · ` : "") + x.title, h("span", x.goal, x.pages && h("span.pages", " You use: ", x.pages.map(pageOf))), x.done && h("span.st.ok", "✓ Done")),
    h("div.jump", jump.map(([k, t]) => btn(t, () => $("#part-" + k).scrollIntoView({behavior: "smooth"})))),
    x.needs && h("div.before", h("b", "Before you start"), h("div", first && ["First finish ", h("a", {href: "#/learn/" + first.id}, first.title), ". "], inlineCode(x.needs.why)), state),
    T.idea && part("idea", T.known ? "What is new for you" : "The idea", T.known && markdown(T.known), markdown(T.idea)),
    part("do", "Do it",
      h("div.row", x.has.map((k, n) => btn(names[k], async () => { const o = await open(); if (k === "pipeline") go("pipeline/" + o.pipeline); else if (k === "query") go("sql/" + o.queries.join(",")); else go("nb/" + o.notebooks[0]); }, n ? "" : "pri")), where && x.go !== "pipelines" && h("a", {href: "#/" + where[1]}, where[0])),
      files(x),
      h("ol.steps", T.steps.map(s => h("li", h("b", s.title), markdown(s.do || ""), s.happens && h("div.what", h("span.lab", "What happens"), markdown(s.happens)), s.where && h("div.what.where", h("span.lab", "Where to find it"), markdown(s.where)), s.why && h("div.what.why", h("span.lab", "Why"), markdown(s.why))))),
      x.note && h("p.sub", x.note), x.real && h("p.sub", x.real)),
    h("h2", {id: "part-check"}, "Check your work"),
    x.checks.length ? [btn("Check my work", async e => { const b = e.target; b.disabled = true; res.replaceChildren(h("p.sub", "Looking at your tables…")); try { const r = await api(`lessons/${id}/check`, {}); res.replaceChildren(...r.checks.map(c => h("div.check", h("span.st." + (c.ok ? "ok" : "bad"), c.ok ? "✓" : "✕"), h("div", c.label, !c.ok && h("div.sub", c.error ? c.error : `Found ${JSON.stringify(c.got)}, expected ${JSON.stringify(c.want)}`)))), r.checks.every(c => c.ok) ? h("p.st.ok", "All correct. This lesson is done.") : h("p.sub", "Not there yet. Look at the lines with ✕.")); } catch (err) { res.replaceChildren(h("div.err", err.message)); } finally { b.disabled = false; } }), res]
      : btn(x.done ? "Mark as not done" : "Mark as done", async () => { await api(`lessons/${id}/done`, {}); route(); }),
    x.n && h("p.enough", h("b", "That is enough to go on."), " Everything below is extra. ", L[i + 1].n ? h("a", {href: "#/learn/" + L[i + 1].id}, `Next: ${L[i + 1].n} · ${L[i + 1].title}`) : h("a", {href: "#/learn"}, "Back to the list")),
    more("code", "Read the code", "The parts of the code that are new in this lesson. Click one to open it.", T.code),
    more("try", "Try it yourself", "Small experiments, for after the check. Paste the code into a new query, or into a new cell.", T.try),
    more("ask", "Test yourself", "Say your answer aloud. Then open the question, and compare.", T.questions),
    more("more", "More about it", "Background, for when you need it.", T.more),
    h("p.sub", {style: "margin-top:20px"}, "To read more afterwards, in your notes: " + x.ref), h("div.row", (x.n ? x.n > 1 : false) && h("a", {href: "#/learn/" + L[i - 1].id}, "Previous: " + L[i - 1].title), h("span.grow"), x.n && L[i + 1].n ? h("a", {href: "#/learn/" + L[i + 1].id}, "Next: " + L[i + 1].title) : h("a", {href: "#/learn"}, "All lessons")), at && jumpTo(at)];
}

// ---------------------------------------------------------------- SQL editor
function seeIt(sql, at) {             // after a CREATE: where to find the new thing
  const m = sql.replace(/^\s*(--.*\n\s*)+/, "").replaceAll("`", "").match(/^CREATE\s+(?:OR\s+REPLACE\s+)?(TABLE|VIEW|VOLUME)\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.]+)/i); if (!m) return null;
  const p = m[2].toLowerCase().split("."), full = [at.catalog, at.schema].slice(0, 3 - p.length).concat(p).join("."), what = m[1].toLowerCase();
  return h("p.meta", `The ${what} is here: `, h("a", {href: "#/catalog/" + (what === "volume" ? "vol/" : "") + full}, "Catalog, " + full));
}
async function sqlEditor(arg) {
  const qs = await api("queries"), ids = (arg || "").split(",").filter(Boolean), q = qs.find(x => x.id === ids[0]) || {name: "", sql: ids.length ? "" : localStorage.labDraft || "SELECT pickup_zip, count(*) AS trips\nFROM samples.nyctaxi.trips\nGROUP BY pickup_zip\nORDER BY trips DESC;"};
  const name = h("input.title-in", {type: "text", value: q.name, placeholder: "Untitled query", "aria-label": "Query name"}), host = h("div.editor"), out = h("div"), where = h("span.sub", "workspace.default"), params = h("div.row");
  let cm, busy = false; const tab = q.id || "main";
  const text = () => cm.somethingSelected() ? cm.getSelection() : cm.getValue();
  const marks = () => [...new Set([...cm.getValue().replace(/'(?:[^'\\]|\\.)*'|--.*$/gm, "").matchAll(/(?<![:\w]):([a-z_]\w*)/gi)].map(m => m[1]))];
  const drawParams = () => { const m = marks(); if (m.join() === params.dataset.m) return; params.dataset.m = m.join(); params.replaceChildren(...m.map(n => h("label", n + " ", h("input", {name: n, size: 14, placeholder: "value"})))); };
  const run = guard(async () => {
    if (busy) return; busy = true; runB.disabled = true; stopB.hidden = false; out.replaceChildren(h("p.st.run", "● Running"));
    try {
      const r = await api("sql", {sql: text(), tab, name: name.value, params: Object.fromEntries([...params.querySelectorAll("input")].map(i => [i.name, i.value]))});
      where.textContent = r.catalog + "." + r.schema;
      out.replaceChildren(...r.results.map(x => h("div.box", h("p.meta", {style: "margin:0 0 6px"}, x.sql.replace(/^\s*(--.*\n\s*)+/, "").replace(/\s+/g, " ").slice(0, 110)), result(x), seeIt(x.sql, r))), ...(r.error ? [h("div.err", {role: "alert"}, r.error)] : []), ...(!r.results.length && !r.error ? [h("p.sub", "There is no statement to run.")] : []));
      drawTree();
    } catch (e) { out.replaceChildren(h("div.err", e.message)); } finally { busy = false; runB.disabled = false; stopB.hidden = true; }
  });
  const runB = btn("Run", run, "pri", {title: "Cmd or Ctrl + Enter. Runs the selection, if there is one"}), stopB = btn("Stop", () => api("sql/cancel", {tab}), "", {hidden: true});
  const save = async () => { const r = await api("queries", {id: q.id, name: name.value, sql: cm.getValue()}); toast("Saved"); if (!q.id) { localStorage.removeItem("labDraft"); go("sql/" + r.id); } };
  const pick = h("select", {"aria-label": "Saved queries", onchange: () => go("sql/" + pick.value)}, h("option", {value: ""}, "Saved queries"), qs.map(x => h("option", {value: x.id, selected: x.id === q.id}, x.name)));
  const treeBox = h("div.tree"), drawTree = async () => treeBox.replaceChildren(...tree(await api("catalog"), null, n => { cm.replaceSelection(n); cm.focus(); }));
  setTimeout(() => { cm = editor(host, q.sql, "sql", {"Cmd-Enter": run, "Ctrl-Enter": run, "Shift-Enter": run}); cm.on("change", () => { drawParams(); if (!q.id) localStorage.labDraft = cm.getValue(); }); drawParams(); });
  drawTree().catch(() => {});
  return [head(name, h("span", "Default place for names without a catalog: ", where)), ids.length > 1 && h("p", "This lesson has several queries: ", ids.map((k, n) => [n ? ", " : "", h("a", {href: "#/sql/" + [k, ...ids.filter(z => z !== k)].join(",")}, (qs.find(z => z.id === k) || {}).name || k)])),
    h("div.split", treeBox, h("div", h("div.row", {style: "margin-bottom:8px"}, runB, stopB, btn("Save", save), pick, btn("New", () => { localStorage.removeItem("labDraft"); go("sql"); }), q.id && del("queries", q.id, "sql")), host, params, out))];
}

// ---------------------------------------------------------------- Catalog
function tree(T, on, insert) {
  const link = (full, label, sub, href) => insert ? h("a", {href: "#", title: "Put this name in the query", onclick: e => { e.preventDefault(); insert(full); }}, label, " ", h("small", sub)) : h("a" + (on === full ? ".on" : ""), {href}, label, " ", h("small", sub));
  const KIND = {MANAGED: "", VIEW: "view", STREAMING_TABLE: "streaming table", MATERIALIZED_VIEW: "materialized view"};
  const openS = JSON.parse(sessionStorage.labTree || "{}");
  const fold = (key, label, kids, force) => { const d = h("details", {open: force || openS[key], ontoggle: () => { openS[key] = d.open; sessionStorage.labTree = JSON.stringify(openS); }}, h("summary", label), kids); return d; };
  return T.map(c => fold(c.name, c.name, c.schemas.map(s => { const p = c.name + "." + s.name; return fold(p, s.name, [s.tables.map(t => link(p + "." + t.name, t.name, KIND[t.kind], `#/catalog/${p}.${t.name}`)), s.volumes.map(v => link("/Volumes/" + (p + "." + v).replaceAll(".", "/") + "/", v, "volume", `#/catalog/vol/${p}.${v}`)), !s.tables.length && !s.volumes.length && h("a", h("small", "empty"))], on && on.startsWith(p + ".")); }), c.name === "workspace" || (on && on.startsWith(c.name + "."))));
}
const ABOUT = {workspace: "Your own schemas, tables, and files. Most lessons put their results here. It isn't the page Workspace, which holds your notebooks.", samples: "Practice data: taxi trips, and customers with orders. The simulator made it at the first start, with invented rows, so that you can ask questions at once. You can read it, but not change it."};
async function catalog(a, b) {
  const T = await api("catalog"), vol = a === "vol", name = vol ? b : a;
  const right = h("div", name ? h("p.sub", "Loading…") : [head("Catalog", "Choose a table or a volume on the left. Names have three parts: catalog, schema, and table."), table(["Catalog", "What it is"], T.map(c => [h("b", c.name), ABOUT[c.name] || "Made by a lesson, or by you."])), h("p", {style: "margin-top:12px"}, h("a", {href: "#/learn/places"}, "Read more in the lesson Find your way"))]);
  if (name) (vol ? volume(name) : tablePage(name)).then(x => right.replaceChildren(...x.flat(9).filter(Boolean))).catch(e => right.replaceChildren(h("div.err", e.message)));
  return [h("div.split", h("div.tree", tree(T, name)), right)];
}
async function tablePage(name) {
  const t = await api("table/" + enc(name)), d = t.detail || {}, link = n => n ? h("a", {href: "#/catalog/" + n}, n) : h("span.sub", "a query, without a result table");
  const lin = (rows, empty) => table(["Table", "Used by", "When"], rows.map(r => [link(r.name), `${r.kind}: ${r.entity}`, r.at]), empty);
  const kind = {MANAGED: "Managed Delta table", VIEW: "View", STREAMING_TABLE: "Streaming table", MATERIALIZED_VIEW: "Materialized view"}[t.kind] || "";
  return [head(name, kind + (d.numFiles != null ? `, ${d.numFiles} file${d.numFiles === 1 ? "" : "s"}, ${(d.sizeInBytes / 1024).toFixed(1)} KB` : ""), btn("Query it", () => { localStorage.labDraft = `SELECT *\nFROM ${name}\nLIMIT 100;`; go("sql"); })),
    t.folder && h("details.more", h("summary", "Where is this table, and who made it?"), whereIs([["In your code", h("code", name)], ["In Databricks", "A managed table is a folder in cloud storage. Unity Catalog chooses the folder, and you never open it. You always use the name."], ["On this computer", [place(t.folder), h("span.sub", "It holds Parquet files with the rows, and the folder _delta_log with the history. Look, but change nothing there by hand.")]], ["Made by", name.startsWith("samples.") ? "The simulator, at its first start." : whoMade(t.made)]])),
    name.startsWith("samples.") && h("p.sub", "Practice data with invented rows. The simulator made this table at its first start. You can read it, but not change it."),
    tabs([["Columns", () => table(["Name", "Type", "Comment"], t.columns.map(c => [h("span", c.name, t.masks[c.name.toLowerCase()] && h("span.sub", " (masked)")), h("code", c.type), c.comment || ""]))],
      ["Sample data", () => t.sample ? result(t.sample) : h("div.err", t.sample_error)],
      t.history && ["History", () => [h("p.sub", `Read an old version with VERSION AS OF. Go back with RESTORE TABLE ${name} TO VERSION AS OF …`), result(t.history)].reduce((f, k) => (f.append(k), f), h("div"))],
      ["Lineage", () => h("div", h("h3", "Comes from"), lin(t.upstream, "No table was recorded as a source."), h("h3", "Feeds"), lin(t.downstream, "Nothing has read this table yet."))],
      ["Permissions", () => h("div", h("p.sub", "You own everything here. Groups need USE CATALOG, USE SCHEMA, and SELECT to read a table."), table(["Principal", "Privilege", "On"], t.grants.map(g => [g.principal, g.privilege, `${g.kind.toLowerCase()} ${g.name}`]), "Nobody else has access."), t.row_filter && h("p", "Row filter: " + t.row_filter.function))],
      ["Details", () => h("div", table(["Property", "Value"], Object.entries(d).map(([k, v]) => [k, String(v ?? "")])), t.ddl && h("pre.code", t.ddl))]].filter(Boolean))];
}
async function volume(name) {
  const root = "/Volumes/" + name.replaceAll(".", "/"), box = h("div"), view = h("div");
  const draw = async path => {
    const F = await api("files?path=" + enc(path));
    box.replaceChildren(h("p", h("code", path), path !== root && btn("Up", () => draw(path.replace(/\/[^/]+\/?$/, "")), "link")), table(["Name", "Size", "Changed", ""], F.map(f => [f.dir ? btn(f.name, () => draw(f.path.replace(/\/$/, "")), "link") : btn(f.name, async () => view.replaceChildren(h("h3", f.name), h("pre.code", (await api("files/content?path=" + enc(f.path))).text)), "link"), f.dir ? "" : f.size + " B", new Date(f.at * 1000).toLocaleString(), f.dir ? "" : h("div.row", h("a", {href: "/api/files/content?download=1&path=" + enc(f.path)}, "Download"), btn("Delete", async e => { if (sure(e.target, "Delete this file?")) { await api("files/delete", {path: f.path}); draw(path); } }, "danger"))]), "This folder is empty."));
  };
  await draw(root);
  const V = await api("volume/" + name);
  return [head(name, "Volume. It holds files, and a table holds rows.", h("a", {href: "#/ingest/" + name}, "Upload files")), h("div.box", volumeIs(name, V)), h("h2", "Files"), h("div.scroll.wide", box), view];
}
const volumeIs = (name, V) => whereIs([["In your code", h("code", `/Volumes/${name.replaceAll(".", "/")}/`)], ["In Databricks", "A folder in the cloud storage of your company. Your code never uses its real address, only the path above."], ["On this computer", [place(V.folder), h("span.sub", "The simulator uses this folder in place of cloud storage. A file that you put there by hand is in the volume, too.")]], ["Made by", whoMade(V.made)]]);

// ---------------------------------------------------------------- Ingest
async function ingest(vol) {
  const T = await api("catalog"), vols = T.flatMap(c => c.schemas.flatMap(s => s.volumes.map(v => `${c.name}.${s.name}.${v}`)));
  const pick = h("select", vols.map(v => h("option", {selected: v === (vol || sessionStorage.labVol)}, v))), out = h("div"), file = h("input", {type: "file", multiple: true, hidden: true});
  const made = h("input", {type: "text", placeholder: "workspace.default.landing"});
  const make = async () => { const n = made.value.trim(); if (!/^\w+\.\w+\.\w+$/.test(n)) throw new Error("Write catalog.schema.volume, such as workspace.shop_demo.landing"); const r = await api("sql", {tab: "ingest", sql: `CREATE SCHEMA IF NOT EXISTS ${n.split(".").slice(0, 2).join(".")}; CREATE VOLUME IF NOT EXISTS ${n}`}); if (r.error) throw new Error(r.error); sessionStorage.labVol = n; toast(`The volume ${n} is there now. The box on this page shows where it is.`); go("ingest/" + n); };
  const where = h("div.box"), drawWhere = async () => {
    const v = pick.value; if (!v) return; sessionStorage.labVol = v;
    const root = "/Volumes/" + v.replaceAll(".", "/"), [V, F] = await Promise.all([api("volume/" + v), api("files?path=" + enc(root))]); if (v !== pick.value) return;
    where.replaceChildren(h("h2", {style: "margin-top:0"}, "Where is this volume?"), h("p.sub", "A volume is a folder for files. A table holds rows, and a volume holds the files that you load into tables. ", h("a", {href: "#/learn/places"}, "Lesson 2 explains both.")), volumeIs(v, V),
      h("b", F.length ? "In it now" : "It is still empty."), F.length ? h("ul", F.slice(0, 8).map(f => h("li", f.name, f.dir ? h("span.sub", " folder") : h("span.sub", ` ${f.size} bytes, ${new Date(f.at * 1000).toLocaleString()}`))), F.length > 8 && h("li.sub", `and ${F.length - 8} more`)) : h("p.sub", "Drop a file in the field above, or use the practice file of ", h("a", {href: "#/learn/uc1"}, "lesson 4"), "."),
      h("div.row", h("a", {href: "#/catalog/vol/" + v}, "Open it in Catalog"), F.length > 0 && h("a", {href: "#/learn/uc2"}, "Next: load the files into a table (lesson 5)")));
  };
  pick.onchange = guard(drawWhere);
  const send = guard(async files => {
    if (!files.length) return; sessionStorage.labVol = pick.value;
    const f = new FormData(); f.append("volume", pick.value); [...files].forEach(x => f.append("files", x));
    const r = await api("files/upload", f, true), v = pick.value; toast("Uploaded: " + r.saved.join(", ")); drawWhere().catch(() => {});
    out.replaceChildren(h("h2", "Uploaded to " + v), ...r.saved.map(n => {
      const target = h("input", {type: "text", value: v.split(".").slice(0, 2).join(".") + "." + n.replace(/\.\w+$/, "").toLowerCase().replace(/\W+/g, "_")}), over = h("input", {type: "checkbox"}), res = h("div"), fmt = n.split(".").pop().toLowerCase();
      return h("div.box", h("b", n), !["csv", "json", "parquet"].includes(fmt) ? h("p.sub", "The file is in the volume.") : [h("p.sub", "The file is in the volume. You can load it with COPY INTO, or make a table from it now:"), h("div.row", target, h("label", over, " Replace the table if it exists"), btn("Create table", async () => { let q; res.replaceChildren(h("p.sub", "Creating…")); try { q = await api("ingest/table", {path: `/Volumes/${v.replaceAll(".", "/")}/${n}`, table: target.value.trim(), format: fmt, replace: over.checked}); } catch (e) { return res.replaceChildren(h("div.err", e.message)); } res.replaceChildren(h("p", "Created ", h("a", {href: "#/catalog/" + q.table}, q.table), " with this SQL:"), h("pre.code", q.sql)); })), res]);
    }));
  });
  file.onchange = () => send(file.files);
  const drop = h("div.drop", {ondragover: e => { e.preventDefault(); drop.classList.add("over"); }, ondragleave: () => drop.classList.remove("over"), ondrop: e => { e.preventDefault(); drop.classList.remove("over"); send(e.dataTransfer.files); }}, h("p", {style: "margin:0 auto 10px"}, "Drop small CSV, JSON, or Parquet files here"), btn("Choose files", () => file.click(), "pri"), file);
  await drawWhere();
  return [head("Ingest data", "Upload files to a volume. Then load them with COPY INTO, Auto Loader, or a pipeline."), vols.length ? [h("div.form", h("label", "Volume"), pick), drop] : h("p", "There is no volume yet. A volume is a folder for files, and a file needs one before you can upload it. Make one below. The lessons use the name ", h("code", "workspace.shop_demo.landing"), "."), out, vols.length > 0 && where, h("h2", "Make a new volume"), h("p.sub", "It is a new, empty folder. Its name has three parts: catalog, schema, and volume."), h("div.form", h("label", "Name"), h("div.row", {style: "flex-wrap:nowrap"}, made, btn("Create", make)))];
}

// ---------------------------------------------------------------- Workspace and notebooks
async function workspace() {
  const N = await api("notebooks"), file = h("input", {type: "file", accept: ".ipynb,.py,.sql", hidden: true});
  file.onchange = guard(async () => { const f = file.files[0]; if (!f) return; const t = await f.text(), ext = f.name.split(".").pop(), name = f.name.replace(/\.\w+$/, ""); const r = await api("notebooks", ext === "ipynb" ? {name, ipynb: t} : {name, source: t, language: ext === "sql" ? "sql" : "python"}); go("nb/" + r.id); });
  const make = l => btn("New " + (l === "sql" ? "SQL" : "Python") + " notebook", async () => go("nb/" + (await api("notebooks", {language: l})).id), l === "python" ? "pri" : "");
  return [head("Workspace", "Your notebooks: the code. Tables and files are on the page Catalog, also those in the catalog named workspace. A lesson copies its notebook here when you open it.", make("python"), make("sql"), btn("Import", () => file.click(), "", {title: ".ipynb, or a Databricks .py or .sql file"}), file), table(["Name", "Language", "Comes from", "Changed"], N.map(n => [h("a", {href: "#/nb/" + n.id}, n.name), n.language === "sql" ? "SQL" : "Python", n.lesson ? lessonLink(n.lesson) : "You, or an import", n.changed || ""]), "There are no notebooks yet. Open a lesson under Learn, or make a new one.")];
}
async function notebook(id) {
  let nb = await api("notebooks/" + id), dirty = false, timer; const cells = new Map(), box = h("div"), wbox = h("div.row.widgets"), st = h("span.sub");
  const name = h("input.title-in", {type: "text", value: nb.name, "aria-label": "Notebook name", onchange: () => save()});
  const lang = h("select", {"aria-label": "Default language", onchange: () => { nb.language = lang.value; save(); draw(); }}, h("option", {value: "python"}, "Python"), h("option", {value: "sql"}, "SQL")); lang.value = nb.language;
  const src = () => nb.cells.map(c => ({id: c.id, source: cells.get(c.id)?.cm ? cells.get(c.id).cm.getValue() : c.source}));
  const save = async () => { clearTimeout(timer); dirty = false; nb.cells.forEach((c, i) => c.source = src()[i].source); await api("notebooks/" + id, {name: name.value, language: lang.value, cells: src()}); };
  const later = () => { dirty = true; clearTimeout(timer); timer = setTimeout(() => save().catch(e => toast(e.message)), 900); };
  cleanups.push(() => { if (dirty) save().catch(() => {}); });
  const kind = s => { const m = s.match(/^\s*%(\w+)/); return m ? m[1] : nb.language; };
  const wvals = () => Object.fromEntries([...wbox.querySelectorAll("[name]")].map(i => [i.name, i.value]));
  let watching = false, last = nb;
  const watch = () => { if (watching) return; watching = true; poll(async () => { const r = await api("notebooks/" + id); update(r); if (!r.busy) { watching = false; return false; } }, 400); };
  const run = async (ids, fresh) => { await save(); await api(`notebooks/${id}/run`, {cells: ids, fresh, widgets: wvals()}); stopB.hidden = false; watch(); };
  const update = r => {
    last = r;
    stopB.hidden = !r.busy; allB.disabled = r.busy;
    st.textContent = r.busy ? "Running" : r.attached ? "Attached to Spark" : "Not attached. The first run starts a session";
    r.cells.forEach(c => { const v = cells.get(c.id); if (!v || !v.outs) return; const key = JSON.stringify([c.outputs, c.state]); if (v.key !== key) { v.key = key; v.outs.replaceChildren(...outputs(c.outputs)); v.st.replaceChildren(c.state ? state(c.state) : "", c.state === "done" || c.state === "error" ? ` ${c.seconds} s` : ""); } });
    const wk = JSON.stringify(r.widgets); if (wbox.dataset.k !== wk) { wbox.dataset.k = wk; wbox.replaceChildren(...Object.entries(r.widgets).map(([n, w]) => h("label", w.label + " ", w.kind === "dropdown" ? h("select", {name: n}, w.choices.map(c => h("option", {selected: c === w.value}, c))) : h("input", {name: n, value: w.value})))); }
  };
  const add = (at, source) => { const c = {id: "new" + Math.random().toString(36).slice(2), source: source || "", outputs: [], state: null}; nb.cells.forEach((x, i) => x.source = src()[i].source); nb.cells.splice(at, 0, c); const saved = save(); draw(); cells.get(c.id)?.edit?.(); return saved; };
  const cellView = c => {
    const v = {}; cells.set(c.id, v); const k = kind(c.source), ed = h("div.ed"), at = () => nb.cells.findIndex(x => x.id === c.id);
    v.st = h("span"); v.outs = h("div.outs", {"aria-live": "polite"});
    const step = guard(async () => { await run([c.id]); const n = cells.get(nb.cells.slice(at() + 1).find(x => kind(x.source) !== "md")?.id); n?.edit?.(); });
    const keys = {"Shift-Enter": step, "Cmd-Enter": guard(() => run([c.id])), "Ctrl-Enter": guard(() => run([c.id]))};
    const move = d => async () => { const i = at(), j = i + d; if (j < 0 || j >= nb.cells.length) return; await save(); [nb.cells[i], nb.cells[j]] = [nb.cells[j], nb.cells[i]]; await save(); draw(); };
    const bar = h("div.bar", k !== "md" && btn("Run", () => run([c.id]), "", {title: "Shift + Enter"}), h("span", {sql: "SQL", python: "Python", md: "Text", pip: "pip", run: "Run", fs: "Files"}[k] || k), v.st, h("span.grow"), btn("+ Code", () => add(at() + 1), "link"), btn("+ Text", () => add(at() + 1, "%md\n"), "link"), btn("↑", move(-1), "link", {"aria-label": "Move up"}), btn("↓", move(1), "link", {"aria-label": "Move down"}), btn("Delete", async e => { if (!sure(e.target, "Sure?")) return; if (nb.cells.length < 2) return toast("A notebook needs one cell."); await save(); nb.cells.splice(at(), 1); await save(); draw(); }, "link"));
    const el = h("div.cell" + (k === "md" ? ".md" : ""), bar, ed, v.outs);
    if (k === "md") {
      const read = h("div.md-body", {tabIndex: 0, title: "Double-click to edit", ondblclick: () => v.edit(), onkeydown: e => { if (e.key === "Enter") { e.preventDefault(); v.edit(); } }}, markdown(c.source.replace(/^\s*%md[ \t]*\n?/, "")));
      ed.append(read); v.outs = null;
      v.edit = () => { ed.replaceChildren(); const cm = v.cm = editor(ed, c.source, "text", {"Shift-Enter": () => cm.getInputField().blur()}); cm.setOption("mode", null); cm.on("change", later); cm.on("blur", () => { c.source = cm.getValue(); v.cm = null; if (kind(c.source) !== "md") return save().then(draw); later(); el.replaceWith(cellView(c)); }); cm.focus(); cm.setCursor(cm.lineCount(), 0); };
    } else setTimeout(() => { const cm = v.cm = editor(ed, c.source, k === "sql" ? "sql" : "python", keys); cm.on("change", () => { c.source = cm.getValue(); later(); }); cm.on("blur", () => setTimeout(() => { const n = kind(cm.getValue()); if (n !== k && el.isConnected) { c.source = cm.getValue(); if (n === "md") v.cm = null; save(); el.replaceWith(cellView(c)); update(last); } }, 250)); /* later, so that the click that took the focus still reaches its button */ v.edit = () => cm.focus(); if (v.want) cm.focus(); }), v.edit = () => v.want = true;
    return el;
  };
  const draw = () => { cells.clear(); box.replaceChildren(...nb.cells.map(cellView), h("div.row", btn("+ Code", () => add(nb.cells.length)), btn("+ Text", () => add(nb.cells.length, "%md\n")))); setTimeout(() => api("notebooks/" + id).then(r => { update(r); if (r.busy) watch(); }).catch(() => {}), 30); };
  const allB = btn("Run all", () => run(null, true), "pri", {title: "Runs every cell in a new session"}), stopB = btn("Stop", () => api(`notebooks/${id}/stop`, {}), "", {hidden: true});
  draw();
  return [head(name, st, allB, stopB, lang, btn("Clear and restart", async () => { await save(); await api(`notebooks/${id}/reset`, {}); route(); }), h("a", {href: `/api/notebooks/${id}/export`}, "Export .ipynb"), btn("Schedule", () => { sessionStorage.labJob = JSON.stringify({name: name.value, tasks: [{key: name.value.replace(/\W+/g, "_"), type: "notebook", target: id, depends_on: [], retries: 0}]}); go("job/new"); }), del("notebooks", id, "workspace")), wbox, box];
}

// ---------------------------------------------------------------- Pipelines
function dag(T) {
  const by = Object.fromEntries(T.map(t => [t.name, t])), depth = {};
  const d = n => depth[n] ??= (depth[n] = 0, 1 + Math.max(-1, ...(by[n].reads || []).filter(r => by[r] && r !== n).map(d)));
  T.forEach(t => d(t.name)); const cols = []; T.forEach(t => (cols[depth[t.name]] ||= []).push(t));
  const nodes = {}, svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const el = h("div.dag", svg, cols.map(c => h("div.col", (c || []).map(t => nodes[t.name] = h("div.node", h("b", t.name), h("span.sub", t.kind), h("div", state(t.state), t.seconds != null && h("span.sub", ` ${t.seconds} s`)), t.written != null && h("div.sub", `${t.written} new, ${t.rows ?? "?"} in total`), (t.expectations || []).map(x => h("div.sub", `${x.name}: ${x.failed} ${{drop: "dropped", fail: "failed", warn: "counted"}[x.action]}`)))))));
  requestAnimationFrame(() => { const b = el.getBoundingClientRect(); svg.setAttribute("width", el.scrollWidth); svg.setAttribute("height", el.scrollHeight); T.forEach(t => (t.reads || []).forEach(r => { if (!nodes[r] || r === t.name) return; const p = nodes[r].getBoundingClientRect(), q = nodes[t.name].getBoundingClientRect(), x1 = p.right - b.left + el.scrollLeft, y1 = p.top + p.height / 2 - b.top, x2 = q.left - b.left + el.scrollLeft, y2 = q.top + q.height / 2 - b.top, l = document.createElementNS(svg.namespaceURI, "path"); l.setAttribute("d", `M${x1},${y1}C${x1 + 17},${y1} ${x2 - 17},${y2} ${x2},${y2}`); l.setAttribute("stroke", "#8c99a5"); l.setAttribute("fill", "none"); svg.append(l); })); });
  return el;
}
async function pipelines() {
  const P = await api("pipelines");
  return [head("Pipelines", "Declare the tables you want. The pipeline works out the order, and what is new.", btn("New pipeline", async () => go("pipeline/" + (await api("pipelines", {name: "New pipeline", files: [{name: "transformations.sql", language: "sql", code: "-- CREATE OR REFRESH STREAMING TABLE ... AS SELECT * FROM STREAM read_files('/Volumes/...', format => 'csv', header => true);\n"}]})).id), "pri")),
    table(["Name", "Writes to", "Last update"], P.map(p => [h("a", {href: "#/pipeline/" + p.id}, p.name), `${p.catalog}.${p.schema}`, p.updates[0] ? h("span", state(p.updates[0].state), " " + p.updates[0].started) : "Never run"]), "There are no pipelines yet. Lesson 12 under Learn makes one for you.")];
}
async function pipeline(id) {
  const p = await api("pipelines/" + id), T = await api("catalog"), name = h("input.title-in", {type: "text", value: p.name, "aria-label": "Pipeline name"}), run = h("div"), eds = [];
  const place = h("select", {"aria-label": "Default catalog and schema"}, T.filter(c => c.name !== "samples").flatMap(c => c.schemas.map(s => h("option", {selected: c.name === p.catalog && s.name === p.schema}, c.name + "." + s.name))));
  const files = h("div"), drawFiles = () => { eds.length = 0; files.replaceChildren(...p.files.map((f, i) => { const host = h("div.editor"); setTimeout(() => { eds[i] = editor(host, f.code, f.language); eds[i].on("change", () => f.code = eds[i].getValue()); }); return h("div", h("div.row", h("b", f.name), p.files.length > 1 && btn("Remove", e => { if (sure(e.target, "Remove this file?")) { p.files.splice(i, 1); drawFiles(); } }, "link")), host); })); };
  const save = () => { const [c, s] = place.value.split("."); return api("pipelines", {id, name: name.value, catalog: c, schema: s, files: p.files}); };
  const drawRun = q => { const u = q.updates[0]; runB.disabled = fullB.disabled = !!q.running; run.replaceChildren(...(u ? [h("div.row", state(u.state), h("span.sub", `${u.full ? "Full refresh" : "Update"} started ${u.started}${u.seconds != null ? `, ${u.seconds} s` : ""}`)), u.error && h("div.err", {role: "alert"}, u.error), u.tables.length ? dag(u.tables) : ""].filter(Boolean) : [h("p.sub", "This pipeline hasn't run yet.")])); };
  const start = async full => { await save(); await api(`pipelines/${id}/run`, {full}); runB.disabled = fullB.disabled = true; watch(); };
  const watch = () => poll(async () => { const q = await api("pipelines/" + id); drawRun(q); if (!q.running) return false; }, 700);
  const runB = btn("Run pipeline", () => start(false), "pri"), fullB = btn("Full refresh", async e => { if (sure(e.target, "Empty the tables and reload?")) await start(true); }, "", {title: "Empties the tables and reads every file again"});
  const addFile = l => btn(l === "sql" ? "+ SQL file" : "+ Python file", () => { p.files.push({name: `file_${p.files.length + 1}.${l === "sql" ? "sql" : "py"}`, language: l, code: l === "sql" ? "" : "from pyspark import pipelines as dp\n"}); drawFiles(); });
  drawFiles(); setTimeout(() => { drawRun(p); if (p.running) watch(); });
  return [head(name, null, runB, fullB, btn("Save", async () => { await save(); toast("Saved"); }), btn("Schedule", async () => { await save(); sessionStorage.labJob = JSON.stringify({name: name.value, tasks: [{key: name.value.replace(/\W+/g, "_"), type: "pipeline", target: id, depends_on: [], retries: 0}]}); go("job/new"); }), del("pipelines", id, "pipelines")), h("div.form", h("label", "Default catalog and schema"), place), run, h("h2", "Code"), files, h("div.row", addFile("sql"), addFile("python"))];
}

// ---------------------------------------------------------------- Jobs
const trig = t => !t || !t.type ? "By hand" : (t.paused ? "Paused: " : "") + {daily: `every day at ${t.at}`, hourly: `every hour at minute ${t.minute || 0}`, minutes: `every ${t.every || 5} minutes`, file: `when a file arrives in ${t.path}`}[t.type];
async function jobs() {
  const J = await api("jobs");
  return [head("Jobs", "A job runs tasks in the right order, at the right time. Schedules work while the lab is running.", btn("New job", () => { delete sessionStorage.labJob; go("job/new"); }, "pri")),
    table(["Name", "Starts", "Next run", "Last run", ""], J.map(j => [h("a", {href: "#/job/" + j.id}, j.name), trig(j.trigger), j.next || "", j.runs[0] ? h("a", {href: "#/run/" + j.runs[0].id}, state(j.runs[0].state), " " + j.runs[0].started) : "Never", btn("Run now", async () => go("run/" + (await api(`jobs/${j.id}/run`, {})).id))]), "There are no jobs yet. Make one from a notebook, a query, or a pipeline.")];
}
async function job(id) {
  const [J, N, Q, P] = await Promise.all(["jobs", "notebooks", "queries", "pipelines"].map(x => api(x)));
  const j = id === "new" ? {name: "New job", tasks: [], params: {}, trigger: {}, notify: "", runs: [], ...JSON.parse(sessionStorage.labJob || "{}")} : J.find(x => x.id === id); if (!j) throw new Error("This job no longer exists.");
  const opts = {notebook: N, sql: Q, pipeline: P}, name = h("input.title-in", {type: "text", value: j.name, "aria-label": "Job name"}), tbox = h("div"), t = {...j.trigger};
  const field = (l, el) => [h("label", l), el];
  const drawTasks = () => tbox.replaceChildren(...j.tasks.map((k, i) => {
    const target = h("select", {onchange: () => k.target = target.value}, opts[k.type].map(o => h("option", {value: o.id, selected: o.id === k.target}, o.name))); if (!opts[k.type].some(o => o.id === k.target)) k.target = opts[k.type][0]?.id;
    return h("div.box", h("div.form", {style: "margin:0"}, field("Task name", h("input", {type: "text", value: k.key, onchange: e => { const old = k.key; k.key = e.target.value.trim().replace(/\W+/g, "_") || old; j.tasks.forEach(z => z.depends_on = z.depends_on.map(x => x === old ? k.key : x)); drawTasks(); }})), field("Type", h("select", {onchange: e => { k.type = e.target.value; k.target = null; drawTasks(); }}, [["notebook", "Notebook"], ["sql", "SQL query"], ["pipeline", "Pipeline"]].map(([v, l]) => h("option", {value: v, selected: v === k.type}, l)))), field("What to run", opts[k.type].length ? target : h("span.sub", "There is nothing of this type yet.")),
      j.tasks.length > 1 && field("Runs after", h("div.row", j.tasks.filter(o => o !== k).map(o => h("label", h("input", {type: "checkbox", checked: k.depends_on.includes(o.key), onchange: e => k.depends_on = e.target.checked ? [...k.depends_on, o.key] : k.depends_on.filter(x => x !== o.key)}), " " + o.key)))), field("Retries", h("input", {type: "number", min: 0, max: 5, value: k.retries || 0, onchange: e => k.retries = Math.max(0, Math.min(5, +e.target.value || 0)), style: "width:80px"})), h("span"), h("div", btn("Remove task", () => { j.tasks.splice(i, 1); j.tasks.forEach(o => o.depends_on = o.depends_on.filter(x => x !== k.key)); drawTasks(); }, "link"))));
  }), btn("+ Add task", () => { let n = j.tasks.length + 1; while (j.tasks.some(x => x.key === "task_" + n)) n++; j.tasks.push({key: "task_" + n, type: "notebook", target: N[0]?.id, depends_on: j.tasks.length ? [j.tasks.at(-1).key] : [], retries: 0}); drawTasks(); }));
  const sbox = h("div"), drawT = () => sbox.replaceChildren(h("div.form", field("Start", h("select", {onchange: e => { t.type = e.target.value; if (t.type === "daily") t.at ||= "06:00"; if (t.type === "minutes") t.every ||= 5; if (t.type === "file") t.path ||= "/Volumes/workspace/shop_demo/landing/"; drawT(); }}, [["", "By hand"], ["daily", "Every day"], ["hourly", "Every hour"], ["minutes", "Every few minutes"], ["file", "When a file arrives"]].map(([v, l]) => h("option", {value: v, selected: v === (t.type || "")}, l)))),
    t.type === "daily" && field("Time on this computer", h("input", {type: "time", value: t.at, onchange: e => t.at = e.target.value})), t.type === "hourly" && field("Minute", h("input", {type: "number", min: 0, max: 59, value: t.minute || 0, onchange: e => t.minute = Math.min(59, Math.max(0, +e.target.value))})), t.type === "minutes" && field("Minutes", h("input", {type: "number", min: 1, max: 720, value: t.every, onchange: e => t.every = Math.max(1, +e.target.value)})), t.type === "file" && field("Folder in a volume", h("input", {type: "text", value: t.path, onchange: e => t.path = e.target.value})), t.type && [h("span"), h("label", h("input", {type: "checkbox", checked: !!t.paused, onchange: e => t.paused = e.target.checked}), " Paused")]));
  const par = h("textarea", {rows: 3, placeholder: "run_date={{job.start_time.iso_date}}", value: Object.entries(j.params || {}).map(([k, v]) => `${k}=${v}`).join("\n")}), mail = h("input", {type: "text", value: j.notify || "", placeholder: "data-team@example.com"});
  const save = async () => { if (!j.tasks.length) throw new Error("Add a task first."); if (j.tasks.some(k => !k.target)) throw new Error("Choose what each task runs."); const r = await api("jobs", {id: j.id, name: name.value, tasks: j.tasks, trigger: t.type ? t : {}, notify: mail.value, params: Object.fromEntries(par.value.split("\n").filter(l => l.includes("=")).map(l => [l.slice(0, l.indexOf("=")).trim(), l.slice(l.indexOf("=") + 1).trim()]))}); delete sessionStorage.labJob; return r; };
  drawTasks(); drawT();
  return [h("p", h("a", {href: "#/jobs"}, "Jobs")), head(name, j.next ? "Next run: " + j.next : null, btn("Run now", async () => { const r = await save(); go("run/" + (await api(`jobs/${r.id}/run`, {})).id); }, "pri"), btn("Save", async () => { const r = await save(); toast("Saved"); go("job/" + r.id); }), j.id && del("jobs", j.id, "jobs")),
    h("h2", "Tasks"), tbox, h("h2", "Schedule or trigger"), sbox, h("h2", "Parameters and notification"), h("div.form", field("Parameters", h("div", par, h("p.meta", "One name=value on each line. Read it as :name in SQL, or with dbutils.widgets.get in Python."))), field("Notify on failure", h("div", mail, h("p.meta", "Nothing is sent. The run page shows the message.")))),
    j.id && [h("h2", "Runs"), table(["Started", "Result", "Seconds", "Started by"], j.runs.map(r => [h("a", {href: "#/run/" + r.id}, r.started), state(r.state), r.seconds ?? "", r.trigger]), "This job hasn't run yet.")]];
}
async function runPage(id) {
  const box = h("div"); let key, openT = {};
  const draw = r => {
    const k = JSON.stringify(r); if (k === key) return; key = k;
    box.replaceChildren(h("p", h("a", {href: "#/jobs"}, "Jobs"), " / ", h("a", {href: "#/job/" + r.job_id}, r.name)), head("Run of " + r.started, h("span", state(r.state), ` ${r.trigger}${r.seconds != null ? `, ${r.seconds} s` : ""}${r.repairs ? `, repaired ${r.repairs} time${r.repairs > 1 ? "s" : ""}` : ""}`), r.state === "RUNNING" ? btn("Cancel", () => api(`jobs/${r.job_id}/cancel`, {})) : r.state !== "SUCCEEDED" && btn("Repair run", async () => { await api(`runs/${id}/repair`, {}); watch(); }, "pri", {title: "Runs only the tasks that failed or were skipped"})),
      Object.keys(r.params || {}).length ? h("p.sub", "Parameters: " + Object.entries(r.params).map(([a, b]) => `${a} = ${b}`).join(", ")) : "", r.email ? h("div.box", h("b", "Email that Databricks would send"), h("div.sub", "To " + r.email.to), h("p", r.email.subject), h("pre.out", r.email.body)) : "",
      ...r.tasks.map(t => h("div.box", h("div.row", h("b", t.key), state(t.state), h("span.sub", `${t.type}${t.seconds != null ? `, ${t.seconds} s` : ""}${t.attempt > 1 ? `, attempt ${t.attempt}` : ""}`)), t.error && h("div.err", t.error), t.outputs?.length ? h("details", {open: openT[t.key] ?? t.state !== "RUNNING", ontoggle: e => openT[t.key] = e.target.open}, h("summary", "Results"), outputs(t.outputs)) : null)));
  };
  const watch = () => poll(async () => { const r = await api("runs/" + id); draw(r); if (r.state !== "RUNNING") return false; }, 700);
  const r = await api("runs/" + id); draw(r); if (r.state === "RUNNING") watch();
  return [box];
}

// ---------------------------------------------------------------- Dashboards
async function dashboards() {
  const D = await api("dashboards");
  return [head("Dashboards", "Charts for people who don't write SQL. Read from Gold tables.", btn("New dashboard", async () => go("dash/" + (await api("dashboards", {name: "New dashboard"})).id), "pri")), table(["Name", "State", "Changed"], D.map(d => [h("a", {href: "#/dash/" + d.id}, d.name), d.published ? "Published" : "Draft", d.changed]), "There are no dashboards yet. Click New dashboard, or follow lesson 10 under Learn.")];
}
async function dash(id, mode) {
  const d = (await api("dashboards")).find(x => x.id === id); if (!d) throw new Error("This dashboard no longer exists.");
  const view = mode === "view", name = view ? d.name : h("input.title-in", {type: "text", value: d.name, "aria-label": "Dashboard name", onchange: () => { d.name = name.value; save(); }}), box = h("div.dash"), form = h("div");
  const save = () => api("dashboards", d);
  const tile = (w, i) => {
    const body = h("div", h("p.sub", "Loading…")); let r, asT = false;
    const paint = () => body.replaceChildren(asT ? grid(r) : chart(r, w));
    api("dashboards/query", {sql: w.sql, name: d.name}).then(x => { r = x; paint(); }).catch(e => body.replaceChildren(h("div.err", e.message)));
    return h("div.box" + (w.wide ? ".wide" : ""), h("div.row", h("b", w.title), h("span.grow"), ["bar", "line"].includes(w.type) && btn("Table", e => { if (!r) return; asT = !asT; e.target.textContent = asT ? "Chart" : "Table"; paint(); }, "link"), !view && [btn("Edit", () => edit(w), "link"), btn("Remove", async e => { if (sure(e.target, "Sure?")) { d.widgets.splice(i, 1); await save(); draw(); } }, "link")]), body);
  };
  const draw = () => box.replaceChildren(...(d.widgets.length ? d.widgets.map(tile) : [h("p.sub", "There are no charts yet. Click Add a visualization.")]));
  const edit = async w => {
    const gold = w || (await api("catalog")).some(c => c.name === "workspace" && c.schemas.some(s => s.name === "shop_demo" && s.tables.some(t => t.name === "daily_sales")));
    const n = {title: "", type: "bar", sql: gold ? "SELECT * FROM workspace.shop_demo.daily_sales" : "SELECT pickup_zip, count(*) AS trips\nFROM samples.nyctaxi.trips\nGROUP BY pickup_zip\nORDER BY pickup_zip", x: "", y: "", ...w}, title = h("input", {type: "text", value: n.title, placeholder: "Paid sales per day, in dollars"}), q = h("textarea", {rows: 4, value: n.sql, style: "font-family:var(--mono);font-size:13px"}), type = h("select", [["bar", "Bar"], ["line", "Line"], ["counter", "Counter"], ["table", "Table"]].map(([v, l]) => h("option", {value: v, selected: v === n.type}, l))), x = h("select"), y = h("select"), wide = h("input", {type: "checkbox", checked: !!n.wide}), prev = h("div"); let r;
    const cur = () => ({title: title.value.trim() || "Untitled chart", type: type.value, sql: q.value, x: x.value, y: y.value, wide: wide.checked});
    const paint = () => r && prev.replaceChildren(chart(r, cur()));
    const load = async () => { try { r = await api("dashboards/query", {sql: q.value, name: d.name}); } catch (e) { r = null; return prev.replaceChildren(h("div.err", e.message)); } const nums = r.columns.filter(c => NUM.test(c.type)); x.replaceChildren(...r.columns.map(c => h("option", {selected: c.name === n.x}, c.name))); y.replaceChildren(...nums.map(c => h("option", {selected: c.name === n.y}, c.name))); if (!n.y && nums.length) y.value = nums.at(-1).name; paint(); };
    [type, x, y].forEach(e => e.onchange = paint);
    form.replaceChildren(h("div.box", h("div.form", h("label", "Title"), title, h("label", "SQL dataset"), h("div", q, !gold && h("p.sub", "A first example, with practice data. ", h("a", {href: "#/learn/uc4"}, "Lesson 10"), " makes a better table for this: workspace.shop_demo.daily_sales."), btn("Run", load)), h("label", "Visualization"), type, h("label", "X axis"), x, h("label", "Y axis, or the number"), y, h("span"), h("label", wide, " Full width")), prev, h("div.row", {style: "margin-top:10px"}, btn(w ? "Save chart" : "Add chart", async () => { if (!r) await load(); if (!r) return; const c = cur(); if (w) Object.assign(w, c); else d.widgets.push(c); await save(); form.replaceChildren(); draw(); }, "pri"), btn("Cancel", () => form.replaceChildren())))); load();
  };
  draw();
  return [view && h("p", h("a", {href: "#/dash/" + id}, "Back to editing")), head(name, d.published ? "Published" : "Draft", !view && [btn("Add a visualization", () => edit(), "pri"), btn(d.published ? "Unpublish" : "Publish", async () => { d.published = !d.published; await save(); if (d.published) go(`dash/${id}/view`); else route(); })], d.published && !view && h("a", {href: `#/dash/${id}/view`}, "View as a reader"), btn("Refresh", draw), !view && del("dashboards", id, "dashboards")), form, box];
}

// ---------------------------------------------------------------- History and compute
const WHAT = [[/^CREATE\s+SCHEMA/, "Makes a schema: a folder in the catalog that groups tables and volumes."], [/^CREATE\s+CATALOG/, "Makes a catalog: the top level, above the schemas."], [/^CREATE\s+VOLUME/, "Makes a volume: a folder for files."], [/^CREATE\s.*\bVIEW\b/, "Makes a view: a saved query with a name. It holds no rows."],
  [/^CREATE\s.*\bTABLE\b.*\bAS\b/, "Makes a table, and fills it with the rows of a query."], [/^CREATE\s.*\bTABLE\b/, "Makes an empty table."], [/^CREATE\s.*\bFUNCTION\b/, "Makes a function that you can use in SQL."], [/^COPY\s+INTO/, "Loads files into a table. It skips the files that it has already loaded."], [/^MERGE/, "Compares new rows with a table: it changes the rows that match, and adds the others."],
  [/^INSERT/, "Adds rows to a table, or replaces them."], [/^UPDATE/, "Changes rows of a table."], [/^DELETE/, "Removes rows from a table."], [/^(DROP|TRUNCATE)/, "Removes a table, a volume, or a schema, or empties a table."], [/^(GRANT|REVOKE)/, "Gives or takes away the right to use something."], [/^RESTORE/, "Brings back an older version of a table."], [/^(OPTIMIZE|VACUUM|ANALYZE)/, "Looks after the files of a table. The rows stay the same."],
  [/^(DESCRIBE|DESC|SHOW|EXPLAIN)/, "Only looks: what is there, or how a query would run."], [/^(USE|SET|DECLARE)/, "Sets something for the statements after it, such as the default schema."], [/^ALTER/, "Changes the settings or the columns of something that exists."], [/^(SELECT|WITH|VALUES|FROM)/, "Reads rows. It changes nothing."]];
async function historyPage() {
  const H = await api("history"), G = [], bare = q => q.sql.replace(/^\s*(--.*\n\s*)+/, "").replace(/\s+/g, " ").trim();
  H.forEach(q => { const l = G.at(-1); if (l && ["sql", "status", "source", "user"].every(k => l[0][k] === q[k])) l.push(q); else G.push([q]); });
  return [head("Query history", "The SQL statements that have run here, the newest first. You didn't type all of them: buttons in the lessons, charts on dashboards, notebooks, and jobs run SQL, too. The column From says who it was. Click a statement to read what it does, and why it ran."),
    h("div.scroll.history", table(["Statement", "Result", "Seconds", "Rows", "User", "From", "When"], G.map(g => { const q = g[0], t = bare(q), what = WHAT.find(w => w[0].test(t.toUpperCase()));
      return [h("details", h("summary", h("code", t.slice(0, 80)), g.length > 1 && h("span.times", `${g.length} times`)), h("div.what", what && h("p", h("b", "What it does: "), what[1]), h("p", h("b", "Why it ran: "), q.why)), h("pre.code", q.sql), q.error && h("div.err", q.error)), state(q.status), (q.ms / 1000).toFixed(1), q.rows ?? "", q.user, fromLink(q), [h("span.day", q.at.slice(0, 10)), h("br"), g.length > 1 && g.at(-1).at.slice(0, 10) === q.at.slice(0, 10) ? h("span.day", `${g.at(-1).at.slice(11, 16)} to ${q.at.slice(11, 16)}`) : q.at.slice(11)]]; }), "Nothing has run yet. Run a query in the SQL editor, and it appears here.")),
    H.length > 0 && h("p.sub", "Only the last 300 statements are kept.")];
}
async function compute() {
  const c = await api("compute"), sc = h("input", {type: "text", placeholder: "scope"}), k = h("input", {type: "text", placeholder: "key"}), v = h("input", {type: "text", placeholder: "invented value"});
  return [head("Compute", "One local Spark runs everything: notebooks, SQL, pipelines, and jobs. On Databricks these would be serverless, a SQL warehouse, or a cluster."),
    table(["Setting", "Value"], [["Spark", c.spark], ["Delta Lake", c.delta], ["Runs on", c.master + (c.master.startsWith("local") ? " (this computer, and how many pieces of work at a time)" : "")], ["Memory", c.memory], ["Time zone of the session", c.timezone], ["Spark UI", c.ui && !["localhost", "127.0.0.1"].includes(location.hostname) ? "Open this page on the computer where the simulator runs" : c.ui ? h("a", {href: c.ui.replace(/\/\/[^:]+/, "//localhost"), target: "_blank", rel: "noopener"}, "Open: jobs, stages, and SQL plans") : "off"]]),
    h("h2", "Where everything is on this computer"), h("p.sub", "In Databricks, your data is in the cloud storage of your company, and your code is in the workspace. Here, all of it is in one folder:"), whereIs([["Everything", place(PLACES.data)], ["Files in volumes", place(PLACES.volumes)], ["Tables", place(PLACES.tables)], ["Notebooks", place(PLACES.notebooks)], ["Saved queries", place(PLACES.queries)], ["Query history", place(PLACES.history)]]), h("p.sub", "To begin again with nothing: stop the simulator, rename the first folder, and start again."),
    h("h2", "Attached notebooks"), table(["Notebook", "User", ""], c.notebooks.map(n => [h("a", {href: "#/nb/" + n.id}, n.name), n.user, n.busy ? state("RUNNING") : "Idle"]), "No notebook is attached."),
    h("h2", "Practice secrets"), h("p.sub", "For dbutils.secrets.get. They are saved as plain text on this computer, so use invented values only."), c.secrets.length ? h("p", c.secrets.join(", ")) : null, h("div.row", {style: "max-width:560px;flex-wrap:nowrap"}, sc, k, v, btn("Save", async () => { await api("secrets", {scope: sc.value.trim(), key: k.value.trim(), value: v.value}); route(); }))];
}

// ---------------------------------------------------------------- navigation
const NAV = [["learn", "Learn", learn], ["workspace", "Workspace", workspace], ["catalog", "Catalog", catalog], ["compute", "Compute", compute], "SQL", ["sql", "SQL editor", sqlEditor], ["dashboards", "Dashboards", dashboards], ["history", "Query history", historyPage], "Data engineering", ["ingest", "Ingest data", ingest], ["pipelines", "Pipelines", pipelines], ["jobs", "Jobs", jobs]];
const MORE = {nb: [notebook, "workspace"], pipeline: [pipeline, "pipelines"], job: [job, "jobs"], run: [runPage, "jobs"], dash: [dash, "dashboards"]};
$("#side").append(...NAV.map(n => typeof n === "string" ? h("div.cap", n) : h("a", {href: "#/" + n[0], "data-k": n[0]}, n[1])));
// ---------------------------------------------------------------- the panel on the right, and the search
let NOTES = null, PLACES = {}, notesTab = "page";
const pageNotes = text => h("div", text.split(/^@folder (\w+)\s*$/m).map((t, i) => i % 2 ? place(PLACES[t] || t) : markdown(t)));
const panel = $("#notes"), notesOn = () => localStorage.labNotes ? localStorage.labNotes === "1" : innerWidth >= 1280;
async function drawNotes(k, note) {
  const show = notesOn() && NOTES && (NOTES[k] || NOTES[note]);
  document.body.classList.toggle("with-notes", !!show); $("#notes-btn").hidden = !(NOTES && (NOTES[k] || NOTES[note])); $("#notes-btn").setAttribute("aria-expanded", !!show); panel.hidden = !show;
  if (!show) return;
  const x = localStorage.labLesson && (await api("lessons")).find(l => l.id === localStorage.labLesson), T = x && await api(`lessons/${x.id}/teach`), body = h("div.notes-body"), tabsRow = h("div.tabs", {role: "tablist"});
  const views = {page: ["This page", () => pageNotes(NOTES[k] || NOTES[note])]};
  if (T) views.lesson = [x.n ? "Lesson " + x.n : "Your lesson", () => h("div", h("p.here", `You are on the page ${NAV.find(n => n[0] === note)[1]}. `, btn("What is this page?", () => draw("page"), "link")), h("h3", x.title), h("p", h("a", {href: "#/learn/" + x.id}, "Back to the lesson")), h("ol.steps", T.steps.map(s => h("li", h("b", s.title), markdown(s.do || ""), s.happens && h("details", h("summary", "What happens"), markdown(s.happens))))), files(x, true))];
  const draw = t => { notesTab = t; [...tabsRow.children].forEach(b => { b.classList.toggle("on", b.dataset.t === t); b.setAttribute("aria-selected", b.dataset.t === t); }); body.replaceChildren(views[t][1]()); };
  tabsRow.append(...Object.entries(views).map(([t, [n]]) => h("button", {type: "button", role: "tab", "data-t": t, onclick: () => draw(t)}, n)), h("span.grow"), h("button.close", {type: "button", title: "Close the notes", "aria-label": "Close the notes", onclick: () => $("#notes-btn").click()}, "×"));
  panel.replaceChildren(tabsRow, body); draw(views[notesTab] ? notesTab : "page");
}
$("#notes-btn").addEventListener("click", () => { localStorage.labNotes = notesOn() ? "0" : "1"; route.notes(); });
const PART = {idea: "The idea", do: "Do it", code: "Read the code", try: "Try it yourself", ask: "Test yourself", more: "More about it"};
{
  const box = $("#search"), list = $("#found"); let timer, no = 0;
  const close = () => { list.hidden = true; };
  const look = async () => {
    const q = box.value.trim(), my = ++no; if (q.length < 2) return close();
    let L, R; try { [L, R] = await Promise.all([api("lessons"), api("search?q=" + enc(q))]); } catch (e) { return toast(e.message); }
    if (my !== no) return;
    list.replaceChildren(...(R.length ? R.map(r => { const x = L.find(l => l.id === r.id); return h("a", {href: "#/learn/" + r.id + (r.part ? "/" + enc(r.part + "~" + r.title) : ""), onclick: close}, h("b", (x.n ? x.n + " · " : "") + x.title), r.part && h("span.sub", ` ${PART[r.part]}${r.title ? ": " + r.title : ""}`), h("div.sub", r.text)); }) : [h("p.sub", "Nothing found. Try other words.")])); list.hidden = false; list.scrollTop = 0;
  };
  box.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(look, 250); });
  box.addEventListener("focus", () => { if (box.value) look(); });
  box.addEventListener("keydown", e => { if (e.key === "Escape") close(); if (e.key === "Enter") { e.preventDefault(); const a = list.querySelector("a"); if (!list.hidden && a) a.click(); else look(); } if (e.key === "ArrowDown" && !list.hidden) { e.preventDefault(); list.querySelector("a")?.focus(); } });
  list.addEventListener("keydown", e => { const a = document.activeElement; if (e.key === "ArrowDown") { e.preventDefault(); a.nextElementSibling?.focus(); } if (e.key === "ArrowUp") { e.preventDefault(); (a.previousElementSibling || box).focus(); } if (e.key === "Escape") { close(); box.focus(); } });
  document.addEventListener("pointerdown", e => { if (!e.target.closest(".find")) close(); });
}
async function route() {
  const no = ++renderNo; cleanups.splice(0).forEach(f => f());
  const [k, ...args] = (location.hash.slice(2) || "learn").split("/").map(decodeURIComponent), item = NAV.find(n => n[0] === k), page = item ? [item[2], k] : MORE[k] || [learn, "learn"];
  document.querySelectorAll("#side a").forEach(a => { const on = a.dataset.k === page[1]; a.classList.toggle("on", on); on ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"); });
  route.notes = () => drawNotes(k, page[1]).catch(e => console.warn(e));
  try { const x = await page[0](...args); if (no === renderNo) { main.replaceChildren(...x.flat(9).filter(v => v != null && v !== false)); main.scrollTop = 0; route.notes(); } }
  catch (e) { if (no === renderNo) main.replaceChildren(h("div.err", {role: "alert"}, e.message)); }
}
async function begin() {
  const e = $("#engine"), u = $("#user"); let s;
  main.replaceChildren(h("h1", "Starting Spark"), h("p.sub", "This takes about 15 seconds. The first start also downloads Delta Lake, so it takes longer."));
  for (;;) { try { s = await api("status"); } catch { s = {}; } if (s.ready || s.error) break; await new Promise(r => setTimeout(r, 1000)); }
  if (s.error) { e.className = "engine bad"; e.textContent = "Spark didn't start"; main.replaceChildren(h("div.err", s.error)); return; }
  e.className = "engine ok"; e.textContent = "● Spark is running";
  if (!s.people.some(p => p.name === USER)) USER = "you";
  u.replaceChildren(...s.people.map(p => h("option", {value: p.name, selected: p.name === USER, title: p.groups.join(", ")}, p.name === "you" ? "You (owner)" : p.name)));
  u.onchange = () => { USER = localStorage.labUser = u.value; toast(USER === "you" ? "You are the owner again" : `Queries now run as ${USER}`); if (!location.hash.startsWith("#/sql") && !location.hash.startsWith("#/nb")) route(); };
  [NOTES, PLACES] = await Promise.all([api("notes").catch(() => null), api("places").catch(() => ({}))]); if (localStorage.labLesson) notesTab = "lesson";
  window.addEventListener("hashchange", route); route();
}
begin();
