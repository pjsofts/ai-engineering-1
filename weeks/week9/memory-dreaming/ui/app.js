// Agent memory: draws each step and animates it from the server's events.
// The same page as the other weeks, with a Data panel for this lesson: the conversation
// the model sees, every session's grade and cost, the agent's disk, transcript reads,
// the injected index and its budget, a dream's diff, the wiki as a graph, parallel
// writers and what survived them, and a scoreboard across steps.
const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const UX = 172, UY = 108;                       // grid unit in px
const SIZE = { llm: [164, 64], agent: [164, 64], code: [164, 64], dream: [176, 64], store: [184, 54], tool: [178, 50], write: [190, 50], io: [104, 48] };
const TAG = { llm: "LLM", agent: "AGENT", tool: "TOOL", write: "TOOL · WRITES MEMORY", code: "CODE", dream: "☾ DREAM · OFFLINE", store: "ON DISK", io: "" };
const isTool = (kind) => kind === "tool" || kind === "write";

const saved = JSON.parse(localStorage.getItem("mem-settings") || "{}");
const state = {
  data: null, list: [], index: 0, wf: null,
  mode: saved.mode || "replay", speed: saved.speed || "normal", step: !!saved.step,
  theme: saved.theme || "dark", layout: saved.layout || "split",
  sidebar: saved.sidebar !== false, trace: saved.trace !== false, panel: saved.panel || "data",
  es: null, running: false, file: null,
  nodes: {}, edges: {}, geo: {},
  lines: {}, lastLine: {}, seen: {}, waiting: {},
  stats: null, inputs: {},
};

function save() {
  const { mode, speed, step, theme, layout, sidebar, trace, panel } = state;
  localStorage.setItem("mem-settings", JSON.stringify({ mode, speed, step, theme, layout, sidebar, trace, panel, last: state.wf?.name }));
}

function el(tag, attrs = {}, ...children) {
  const node = tag.startsWith("svg:") ? document.createElementNS(SVG, tag.slice(4)) : document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.setAttribute("class", value);
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) if (child != null) node.append(child);
  return node;
}

const clip = (text, n) => { text = String(text ?? "").replace(/\s+/g, " ").trim(); return text.length > n ? text.slice(0, n - 1) + "…" : text; };

// ---------------------------------------------------------------- boot
// The static build (GitHub Pages) has no server: it sets window.STATIC and
// plays back runs recorded by export_static.py instead of running Python.
const STATIC = !!window.STATIC;

async function boot() {
  state.data = await (await fetch(STATIC ? "data.json" : "/api/workflows")).json();
  if (STATIC) {
    state.mode = "replay";
    $("mode").classList.add("hidden");
    $("task").readOnly = true;
    $("task").title = "A recorded run: the input is fixed. Run the project locally to try your own.";
    $("reset-task").classList.add("hidden");
  }
  state.list = state.data.workflows;
  $("help-model").textContent = `Live: ${state.data.model} via ${state.data.base_url}` +
    (state.data.has_key ? "" : " (no OPENAI_API_KEY found, so only Replay works)");
  renderSidebar();
  applySettings();
  const last = state.list.findIndex((w) => w.name === (location.hash.slice(1) || saved.last));
  select(last >= 0 ? last : 0);
  wireControls();
}

function renderSidebar() {
  const nav = $("sidebar");
  nav.innerHTML = "";
  let module = null, n = 0;
  state.list.forEach((wf, i) => {
    if (wf.module !== module) { module = wf.module; nav.append(el("h3", { text: module })); }
    n += 1;
    nav.append(el("a", { "data-i": i, onclick: () => select(i) }, el("span", { class: "n", text: n }), el("span", { text: wf.title })));
  });
}

function applySettings() {
  document.documentElement.dataset.theme = state.theme;
  for (const id of ["mode", "speed"]) {
    for (const b of $(id).querySelectorAll("button")) b.classList.toggle("on", b.dataset.value === state[id]);
  }
  $("step").classList.toggle("on", state.step);
  $("app").classList.toggle("no-sidebar", !state.sidebar);
  $("app").classList.toggle("no-trace", !state.trace);
  for (const b of document.querySelectorAll(".panel-tabs button")) b.classList.toggle("on", b.dataset.panel === state.panel);
  $("data").classList.toggle("hidden", state.panel !== "data");
  $("trace").classList.toggle("hidden", state.panel !== "trace");
  $("stage").className = "stage" + (state.layout === "split" ? "" : " " + state.layout);
  save();
}

function select(i) {
  if (state.running) stop();
  state.index = (i + state.list.length) % state.list.length;
  state.wf = state.list[state.index];
  history.replaceState(null, "", "#" + state.wf.name);
  for (const a of $("sidebar").querySelectorAll("a")) a.classList.toggle("on", +a.dataset.i === state.index);
  $("wf-module").textContent = state.wf.module;
  $("wf-title").textContent = state.wf.title;
  $("wf-summary").textContent = state.wf.summary;
  const decides = state.wf.decides;
  $("wf-decides").textContent = decides.charAt(0).toUpperCase() + decides.slice(1);
  $("wf-decides-box").className = "decides " + (decides.startsWith("model") ? "model" : "code");
  $("wf-hint").textContent = state.wf.hint || "";
  const task = $("task");
  task.value = state.inputs[state.wf.name] ?? state.wf.example;
  task.rows = Math.min(3, task.value.split("\n").length);
  $("ask-who").textContent = "input() · " + (state.wf.ask || "a person decides");
  state.file = Object.keys(state.wf.files)[0];
  reset();
  renderDiagram();
  renderTabs();
  renderCode();
  setStatus("Press <b>Enter</b> to run" + (state.step ? " · step mode: <b>Space</b> advances" : ""));
  save();
}

// ---------------------------------------------------------------- diagram
function renderDiagram() {
  const svg = $("diagram");
  svg.innerHTML = "";
  svg.classList.remove("finished");
  const nodes = state.wf.nodes;
  const geo = {};
  for (const n of nodes) {
    const [w, h] = SIZE[n.kind];
    geo[n.id] = { x: n.x * UX, y: n.y * UY, w, h, kind: n.kind };
  }
  state.geo = geo;
  const xs = Object.values(geo).flatMap((g) => [g.x - g.w / 2, g.x + g.w / 2]);
  const ys = Object.values(geo).flatMap((g) => [g.y - g.h / 2 - 50, g.y + g.h / 2 + 24]);
  const pad = 30;
  const minX = Math.min(...xs) - pad, minY = Math.min(...ys) - pad;
  svg.setAttribute("viewBox", `${minX} ${minY} ${Math.max(...xs) - minX + pad} ${Math.max(...ys) - minY + pad + 30}`);

  const defs = el("svg:defs");
  for (const [name, color] of [["code", "var(--edge)"], ["model", "var(--model)"], ["lit", "var(--lit)"], ["used", "var(--text)"]]) {
    defs.append(el("svg:marker", { id: "arrow-" + name, viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" },
      el("svg:path", { d: "M0,0 L10,5 L0,10 z", style: `fill:${color}` })));
  }
  svg.append(defs);

  const edgeLayer = el("svg:g"), nodeLayer = el("svg:g"), fxLayer = el("svg:g", { id: "fx" });
  svg.append(edgeLayer, nodeLayer, fxLayer);
  const pairs = new Set(state.wf.edges.map((e) => `${e.from}>${e.to}`));
  for (const e of state.wf.edges) {
    const key = `${e.from}>${e.to}`;
    const two = e.from !== e.to && pairs.has(`${e.to}>${e.from}`);
    const shape = edgeShape(geo[e.from], geo[e.to], two);
    const path = el("svg:path", { class: "wire", d: shape.d, "marker-end": `url(#arrow-${e.by})` });
    const g = el("svg:g", { class: `edge ${e.by}` }, path);
    if (e.label) g.append(el("svg:text", { x: shape.lx, y: shape.ly + 4, "text-anchor": "middle", text: e.label }));
    const count = el("svg:text", { class: "count", x: shape.lx, y: shape.ly + (e.label ? 20 : 4), "text-anchor": "middle" });
    g.append(count);
    edgeLayer.append(g);
    state.edges[key] = { g, path, count, n: 0, by: e.by, timer: null };
  }
  for (const n of nodes) {
    const g = geo[n.id];
    const box = el("svg:rect", { class: "box", x: g.x - g.w / 2, y: g.y - g.h / 2, width: g.w, height: g.h, rx: n.kind === "io" ? g.h / 2 : 14 });
    const hasSub = n.kind !== "io";
    const label = el("svg:text", { class: "label", x: g.x, y: g.y + (hasSub ? -2 : 6), text: n.label });
    const sub = el("svg:text", { class: "sub", x: g.x, y: g.y + 19 });
    const tag = el("svg:text", { class: "tag", x: g.x - g.w / 2 + 4, y: g.y - g.h / 2 - 7, text: TAG[n.kind] });
    const badge = el("svg:g", { class: "badge hidden" },
      el("svg:circle", { cx: g.x + g.w / 2 - 4, cy: g.y - g.h / 2 + 2, r: 13 }),
      el("svg:text", { x: g.x + g.w / 2 - 4, y: g.y - g.h / 2 + 6 }));
    const group = el("svg:g", { class: `node kind-${n.kind}`, "data-id": n.id }, box, label, sub, tag, badge);
    group.addEventListener("click", (ev) => showPopover(n.id, ev));
    nodeLayer.append(group);
    const fit = g.w - 18, width = label.getComputedTextLength();
    if (width > fit) label.style.fontSize = `${parseFloat(getComputedStyle(label).fontSize) * fit / width}px`;
    state.nodes[n.id] = { g: group, sub, badge, label: n.label, kind: n.kind, count: 0, active: 0, last: null };
  }
}

function boxPoint(g, tx, ty) {
  // where the ray from the centre of box g towards (tx, ty) leaves the box
  const dx = tx - g.x, dy = ty - g.y;
  const sx = (g.w / 2 + 3) / Math.abs(dx || 1e-9), sy = (g.h / 2 + 3) / Math.abs(dy || 1e-9);
  const s = Math.min(sx, sy);
  return [g.x + dx * s, g.y + dy * s];
}

function bezier(p0, c, p1, t) {
  const u = 1 - t;
  return [u * u * p0[0] + 2 * u * t * c[0] + t * t * p1[0], u * u * p0[1] + 2 * u * t * c[1] + t * t * p1[1]];
}

function hitsOther(a, b, c) {
  const others = Object.values(state.geo).filter((g) => g !== a && g !== b);
  for (let t = 0.08; t < 0.95; t += 0.04) {
    const [x, y] = bezier([a.x, a.y], c, [b.x, b.y], t);
    if (others.some((g) => Math.abs(x - g.x) < g.w / 2 + 10 && Math.abs(y - g.y) < g.h / 2 + 10)) return true;
  }
  return false;
}

function edgeShape(a, b, twoWay) {
  if (a === b) { // self loop above the node
    const top = a.y - a.h / 2, l = a.x - 40, r = a.x + 40;
    return { d: `M${l},${top - 2} C${l - 20},${top - 70} ${r + 20},${top - 70} ${r},${top - 4}`, lx: a.x, ly: top - 62 };
  }
  const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
  const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
  const nx = -(b.y - a.y) / len, ny = (b.x - a.x) / len;
  const offsets = twoWay ? [34, 70, 110] : [0, 60, -60, 110, -110, 160, -160];
  let c = [mx, my];
  for (const off of offsets) {
    c = [mx + nx * off, my + ny * off];
    if (!hitsOther(a, b, c)) break;
  }
  const p0 = boxPoint(a, ...c), p1 = boxPoint(b, ...c);
  let [lx, ly] = bezier(p0, c, p1, 0.5);
  if (twoWay) { lx += nx * 34; ly += ny * 22; } // keep the two labels of a pair apart
  return { d: `M${p0[0]},${p0[1]} Q${c[0]},${c[1]} ${p1[0]},${p1[1]}`, lx, ly };
}

function lightEdge(from, to) {
  const e = state.edges[`${from}>${to}`];
  if (!e) return;
  e.n += 1;
  e.g.classList.add("used", "lit");
  e.path.setAttribute("marker-end", "url(#arrow-lit)");
  e.count.textContent = e.n > 1 ? `×${e.n}` : "";
  clearTimeout(e.timer);
  e.timer = setTimeout(() => {
    e.g.classList.remove("lit");
    e.path.setAttribute("marker-end", `url(#arrow-${e.by === "model" ? "model" : "used"})`);
  }, 1100);
  // a dot that travels along the wire
  const dot = el("svg:circle", { class: "pulse", r: 7 });
  $("fx").append(dot);
  const total = e.path.getTotalLength(), start = performance.now(), dur = 650;
  const tick = (now) => {
    const t = Math.min(1, (now - start) / dur);
    const p = e.path.getPointAtLength(total * (1 - Math.pow(1 - t, 2)));
    dot.setAttribute("cx", p.x); dot.setAttribute("cy", p.y);
    if (t < 1) requestAnimationFrame(tick); else dot.remove();
  };
  requestAnimationFrame(tick);
}

function nodeState(id, patch) {
  const n = state.nodes[id];
  if (!n) return;
  Object.assign(n, patch);
  const cls = n.g.classList;
  cls.toggle("active", n.active > 0);
  cls.toggle("done", n.count > 0 && n.active === 0 && !n.failed);
  cls.toggle("failed", !!n.failed);
  cls.toggle("thinking", (n.thinking || 0) > 0);
  cls.toggle("paused", !!n.paused);
  n.badge.classList.toggle("hidden", n.count < 2);
  n.badge.querySelector("text").textContent = `×${n.count}`;
}

function setSub(id, text) {
  const n = state.nodes[id];
  if (n && n.kind !== "io") n.sub.textContent = clip(text, 26);
}

function showPopover(id, ev) {
  const n = state.nodes[id], pop = $("popover");
  if (!n) return;
  pop.innerHTML = "";
  pop.append(el("h4", { text: n.label }));
  if (!n.last) pop.append(el("div", { class: "muted", text: "Not run yet." }));
  else {
    if (n.last.args && Object.keys(n.last.args).length) {
      pop.append(el("div", { class: "muted", text: "called with" }), el("pre", { dir: "auto", text: Object.entries(n.last.args).map(([k, v]) => `${k} = ${v}`).join("\n") }));
    }
    if (n.last.value !== undefined) pop.append(el("div", { class: "muted", text: "returned" }), el("pre", { dir: "auto", text: n.last.value }));
    pop.append(el("div", { class: "muted", text: `ran ${n.count}×` }));
  }
  const wrap = $("diagram").parentElement.getBoundingClientRect();
  pop.style.left = Math.min(ev.clientX - wrap.left + 12, wrap.width - 470) + "px";
  pop.style.top = Math.max(8, ev.clientY - wrap.top - 20) + "px";
  pop.classList.remove("hidden");
  ev.stopPropagation();
}
document.addEventListener("click", (ev) => { if (!$("popover").contains(ev.target)) $("popover").classList.add("hidden"); });

// ---------------------------------------------------------------- code view
const KEYWORDS = new Set("False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield".split(" "));
const BUILTINS = new Set("print len range list dict set str int float bool isinstance enumerate zip open min max sum sorted any all repr type super eval exec next iter map filter getattr hasattr setattr".split(" "));
const TOKEN = /([rRbBfFuU]{0,2})("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(#[^\n]*)|\b(\d[\d_]*(?:\.\d+)?)\b|([A-Za-z_]\w*)/g;

const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function highlight(source) {
  // returns one HTML string per line
  const parts = []; // [class, text]
  let last = 0, prev = "", m;
  TOKEN.lastIndex = 0;
  while ((m = TOKEN.exec(source))) {
    if (m.index > last) parts.push([null, source.slice(last, m.index)]);
    if (m[2] !== undefined) parts.push([/f/i.test(m[1]) ? "fstr" : "str", m[1] + m[2]]);
    else if (m[3] !== undefined) parts.push(["com", m[3]]);
    else if (m[4] !== undefined) parts.push(["num", m[4]]);
    else {
      const w = m[5], after = source[m.index + w.length];
      let cls = null;
      if (KEYWORDS.has(w)) cls = ["True", "False", "None"].includes(w) ? "const" : "kw";
      else if (prev === "def" || prev === "class") cls = "def";
      else if (w === "self") cls = "self";
      else if (BUILTINS.has(w) && after === "(") cls = "bi";
      else if (after === "(") cls = "call";
      else if (/^[A-Z][A-Z0-9_]+$/.test(w)) cls = "const";
      parts.push([cls, w]);
      prev = w;
    }
    if (m[5] === undefined) prev = "";
    last = TOKEN.lastIndex;
  }
  if (last < source.length) parts.push([null, source.slice(last)]);

  const lines = [""];
  for (const [cls, text] of parts) {
    text.split("\n").forEach((piece, i) => {
      if (i > 0) lines.push("");
      if (!piece) return;
      let html = esc(piece);
      if (cls === "fstr") html = `<span class="tok-str">${html.replace(/\{[^{}]*\}/g, (x) => x.startsWith("{{") ? x : `<span class="tok-fx">${x}</span>`)}</span>`;
      else if (cls) html = `<span class="tok-${cls}">${html}</span>`;
      lines[lines.length - 1] += html;
    });
  }
  return lines;
}

function renderTabs() {
  const tabs = $("tabs");
  tabs.innerHTML = "";
  for (const name of Object.keys(state.wf.files)) {
    tabs.append(el("button", { class: name === state.file ? "on" : "", "data-file": name, text: name, onclick: () => { state.file = name; renderTabs(); renderCode(); } }));
  }
  markBusyTabs();
}

function renderCode() {
  const box = $("code");
  box.innerHTML = "";
  const lines = highlight(state.wf.files[state.file]);
  if (lines.length && lines[lines.length - 1] === "") lines.pop();
  lines.forEach((html, i) => {
    const row = el("div", { class: "ln", "data-line": i + 1 }, el("span", { class: "num", text: i + 1 }));
    const src = el("span", { class: "src" });
    src.innerHTML = html || " ";
    row.append(src);
    box.append(row);
  });
  box.scrollTop = 0;
  paintLines(false);
}

function paintLines(scroll = true) {
  const box = $("code"), file = state.file;
  const active = state.lines[file] || {};
  const seen = state.seen[file] || new Set();
  const waiting = new Set(Object.entries(state.waiting).filter(([, v]) => v && v.file === file).map(([, v]) => v.line));
  let target = null;
  for (const row of box.children) {
    const n = +row.dataset.line;
    const threads = Object.entries(active).filter(([, line]) => line === n).map(([t]) => +t);
    row.className = "ln" + (seen.has(n) ? " seen" : "") + (threads.length ? ` active t${threads[0] % 4}` : "") +
      (waiting.has(n) ? " waiting" : "") + (state.errorAt && state.errorAt.file === file && state.errorAt.line === n ? " err" : "");
    if (threads.length && (target === null || threads[0] === 0)) target = row;
  }
  if (scroll && target) {
    const top = target.offsetTop, view = box.scrollTop, h = box.clientHeight;
    if (top < view + 40 || top > view + h * 0.6) box.scrollTo({ top: top - h * 0.3, behavior: "smooth" });
  }
  markBusyTabs();
}

function markBusyTabs() {
  for (const b of $("tabs").querySelectorAll("button")) {
    const lines = state.lines[b.dataset.file] || {};
    b.classList.toggle("busy", b.dataset.file !== state.file && Object.values(lines).some((v) => v != null));
  }
}

let paintQueued = false;
function queuePaint() {
  if (paintQueued) return;
  paintQueued = true;
  requestAnimationFrame(() => { paintQueued = false; paintLines(); });
}

// ---------------------------------------------------------------- trace panel
function trace(node, cls = "") {
  const box = $("trace");
  const stick = box.scrollTop + box.clientHeight >= box.scrollHeight - 30;
  node.classList.add("ev");
  if (cls) cls.split(" ").forEach((c) => c && node.classList.add(c));
  box.append(node);
  if (stick) box.scrollTop = box.scrollHeight;
  return node;
}
const stamp = (t) => el("span", { class: "t", text: `${t.toFixed(1)}s` });
const kindOf = (id) => state.nodes[id]?.kind || "code";
const labelOf = (id) => state.nodes[id]?.label || id || "";

function traceLLM(ev) {
  const r = ev.request;
  const body = el("div");
  if (r.messages) {
    const lastAssistant = r.messages.map((m) => m.role).lastIndexOf("assistant");
    const fresh = r.messages.slice(lastAssistant + 1);
    const all = el("details", {}, el("summary", { text: `full conversation: ${r.messages.length} messages` + (r.tools.length ? ` · tools: ${r.tools.join(", ")}` : "") }),
      ...r.messages.map((m) => msgBox(m)));
    body.append(...fresh.filter((m) => m.role !== "system" || r.messages.length === 1).map((m) => msgBox(m)), all);
  } else {
    body.append(el("details", {}, el("summary", { text: "system prompt" }), msgBox({ role: "system", content: r.system })), msgBox({ role: "user", content: r.prompt }));
  }
  const reply = el("div", { class: "reply muted", text: "…thinking" });
  const who = `LLM · ${labelOf(ev.node) || ev.kind}`;
  const entry = trace(el("div", {}, stamp(ev.t), el("span", { class: "who", text: who }), body, reply), "llm-call k-llm");
  return { entry, reply };
}

function msgBox(m) {
  const box = el("div", { class: "msg", dir: "auto" }, el("span", { class: "role", text: m.role }));
  box.append(document.createTextNode(clip(m.content, 1200) || ""));
  if (m.tool_calls) box.append(el("div", { class: "calls", text: m.tool_calls.join("\n") }));
  return box;
}

// ---------------------------------------------------------------- data panel
// The conversation: every chat() call sends the whole list of messages again,
// so the card is redrawn from the request each time. The reply is added below it.
// The server also sends a "view" for eval rows, token counts and summaries.
function addCard(title, body, cls = "") {
  const box = $("data");
  box.querySelector(".data-empty")?.remove();
  const card = el("div", { class: "card " + cls }, el("div", { class: "card-head", text: title }), body);
  box.append(card);
  card.scrollIntoView({ behavior: "smooth", block: "nearest" });
  return card;
}

function bubble(m, fresh) {
  const box = el("div", { class: `bubble role-${m.role}` + (fresh ? " fresh" : ""), dir: "auto" },
    el("span", { class: "role", text: m.role === "tool" ? "tool result" : m.role }));
  if (m.content) box.append(el("div", { class: "content", text: m.content.length > 900 ? m.content.slice(0, 899) + "…" : m.content }));
  if (m.tool_calls) box.append(el("div", { class: "calls", text: m.tool_calls.map((c) => "→ " + c).join("\n") }));
  return box;
}

// Two messages that start a conversation: when they change, a different agent
// (or a fresh context) is talking, so it gets its own card. Parallel sub-agents
// each talk on their own thread, so the reply goes to that thread's card.
const convoKey = (messages) => JSON.stringify(messages.slice(0, 2).map((m) => [m.role, m.content]));

function showConversation(request, thread) {
  const key = convoKey(request.messages);
  const old = state.convos[key];
  const known = old ? old.count : 0;
  const list = el("div", { class: "convo" }, ...request.messages.map((m, i) => bubble(m, old && i >= known)));
  const sub = el("div", { class: "card-sub", text:
    `${request.messages.length} messages sent` + (request.tools.length ? ` · tools on the table: ${request.tools.join(", ")}` : " · no tools") });
  const body = el("div", {}, sub, list);
  let card;
  if (old && old.card.isConnected) {
    card = old.card;
    card.replaceChild(body, card.lastChild);
  } else {
    card = addCard("", body, "wide convo-card");
    if (Object.keys(state.convos).length) card.querySelector(".card-head").before(el("div", { class: "fresh-tag", text: "a new conversation" }));
  }
  card.querySelector(".card-head").textContent = `What the model sees · call ${state.stats.llm}`;
  state.convos[key] = { card, list, count: request.messages.length };
  state.pending[thread] = state.convos[key];
  list.append(el("div", { class: "bubble role-assistant waiting", text: "…thinking" }));
  list.lastChild.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function addReply(reply, thread) {
  const c = state.pending[thread];
  if (!c) return;
  delete state.pending[thread];
  c.list.querySelector(".waiting")?.remove();
  const m = { role: "assistant", content: reply.text, tool_calls: reply.tool_calls.length ? reply.tool_calls : null };
  c.list.append(bubble(m, true));
  c.list.lastChild.classList.add("reply");
  c.list.lastChild.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function addView(v) {
  if (v.kind === "session") showSession(v);
  else if (v.kind === "memory") showDisk(v);
  else if (v.kind === "search") showSearch(v);
  else if (v.kind === "index") showIndex(v);
  else if (v.kind === "diff") showDiff(v);
  else if (v.kind === "wiki") showWiki(v);
  else if (v.kind === "facts") showFacts(v);
  else if (v.kind === "worker") showWorker(v);
  else if (v.kind === "treemap") showTreemap(v);
}

// One card that follows its data as it changes, and flashes on every update.
function liveCard(id, title, body, cls) {
  const old = state.cards[id];
  if (old && old.isConnected) {
    old.replaceChild(body, old.lastChild);
    old.querySelector(".card-head").textContent = title;
    old.classList.remove("flash"); void old.offsetWidth; old.classList.add("flash");
    return old;
  }
  return (state.cards[id] = addCard(title, body, cls));
}

const k = (n) => (n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n));
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const MARK = { true: "✔", false: "✘", null: "?" };

// ---- sessions: one row per fresh conversation, graded or not
function showSession(v) {
  (state.sessions[v.home] ||= []).push(v);
  for (const home of Object.keys(state.sessions)) drawSessions(home, home === v.home);
}

// Every card uses the same token scale, so two agents can be compared by eye.
function drawSessions(home, fresh) {
  const list = state.sessions[home];
  const right = list.filter((s) => s.correct === true).length;
  const tokens = list.reduce((sum, s) => sum + s.tokens, 0);
  const max = Math.max(...Object.values(state.sessions).flat().map((s) => s.tokens), 1);
  const strip = el("div", { class: "strip" }, ...list.map((s) =>
    el("div", { class: `tile ok-${s.correct}`, title: s.question },
      el("b", { text: MARK[s.correct] }), el("span", { text: s.name.replace("session-", "#") }))));
  const rows = list.map((s) => el("tr", { class: `ok-${s.correct}` },
    el("td", { class: "mono", text: s.name.replace("session-", "#") }),
    el("td", { class: "q", dir: "auto", text: s.question }),
    el("td", { class: "mono ans", text: s.answer }),
    el("td", { class: "mono", text: s.expected ?? "?" }),
    el("td", { class: "bar-cell" }, el("div", { class: "tbar" }, el("i", { style: `width:${(s.tokens / max) * 100}%` })),
      el("span", { class: "mono small", text: `${k(s.tokens)} · ${plural(s.calls, "call")}` }))));
  const graded = list.every((s) => s.graded);
  const body = el("div", {},
    el("div", { class: "card-sub", text: graded
      ? "Graded: after each answer the grader says right or wrong, and the agent gets one more turn."
      : "Not graded, like production: checked offline here, the agent never hears the result." }),
    strip,
    el("table", { class: "features sessions" },
      el("thead", {}, el("tr", {}, ...["", "question", "answered", "expected", "tokens sent"].map((h) => el("th", { text: h })))),
      el("tbody", {}, ...rows)));
  const title = `Sessions · ${home} · ${right} of ${list.length} right · ${k(tokens)} tokens`;
  const old = state.cards["sessions:" + home];
  if (!fresh && old?.isConnected) { old.replaceChild(body, old.lastChild); return; }   // rescale only, no flash
  liveCard("sessions:" + home, title, body, "wide sessions-card");
}

// ---- the agent's disk: transcripts (layer 0) and memories (layers 1-3)
function showDisk(v) {
  const max = Math.max(...v.files.map((f) => f.chars), 1);
  const mem = v.files.length
    ? el("ul", { class: "tree" }, ...v.files.map((f) => el("li", { class: f.path === v.path.replace(/^\/memories\/?/, "") ? "hot" : "" },
        el("span", { class: "mono", text: f.path }), el("i", { class: "fbar", style: `width:${Math.max(3, (f.chars / max) * 60)}px` }),
        el("span", { class: "muted mono small", text: `${f.chars} ch` }))))
    : el("div", { class: "muted small", text: "(empty)" });
  const logs = v.transcripts.length
    ? el("ul", { class: "tree" }, ...v.transcripts.map((t) => el("li", {}, el("span", { class: "mono", text: t.name + ".jsonl" }),
        el("span", { class: "muted mono small", text: `${t.messages} msgs` }))))
    : el("div", { class: "muted small", text: "(none yet)" });
  const cols = el("div", { class: "disk" },
    el("div", {}, el("div", { class: "layer-tag l0", text: "layer 0 · transcripts/" }), logs),
    el("div", {}, el("div", { class: "layer-tag l1", text: "layers 1–3 · memories/" }), mem));
  const body = el("div", {}, cols);
  if (v.content) {
    const pre = el("pre", { class: "file-view" });
    const at = v.new ? v.content.indexOf(v.new.trim()) : -1;
    if (at >= 0) {
      const end = at + v.new.trim().length;
      pre.append(v.content.slice(0, at), el("mark", { text: v.content.slice(at, end) }), v.content.slice(end));
    } else pre.textContent = v.content;
    body.append(el("div", { class: "card-sub mono", text: `${v.action}("${v.path}")` }), pre);
  }
  liveCard("disk:" + v.home, `The agent's disk · home/${v.home}/ · ${plural(v.files.length, "memory file")}`, body, "wide disk-card");
}

// ---- reading old transcripts: every search and read, and what it cost
function showSearch(v) {
  const list = (state.searches[v.home] ||= []);
  list.push(v);
  const chars = list.reduce((sum, s) => sum + s.chars, 0);
  const rows = el("ol", { class: "journal" }, ...list.map((s, i) => el("li", { class: i === list.length - 1 ? "st-saved" : "" },
    el("span", { class: "icon", text: s.tool === "read_transcript" ? "📄" : "🔍" }),
    el("span", { class: "mono step", text: s.tool === "read_transcript" ? `read ${s.query}` : `"${s.query}"` }),
    el("span", { class: "muted res", text: `${k(s.chars)} characters` }))));
  const last = el("pre", { class: "file-view small-view", text: v.result.split("\n").slice(0, 12).join("\n") + (v.result.split("\n").length > 12 ? "\n…" : "") });
  const body = el("div", {}, el("div", { class: "card-sub", text: "Raw logs: the answer is in there, the lesson isn't. Everything read goes into the context." }), rows,
    el("div", { class: "card-sub mono", text: "latest result" }), last);
  liveCard("search:" + v.home, `Reading old transcripts · ${plural(list.length, "read")} · ${k(chars)} characters`, body, "wide search-card");
}

// ---- layer 3: what got injected, and what the budget cut
function showIndex(v) {
  const n = v.kept.length + v.cut.length;
  const lines = el("ol", { class: "index-lines" },
    ...v.kept.map((t) => el("li", { dir: "auto", text: t || " " })),
    ...(v.cut.length ? [el("li", { class: "cutline", text: `✂  budget: ${v.max_lines} lines · everything below is never loaded` })] : []),
    ...v.cut.map((t) => el("li", { class: "cut", dir: "auto", text: t || " " })));
  const meter = (used, max, label) => el("div", { class: "meter" }, el("span", { class: "muted small", text: label }),
    el("div", { class: "tbar" }, el("i", { style: `width:${Math.min(100, (used / max) * 100)}%` })), el("span", { class: "mono small", text: `${used} / ${max}` }));
  const body = el("div", {},
    el("div", { class: "card-sub", text: "MEMORY.md goes into the system prompt of every session. No tool call: it's just there." }),
    meter(v.kept.length, v.max_lines, "lines"), meter(v.chars, v.max_chars, "chars"), lines);
  const title = `Injected · ${v.home} · MEMORY.md · ${v.kept.length} of ${n} lines loaded`;
  const card = addCard(title, body, "half index-card" + (v.cut.length ? " fail-card" : " pass-card"));
  const cutline = lines.querySelector(".cutline");
  if (cutline) lines.scrollTop = cutline.offsetTop - lines.clientHeight / 2;   // show the cut
}

// ---- what a dream changed
function showDiff(v) {
  const pre = el("pre", { class: "diff" }, ...v.text.split("\n").map((line) => el("span", {
    class: line.startsWith("+++") || line.startsWith("---") ? "d-file" : line.startsWith("+") ? "d-add" : line.startsWith("-") ? "d-del" : line.startsWith("@@") ? "d-hunk" : "",
    text: line + "\n" })));
  addCard("What the dream changed · before → after", el("div", {},
    el("div", { class: "card-sub", text: "Red: the claim the transcripts contradicted. Green: what the dream wrote, with its source." }), pre), "wide diff-card");
}

// ---- layer 2: the wiki as a graph. Broken links point at ghost pages.
function showWiki(v) {
  state.wikiPasses.push(v);
  const order = (state.wikiOrder ||= []);
  const names = [...Object.keys(v.pages), ...v.broken.map(([, to]) => to)];
  for (const name of names) if (!order.includes(name)) order.push(name);
  const W = 760, H = 330, cx = W / 2, cy = H / 2;
  const ring = order.filter((n) => n !== "index");
  const pos = { index: [cx, cy] };
  ring.forEach((n, i) => { const a = -Math.PI / 2 + (i / ring.length) * Math.PI * 2; pos[n] = [cx + Math.cos(a) * 300, cy + Math.sin(a) * 128]; });
  const svg = el("svg:svg", { viewBox: `0 0 ${W} ${H}`, class: "wiki-graph", role: "img", "aria-label": "Wiki pages and links" });
  for (const [page, links] of Object.entries(v.pages)) for (const to of links) {
    if (!pos[page] || !pos[to]) continue;
    const broken = !(to in v.pages);
    svg.append(el("svg:line", { class: broken ? "wl broken" : "wl", x1: pos[page][0], y1: pos[page][1], x2: pos[to][0], y2: pos[to][1] }));
  }
  for (const name of order) {
    const [x, y] = pos[name], real = name in v.pages, orphan = v.orphans.includes(name);
    const g = el("svg:g", { class: `wn${real ? "" : " ghost"}${name === "index" ? " home" : ""}${orphan ? " orphan" : ""}` },
      el("svg:rect", { x: x - 66, y: y - 17, width: 132, height: 34, rx: 9 }),
      el("svg:text", { x, y: y + 5, "text-anchor": "middle", text: real ? name : `${name} ?` }),
      el("svg:title", { text: real ? `${name}: links to ${v.pages[name].join(", ") || "nothing"}` : `${name}: linked to, but nobody wrote it` }));
    svg.append(g);
  }
  const history = state.wikiPasses.map((p, i) => `lint ${i + 1}: ${p.broken.length} broken`).join("  →  ");
  const body = el("div", {},
    el("div", { class: "card-sub", text: "One page per subject. Links make it a map: start at index, follow a link, land on the page you need." }),
    svg,
    el("div", { class: "legend-row" }, el("span", {}, el("i", { class: "key wiki-ok" }), "link"), el("span", {}, el("i", { class: "key wiki-broken" }), "broken: the page doesn't exist"),
      el("span", { class: "mono", text: history })));
  const card = liveCard("wiki", `The wiki · ${v.summary}`, body, "wide wiki-card");
  card.classList.toggle("fail-card", v.broken.length > 0);
  card.classList.toggle("pass-card", v.broken.length === 0);
}

// ---- step 7: parallel writers, and what survived
function showWorker(v) {
  const rows = (state.workers[v.home] ||= {});
  const row = (rows[v.subject] ||= { subject: v.subject, page: v.page });
  if (v.status === "reading") row.read = v.chars; else row.wrote = v.chars;
  const shared = new Set(Object.values(rows).map((r) => r.page)).size === 1 && Object.keys(rows).length > 1;
  const table = el("table", { class: "features" },
    el("thead", {}, el("tr", {}, ...["worker", "page", "1 · read", "3 · wrote"].map((h) => el("th", { text: h })))),
    el("tbody", {}, ...Object.values(rows).map((r) => el("tr", {},
      el("td", { class: "mono", text: r.subject }), el("td", { class: "mono", text: r.page }),
      el("td", { text: r.read === undefined ? "…" : r.read ? `${r.read} ch` : "empty" }),
      el("td", { class: "state", text: r.wrote === undefined ? "▶ thinking…" : `${r.wrote} ch` })))));
  const body = el("div", {}, el("div", { class: "card-sub", text: shared
    ? "Three writers, one page. Each read it, thought for a while, and wrote the whole page back."
    : "One writer per page. Nobody can overwrite anybody." }), table);
  liveCard("workers:" + v.home, `Writers · ${v.home} · ${shared ? "1 shared page" : plural(Object.keys(rows).length, "page")}`, body, "half workers-card");
}

function showFacts(v) {
  const survived = v.facts.filter((f) => f.survived).length;
  const list = el("ul", { class: "facts" }, ...v.facts.map((f) => el("li", { class: f.survived ? "ok" : "lost" },
    el("span", { class: "icon", text: f.survived ? "✔" : "✘" }), el("span", { dir: "auto", text: f.text }))));
  const card = addCard(`Definitions · ${v.home} · ${survived} of ${v.facts.length} survived`, el("div", {},
    el("div", { class: "card-sub", text: "Checked word for word: is each definition still somewhere in memory?" }), list),
    "half facts-card " + (survived === v.facts.length ? "pass-card" : "fail-card"));
  return card;
}

// ---- step 3: a treemap of the memory folder. Same scale for both agents.
function showTreemap(v) {
  const total = v.files.reduce((s, f) => s + f.chars, 0);
  const W = 360, H = 210, ref = Math.max(2000, total);
  const scale = Math.sqrt(total / ref), w = W * scale, h = H * scale;
  const svg = el("svg:svg", { viewBox: `0 0 ${W} ${H}`, class: "treemap", role: "img", "aria-label": `Memory files of ${v.home}` });
  svg.append(el("svg:rect", { class: "tm-frame", x: 0.5, y: 0.5, width: W - 1, height: H - 1, rx: 6 }));
  const rects = [];
  (function split(items, x, y, w, h) {
    if (!items.length) return;
    if (items.length === 1) { rects.push({ ...items[0], x, y, w, h }); return; }
    const sum = items.reduce((s, f) => s + f.chars, 0);
    let acc = 0, i = 0;
    while (i < items.length - 1 && acc + items[i].chars <= sum / 2) acc += items[i++].chars;
    if (i === 0) acc = items[i++].chars;
    const f = acc / sum;
    if (w >= h) { split(items.slice(0, i), x, y, w * f, h); split(items.slice(i), x + w * f, y, w * (1 - f), h); }
    else { split(items.slice(0, i), x, y, w, h * f); split(items.slice(i), x, y + h * f, w, h * (1 - f)); }
  })([...v.files].sort((a, b) => b.chars - a.chars), 0, 0, w, h);
  rects.forEach((r, i) => svg.append(el("svg:g", { class: "tm" },
    el("svg:rect", { x: r.x + 1, y: r.y + 1, width: Math.max(0, r.w - 2), height: Math.max(0, r.h - 2), rx: 3, style: `--i:${i}` }),
    r.w > 54 && r.h > 18 ? el("svg:text", { x: r.x + 6, y: r.y + 15, text: r.path.split("/").pop() }) : null,
    el("svg:title", { text: `${r.path}: ${r.chars} characters` }))));
  addCard(`Memory · ${v.home} · ${plural(v.files.length, "file")} · ${total.toLocaleString()} characters`, el("div", {},
    el("div", { class: "card-sub", text: "Area = characters. Both agents are drawn to the same scale." }), svg), "half treemap-card");
}

// ---- every step you've run, side by side (kept in this browser)
function saveScore() {
  const homes = Object.entries(state.sessions).map(([home, list]) => ({
    home, right: list.filter((s) => s.correct === true).length, total: list.length,
    tokens: list.reduce((sum, s) => sum + s.tokens, 0) }));
  if (!homes.length) return;
  const scores = JSON.parse(localStorage.getItem("mem-scores") || "{}");
  scores[state.wf.name] = { title: state.wf.title, homes, at: Date.now() };
  localStorage.setItem("mem-scores", JSON.stringify(scores));
  showScoreboard(scores);
}

function showScoreboard(scores) {
  const rows = state.list.filter((w) => scores[w.name]).flatMap((w) => scores[w.name].homes.map((h) => ({ ...h, step: w.title, current: w.name === state.wf.name })));
  if (rows.length < 2) return;
  const maxTokens = Math.max(...rows.map((r) => r.tokens), 1);
  const table = el("table", { class: "features scoreboard" },
    el("thead", {}, el("tr", {}, ...["step", "disk", "right", "", "tokens", ""].map((h) => el("th", { text: h })))),
    el("tbody", {}, ...rows.map((r) => el("tr", { class: r.current ? "current" : "" },
      el("td", { text: r.step }), el("td", { class: "mono", text: r.home }),
      el("td", { class: "mono", text: `${r.right} / ${r.total}` }),
      el("td", { class: "bar-cell" }, el("div", { class: "tbar ok" }, el("i", { style: `width:${(r.right / r.total) * 100}%` }))),
      el("td", { class: "mono", text: k(r.tokens) }),
      el("td", { class: "bar-cell" }, el("div", { class: "tbar" }, el("i", { style: `width:${(r.tokens / maxTokens) * 100}%` })))))));
  addCard("Scoreboard · every step you've run", el("div", {},
    el("div", { class: "card-sub", text: "Same questions, same model. Only memory changed. (Kept in this browser.)" }), table), "wide scoreboard-card");
}

// ---------------------------------------------------------------- input() dialog
function showAsk(ev) {
  state.asking = ev.node;
  if (ev.node) nodeState(ev.node, { paused: true });
  $("ask-prompt").textContent = ev.prompt;
  $("ask").classList.remove("hidden");
  setStatus("<b>Waiting for you</b> · Y = yes, N = no", "paused");
}

function answer(value) {
  if ($("ask").classList.contains("hidden")) return;
  $("ask").classList.add("hidden");
  fetch(`/api/control?action=answer&value=${encodeURIComponent(value)}`);
  setStatus(`<b>Running</b> · ${state.mode}`);
}

// ---------------------------------------------------------------- running
function reset() {
  state.nodes = {}; state.edges = {};
  state.lines = {}; state.lastLine = {}; state.seen = {}; state.waiting = {};
  state.errorAt = null; state.pendingLLM = {};
  state.stats = { llm: 0, tools: 0, start: 0 };
  state.convos = {}; state.pending = {}; state.cards = {};
  state.sessions = {}; state.searches = {}; state.workers = {}; state.wikiPasses = []; state.wikiOrder = [];
  $("ask").classList.add("hidden");
  $("trace").innerHTML = "";
  $("data").innerHTML = "";
  $("data").append(el("div", { class: "data-empty muted", text: "Run the step: each session's grade and cost appear here, with the agent's disk, what it reads, and what the dreams change." }));
  $("popover").classList.add("hidden");
}

function setStatus(html, cls = "") {
  $("status").innerHTML = html;
  $("status").className = "status " + cls;
}

function run() {
  if (state.running) stop();
  state.inputs[state.wf.name] = $("task").value;
  reset();
  renderDiagram();
  paintLines(false);
  if (state.mode === "live" && !state.data.has_key) {
    setStatus("No API key: add OPENAI_API_KEY to .env, or use Replay", "error");
    return;
  }
  state.running = true;
  if (STATIC) {
    state.es = new Player(state.data.recordings[state.wf.name], handle);
    state.stats.start = performance.now();
    updateButtons();
    setStatus("<b>Running</b> · recorded replay");
    return;
  }
  const params = new URLSearchParams({ workflow: state.wf.name, task: $("task").value, mode: state.mode, step: state.step ? "1" : "0", speed: state.speed });
  state.es = new EventSource("/api/run?" + params);
  state.stats.start = performance.now();
  updateButtons();
  setStatus(`<b>Running</b> · ${state.mode}`);
  state.es.onmessage = (msg) => handle(JSON.parse(msg.data));
  state.es.onerror = () => { if (state.running) finish("Connection lost", "error"); };
}

function stop() {
  if (!STATIC) fetch("/api/control?action=stop");
  finish("Stopped");
}

function finish(text, cls = "") {
  state.es?.close();
  state.es = null;
  state.running = false;
  state.paused = null;
  for (const id of Object.keys(state.nodes)) nodeState(id, { paused: false, thinking: 0 });
  updateButtons();
  if (text) setStatus(text, cls);
}

function updateButtons() {
  $("run").disabled = false;
  $("run").textContent = state.running ? "↻ Restart" : "▶ Run";
  $("stop").disabled = !state.running;
  $("next").disabled = !state.paused;
}

function control(action, value) {
  if (STATIC) { if (action === "next" || (action === "step" && value === "0")) state.es?.resume?.(); return; }
  if (state.running) fetch(`/api/control?action=${action}` + (value !== undefined ? `&value=${value}` : ""));
}

function next() {
  if (!state.paused) return;
  control("next");
}

// Plays recorded events on a virtual clock, so speed changes and step-mode
// pauses work just like a live run.
const PLAYBACK = { slow: 2, normal: 1, fast: 0.35 };

class Player {
  constructor(events, onEvent) {
    this.events = events;
    this.onEvent = onEvent;
    this.i = 0;
    this.clock = 0;
    this.pausedAt = null;
    this.closed = false;
    this.last = performance.now();
    requestAnimationFrame((now) => this.tick(now));
  }

  tick(now) {
    if (this.closed) return;
    const dt = (now - this.last) / 1000;
    this.last = now;
    if (!this.pausedAt) this.clock += dt / PLAYBACK[state.speed];
    while (!this.pausedAt && this.i < this.events.length && this.events[this.i].t <= this.clock) {
      const ev = this.events[this.i++];
      this.onEvent(ev);
      if (state.step && ev.type === "enter" && state.nodes[ev.node] && ev.node !== "input" && ev.node !== "output") {
        this.pausedAt = ev.node;
        this.onEvent({ type: "paused", node: ev.node });
      }
    }
    if (this.i < this.events.length) requestAnimationFrame((t) => this.tick(t));
  }

  resume() {
    if (!this.pausedAt) return;
    const node = this.pausedAt;
    this.pausedAt = null;
    this.onEvent({ type: "resumed", node });
  }

  close() { this.closed = true; }
}

function summaryLine() {
  const s = state.stats, secs = ((performance.now() - s.start) / 1000).toFixed(1);
  const n = (k, word) => `${k} ${word}${k === 1 ? "" : "s"}`;
  return `${secs}s · ${n(s.llm, "LLM call")} · ${n(s.tools, "tool call")}`;
}

function handle(ev) {
  switch (ev.type) {
    case "enter": {
      const n = state.nodes[ev.node];
      if (!n) break;
      n.last = { args: ev.args };
      nodeState(ev.node, { count: n.count + 1, active: n.active + 1, failed: false });
      const args = Object.entries(ev.args || {});
      if (isTool(n.kind)) { state.stats.tools += 1; setSub(ev.node, args.map(([, v]) => v).join(", ")); }
      else if (ev.node !== "input" && ev.node !== "output") setSub(ev.node, "running…");
      if (ev.node !== "input" && ev.node !== "output" && ev.fn !== "chat") {
        trace(el("div", {}, stamp(ev.t), el("span", { class: "who", text: `▶ ${n.label}` }),
          args.length ? el("div", { class: "args", dir: "auto", text: args.map(([k, v]) => `${k} = ${clip(v, 220)}`).join("\n") }) : null), `k-${n.kind}`);
      }
      break;
    }
    case "exit": {
      const n = state.nodes[ev.node];
      if (!n) break;
      n.last = { ...(n.last || {}), value: ev.value };
      nodeState(ev.node, { active: Math.max(0, n.active - 1), failed: ev.failed, paused: false });
      if (ev.node !== "input") setSub(ev.node, ev.value);
      if (isTool(n.kind) || n.kind === "code" || n.kind === "dream" || n.kind === "store" || ev.failed) {
        trace(el("div", {}, stamp(ev.t), el("span", { class: "who", text: `${ev.failed ? "✗" : "↩"} ${n.label}` }), el("div", { class: "val", dir: "auto", text: clip(ev.value, 400) })), ev.failed ? "error" : `k-${n.kind}`);
      }
      break;
    }
    case "edge": lightEdge(ev.from, ev.to); break;
    case "paused": {
      state.paused = ev.node;
      nodeState(ev.node, { paused: true });
      setStatus(`<b>Paused</b> before <b>${labelOf(ev.node)}</b> · press <b>Space</b>`, "paused");
      updateButtons();
      break;
    }
    case "resumed": {
      state.paused = null;
      nodeState(ev.node, { paused: false });
      setStatus(`<b>Running</b> · ${state.mode}`);
      updateButtons();
      break;
    }
    case "line": {
      (state.lines[ev.file] ||= {})[ev.thread] = ev.line;
      (state.seen[ev.file] ||= new Set()).add(ev.line);
      state.lastLine[ev.thread] = { file: ev.file, line: ev.line };
      if (ev.file === state.file) queuePaint(); else markBusyTabs();
      break;
    }
    case "ret": {
      if (state.lines[ev.file]) state.lines[ev.file][ev.thread] = null;
      queuePaint();
      break;
    }
    case "idle": {
      for (const file of Object.keys(state.lines)) if (ev.thread !== 0) state.lines[file][ev.thread] = null;
      queuePaint();
      break;
    }
    case "view": addView(ev); break;
    case "ask": showAsk(ev); break;
    case "answered": {
      $("ask").classList.add("hidden");
      if (state.asking) nodeState(state.asking, { paused: false });
      if (state.asking) setSub(state.asking, ev.answer === "y" ? "yes" : "no");
      trace(el("div", {}, stamp(ev.t), el("span", { class: "who", text: `👤 You answered: ${ev.answer}` })), "k-human");
      state.asking = null;
      break;
    }
    case "llm_start": {
      state.stats.llm += 1;
      if (ev.request.messages) showConversation(ev.request, ev.thread);
      if (ev.node) { const n = state.nodes[ev.node]; nodeState(ev.node, { thinking: (n.thinking || 0) + 1 }); setSub(ev.node, "thinking…"); }
      state.waiting[ev.thread] = state.lastLine[ev.thread];
      state.pendingLLM[ev.thread] = traceLLM(ev);
      queuePaint();
      break;
    }
    case "llm_end": {
      if (ev.node) { const n = state.nodes[ev.node]; nodeState(ev.node, { thinking: Math.max(0, (n.thinking || 1) - 1) }); }
      state.waiting[ev.thread] = null;
      const pending = state.pendingLLM[ev.thread];
      if (pending) {
        pending.reply.className = "reply";
        pending.reply.setAttribute("dir", "auto");
        pending.reply.textContent = "";
        if (ev.reply.text) pending.reply.append(document.createTextNode(clip(ev.reply.text, 1500)));
        if (ev.reply.tool_calls.length) pending.reply.append(el("div", { class: "calls", text: "→ " + ev.reply.tool_calls.join("\n→ ") }));
        pending.entry.querySelector(".t").textContent = `${ev.t.toFixed(1)}s · ${ev.seconds}s`;
      }
      addReply(ev.reply, ev.thread);
      if (ev.node && ev.reply.tool_calls.length) setSub(ev.node, "→ " + ev.reply.tool_calls.map((c) => c.split("(")[0]).join(", "));
      queuePaint();
      break;
    }
    case "done": {
      $("diagram").classList.add("finished");
      addCard("Output", el("pre", { class: "output-text", dir: "auto", text: ev.result }), "wide output");
      saveScore();
      trace(el("div", {}, stamp(ev.t), el("span", { class: "who", text: "✓ Output" }), el("div", { class: "reply", dir: "auto", text: ev.result })), "done");
      state.lines = {}; state.waiting = {};
      paintLines(false);
      finish(`<b>Done</b> · ${summaryLine()}`);
      break;
    }
    case "error": {
      state.errorAt = ev.file ? { file: ev.file, line: ev.line } : null;
      trace(el("div", {}, stamp(ev.t), el("span", { class: "who", text: "✗ " + ev.message }), el("details", {}, el("summary", { text: "traceback" }), el("pre", { class: "val", text: ev.trace }))), "error");
      if (ev.file && state.wf.files[ev.file] && ev.file !== state.file) { state.file = ev.file; renderTabs(); renderCode(); }
      paintLines();
      finish(`<b>Error</b> · ${ev.message}`, "error");
      break;
    }
    case "stopped": finish("Stopped"); break;
    case "end": if (state.running) finish(""); break;
  }
}

// ---------------------------------------------------------------- controls
function wireControls() {
  $("run").onclick = run;
  $("stop").onclick = stop;
  $("next").onclick = next;
  $("help-btn").onclick = () => $("help").classList.toggle("hidden");
  $("help").onclick = () => $("help").classList.add("hidden");
  $("toggle-sidebar").onclick = () => { state.sidebar = !state.sidebar; applySettings(); };
  for (const b of document.querySelectorAll(".panel-tabs button")) b.onclick = () => { state.panel = b.dataset.panel; state.trace = true; applySettings(); };
  $("reset-task").onclick = () => { $("task").value = state.wf.example; delete state.inputs[state.wf.name]; };
  $("task").addEventListener("input", () => { state.inputs[state.wf.name] = $("task").value; });
  for (const id of ["mode", "speed"]) {
    $(id).addEventListener("click", (ev) => {
      const v = ev.target.dataset.value;
      if (!v) return;
      setOption(id, v);
    });
  }
  $("step").onclick = toggleStep;
  $("ask-yes").onclick = () => answer("y");
  $("ask-no").onclick = () => answer("n");
  document.addEventListener("keydown", onKey);
}

function setOption(id, value) {
  state[id] = value;
  applySettings();
  if (id === "speed") control("speed", value);
}

function toggleStep() {
  state.step = !state.step;
  applySettings();
  control("step", state.step ? "1" : "0");
}

function onKey(ev) {
  if (!$("ask").classList.contains("hidden")) {           // the input() dialog is open
    if (ev.key === "y" || ev.key === "Y") answer("y");
    else if (ev.key === "n" || ev.key === "N") answer("n");
    else if (ev.key === "Escape") stop();
    else return;
    ev.preventDefault();
    return;
  }
  const typing = ev.target.tagName === "TEXTAREA";
  if (typing) {
    if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); ev.target.blur(); run(); }
    if (ev.key === "Escape") ev.target.blur();
    return;
  }
  if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
  const speeds = ["slow", "normal", "fast"];
  const files = Object.keys(state.wf.files);
  const key = ev.key;
  if (key === "Enter") run();
  else if (key === " " || key === "ArrowRight") { if (state.paused) next(); else if (!state.running && key === " ") run(); }
  else if (key === "PageDown") { if (state.paused) next(); else select(state.index + 1); }
  else if (key === "ArrowDown") select(state.index + 1);
  else if (key === "ArrowUp" || key === "PageUp") select(state.index - 1);
  else if (key === "Escape") { if (!$("help").classList.contains("hidden")) $("help").classList.add("hidden"); else if (state.running) stop(); }
  else if (key === "s" || key === "S") toggleStep();
  else if (key === "m" || key === "M") setOption("mode", state.mode === "replay" ? "live" : "replay");
  else if (key === "-") setOption("speed", speeds[Math.max(0, speeds.indexOf(state.speed) - 1)]);
  else if (key === "=" || key === "+") setOption("speed", speeds[Math.min(2, speeds.indexOf(state.speed) + 1)]);
  else if (key === "1") { state.layout = "split"; applySettings(); }
  else if (key === "2") { state.layout = "diagram-only"; applySettings(); }
  else if (key === "3") { state.layout = "code-only"; applySettings(); }
  else if (key === "[" || key === "]") {
    const i = (files.indexOf(state.file) + (key === "]" ? 1 : -1) + files.length) % files.length;
    state.file = files[i]; renderTabs(); renderCode();
  }
  else if (key === "l" || key === "L") { state.trace = !state.trace; applySettings(); }
  else if (key === "d" || key === "D") { state.panel = state.panel === "data" ? "trace" : "data"; state.trace = true; applySettings(); }
  else if (key === "b" || key === "B") { state.sidebar = !state.sidebar; applySettings(); }
  else if (key === "t" || key === "T") { state.theme = state.theme === "dark" ? "light" : "dark"; applySettings(); }
  else if (key === "?") $("help").classList.toggle("hidden");
  else return;
  ev.preventDefault();
}

boot();
