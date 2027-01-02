// The "Plejd BLE" page. Plain web component, no build step. All text from the mesh is set with textContent.
const DOMAIN = "pyplejd_ble_log";
// what a row is: filter value, label, shown from the start, color of its dot and check box
const KINDS = [["rx", "Received", true, "#2e7d32"], ["tx", "Sent by HA", true, "#1e88e5"],
  ["state", "State check answers", false, "#8a8a8a"], ["debug", "Debug lines", true, "#8e24aa"], ["note", "Notes", true, "#f9a825"]];
const DOTS = Object.fromEntries(KINDS.map(([kind, , , color]) => [kind, color]));
// message kinds: short label and its color
const TAGS = { 0x0015: ["ask buttons", "#6d4c41"], 0x0016: ["button", "#c62828"], 0x001b: ["clock", "#00838f"],
  0x0021: ["scene", "#6a1b9a"], 0x0097: ["order", "#1565c0"], 0x0098: ["level", "#2e7d32"], 0x00c8: ["level", "#2e7d32"],
  0x0420: ["sensor", "#ad5700"], 0x0434: ["light", "#827717"], 0x002b: ["fault", "#ad1457"] };
// the filters are remembered in this browser
const SAVED = "pyplejd_ble_log.filters";
const DEFAULTS = () => ({ kinds: KINDS.filter((k) => k[2]).map((k) => k[0]), addresses: [], hidden: [], scenes: [],
  follow: false, unknown: false, changes: false, search: "", from: "", to: "", fold: true, live: true, paused: null, range: "all", onlyUnclear: false });
const RANGES = [["hour", "Last hour"], ["today", "Today"], ["all", "Everything kept"]];
const MOST = 20; // messages in one comparison
// How far before and after its moment a time view reaches (seconds).
const SPANS = [[0, "0 s"], [2, "2 s"], [5, "5 s"], [10, "10 s"], [20, "20 s"], [60, "1 min"], [120, "2 min"], [300, "5 min"], [600, "10 min"]];
// A time view: `at` (seconds) with `before` and `after` around it.
const spanOf = (view) => ({ start: view.at - view.before, end: view.at + view.after });

function savedFilters() {
  const filters = DEFAULTS();
  try {
    const saved = JSON.parse(localStorage.getItem(SAVED) || "{}");
    for (const [key, value] of Object.entries(filters)) {
      const same = key === "paused" ? typeof saved[key] === "number"
        : typeof saved[key] === typeof value && Array.isArray(saved[key]) === Array.isArray(value);
      if (same) filters[key] = saved[key];
    }
  } catch { /* no storage, or not readable: start with the defaults */ }
  if (!filters.live && filters.paused === null) filters.paused = Date.now() / 1000;
  return filters;
}

const tag = (command) => TAGS[command] || [`0x${command.toString(16).padStart(4, "0")}`, "#546e7a"];

const CSS = `
:host{display:block;height:100%;overflow:auto;background:var(--primary-background-color,#fafafa);
  color:var(--primary-text-color,#212121);font:15px/1.4 var(--paper-font-body1_-_font-family,Roboto,sans-serif)}
.wrap{max-width:1100px;margin:0 auto;padding:12px}
header{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
h1{font-size:20px;font-weight:500;margin:0;flex:1}
button,select,input{font:inherit;color:inherit;background:var(--card-background-color,#fff);
  border:1px solid var(--divider-color,#ddd);border-radius:8px;padding:7px 10px;max-width:100%}
button{cursor:pointer}
button.main{background:var(--primary-color,#03a9f4);color:var(--text-primary-color,#fff);border-color:transparent}
.card{background:var(--card-background-color,#fff);border:1px solid var(--divider-color,#ddd);border-radius:12px;padding:10px;margin-top:10px}
.line{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
label{display:inline-flex;gap:5px;align-items:center}
summary{cursor:pointer;font-weight:500}
.row{display:flex;gap:10px;padding:6px 4px;border-top:1px solid var(--divider-color,#eee)}
.row:first-child{border-top:0}
.row.tap{cursor:pointer}
.time{flex:0 0 92px;color:var(--secondary-text-color,#666);font-variant-numeric:tabular-nums}
.what{flex:1;min-width:0;overflow-wrap:anywhere}
.hex{font-family:ui-monospace,Menlo,monospace;font-size:12px;color:var(--secondary-text-color,#666);font-variant-ligatures:none;font-feature-settings:'calt' 0}
.dot{flex:0 0 10px;height:10px;border-radius:50%;margin-top:6px}
.tag{display:inline-block;margin-right:6px;padding:0 7px;border-radius:9px;color:#fff;font-size:12px;font-weight:400}
input.kind{appearance:none;-webkit-appearance:none;box-sizing:border-box;width:20px;height:20px;margin:0;padding:0;
  border-radius:50%;border:2px solid var(--c);background:transparent;cursor:pointer}
input.kind:checked{background:var(--c) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'%3E%3Cpath d='M5 10.5l3.2 3L15 7' fill='none' stroke='white' stroke-width='2.4'/%3E%3C/svg%3E") center/100%}
.pick{position:relative}
.pick>summary{list-style:none;font-weight:400;border:1px solid var(--divider-color,#ddd);border-radius:8px;padding:7px 10px}
.pick>summary::after{content:" ▾"}
.pick>div{position:absolute;z-index:5;top:calc(100% + 4px);left:0;width:max-content;max-width:80vw;max-height:60vh;overflow:auto;
  background:var(--card-background-color,#fff);border:1px solid var(--divider-color,#ddd);border-radius:10px;
  box-shadow:0 4px 16px rgba(0,0,0,.2);padding:4px 12px}
.pick label{display:flex;padding:7px 0}
.pick .head{font-weight:500;margin-top:8px;border-top:1px solid var(--divider-color,#eee);padding-top:6px}
.pick>summary{max-width:70vw;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.state .what>div:first-child,.debug .what,.mark .what{color:var(--secondary-text-color,#666)}
.note{background:rgba(255,193,7,.18)}
.unknown .what>div:first-child{font-weight:600}
.day{font-weight:500;margin:10px 4px 2px}
pre{margin:2px 0 8px;padding:10px;border-radius:8px;background:var(--secondary-background-color,#eef);
  font:13px/1.45 ui-monospace,Menlo,monospace;overflow-x:auto;font-variant-ligatures:none;font-feature-settings:'calt' 0}
[hidden]{display:none!important}
button.on{background:var(--primary-color,#03a9f4);color:var(--text-primary-color,#fff);border-color:transparent}
button:disabled{opacity:.5;cursor:default}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:6px 5px;border-top:1px solid var(--divider-color,#eee);vertical-align:top}
th{font-weight:500;border-top:0}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
tr.tap{cursor:pointer}
tr.unknown td:first-child{font-weight:600}
tr.device{background:var(--secondary-background-color,#f1f1f5)}
tr.device td:first-child{padding-left:22px}
.scroll{overflow-x:auto}
table.bytes{width:auto;font:13px/1.4 ui-monospace,Menlo,monospace;font-variant-ligatures:none;font-feature-settings:'calt' 0}
table.bytes th,table.bytes td{padding:4px 3px;border-top:0;white-space:nowrap;text-align:center}
table.bytes th:first-child,table.bytes td:first-child{text-align:left;padding-right:10px}
td.diff{background:#ffd54f;color:#000;font-weight:700;border-radius:4px}
.pickbar{position:sticky;top:0;z-index:4}
.row.chosen{background:rgba(3,169,244,.18)}
.unclear,.guess{text-decoration:underline #e65100;text-decoration-thickness:3px;text-underline-offset:3px}
.guess{text-decoration-style:dotted}
.hex .unclear{color:#e65100;font-weight:700}
@media (max-width:600px){table:not(.bytes){font-size:13px}table:not(.bytes) th,table:not(.bytes) td{padding:6px 2px}
  tr.device td:first-child{padding-left:8px}}
.tools{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 8px}
.muted{color:var(--secondary-text-color,#666)}
.card.aside{opacity:.45}
.asideNote{margin-top:10px;font-weight:500}
.error{color:var(--error-color,#c62828)}
textarea{width:100%;height:160px;font:12px ui-monospace,Menlo,monospace}
`;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

const pad = (n, w = 2) => String(n).padStart(w, "0");
const clock = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
const day = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const localInput = (ts) => { const d = new Date(ts * 1000); return `${day(d)}T${clock(d)}`; };
const iso = (value, endOfSecond) => value ? new Date(new Date(value).getTime() + (endOfSecond ? 999 : 0)).toISOString() : undefined;

// A message's hex with the bytes that are not understood, or only guessed, marked.
function hexLine(item) {
  const marked = (i) => item.unclear?.includes(i) ? "unclear" : item.guess?.includes(i) ? "guess" : "";
  const parts = [];
  (item.hex.match(/../g) || []).forEach((byte, i) => {
    const last = parts[parts.length - 1];
    if (last && last[0] === marked(i)) last[1] += byte; else parts.push([marked(i), byte]);
  });
  return el("div", { className: "hex" }, ...parts.map(([mark, text]) => (mark ? el("span", { className: mark }, text) : text)));
}

// The byte drawing: each byte group with a line down to its meaning; a list when that is too wide.
function drawing(fields, width) {
  const at = [];
  let col = 0;
  for (const [hex] of fields) { at.push(col); col += hex.length + 3; }
  const bars = (n) => { let line = ""; for (let i = 0; i < n; i++) line = line.padEnd(at[i]) + "|"; return line; };
  const lines = [fields.map(([hex]) => hex).join("   "), bars(fields.length)];
  for (let i = fields.length - 1; i >= 0; i--) {
    lines.push((bars(i).padEnd(at[i]) + "+").padEnd(col, "-") + " " + fields[i][1]);
    if (fields[i][2]) lines.push(bars(i).padEnd(at[i] + 2) + fields[i][2]);
  }
  if (Math.max(...lines.map((l) => l.length)) <= width) return { text: lines.join("\n"), tree: true };
  const w = Math.max(...fields.map(([hex]) => hex.length));
  return { tree: false, text: fields.map(([hex, meaning, note]) =>
    `${hex.padEnd(w)}  ${meaning}` + (note ? `\n${" ".repeat(w + 2)}${note}` : "")).join("\n") };
}

// ---- Export: the time window as text ---------------------------------------------------------------------------

class Export {
  constructor(page) {
    this.page = page;
    this.all = el("input", { type: "checkbox", checked: true, onchange: () => this.count() });
    this.counted = el("span", { className: "muted" });
    this.box = el("div");
    this.node = el("details", { className: "card", ontoggle: () => this.count() },
      el("summary", {}, "Export"),
      el("p", { className: "muted" }, "Exports the time window set above. Empty fields mean from the oldest or up to now."),
      el("div", { className: "line" },
        el("label", {}, this.all, "Everything in the window (ignore the other filters)")),
      el("div", { className: "line" }, this.counted,
        el("button", { className: "main", onclick: () => this.download() }, "Download"),
        el("button", { onclick: () => this.copy() }, "Copy")),
      this.box);
  }

  query() {
    const q = this.page._query();
    return this.all.checked ? { start: q.start, end: q.end } : q;
  }

  async count() {
    if (!this.node.open) return;
    this.counted.textContent = "Counting…";
    this.box.replaceChildren();
    try {
      const result = await this.page._ws("export", { ...this.query(), count_only: true });
      this.counted.textContent = result.cut ? `More than ${result.count} lines: narrow the time window` : `${result.count} lines`;
    } catch (err) { this.counted.textContent = err?.message || String(err); }
  }

  async text() {
    const result = await this.page._ws("export", this.query());
    this.counted.textContent = result.cut ? `First ${result.count} lines only` : `${result.count} lines`;
    return result.text;
  }

  async download() {
    try {
      const url = URL.createObjectURL(new Blob([await this.text()], { type: "text/plain" }));
      const now = new Date();
      const link = el("a", { href: url, download: `plejd_ble_${day(now)}_${clock(now).replaceAll(":", "")}.txt` });
      this.page.shadowRoot.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (err) { this.page._fail(err); }
  }

  // For where a download does not work (some apps): the clipboard, or a box to copy from by hand.
  async copy() {
    try {
      const text = await this.text();
      try {
        await navigator.clipboard.writeText(text);
        this.counted.textContent += ", copied";
      } catch {
        const box = el("textarea", { value: text, readOnly: true });
        this.box.replaceChildren(el("p", {}, "Select all in the box and copy:"), box);
        box.select();
      }
    } catch (err) { this.page._fail(err); }
  }
}

// ---- Overview: one row per message kind, with its devices ---------------------------------------------------

class Overview {
  constructor(page) {
    this.page = page;
    this.kinds = [];
    this.expanded = new Set(); // message kinds opened
    const f = page._filters;
    const range = el("select", { onchange: (ev) => { f.range = ev.target.value; page._save(); this.load(); } },
      ...RANGES.map(([value, label]) => el("option", { value }, label)));
    range.value = f.range;
    this.list = el("div", { className: "card scroll" });
    this.node = el("div", { hidden: true },
      el("div", { className: "card line" }, el("label", {}, "Time", range),
        el("button", { onclick: () => this.load() }, "Refresh"),
        el("label", {}, el("input", { type: "checkbox", checked: f.onlyUnclear,
          onchange: (ev) => { f.onlyUnclear = ev.target.checked; page._save(); this.render(); } }),
          "Only with something not understood"),
        el("span", { className: "muted" }, "Received and sent messages. Tap a kind to see its devices.")),
      this.list);
  }

  // The start of the overview's time choice, or nothing for everything that is kept.
  since() {
    const range = this.page._filters.range, now = new Date();
    if (range === "hour") return new Date(now.getTime() - 3600000).toISOString();
    if (range === "today") return new Date(now.getFullYear(), now.getMonth(), now.getDate()).toISOString();
    return undefined;
  }

  async load() {
    try {
      this.kinds = (await this.page._ws("overview", { start: this.since() })).kinds;
      this.page._status.textContent = "";
      this.render();
    } catch (err) { this.page._fail(err); }
  }

  render() {
    const when = (ts) => { const d = new Date(ts * 1000); return day(d) === day(new Date()) ? clock(d) : `${day(d).slice(5)} ${clock(d)}`; };
    const num = (value) => el("td", { className: "n" }, String(value));
    const head = el("tr", {}, ...["Message kind", "Count", "Different", "Not understood", "Devices", "Last seen"].map((label, i) =>
      el("th", { className: i && i < 5 ? "n" : "" }, label)));
    const rows = [head];
    const only = this.page._filters.onlyUnclear;
    const open_ = (x, kind) => !only || x.unclear > 0 || kind.unknown || kind.guess;
    for (const kind of this.kinds.filter((k) => open_(k, k))) {
      const open = this.expanded.has(kind.command);
      rows.push(el("tr", { className: `kind tap${kind.unknown ? " unknown" : ""}`, onclick: () => {
        if (open) this.expanded.delete(kind.command); else this.expanded.add(kind.command);
        this.render();
      } }, el("td", {}, this.page._tag(kind.command), kind.name,
        kind.guess && !kind.name.includes("not confirmed") ? el("div", { className: "muted" }, "partly a guess") : null),
        num(kind.count), num(kind.different), num(kind.unclear || "–"), num(kind.devices.length),
        el("td", {}, when(kind.last))));
      if (!open) continue;
      for (const device of kind.devices.filter((d) => open_(d, kind))) {
        const title = `${device.address}: ${device.name}`;
        rows.push(el("tr", { className: "device" },
          el("td", {}, title, el("div", { className: "tools", style: "margin:6px 0 0" },
            el("button", { onclick: () => this.messagesOf(kind, device) }, "Messages"),
            el("button", { disabled: device.different < 2, onclick: () => this.compareLatest(kind, device) }, "Compare"))),
          num(device.count), num(device.different), num(device.unclear || "–"), el("td"), el("td", {}, when(device.last))));
      }
    }
    this.list.replaceChildren(rows.length > 1 ? el("table", {}, ...rows)
      : el("div", { className: "muted" }, this.kinds.length ? "Everything in this time is understood." : "No messages in this time."));
  }

  messagesOf(kind, device) {
    const page = this.page;
    page._choose(null);
    page._go("messages");
    page._show({ title: `${tag(kind.command)[0]} messages from`, text: `${device.address}: ${device.name}`,
      addresses: [device.address], commands: [kind.command], start: this.since() });
  }

  async compareLatest(kind, device) {
    try {
      const { items } = await this.page._ws("variants", { command: kind.command, address: device.address, start: this.since() });
      this.page._comparison.show(items, "overview");
    } catch (err) { this.page._fail(err); }
  }
}

// ---- Comparison: messages one under the other, byte under byte -----------------------------------------------

class Comparison {
  constructor(page) {
    this.page = page;
    this.node = el("div", { hidden: true });
  }

  // The chosen messages one under the other, byte under byte, oldest first.
  show(items, from) {
    const lines = [...items].sort((a, b) => a.ts - b.ts || a.id - b.id);
    const bytes = lines.map((item) => item.hex.match(/../g) || []);
    const width = Math.max(0, ...bytes.map((b) => b.length));
    const columns = [...Array(width).keys()];
    const changed = columns.map((i) => new Set(bytes.map((b) => b[i])).size > 1);
    const odd = columns.map((i) => lines.some((x) => x.unclear?.includes(i)));
    const mark = (item, i) => item.unclear?.includes(i) ? "unclear" : item.guess?.includes(i) ? "guess" : "";
    const alike = (of) => new Set(lines.map(of)).size < 2;
    const mixed = [
      alike((x) => x.kind === "state") ? null : "state check answers are laid out differently from other messages",
      alike((x) => x.command) ? null : "they are of different message kinds",
      alike((x) => x.hex.slice(0, 2)) ? null : "they are from different addresses",
    ].filter(Boolean);
    const stamp = (ts) => { const d = new Date(ts * 1000); return `${clock(d)}.${Math.floor((ts % 1) * 10)}`; };
    const several = new Set(lines.map((x) => day(new Date(x.ts * 1000)))).size > 1;
    const time = (ts) => (several ? `${day(new Date(ts * 1000)).slice(5)} ` : "") + stamp(ts);
    const table = el("table", { className: "bytes" },
      el("tr", {}, el("th", {}, "Byte"), ...columns.map((i) => el("th", { className: odd[i] ? "unclear" : "" }, String(i + 1)))),
      ...lines.map((item, n) => el("tr", { className: "line-of" }, el("td", {}, time(item.ts)),
        ...columns.map((i) => el("td", { className: n && bytes[n][i] !== bytes[n - 1][i] ? "diff" : "" },
          el("span", { className: mark(item, i) }, bytes[n][i] ?? ""))))),
      el("tr", { className: "marks" }, el("td", {}, "changed"), ...columns.map((i) => el("td", {}, changed[i] ? "^^" : ""))));
    // what the bytes are, going by the longest message
    const longest = lines[bytes.findIndex((b) => b.length === width)];
    let at = 0;
    const meanings = (longest?.fields || []).map(([hex, meaning]) => {
      const first = at + 1;
      at += hex.split(" ").length;
      const unsure = odd.slice(first - 1, at).some(Boolean) && !meaning.startsWith("meaning not known");
      return el("div", {}, `${at > first ? `Bytes ${first}–${at}` : `Byte ${first}`}: ${meaning.replace(/: value .*/, "")}`
        + (unsure ? " (not understood)" : ""));
    });
    const count = changed.filter(Boolean).length;
    this.node.replaceChildren(...[
      el("div", { className: "card line" }, el("button", { className: "main", onclick: () => this.page._go(from) }, "Back"),
        el("span", {}, `${lines.length} messages, oldest first. ${count} of ${width} bytes change. `
          + "Yellow: differs from the line above. Orange line: not understood.")),
      mixed.length ? el("div", { className: "card error" }, `Take care: ${mixed.join("; ")}.`) : null,
      el("div", { className: "card scroll" }, table),
      el("div", { className: "card" }, el("b", {}, "What each line says"),
        ...lines.map((item) => el("div", {}, `${time(item.ts)}  ${item.text}`))),
      el("div", { className: "card" }, el("b", {}, "What the bytes are"), ...meanings),
    ].filter(Boolean));
    this.page._go("compare");
  }
}

// ---- the page: the message list and its filters ---------------------------------------------------------------

class PyplejdBleLogPage extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._items = [];
    this._more = null;
    this._searched = null; // how far back a search got, when it stopped before filling the list
    this._open = null;
    this._view = null; // a time view (around a note or a moment) or one device's messages, in place of what the filters give
    this._screen = "messages"; // or "overview" or "compare"
    this._chosen = null; // while messages are picked for a comparison: id -> message
    this._filters = savedFilters();
    this._request = 0;
    this._ticks = 0;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (first) {
      this._build();
      if (this._pending) { this._show(this._pending); this._pending = null; } else this._load();
      this._seen();
    }
  }

  set narrow(narrow) { this._narrow = narrow; if (this._menu) this._menu.narrow = narrow; }

  connectedCallback() {
    // the Plejd panel opens this page with ?at=<seconds>&about=<text>: the time around that moment
    this._onAddress = () => this._fromAddress();
    window.addEventListener("location-changed", this._onAddress);
    this._fromAddress();
    this._timer = setInterval(() => {
      // not while reading a row or older rows: the list would move under the finger
      const f = this._filters; // a search looks through many rows, so it is not repeated by itself
      const view = this._view; // the time after a note fills up while it is watched
      const grows = view ? !view.commands && Date.now() / 1000 < spanOf(view).end + 5
        : f.live && !f.search && !f.unknown && !this._older && !f.to;
      if (grows && this._screen === "messages" && !this._chosen && this._open === null && !document.hidden) this._load(true);
      // new addresses and message kinds, but not while a list is being picked from
      if (++this._ticks % 20 === 0 && !this._picks.some((p) => p.node.open)) this._seen();
    }, 3000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    window.removeEventListener("location-changed", this._onAddress);
  }

  // ?at=<seconds since 1970>&about=<text> in the page's address: show the time around that moment, once.
  _fromAddress() {
    const params = new URLSearchParams(window.location.search);
    const at = Number(params.get("at"));
    if (!params.has("at") || !Number.isFinite(at)) return;
    history.replaceState(history.state, "", window.location.pathname); // a reload shows the usual list
    const view = { title: "From the Plejd panel", text: params.get("about") || "", at, before: 20, after: 20 };
    if (!this._list) { this._pending = view; return; } // shown once the page is built
    this._choose(null);
    this._go("messages");
    this._show(view);
  }

  _ws(type, data = {}) { return this._hass.callWS({ type: `${DOMAIN}/${type}`, ...data }); }

  _query() {
    // Around a note the filters are set aside, not changed: "Back" brings them back as they were.
    const view = this._view;
    if (view?.commands) { // from the overview: one device and one message kind
      return { kinds: ["rx", "tx"], addresses: view.addresses, commands: view.commands, hidden: [], scenes: [], follow: false,
        unknown: false, changes: false, search: "", start: view.start };
    }
    if (view) {
      const { start, end } = spanOf(view);
      return { kinds: ["rx", "tx", "note", "mark"], addresses: [], hidden: [], scenes: [], follow: false, unknown: false,
        changes: true, search: "", start: new Date(start * 1000).toISOString(), end: new Date(end * 1000).toISOString() };
    }
    const f = this._filters;
    return { kinds: [...f.kinds, "mark"], addresses: f.addresses, hidden: f.hidden, scenes: f.scenes, follow: f.follow,
      unknown: f.unknown, changes: f.changes, search: f.search, start: iso(f.from), end: iso(f.to, true) };
  }

  // Without Live the list ends where it was paused. A "To" time says by itself where to end.
  _listQuery() {
    const f = this._filters, query = this._query();
    if (!this._view && !f.live && !f.to) query.end = new Date(f.paused * 1000).toISOString();
    return query;
  }

  _save() {
    const f = this._filters;
    try { localStorage.setItem(SAVED, JSON.stringify(f)); } catch { /* then they last until the page is left */ }
    this._pausedText.textContent = f.live ? "" : `Paused at ${clock(new Date(f.paused * 1000))}`;
  }

  _build() {
    const f = this._filters;
    const change = (apply) => (ev) => { apply(ev.target); this._leaveView(); this._open = null; this._load(); };
    this._menu = el("ha-menu-button", { hass: this._hass, narrow: this._narrow });
    this._seenLists = { addresses: [], commands: [], scenes: [] };
    this._picks = [
      this._picker("addresses", "All addresses", "addresses", () => this._addressGroups()),
      this._kindPicker(),
      this._picker("scenes", "No scene filter", "scenes", () => [[false, "Scenes"], [true, "Schedules"]].map(
        ([scheduled, heading]) => [heading,
        this._seenLists.scenes.filter((s) => s[2] === scheduled).map(([number, name]) => [number, name])])),
    ];
    this._picks[2].extra = () => el("label", {}, el("input", { type: "checkbox", checked: f.follow,
      onchange: (ev) => { f.follow = ev.target.checked; this._reload(); } }), "Also their outputs\u2019 reports within 5 s");
    // a tap anywhere else closes an open list
    this.shadowRoot.addEventListener("click", (ev) => {
      for (const p of this._picks) if (!ev.composedPath().includes(p.node)) p.node.open = false;
    });
    this._pausedText = el("span", { className: "muted" });
    this._from = el("input", { type: "datetime-local", step: 1, value: f.from, onchange: change((t) => { f.from = t.value; this._export.count(); }) });
    this._to = el("input", { type: "datetime-local", step: 1, value: f.to, onchange: change((t) => { f.to = t.value; this._export.count(); }) });
    const check = (label, checked, onchange) => el("label", {}, el("input", { type: "checkbox", checked, onchange }), label);
    this._export = new Export(this);
    this._status = el("div", { className: "muted" });
    this._viewText = el("div");
    // widen or narrow a time view: how far before and after its moment
    const spanPick = (side) => el("select", { onchange: (ev) => this._show({ ...this._view, [side]: Number(ev.target.value) }) },
      ...SPANS.map(([value, label]) => el("option", { value }, label)));
    this._before = spanPick("before");
    this._after = spanPick("after");
    this._spanLine = el("div", { className: "line" }, el("label", {}, "Show", this._before, "before and"),
      el("label", {}, this._after, "after"));
    this._viewBar = el("div", { className: "card", hidden: true }, this._viewText, this._spanLine,
      el("div", { className: "line" }, el("button", { className: "main", onclick: () => {
        const toOverview = Boolean(this._view?.commands);
        this._show(null);
        if (toOverview) this._go("overview");
      } }, "Back")));
    this._list = el("div", { className: "card" });
    this._older_button = el("button", { onclick: () => this._loadOlder() }, "Load older");
    this._tabs = [["messages", "Messages"], ["overview", "Overview"]].map(([screen, label]) =>
      el("button", { onclick: () => this._go(screen) }, label));
    this._compareButton = el("button", { onclick: () => this._choose(this._chosen ? null : new Map()) }, "Compare…");
    this._pickText = el("span");
    this._pickGo = el("button", { className: "main", onclick: () => this._comparison.show([...this._chosen.values()], "messages") }, "Show");
    this._pickBar = el("div", { className: "card line pickbar", hidden: true }, this._pickText, this._pickGo,
      el("button", { onclick: () => this._choose(null) }, "Cancel"));
    // While a view is open the filters are set aside: shown greyed out, and they can't be changed until Back.
    this._asideNote = el("div", { className: "asideNote", hidden: true }, "Set aside while this view is open: tap Back to use them.");
    this._messages = el("div", {}, this._asideNote,
      el("div", { className: "card line filters" },
        ...KINDS.map(([kind, label, , color]) => {
          const node = check(label, f.kinds.includes(kind), change((t) => {
            f.kinds = t.checked ? [...f.kinds, kind] : f.kinds.filter((k) => k !== kind);
          }));
          node.firstChild.className = "kind";
          node.firstChild.style.setProperty("--c", color);
          return node;
        })),
      el("div", { className: "card line filters" }, ...this._picks.map((p) => p.node),
        el("input", { type: "search", placeholder: "Search words or hex", value: f.search,
          onchange: change((t) => { f.search = t.value; }) }),
        check("Only unknown", f.unknown, change((t) => { f.unknown = t.checked; })),
        check("Only changes", f.changes, change((t) => { f.changes = t.checked; })),
        check("Fold repeats", f.fold, (ev) => { f.fold = ev.target.checked; this._save(); this._render(); }),
        check("Live", f.live, (ev) => {
          f.live = ev.target.checked;
          f.paused = f.live ? null : Date.now() / 1000;
          this._save();
          if (f.live || this._view) { this._leaveView(); this._load(); }
        }),
        this._pausedText,
        el("button", { onclick: () => this._reset() }, "Reset filters")),
      el("div", { className: "card line filters" }, el("label", {}, "From", this._from), el("label", {}, "To", this._to),
        el("button", { onclick: () => { f.from = f.to = this._from.value = this._to.value = ""; this._leaveView(); this._load(); this._export.count(); } }, "Clear")),
      this._export.node, el("div", { className: "tools", style: "margin:10px 0 0" }, this._compareButton),
      this._viewBar, this._pickBar, this._list, this._older_button);

    this._overview = new Overview(this);
    this._comparison = new Comparison(this);

    this.shadowRoot.append(el("style", { textContent: CSS }), el("div", { className: "wrap" },
      el("header", {}, this._menu, el("h1", {}, "Plejd BLE log"), ...this._tabs,
        el("button", { className: "main", onclick: () => this._mark() }, "Note now")),
      this._status, this._messages, this._overview.node, this._comparison.node));
    this._go("messages");
    this._save();
  }

  // The message list's filters back to how a new install starts (the overview keeps its own choices).
  _reset() {
    const f = this._filters;
    this._filters = { ...DEFAULTS(), range: f.range, onlyUnclear: f.onlyUnclear };
    this._view = this._chosen = this._open = null;
    this._older = false;
    this._items = [];
    this.shadowRoot.replaceChildren();
    this._build(); // the controls show the defaults
    this._load();
    this._seen();
  }

  _go(screen) {
    this._screen = screen;
    this._messages.hidden = screen !== "messages";
    this._overview.node.hidden = screen !== "overview";
    this._comparison.node.hidden = screen !== "compare";
    this._tabs.forEach((tab, i) => { tab.className = ["messages", "overview"][i] === screen ? "on" : ""; });
    if (screen === "overview") this._overview.load();
  }

  // Picking messages for a comparison: null ends it.
  _choose(chosen) {
    this._chosen = chosen;
    this._open = null;
    this._picking();
    this._render();
  }

  _picking() {
    const count = this._chosen?.size ?? 0;
    this._pickBar.hidden = !this._chosen;
    this._compareButton.className = this._chosen ? "on" : "";
    this._pickText.textContent = `Tap 2 to ${MOST} messages to compare. ${count} chosen.`;
    this._pickGo.disabled = count < 2;
  }

  async _seen() {
    try {
      this._seenLists = await this._ws("seen");
      for (const picker of this._picks) picker.show();
    } catch (err) { this._fail(err); }
  }

  // Shows the time around a note, or with null the filtered list again.
  _show(view) {
    this._view = view;
    this._export.node.hidden = Boolean(view?.commands); // an export goes by time, not by device
    this._more = this._searched = null;
    this._open = null;
    this._older = false;
    this._items = [];
    this._load();
    this._export.count();
    if (view) this._viewBar.scrollIntoView({ block: "nearest" });
  }

  // Back to the filtered list from a note's or a device's view (the Export box shows again).
  _leaveView() {
    this._view = null;
    this._export.node.hidden = false;
    this._older = false;
  }

  _reload() {
    this._leaveView();
    this._open = null;
    this._load();
    this._export.count();
  }

  _addressGroups() {
    return [["output", "Outputs"], ["room", "Rooms"], ["group", "Input groups"], ["device", "Buttons and sensors"],
      ["other", "Other"]].map(([group, heading]) => [heading, this._seenLists.addresses
        .filter((a) => a[1] === group).map(([address, , name]) => [address, `${address}: ${name}`])]);
  }

  // Every kind is ticked until it is unticked, so a kind that turns up later is shown.
  _kindPicker() {
    const summary = el("summary", {}, "All message kinds"), list = el("div");
    const picker = { node: el("details", { className: "pick" }, summary, list) };
    picker.show = () => {
      const f = this._filters, kinds = this._seenLists.commands;
      const hide = (hidden) => { f.hidden = hidden; picker.show(); this._reload(); };
      const top = list.scrollTop;
      list.replaceChildren(
        el("div", { className: "tools" },
          el("button", { onclick: (ev) => { ev.stopPropagation(); hide([]); } }, "Select all"),
          el("button", { onclick: (ev) => { ev.stopPropagation(); hide(kinds.map(([command]) => command)); } }, "Deselect all")),
        ...kinds.map(([command, name]) => el("label", {},
          el("input", { type: "checkbox", checked: !f.hidden.includes(command), onchange: (ev) => hide(ev.target.checked
            ? this._filters.hidden.filter((c) => c !== command) : [...this._filters.hidden, command]) }),
          this._tag(command), name)));
      list.scrollTop = top;
      summary.textContent = !f.hidden.length ? "All message kinds"
        : `${f.hidden.length} message kind${f.hidden.length === 1 ? "" : "s"} hidden`;
    };
    picker.show();
    return picker;
  }

  // A drop-down list of check boxes; nothing ticked means everything. `groups()` gives [heading, [value, name, tag]].
  _picker(key, all, noun, groups) {
    const summary = el("summary", {}, all), list = el("div");
    const picker = { node: el("details", { className: "pick" }, summary, list), extra: null };
    picker.show = () => {
      const chosen = this._filters[key];
      const choose = (values) => { this._filters[key] = values; picker.show(); this._reload(); };
      const option = (checked, onchange, ...label) =>
        el("label", {}, el("input", { type: "checkbox", checked, onchange }), ...label);
      const names = new Map();
      const rows = [option(!chosen.length, () => choose([]), all)];
      for (const [heading, options] of groups()) {
        if (heading && options.length) rows.push(el("div", { className: "head" }, heading));
        for (const [value, name, tag] of options) {
          names.set(value, name);
          rows.push(option(chosen.includes(value), (ev) => choose(ev.target.checked
            ? [...this._filters[key], value] : this._filters[key].filter((v) => v !== value)), ...(tag ? [tag] : []), name));
        }
      }
      const top = list.scrollTop; // a long list stays where it was
      list.replaceChildren(...(picker.extra ? [picker.extra()] : []), ...rows);
      list.scrollTop = top;
      summary.textContent = !chosen.length ? all
        : chosen.length === 1 ? names.get(chosen[0]) ?? `1 ${noun}` : `${chosen.length} ${noun}`;
    };
    picker.show();
    return picker;
  }

  _tag(command) {
    const [label, color] = tag(command);
    return el("span", { className: "tag", style: `background:${color}` }, label);
  }

  async _load(quiet) {
    const request = ++this._request, view = this._view;
    this._save();
    this._viewBar.hidden = !view;
    this._asideNote.hidden = !view;
    for (const card of this._messages.querySelectorAll(".card.filters")) {
      card.classList.toggle("aside", Boolean(view));
      card.inert = Boolean(view); // no taps, no typing
    }
    if (view) for (const p of this._picks) p.node.open = false;
    const oldestFirst = view && !view.commands;
    this._spanLine.hidden = !view || Boolean(view.commands);
    if (view && !view.commands) {
      for (const [pick, value] of [[this._before, view.before], [this._after, view.after]]) {
        if (!SPANS.some(([v]) => v === value)) pick.append(el("option", { value }, `${value} s`));
        pick.value = String(value);
      }
    }
    if (view) this._viewText.replaceChildren(el("b", {}, view.commands || !view.text ? `${view.title} ${view.text}` : `${view.title} “${view.text}”`),
      el("p", { className: "muted" }, view.commands ? "Newest first. Your filters are set aside until you tap Back."
        : "Oldest first. Received and sent messages, without repeats and clock messages. "
          + "Your filters are set aside until you tap Back. Export saves this time."));
    try {
      const result = await this._ws("list", { ...this._listQuery(), limit: 200 });
      // a note's time is short: all of it is fetched, then turned so that the oldest is first
      while (oldestFirst && result.more && result.items.length < 2000 && request === this._request) {
        const next = await this._ws("list", { ...this._listQuery(), limit: 200, before: result.more });
        result.items.push(...next.items);
        result.more = next.more;
        result.searched = next.searched;
      }
      if (request !== this._request) return;
      if (oldestFirst) { result.items.reverse(); result.more = result.searched = null; }
      const same = (a, b) => a.length === b.length && a[0]?.id === b[0]?.id && a.at(-1)?.id === b.at(-1)?.id;
      if (quiet && same(result.items, this._items)) return;
      this._items = result.items;
      this._more = result.more;
      this._searched = result.searched;
      this._status.className = "muted";
      this._status.textContent = "";
      this._render();
    } catch (err) { this._fail(err); }
  }

  async _loadOlder() {
    const request = ++this._request;
    this._older = true;
    try {
      const result = await this._ws("list", { ...this._listQuery(), limit: 200, before: this._more });
      if (request !== this._request) return;
      this._items = [...this._items, ...result.items];
      this._more = result.more;
      this._searched = result.searched;
      this._render();
    } catch (err) { this._fail(err); }
  }

  _fail(err) {
    this._status.className = "error";
    this._status.textContent = err?.message || String(err);
  }

  _folded() {
    if ((this._view && !this._view.commands) || !this._filters.fold) return this._items.map((item) => ({ item, times: 1 }));
    const out = [], last = new Map();
    for (const item of this._items) { // newest first
      const key = item.hex && `${item.kind}|${item.hex}`;
      const found = key ? last.get(key) : undefined;
      // Only reports and state checks repeat by themselves; presses and orders are each an event.
      const repeats = item.kind === "state" || /^..01..(0098|00c8|001b|0420)/.test(item.hex);
      if (found && repeats && found.oldest - item.ts <= 300) { found.times += 1; found.oldest = item.ts; continue; }
      const entry = { item, times: 1, oldest: item.ts };
      out.push(entry);
      if (key) last.set(key, entry);
    }
    return out;
  }

  _render() {
    const rows = [];
    let shownDay = "";
    for (const { item, times, oldest } of this._folded()) {
      const when = new Date(item.ts * 1000);
      if (day(when) !== shownDay) { shownDay = day(when); rows.push(el("div", { className: "day" }, shownDay)); }
      const picking = this._chosen !== null;
      const tap = picking ? Boolean(item.fields) : Boolean(item.fields) || item.kind === "note";
      const open = !picking && this._open === item.id;
      const chosen = picking && this._chosen.has(item.id);
      const press = () => {
        if (!picking) this._open = open ? null : item.id;
        else if (chosen) this._chosen.delete(item.id);
        else if (this._chosen.size < MOST) this._chosen.set(item.id, item);
        if (picking) this._picking();
        this._render();
      };
      rows.push(el("div", { className: `row ${item.kind}${item.unknown ? " unknown" : ""}${tap ? " tap" : ""}${chosen ? " chosen" : ""}`,
          onclick: tap ? press : () => {} },
        picking ? el("input", { type: "checkbox", checked: chosen, disabled: !item.fields }) : null,
        el("div", { className: "time" }, `${clock(when)}.${pad(Math.floor((item.ts % 1) * 10), 1)}`),
        el("span", { className: "dot", style: DOTS[item.kind] ? `background:${DOTS[item.kind]}` : "" }),
        el("div", { className: "what" },
          el("div", {}, item.command !== null && item.command !== undefined ? this._tag(item.command) : null,
            item.kind === "note" ? `Note: ${item.text}` : item.text,
            times > 1 ? el("span", { className: "muted" }, `  × ${times} since ${clock(new Date(oldest * 1000))}`
              // the count goes on in rows that are not loaded yet
              + (this._more && oldest - this._items[this._items.length - 1].ts <= 300 ? " or earlier" : "")) : null),
          item.hex ? hexLine(item) : null)));
      if (open) rows.push(this._detail(item));
    }
    if (this._searched) {
      const back = new Date(this._searched * 1000);
      rows.push(el("div", { className: "muted" }, `Searched back to ${day(back)} ${clock(back)} only. Tap “Load older” to search further.`));
    } else if (!rows.length) rows.push(el("div", { className: "muted" }, "No messages match."));
    this._list.replaceChildren(...rows);
    this._older_button.hidden = !this._more;
  }

  _detail(item) {
    const around = (seconds) => () => {
      const f = this._filters;
      f.from = this._from.value = localInput(Math.floor(item.ts - seconds));
      f.to = this._to.value = localInput(Math.floor(item.ts + seconds));
      this._export.node.open = true;
      this._older = false;
      this._load();
      this._export.count();
      this._export.node.scrollIntoView({ block: "nearest" });
    };
    if (item.kind === "note") {
      const show = (before, after) => () => this._show({ title: "Note", text: item.text, note: item.id, at: item.ts, before, after });
      return el("div", { className: "tools" },
        el("button", { onclick: show(0, 120) }, "Show next 2 min"),
        el("button", { onclick: show(20, 20) }, "Show ±20 s"),
        el("button", { onclick: async () => {
          const text = prompt(`Note for ${clock(new Date(item.ts * 1000))}`, item.text);
          if (text === null || !text.trim() || text.trim() === item.text) return;
          try {
            await this._ws("note/edit", { row: item.id, text: text.trim() });
            if (this._view?.note === item.id) this._view = { ...this._view, text: text.trim() };
            this._load();
          } catch (err) { this._fail(err); }
        } }, "Edit note"),
        el("button", { onclick: async () => {
          if (!confirm("Delete this note?")) return;
          await this._ws("note/delete", { row: item.id });
          this._show(this._view?.note === item.id ? null : this._view);
        } }, "Delete note"));
    }
    const width = Math.floor((this._list.clientWidth - 40) / 7.9);
    const { text, tree } = drawing(item.fields, width);
    return el("div", {},
      el("pre", { style: `white-space:${tree ? "pre" : "pre-wrap"}` }, [text, ...item.bits].join("\n")),
      el("div", { className: "tools" },
        el("button", { onclick: () => this._noteAt(item.ts) }, "Note here"),
        ...(this._view ? [] : [
          el("button", { onclick: around(5) }, "Export ±5 s"),
          el("button", { onclick: around(20) }, "Export ±20 s"),
          el("button", { onclick: around(120) }, "Export ±2 min")])));
  }

  // A note at a message's time: it shows right after that message.
  async _noteAt(ts) {
    const text = prompt(`Note for ${clock(new Date(ts * 1000))}`, "");
    if (text === null) return;
    try {
      await this._ws("note", { ts, text: text.trim() || "Note" });
      this._open = null;
      this._load();
    } catch (err) { this._fail(err); }
  }

  async _mark() {
    const ts = Date.now() / 1000; // the moment of the tap, not of writing the text
    const text = prompt(`Note for ${clock(new Date(ts * 1000))}`, "");
    if (text === null) return;
    try {
      await this._ws("note", { ts, text: text.trim() || "Note" });
      if (this._screen !== "messages") return; // the note is kept, and shows in the list
      if (!this._filters.kinds.includes("note")) return;
      if (this._view) this._leaveView();
      if (!this._filters.live) this._filters.paused = ts + 0.001; // a paused list moves up to the note, not past it
      this._load();
    } catch (err) { this._fail(err); }
  }
}

customElements.define("pyplejd-ble-log-page", PyplejdBleLogPage);
