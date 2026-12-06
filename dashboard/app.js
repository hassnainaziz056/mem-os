// MEM-OS dashboard: reads and updates project memory only through the REST API
// (`memos api`, see docs/design.md). It never touches SQLite directly.
// API address: ?api=http://127.0.0.1:8765 (default).
// Everything is worded for a person who has never seen MEM-OS (or Git) before,
// while the details a professional wants (ids, paths, branches, hashes) stay visible.

const API = (new URLSearchParams(location.search).get("api") || "http://127.0.0.1:8765").replace(/\/+$/, "");
const TIMELINE_FETCH = 500; // events fetched once; filters run here

const $ = (sel) => document.querySelector(sel);

// ---- icons (Lucide, MIT) as inline SVG: no emoji, same look on every computer --------------
const ICONS = {
  lightbulb: [["path", "M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"], ["path", "M9 18h6"], ["path", "M10 22h4"]],
  task: [["rect", { x: 8, y: 2, width: 8, height: 4, rx: 1 }], ["path", "M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"], ["path", "M12 11h4"], ["path", "M12 16h4"], ["path", "M8 11h.01"], ["path", "M8 16h.01"]],
  shield: [["path", "M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"]],
  alert: [["path", "m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"], ["path", "M12 9v4"], ["path", "M12 17h.01"]],
  pin: [["path", "M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"], ["circle", { cx: 12, cy: 10, r: 3 }]],
  filePlus: [["path", "M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"], ["path", "M14 2v4a2 2 0 0 0 2 2h4"], ["path", "M9 15h6"], ["path", "M12 18v-6"]],
  pencil: [["path", "M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"], ["path", "m15 5 4 4"]],
  trash: [["path", "M3 6h18"], ["path", "M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"], ["path", "M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"]],
  commit: [["circle", { cx: 12, cy: 12, r: 3 }], ["path", "M3 12h6"], ["path", "M15 12h6"]],
  upload: [["path", "M12 15V3"], ["path", "m7 8 5-5 5 5"], ["path", "M5 21h14"]],
  branch: [["path", "M6 3v12"], ["circle", { cx: 18, cy: 6, r: 3 }], ["circle", { cx: 6, cy: 18, r: 3 }], ["path", "M18 9a9 9 0 0 1-9 9"]],
  folder: [["path", "M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"]],
  done: [["circle", { cx: 12, cy: 12, r: 10 }], ["path", "m9 12 2 2 4-4"]],
  todo: [["circle", { cx: 12, cy: 12, r: 10 }]],
  copy: [["rect", { x: 8, y: 8, width: 14, height: 14, rx: 2 }], ["path", "M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"]],
  help: [["circle", { cx: 12, cy: 12, r: 10 }], ["path", "M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"], ["path", "M12 17h.01"]],
  layers: [["path", "M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"], ["path", "m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"], ["path", "m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"]],
  home: [["path", "M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"], ["path", "M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"]],
  book: [["path", "M12 7v14"], ["path", "M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"]],
  clock: [["circle", { cx: 12, cy: 12, r: 10 }], ["path", "M12 6v6l4 2"]],
  review: [["path", "M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"], ["circle", { cx: 12, cy: 12, r: 3 }]],
  send: [["path", "M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"], ["path", "m21.854 2.147-10.94 10.939"]],
  search: [["circle", { cx: 11, cy: 11, r: 8 }], ["path", "m21 21-4.3-4.3"]],
  check: [["path", "M20 6 9 17l-5-5"]],
  x: [["path", "M18 6 6 18"], ["path", "m6 6 12 12"]],
  arrow: [["path", "M5 12h14"], ["path", "m12 5 7 7-7 7"]],
  terminal: [["path", "m4 17 6-6-6-6"], ["path", "M12 19h8"]],
  bot: [["path", "M12 8V4H8"], ["rect", { x: 4, y: 8, width: 16, height: 12, rx: 2 }], ["path", "M2 14h2"], ["path", "M20 14h2"], ["path", "M15 13v2"], ["path", "M9 13v2"]],
  lock: [["rect", { x: 3, y: 11, width: 18, height: 11, rx: 2 }], ["path", "M7 11V7a5 5 0 0 1 10 0v4"]],
  dot: [["circle", { cx: 12, cy: 12, r: 4 }]],
  moon: [["path", "M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"]],
  sun: [["circle", { cx: 12, cy: 12, r: 4 }], ["path", "M12 2v2"], ["path", "M12 20v2"], ["path", "m4.93 4.93 1.41 1.41"], ["path", "m17.66 17.66 1.41 1.41"], ["path", "M2 12h2"], ["path", "M20 12h2"], ["path", "m6.34 17.66-1.41 1.41"], ["path", "m19.07 4.93-1.41 1.41"]],
};

function icon(name, cls = "") {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 2,
    "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", focusable: "false",
    class: "icon" + (cls ? " " + cls : "") })) svg.setAttribute(k, v);
  for (const [tag, attrs] of ICONS[name] || ICONS.dot) {
    const part = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(typeof attrs === "string" ? { d: attrs } : attrs)) part.setAttribute(k, v);
    svg.append(part);
  }
  return svg;
}

// ---- plain-language labels ----------------------------------------------
const TYPES = {
  decision:    { label: "Decisions",       one: "Decision",       icon: "lightbulb", help: "Choices that were made, and why. The next assistant should follow them." },
  task:        { label: "Tasks",           one: "Task",           icon: "task",      help: "Work that still has to be done (or was finished)." },
  requirement: { label: "Rules",           one: "Rule",           icon: "shield",    help: "Things the project must always do or never do." },
  error:       { label: "Failed attempts", one: "Failed attempt", icon: "alert",     help: "Approaches that were tried and did not work, so nobody wastes time trying them again." },
  state_note:  { label: "Status notes",    one: "Status note",    icon: "pin",       help: "Where the work currently stands: what is half-done, what works, what is broken." },
};
const CONFIDENCE = {
  confirmed:    { label: "Confirmed",      help: "A person or a passing test confirmed this." },
  likely:       { label: "Probably right", help: "The assistant believes this but nobody has confirmed it." },
  needs_review: { label: "Not sure yet",   help: "The assistant was unsure. Check it on the \"Needs your check\" tab." },
};
const STATUS = {
  active:     "Current",
  superseded: "Replaced",
  done:       "Finished",
  rejected:   "Rejected",
};

// Words a beginner may not know. Shown on the Help tab.
const GLOSSARY = [
  ["bot", "AI assistant", "A program that writes code for you when you ask in plain words: Claude Code, Cursor, Antigravity, ChatGPT and others."],
  ["book", "Note (memory)", "A short piece of knowledge an assistant saved about your project, so the next assistant does not have to guess it."],
  ["lightbulb", "Decision", "A choice that was made, with the reason. Example: \"Use SQLite because the app runs offline.\""],
  ["task", "Task", "Work that is not finished yet. When it is done, the assistant marks it Finished."],
  ["shield", "Rule", "Something that must always (or never) happen. Example: \"Never store passwords in plain text.\""],
  ["alert", "Failed attempt", "Something that was tried and did not work, with why. It stops the next assistant from making the same mistake."],
  ["pin", "Status note", "Where the work stands right now: what is half-done, what works, what is broken."],
  ["send", "Handoff brief", "A short summary of all the important notes, made for the next assistant to read before it starts."],
  ["review", "Needs your check", "Notes the assistant was not sure about. You say yes (keep it) or no (discard it)."],
  ["layers", "Replaced (superseded)", "An old note that a newer note corrected. It is kept as history, but the next assistant ignores it."],
  ["done", "Confidence", "How sure the assistant was: Confirmed (checked), Probably right, or Not sure yet."],
  ["commit", "Commit", "A saved version of your code in Git, like a save point in a game. It is saved on this computer only. You can always go back to it."],
  ["upload", "Push", "Sends your commits to the online copy of the project (for example GitHub), so others and other computers can see them."],
  ["branch", "Branch", "A separate copy of the work in Git, where you can try something without breaking the main version."],
  ["terminal", "Terminal", "The text window where you type commands such as memos init (PowerShell on Windows, Terminal on Mac)."],
  ["lock", "MCP", "The standard way AI assistants connect to tools like MEM-OS. You don't need to touch it: memos init sets it up."],
];

// ---- API helpers ---------------------------------------------------------
// The project being shown. Every call except /api/projects asks for that project's data only.
let project = new URLSearchParams(location.search).get("project") || "";
try { project = project || localStorage.getItem("memos-project") || ""; } catch {}
let projects = [];
let connected = false;
let repoPath = "";

async function api(path, options = {}) {
  if (project && !path.startsWith("/api/projects")) {
    path += (path.includes("?") ? "&" : "?") + "project=" + encodeURIComponent(project);
  }
  let res;
  try {
    res = await fetch(API + path, {
      ...options,
      headers: options.body ? { "Content-Type": "application/json" } : undefined,
    });
  } catch {
    throw new Error(`The dashboard cannot reach MEM-OS at ${API}. Start it in a terminal with: memos api`);
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(body?.error || `${res.status} ${res.statusText}`);
  return body;
}

// action: optional { label, run } shown as a link after the text (e.g. Undo)
function showMessage(text, kind = "info", action = null) {
  const box = $("#message");
  box.textContent = text;
  if (text && action) {
    box.append(el("button", { type: "button", class: "msg-action", onclick: action.run }, action.label));
  }
  box.className = "message " + kind;
  box.hidden = !text;
}

// Build an element with text content only (memory text is user data: never innerHTML).
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === undefined || c === null || c === false || c === "") continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

const empty = (text, hint) => el("div", { class: "empty" }, el("p", {}, text), hint ? el("p", { class: "small" }, hint) : null);

// A command the user can copy with one click.
function command(text) {
  const btn = el("button", { type: "button", class: "copy", "aria-label": `Copy the command ${text}` }, icon("copy"), "Copy");
  btn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text);
      btn.replaceChildren(icon("check"), "Copied");
      setTimeout(() => btn.replaceChildren(icon("copy"), "Copy"), 1600);
    } catch {
      showMessage("Your browser blocked copying. Select the command and copy it by hand.", "error");
    }
  });
  return el("div", { class: "cmd-box" }, el("code", {}, text), btn);
}

const quote = (s) => (/\s/.test(s) ? `"${s}"` : s);

// ---- time ----------------------------------------------------------------
const toDate = (iso) => (iso ? new Date(iso) : null);

function ago(iso) {
  const d = toDate(iso);
  if (!d || isNaN(d)) return "";
  const s = Math.round((Date.now() - d) / 1000);
  if (s < 45) return "just now";
  if (s < 3600) return plural(Math.max(1, Math.round(s / 60)), "minute") + " ago";
  if (s < 86400) return plural(Math.round(s / 3600), "hour") + " ago";
  if (s < 604800) return plural(Math.round(s / 86400), "day") + " ago";
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}
const plural = (n, word) => `${n} ${n === 1 ? word : /[^aeiou]y$/.test(word) ? word.slice(0, -1) + "ies" : word + "s"}`;
const fullTime = (iso) => { const d = toDate(iso); return d && !isNaN(d) ? d.toLocaleString() : ""; };
const clock = (iso) => { const d = toDate(iso); return d && !isNaN(d) ? d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" }) : ""; };
const newestFirst = (a, b) => String(b.created_at).localeCompare(String(a.created_at));

function dayHeading(iso) {
  const d = toDate(iso);
  if (!d || isNaN(d)) return "Unknown day";
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const that = new Date(d); that.setHours(0, 0, 0, 0);
  const diff = Math.round((today - that) / 86400000);
  if (diff === 0) return "Today";
  if (diff === 1) return "Yesterday";
  return d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
}

// "claude-code (new session)" -> "Claude Code (new session)"
function who(source) {
  if (!source) return "unknown";
  const names = { "claude-code": "Claude Code", "claude-desktop": "Claude app", cursor: "Cursor", chatgpt: "ChatGPT",
                  antigravity: "Antigravity", copilot: "GitHub Copilot", "kilo-code": "Kilo Code", opencode: "OpenCode", dashboard: "you (dashboard)", developer: "the developer", cli: "the command line" };
  return source.replace(/^[a-z-]+/, (w) => names[w] || w);
}

// ---- tabs ----------------------------------------------------------------
const loaders = { projects: loadProjects, home: loadHome, memories: loadMemories, timeline: loadTimeline,
                  review: loadReview, handoff: loadHandoff, help: loadHelp };

function openTab(name) {
  for (const btn of document.querySelectorAll("[role=tab]")) {
    const on = btn.dataset.tab === name;
    btn.setAttribute("aria-selected", on);
    $(`#tab-${btn.dataset.tab}`).hidden = !on;
    if (on) btn.scrollIntoView({ block: "nearest", inline: "nearest" }); // phones: tab bar scrolls sideways
  }
  try { localStorage.setItem("memos-tab", name); } catch {}
  showMessage("");
  loaders[name]();
}

// ---- shared: one event as a sentence --------------------------------------
function describeEvent(e) {
  if (e.kind === "file_change") {
    const verb = { added: "Created", modified: "Edited", deleted: "Deleted" }[e.detail] || "Changed";
    const name = { added: "filePlus", modified: "pencil", deleted: "trash" }[e.detail] || "pencil";
    return { icon: name, tone: e.detail === "deleted" ? "bad" : "", text: [verb + " the file ", el("code", {}, e.path || "a file")] };
  }
  if (e.kind === "commit") {
    return { icon: "commit", tone: "good", text: ["Committed (saved on this computer): ", el("q", {}, e.detail || "(no message)"), " ",
      el("span", { class: "muted mono", title: "Commit id" }, (e.commit_hash || "").slice(0, 7)),
      e.online === true ? el("span", { class: "muted small" }, " · on GitHub") : "",
      e.online === false ? el("span", { class: "muted small" }, " · not on GitHub yet") : ""] };
  }
  if (e.kind === "push") {
    return { icon: "upload", tone: "good", text: ["Pushed to GitHub: ", e.detail || "commits now online", " ",
      el("span", { class: "muted mono", title: "Online copy and newest commit" }, `${e.path || ""} ${(e.commit_hash || "").slice(0, 7)}`.trim())] };
  }
  if (e.kind === "branch_switch") {
    const from = (e.detail || "").replace(/^from\s+/, "");
    return { icon: "branch", tone: "", text: ["Switched to branch ", el("b", {}, e.branch || "?"),
      from && from !== "None" ? ` (was on ${from})` : ""] };
  }
  return { icon: "dot", tone: "", text: [e.kind, e.path ? ` ${e.path}` : "", e.detail ? ` ${e.detail}` : ""] };
}

function eventRow(e, showDay = false) {
  const { icon: name, tone, text } = describeEvent(e);
  return el("div", { class: "event" },
    el("span", { class: "event-icon " + tone }, icon(name)),
    el("div", { class: "event-body" },
      el("div", {}, text),
      el("div", { class: "muted small" },
        e.branch && e.kind !== "branch_switch" ? `on branch ${e.branch} · ` : "",
        el("time", { datetime: e.created_at, title: fullTime(e.created_at) }, showDay ? ago(e.created_at) : clock(e.created_at)))),
  );
}

// ---- overview: setup checklist ---------------------------------------------
function renderSetup({ running, hasProject, notes, events }) {
  const repo = repoPath ? quote(repoPath) : "C:\\path\\to\\your-project";
  const steps = [
    { done: running, title: "MEM-OS is running",
      yes: "The dashboard is talking to MEM-OS on your computer.",
      no: "Open a terminal and start MEM-OS. Keep that window open while you work.",
      cmd: "memos api" },
    { done: hasProject, title: "Your project is connected",
      yes: "MEM-OS has a memory for this project, and your assistants know where to find it.",
      no: "Open a terminal inside your project folder and run this once.",
      cmd: "memos init" },
    { done: notes > 0, title: "An AI assistant has saved notes",
      yes: `${plural(notes, "note")} saved so far.`,
      no: "Open the project in Claude Code, Cursor or Antigravity and ask it to work on something. It saves notes by itself." },
    { done: events > 0, title: "MEM-OS is recording file changes",
      yes: "Changes to your files and saved versions are being recorded.",
      no: "Run this in a second terminal and leave it open. It writes down every file change and commit.",
      cmd: `memos --repo ${repo} watch` },
  ];
  const doneCount = steps.filter((s) => s.done).length;
  const all = doneCount === steps.length;
  const box = $("#setup");
  box.className = "card setup" + (all ? " complete" : "");
  const list = el("ol", { class: "checklist" }, ...steps.map((s, i) => el("li", { class: s.done ? "done" : "todo" },
    el("span", { class: "check" }, icon(s.done ? "done" : "todo")),
    el("div", {},
      el("b", {}, `${i + 1}. ${s.title}`),
      el("span", { class: "sr-only" }, s.done ? " (done)" : " (not done yet)"),
      el("p", { class: "small" }, s.done ? s.yes : s.no),
      !s.done && s.cmd ? command(s.cmd) : null))));
  const bar = el("div", { class: "progress", role: "progressbar", "aria-valuemin": 0, "aria-valuemax": steps.length,
                          "aria-valuenow": doneCount, "aria-label": "Setup progress" },
    el("span", { style: `width:${(doneCount / steps.length) * 100}%` }));
  const details = el("details", { open: all ? undefined : "" },
    el("summary", {}, el("span", { class: "setup-title" },
      icon(all ? "done" : "help", all ? "good" : ""),
      all ? "Everything is set up" : "Is everything set up?"),
      el("span", { class: "muted small" }, `${doneCount} of ${steps.length} steps done`)),
    bar, list);
  box.replaceChildren(details);
}

// ---- overview: motion helpers ------------------------------------------------
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let heroRun = 0; // a newer render cancels an older typing animation

function animateCount(node, to) {
  const from = Number(node.dataset.count) || 0;
  node.dataset.count = to;
  if (REDUCED.matches || from === to) { node.textContent = String(to); return; }
  const start = performance.now(), dur = 900;
  const step = (now) => {
    const t = Math.min(1, (now - start) / dur);
    node.textContent = String(Math.round(from + (to - from) * (1 - Math.pow(1 - t, 3))));
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
  // rAF pauses in background tabs: always land on the real number.
  setTimeout(() => { if (node.dataset.count === String(to)) node.textContent = String(to); }, dur + 150);
}

async function typeInto(node, text, run) {
  if (REDUCED.matches) { node.textContent = text; return; }
  const caret = el("span", { class: "caret", "aria-hidden": "true" }, "▌");
  for (let i = 1; i <= text.length; i++) {
    if (run !== heroRun) return;
    node.replaceChildren(text.slice(0, i), caret);
    await wait(28 + Math.random() * 40);
  }
  node.replaceChildren(text);
}

// Background texture for the hero: a field of characters (decoration only, aria-hidden).
function drawAscii(seed) {
  const chars = " .:-=+*#%@";
  const rows = [];
  for (let y = 0; y < 44; y++) {
    let row = "";
    for (let x = 0; x < 120; x++) {
      const v = Math.sin(x / 7 + seed) * Math.cos(y / 5 - seed / 2) + Math.sin((x + y) / 11);
      row += chars[Math.max(0, Math.min(chars.length - 1, Math.floor((v + 2) / 4 * chars.length)))];
    }
    rows.push(row);
  }
  $("#ascii").textContent = rows.join("\n");
}

// ---- overview: hero ------------------------------------------------------------
// The hero speaks plain language: a welcome line, then up to three cards (what to do next,
// what not to retry, the last change). Each card opens to the full note, a fixed hint
// explaining that kind of memory, and buttons. Every word of a card comes from real data,
// except the fixed hints, which describe the kind and never the content.
const HINTS = {
  task: "A task is work an assistant started but hasn't finished. The next assistant should continue it.",
  error: "A failed attempt is something an assistant tried that didn't work. It's saved so nobody wastes time on it again.",
  state_note: "A status note says where the work stands right now: what works, what's half-done and what's broken.",
  decision: "A decision is a choice that was made, with the reason. The next assistant should follow it.",
  requirement: "A rule is something the project must always (or never) do.",
  event: "MEM-OS writes down every file change and saved version (commit) by itself, so you can see what happened while you were away.",
};
const KIND_COLOR = { task: "task", error: "error", state_note: "state", decision: "decision", requirement: "requirement" };

// First sentence or clause of the real note, without the bracketed technical detail.
function summary(text) {
  let s = String(text || "").split(/(?<=[.;!?])\s+|;\s*/)[0].replace(/\s*\([^)]*\)/g, "").replace(/[.;]+$/, "").trim();
  if (s.length > 150) s = s.slice(0, 150).replace(/\s+\S*$/, "") + "…";
  return s;
}

let heroCardSeq = 0;
function heroCard({ tone, iconName, tag, sum, hint, full, meta, actions }) {
  const id = `hero-card-${++heroCardSeq}`;
  const body = el("div", { class: "hc-body", id, hidden: "" },
    el("p", { class: "hc-hint" }, icon("help"), hint),
    full ? el("p", { class: "hc-full" }, el("span", { class: "hc-label" }, "Full note"), full) : null,
    el("p", { class: "hc-meta" }, meta),
    actions.length ? el("div", { class: "hc-acts" }, ...actions) : null);
  const head = el("button", { type: "button", class: "hc-head", "aria-expanded": "false", "aria-controls": id },
    el("span", { class: "hc-icon" }, icon(iconName)),
    el("span", { class: "hc-text" }, el("span", { class: "hc-tag" }, tag), el("span", { class: "hc-sum" }, sum)),
    el("span", { class: "hc-chev", "aria-hidden": "true" }, icon("arrow")));
  head.addEventListener("click", () => {
    const open = head.getAttribute("aria-expanded") !== "true";
    head.setAttribute("aria-expanded", String(open));
    body.hidden = !open;
  });
  return el("article", { class: `hcard ht-${tone}` }, head, body);
}

function memoryCardFor(m, tag) {
  const t = TYPES[m.type] || { one: m.type, label: "memories", icon: "dot" };
  const conf = (CONFIDENCE[m.confidence] || { label: m.confidence }).label.toLowerCase();
  const replaces = mapRows.filter((o) => o.superseded_by === m.id).map((o) => `replaces #${o.id}`);
  return heroCard({
    tone: KIND_COLOR[m.type] || "plain", iconName: t.icon, tag, sum: summary(m.content), hint: HINTS[m.type] || "",
    full: m.content,
    meta: [`${t.one} #${m.id}`, conf, `saved by ${who(m.source)}`, ago(m.created_at), ...replaces].join(" · "),
    actions: [
      el("button", { type: "button", class: "pill outline-light sm", onclick: () => focusMapNode(m.id) }, "Show on map"),
      el("button", { type: "button", class: "pill outline-light sm", onclick: () => { memoryType = m.type; openTab("memories"); } }, `All ${t.label.toLowerCase()}`),
    ],
  });
}

async function renderHero({ name, active, events }) {
  const run = ++heroRun;
  const cmd = $("#hero-cmd"), out = $("#hero-out");
  out.replaceChildren();
  $("#hero-lead").replaceChildren("Here's where ", el("b", {}, name), " stands, so you and your AI can pick up where you left off.");
  cmd.setAttribute("aria-label", `memos connect ${name}`);
  await typeInto(cmd, `let memory = memos.connect("${name}");`, run);
  if (run !== heroRun) return;
  const of = (t) => active.filter((m) => m.type === t).sort(newestFirst);
  const cards = [];
  const task = of("task")[0], state = of("state_note")[0], err = of("error")[0];
  if (task) cards.push(memoryCardFor(task, "Do this next"));
  else if (state) cards.push(memoryCardFor(state, "Where things stand"));
  if (err) cards.push(memoryCardFor(err, "Don't try this again"));
  const last = events[0];
  if (last) {
    const d = describeEvent(last);
    cards.push(heroCard({
      tone: "plain", iconName: d.icon, tag: `Last change · ${ago(last.created_at)}`, sum: el("span", {}, d.text), hint: HINTS.event, full: null,
      meta: [last.branch ? `branch ${last.branch}` : "", fullTime(last.created_at)].filter(Boolean).join(" · "),
      actions: [el("button", { type: "button", class: "pill outline-light sm", onclick: () => openTab("timeline") }, "See everything that changed")],
    }));
  }
  if (!cards.length) {
    out.append(el("div", { class: "hcard empty-card" }, el("p", {}, "Nothing saved yet."),
      el("p", { class: "small muted" }, "Open this project in Claude Code, Cursor or Antigravity and ask it to work. Its notes show up here.")));
    return;
  }
  for (const c of cards) {
    if (run !== heroRun) return;
    out.append(c);
    if (!REDUCED.matches) await wait(180);
  }
}

// ---- overview: what the next assistant reads ---------------------------------------
function kindLabel(m) {
  return m.status === "active" ? (TYPES[m.type]?.one || m.type) : `${TYPES[m.type]?.one || m.type}, ${STATUS[m.status] || m.status}`;
}

function renderNext(all, active, brief) {
  animateCount($("#count-active"), active.length);
  $("#count-active-note").textContent = active.length === 1 ? "current memory the next assistant reads" : "current memories the next assistant reads";
  // One bar per CURRENT memory, so the bars always match the big number. Old ones are only mentioned below.
  const bars = [...active].sort((a, b) => a.id - b.id).map((m, i) => el("button", {
    type: "button", class: `b labelled k-${m.type}`, style: `--i:${i}`,
    "aria-label": `Memory #${m.id}: ${kindLabel(m)}. Show it on the map.`, title: `#${m.id} · ${m.content}`,
    onclick: () => { focusMapNode(m.id); },
  }, el("span", { "aria-hidden": "true" }, TYPES[m.type]?.one || m.type)));
  const code = $("#memory-barcode");
  code.replaceChildren(...bars);
  code.setAttribute("role", bars.length ? "group" : "img");
  code.setAttribute("aria-label", bars.length ? "One bar per current memory" : "No memories yet");
  const old = all.length - active.length;
  const note = $("#barcode-note");
  if (!all.length) note.replaceChildren("// no memories saved yet");
  else note.replaceChildren("// click a bar to find that memory on the map",
    old ? el("br") : null,
    old ? el("button", { type: "button", class: "link small", onclick: () => {
      $("#memory-filters [name=status]").value = "superseded"; memoryType = ""; openTab("memories");
    } }, `+ ${old} older ${old === 1 ? "memory was" : "memories were"} replaced and kept only as history`) : null);
  const meter = $("#token-meter");
  if (brief) {
    // The bar spans the most the brief may grow to (6,000), with a tick at every 1,500-token step.
    const ceiling = brief.ceiling || brief.max_tokens;
    const pct = Math.min(100, Math.round((brief.est_tokens / ceiling) * 100));
    const fmt = (n) => n.toLocaleString();
    $("#token-text").textContent = `${fmt(brief.est_tokens)} / ${fmt(brief.max_tokens)} tokens`;
    const steps = Math.round(ceiling / (brief.max_tokens / (brief.step || 1)));
    meter.style.setProperty("--steps", brief.auto ? steps : 1);
    $("#token-note").textContent = brief.auto
      ? `// size ${brief.step} of ${steps}: it grows by ${fmt(brief.max_tokens / brief.step)} tokens when more memories need room, up to ${fmt(ceiling)}`
      : `// fixed size of ${fmt(brief.max_tokens)} tokens`;
    meter.setAttribute("aria-valuemax", ceiling);
    meter.setAttribute("aria-valuenow", brief.est_tokens);
    requestAnimationFrame(() => { meter.firstElementChild.style.width = pct + "%"; });
  } else {
    $("#token-text").textContent = "not built";
    $("#token-note").textContent = "";
    meter.firstElementChild.style.width = "0";
  }
}

// ---- overview: matrix --------------------------------------------------------------
function renderMatrix(active, events) {
  const rows = Object.entries(TYPES).map(([key, t]) => {
    const n = active.filter((m) => m.type === key).length;
    return el("button", { type: "button", class: "kind-row" + (n ? "" : " zero"),
      "aria-label": `${t.label}: ${n}. Open these memories.`,
      onclick: () => { memoryType = key; openTab("memories"); } },
      t.label, el("span", { class: `n k-${key}` }, String(n)), el("span", { class: "why" }, t.help.split(".")[0]));
  });
  $("#kind-matrix").replaceChildren(...rows);
  const by = {};
  for (const m of active) { const w = who(m.source); by[w] = (by[w] || 0) + 1; }
  const src = Object.entries(by).sort((a, b) => b[1] - a[1]);
  $("#source-matrix").replaceChildren(...(src.length
    ? src.map(([w, n]) => el("div", { class: "source-row" }, w, el("span", { class: "n" }, `×${n}`)))
    : [el("p", { class: "muted small" }, "No assistant has saved a memory yet.")]));
  renderEventStrip(events);
}

// ---- overview: recent changes strip (one bar per change, click for details) ----------
const STRIP_SIZE = 30; // bars in the recent-changes strip: the newest 30 events
const EV_KIND = {
  saved: ["Committed (saved on this computer)", "committed (saved on this computer)"],
  pushed: ["Pushed to GitHub", "pushed to GitHub"],
  edited: ["File edited", "file edited"],
  created: ["File created", "file created"],
  deleted: ["File deleted", "file deleted"],
  branch: ["Switched branch", "branch switch"],
};
const FILE_CATS = ["edited", "created", "deleted"];

// For each file change, the first later commit that saved that file (by the commit's own time,
// read from Git), or null: saves after the last commit, files left out of a commit, and saves
// that changed nothing (so there was nothing to commit). The last two are told apart by
// `uncommitted`, which says whether git status lists the file right now.
function committedIn(chron) {
  const commits = chron.filter((e) => e.kind === "commit" && Array.isArray(e.files))
    .map((e) => ({ e, t: Date.parse(e.committed_at || e.created_at), files: new Set(e.files) }))
    .sort((a, b) => a.t - b.t);
  return chron.map((e) => {
    if (!FILE_CATS.includes(evCategory(e)) || !e.path) return null;
    const t = Date.parse(e.created_at);
    return commits.find((c) => c.t >= t && c.files.has(e.path))?.e || null;
  });
}
function evCategory(e) {
  if (e.kind === "commit") return "saved";
  if (e.kind === "push") return "pushed";
  if (e.kind === "branch_switch") return "branch";
  return { added: "created", deleted: "deleted" }[e.detail] || "edited";
}
function evText(e, cat) {
  if (cat === "saved") return `“${e.detail || "(no message)"}”`;
  if (cat === "pushed") return `${e.detail || "Commits now online"} (${e.path || "online copy"})`;
  if (cat === "branch") return `Now on branch ${e.branch || "?"}`;
  return `${{ edited: "Edited", created: "Created", deleted: "Deleted" }[cat]} ${e.path || "a file"}`;
}

let evPop = null;
function closeEvPop() {
  if (!evPop) return;
  evPop.btn.setAttribute("aria-expanded", "false");
  evPop.node.remove();
  evPop = null;
}
document.addEventListener("click", (ev) => { if (evPop && !evPop.node.contains(ev.target)) closeEvPop(); });
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && evPop) { const b = evPop.btn; closeEvPop(); b.focus(); } });

function openEvPop(btn, e, i, n, saved, gitKnown) {
  const strip = $("#event-strip");
  const cat = evCategory(e);
  const lines = [
    el("button", { type: "button", class: "ev-x", "aria-label": "Close", onclick: closeEvPop }, "×"),
    el("div", { class: `ev-kind c-${cat}` }, EV_KIND[cat][0]),
    el("div", {}, FILE_CATS.includes(cat) ? (e.path || "a file") : evText(e, cat)),
    el("div", { class: "ev-meta" }, [`change ${i + 1} of ${n}`, fullTime(e.created_at),
      e.branch && cat !== "branch" ? `branch ${e.branch}` : "", (e.commit_hash || "").slice(0, 7)].filter(Boolean).join(" · ")),
  ];
  if (cat === "saved" && e.online === true) lines.push(el("div", { class: "ev-gh yes" }, "✓ On GitHub: a push sent it there."));
  if (cat === "saved" && e.online === false) lines.push(el("div", { class: "ev-gh no" }, "Not on GitHub yet: run git push to copy it there."));
  if (cat === "saved" && e.online == null) lines.push(el("div", { class: "ev-gh" }, "This project is not linked to GitHub, so it stays on this computer."));
  if (cat === "pushed") lines.push(el("div", { class: "ev-gh yes" }, "Your commits up to this point are now on GitHub."));
  if (FILE_CATS.includes(cat) && saved) lines.push(el("div", { class: "ev-gh yes" },
    `✓ Then committed: saved in commit ${saved.commit_hash.slice(0, 7)} “${saved.detail || "(no message)"}”.`));
  else if (FILE_CATS.includes(cat) && e.uncommitted === false) lines.push(el("div", { class: "ev-gh yes" },
    "✓ Nothing to commit: the file is the same as in your last commit (this save changed nothing, or the change was undone)."));
  else if (FILE_CATS.includes(cat) && e.uncommitted === true) lines.push(el("div", { class: "ev-gh no" },
    "Not committed yet: git status lists this file. Commit it to save the change."));
  else if (FILE_CATS.includes(cat) && gitKnown) lines.push(el("div", { class: "ev-gh no" },
    "Not in a commit yet."));
  const node = el("div", { class: "ev-pop", role: "status" }, lines);
  strip.append(node);
  const sr = strip.getBoundingClientRect(), br = btn.getBoundingClientRect(), pw = node.offsetWidth;
  const centre = br.left - sr.left + br.width / 2;
  const left = Math.min(Math.max(centre, pw / 2), sr.width - pw / 2);
  node.style.left = left + "px";
  node.style.setProperty("--arrow", (centre - left + pw / 2) + "px");
  btn.setAttribute("aria-expanded", "true");
  evPop = { node, btn };
}

function renderEventStrip(events) {
  closeEvPop();
  const chron = [...events].reverse(); // oldest first
  const seen = new Set(chron.map(evCategory));
  const saved = committedIn(chron);
  const gitKnown = chron.some((e) => e.kind === "commit" && Array.isArray(e.files));
  $("#event-barcode").replaceChildren(...chron.map((e, i) => {
    const cat = evCategory(e);
    const settled = saved[i] || (FILE_CATS.includes(cat) && e.uncommitted === false);
    const done = saved[i] ? `, then committed in ${saved[i].commit_hash.slice(0, 7)}`
      : settled ? ", nothing to commit" : FILE_CATS.includes(cat) && e.uncommitted ? ", not committed yet" : "";
    const btn = el("button", { type: "button", class: `b ev-${cat}${settled ? " committed" : ""}`, style: `--i:${i}`,
      "aria-expanded": "false",
      "aria-label": `Change ${i + 1} of ${chron.length}: ${EV_KIND[cat][0]}${done}. ${evText(e, cat)}` });
    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const same = evPop?.btn === btn;
      closeEvPop();
      if (!same) openEvPop(btn, e, i, chron.length, saved[i], gitKnown);
    });
    return btn;
  }));
  $("#event-barcode").setAttribute("aria-label", `${plural(events.length, "recorded change")}, oldest first. Click a bar for details.`);
  const always = ["saved", "pushed", "edited", "created"];
  const statusKnown = chron.some((e) => typeof e.uncommitted === "boolean");
  const keys = [...always, ...["deleted", "branch"].filter((k) => seen.has(k))];
  $("#event-note").replaceChildren(...(events.length
    ? [el("span", {}, `// last ${plural(events.length, "recorded change")} · click a bar`),
       ...keys.map((k) => el("span", {}, el("span", { class: `sw ev-${k}` }),
         k === "edited" && statusKnown ? "edited, not committed yet" : EV_KIND[k][1])),
       ...(chron.some((e, i) => saved[i] || e.uncommitted === false)
         ? [el("span", {}, el("span", { class: "sw ev-edited committed" }), "edited, already committed")] : []),
       el("span", {}, "oldest → newest")]
    : [el("span", {}, "// no changes recorded yet: run memos watch")]));
}

// ---- overview: memory map ------------------------------------------------------------
const MAP_ORDER = ["task", "decision", "requirement", "error", "state_note"];
let mapRows = [];

// What a kind of memory is, in one plain sentence (shown when a map dot is clicked)
const MAP_MEANING = {
  task: "Work that is not finished yet. The next AI should continue it.",
  decision: "A choice that was made. The next AI should follow it.",
  requirement: "Something the project must always (or never) do.",
  error: "Something that was tried and did not work. The next AI should not try it again.",
  state_note: "Where the work stands right now.",
};

// A long note split into short points, with code names (with _ ( / . inside) shown as grey chips
function notePoints(text) {
  const parts = String(text || "").split(/;\s+|(?<=\.)\s+(?=[A-Z])/)
    .map((s) => s.replace(/[.;]\s*$/, "").trim()).filter(Boolean)
    .map((s) => (/^[a-z]+[\s,]/.test(s) ? s[0].toUpperCase() + s.slice(1) : s)); // never capitalise a code name
  const re = /([A-Za-z_][\w.\/]*(?:\([^)]*\))|[\w-]+(?:[\/_.][\w-]+)+(?:\(\))?)/g;
  return parts.map((p) => {
    const bits = [];
    let last = 0, mt;
    while ((mt = re.exec(p))) {
      if (mt.index > last) bits.push(p.slice(last, mt.index));
      bits.push(el("code", {}, mt[0]));
      last = re.lastIndex;
    }
    bits.push(p.slice(last));
    return el("li", {}, bits);
  });
}

function showMapDetail(m) {
  const t = TYPES[m.type] || { one: m.type };
  const box = $("#map-detail");
  for (const n of document.querySelectorAll(".node")) n.setAttribute("aria-pressed", String(n.dataset.id === String(m.id)));
  box.style.setProperty("--c", `var(--${KIND_COLOR[m.type] || "muted"})`);
  const byId = (id) => mapRows.find((o) => o.id === id);
  const jump = (id) => byId(id) && el("button", { type: "button", class: "md-jump", onclick: () => showMapDetail(byId(id)) }, `See #${id}`, icon("arrow"));
  const older = mapRows.filter((o) => o.superseded_by === m.id);
  const used = {
    active: [el("span", { class: "md-badge yes" }, "✓ Yes"), "The next AI reads this note.",
      older.length ? el("span", { class: "muted small" }, ` It replaced an older note (${older.map((o) => "#" + o.id).join(", ")}).`) : ""],
    superseded: [el("span", { class: "md-badge no" }, "✗ No, it's old"), `A newer note (#${m.superseded_by}) replaced it.`, jump(m.superseded_by)],
    done: [el("span", { class: "md-badge done" }, "✓ Finished"), "This task is done, so the next AI skips it."],
    rejected: [el("span", { class: "md-badge no" }, "✗ No, rejected"), "Someone checked it and said it was wrong."],
  }[m.status] || [STATUS[m.status] || m.status];
  const row = (q, ...a) => el("div", { class: "md-q" }, el("b", {}, q), el("div", {}, ...a));
  box.replaceChildren(
    el("div", { class: "md-top" }, el("span", { class: "md-pill" }, t.one), el("span", { class: "md-id" }, `note #${m.id}`)),
    row("What is it?", MAP_MEANING[m.type] || t.help || ""),
    row("Still used?", el("div", { class: "md-status" }, ...used)),
    row("The note", el("ul", { class: "md-points" }, notePoints(m.content))),
    row("Saved", el("span", { class: "muted small" },
      `by ${who(m.source)} · ${ago(m.created_at)} · ${(CONFIDENCE[m.confidence] || { label: m.confidence }).label.toLowerCase()}`)),
    el("button", { type: "button", class: "link", onclick: () => { memoryType = m.type; openTab("memories"); } },
      `All ${(TYPES[m.type]?.label || "memories").toLowerCase()}`, icon("arrow")),
  );
}

function focusMapNode(id) {
  const node = document.querySelector(`.node[data-id="${id}"]`);
  if (!node) return;
  node.scrollIntoView({ block: "center", behavior: REDUCED.matches ? "auto" : "smooth" });
  node.focus({ preventScroll: true });
  node.click();
}

function renderMap(all) {
  mapRows = all;
  const box = $("#memory-map");
  if (!all.length) {
    box.replaceChildren(el("div", { class: "map-empty" }, el("p", {}, "The map is empty: no memories yet.",
      el("br"), el("span", { class: "small" }, "Each memory an assistant saves becomes a node here."))));
    return;
  }
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 100 100");
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("aria-hidden", "true");
  const pos = {};
  const hubs = [];
  const kinds = MAP_ORDER.filter((k) => all.some((m) => m.type === k));
  kinds.forEach((k, ki) => {
    const a = -Math.PI / 2 + (ki / kinds.length) * Math.PI * 2;
    const cx = 50 + Math.cos(a) * 30, cy = 50 + Math.sin(a) * 30;
    hubs.push({ k, cx, cy });
    const group = all.filter((m) => m.type === k).sort((x, y) => x.id - y.id);
    group.forEach((m, i) => {
      const r = group.length === 1 ? 0 : 7 + (i % 2) * 3;
      const b = a + (i / group.length) * Math.PI * 2;
      pos[m.id] = { x: cx + Math.cos(b) * r, y: cy + Math.sin(b) * r * 1.2 };
    });
  });
  const line = (x1, y1, x2, y2, cls) => {
    const l = document.createElementNS(NS, "line");
    for (const [k, v] of Object.entries({ x1, y1, x2, y2, class: cls, "vector-effect": "non-scaling-stroke" })) l.setAttribute(k, v);
    svg.append(l);
  };
  for (const h of hubs) line(50, 50, h.cx, h.cy, "spoke");
  for (const m of all) if (m.superseded_by && pos[m.superseded_by]) line(pos[m.id].x, pos[m.id].y, pos[m.superseded_by].x, pos[m.superseded_by].y, "edge");
  const nodes = all.map((m, i) => {
    const p = pos[m.id];
    const on = m.status === "active";
    return el("button", { type: "button", class: `node ${on ? `k-${m.type}` : "old"}`, "data-id": m.id, "aria-pressed": "false",
      style: `left:${p.x}%;top:${p.y}%;--i:${i};--d:${on ? 24 : 16}px`,
      "aria-label": `Memory #${m.id}, ${kindLabel(m)}: ${m.content.slice(0, 80)}`,
      onclick: () => showMapDetail(m) });
  });
  const labels = hubs.map((h) => el("span", { class: "hub", style: `left:${h.cx}%;top:${h.cy < 50 ? h.cy - 15 : h.cy + 15}%` }, TYPES[h.k].label));
  box.replaceChildren(svg, el("span", { class: "hub", style: "left:50%;top:50%;color:var(--text)" }, "MEM-OS"), ...labels, ...nodes);
}

// ---- overview: handoff flow -----------------------------------------------------------
const ASSISTANTS = [
  { name: "Claude Code", how: "reads the brief by itself", setup: "memos init", free: false, logo: "claude-color" },
  { name: "Cursor", how: "reads the brief by itself", setup: "memos init", free: false, logo: "cursor" },
  { name: "Antigravity", how: "reads the brief by itself", setup: "memos antigravity", free: true, logo: "antigravity-color" },
  { name: "GitHub Copilot", how: "VS Code agent mode, reads it by itself", setup: "memos init", free: true, logo: "githubcopilot" },
  { name: "Kilo Code", how: "VS Code extension, reads it by itself", setup: "memos init", free: true, logo: "kilocode" },
  { name: "OpenCode", how: "terminal or desktop app, reads it by itself (project must be a Git repo)", setup: "memos init", free: true, logo: "opencode" },
  { name: "Claude app", how: "desktop chat, reads it by itself", setup: "memos claude-desktop", free: false, logo: "claude-color" },
  { name: "ChatGPT / any chat", how: "paste the brief as your first message", setup: "memos handoff --for chatgpt", free: true, logo: "openai" },
];

function renderFlow(active, brief) {
  const sources = [...new Set(active.map((m) => who(m.source)))];
  const end = (tag, whoText, sub) => el("div", { class: "flow-end" }, el("span", { class: "tag" }, tag), el("span", { class: "who" }, whoText), sub);
  const from = end("FROM · wrote the memories", sources.length ? sources.join(", ") : "No assistant yet",
    el("span", { class: "sub" }, sources.length ? plural(active.length, "current memory") : "memories appear when an assistant works"));
  const core = el("div", { class: "flow-core" },
    el("span", { class: "packet", "aria-hidden": "true" }),
    el("span", { class: "tag" }, "MEM-OS · on this computer"),
    el("ul", {},
      el("li", {}, "secrets removed before saving"),
      el("li", {}, "replaced memories left out"),
      brief ? el("li", {}, `${brief.included} of ${brief.candidates} memories packed`) : null,
      brief ? el("li", {}, `${brief.est_tokens} of ${brief.max_tokens} tokens used`) : null));
  const to = end("TO · the next assistant", `Any of ${ASSISTANTS.length}`,
    el("div", { class: "chips-line" }, ...ASSISTANTS.map((a) => el("span", { class: "mini" }, a.name))));
  $("#flow").replaceChildren(from, core, to);
}

// ---- overview --------------------------------------------------------------
async function loadHome() {
  const feed = $("#home-activity");
  drawAscii(project.length);
  if (!connected || !project) {
    renderSetup({ running: connected, hasProject: false, notes: 0, events: 0 });
    renderNext([], [], null);
    renderMatrix([], []);
    renderMap([]);
    renderFlow([], null);
    renderHero({ name: project || "your-project", active: [], events: [] });
    feed.replaceChildren(empty("Nothing to show yet.", connected ? "Add a project first (step 2 above)." : "Start MEM-OS first (step 1 above)."));
    return;
  }
  try {
    const [all, events, brief] = await Promise.all([
      api("/api/memories?status=all"), api(`/api/events?limit=${STRIP_SIZE}`), api("/api/handoff").catch(() => null),
    ]);
    const active = all.filter((m) => m.status === "active");
    renderSetup({ running: true, hasProject: true, notes: active.length, events: events.length });
    renderHero({ name: project, active, events });
    renderNext(all, active, brief);
    renderMatrix(active, events);
    renderMap(all);
    renderFlow(active, brief);
    const recent = events.slice(0, 6);
    feed.replaceChildren(...(recent.length ? recent.map((e) => eventRow(e, true))
      : [empty("No changes recorded yet.", "Step 4 above starts recording file changes and commits.")]));
    if (recent.length) feed.append(el("button", { type: "button", class: "link", onclick: () => openTab("timeline") }, "See everything that changed", icon("arrow")));
  } catch (e) {
    heroRun++; // stop any typing still running
    $("#hero-lead").replaceChildren("Your memory is saved on this computer, but the dashboard couldn't load it just now.");
    $("#hero-out").replaceChildren(el("div", { class: "hcard empty-card" }, el("p", {}, "Couldn't load this project's memory."),
      el("p", { class: "small muted" }, "Make sure the terminal running memos api is still open, then reload this page.")));
    feed.replaceChildren(empty("Nothing to show while MEM-OS is not connected."));
    showMessage(e.message, "error");
  }
  observeReveal();
}

// ---- scroll reveal -------------------------------------------------------------------
const revealer = "IntersectionObserver" in window && !REDUCED.matches
  ? new IntersectionObserver((entries) => entries.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("in"); revealer.unobserve(en.target); } }), { rootMargin: "0px 0px -8% 0px" })
  : null;
function observeReveal() {
  for (const n of document.querySelectorAll(".reveal:not(.in)")) {
    if (revealer) revealer.observe(n); else n.classList.add("in");
  }
}

// ---- memories ------------------------------------------------------------
let memoryType = ""; // "" = all kinds
let memoryRows = [];

function renderChips(counts) {
  const chips = [["", { label: "All", icon: "layers" }], ...Object.entries(TYPES)].map(([key, t]) =>
    el("button", { type: "button", class: "chip", "aria-pressed": String(memoryType === key),
                   onclick: () => { memoryType = key; loadMemories(); } },
      icon(t.icon), t.label, el("span", { class: "chip-n" }, String(key ? counts[key] || 0 : counts.all))));
  $("#type-chips").replaceChildren(...chips);
  $("#type-help").textContent = memoryType ? TYPES[memoryType].help
    : "All kinds of notes. Pick a kind above to narrow the list.";
}

function memoryCard(m) {
  const t = TYPES[m.type] || { one: m.type, icon: "dot" };
  const c = CONFIDENCE[m.confidence] || { label: m.confidence, help: "" };
  const old = m.status !== "active";
  return el("article", { class: "memory card" + (old ? " old" : "") },
    el("header", { class: "memory-head" },
      el("span", { class: `kind kind-${m.type}` }, icon(t.icon), t.one),
      el("span", { class: `badge conf-${m.confidence}`, title: c.help }, c.label),
      old ? el("span", { class: `badge status-${m.status}` }, STATUS[m.status] || m.status) : null,
      el("span", { class: "muted small id", title: "Note number" }, `#${m.id}`)),
    el("p", { class: "memory-text" }, m.content),
    m.superseded_by ? el("p", { class: "note small" }, `This was replaced by a newer note (#${m.superseded_by}), so the next assistant ignores it.`) : null,
    el("footer", { class: "muted small" }, `Saved by ${who(m.source)} · `,
      el("time", { datetime: m.created_at, title: fullTime(m.created_at) }, ago(m.created_at))),
  );
}

function renderMemories() {
  const q = (new FormData($("#memory-filters")).get("q") || "").trim().toLowerCase();
  const counts = { all: memoryRows.length };
  for (const m of memoryRows) counts[m.type] = (counts[m.type] || 0) + 1;
  renderChips(counts);
  const rows = memoryRows.filter((m) => (!memoryType || m.type === memoryType) && (!q || m.content.toLowerCase().includes(q)));
  const list = $("#memory-list");
  if (!rows.length) {
    return list.replaceChildren(memoryRows.length
      ? empty("No notes match.", "Try another kind, or change \"Show\" to \"Everything\".")
      : empty("No notes saved yet.", "They appear here when an assistant saves a decision, task, rule or failed attempt."));
  }
  list.replaceChildren(...rows.map(memoryCard));
}

async function loadMemories() {
  const form = new FormData($("#memory-filters"));
  const params = new URLSearchParams({ status: form.get("status") || "active" });
  if (form.get("confidence")) params.set("confidence", form.get("confidence"));
  try {
    memoryRows = await api(`/api/memories?${params}`);
    renderMemories();
  } catch (e) {
    memoryRows = [];
    $("#memory-list").replaceChildren(empty("Could not load the notes."));
    showMessage(e.message, "error");
  }
}

// ---- timeline ------------------------------------------------------------
// Same matching as memos/timeline/query.py: a file (exact) or a folder (everything under it).
function normalisePath(p) {
  p = (p || "").replace(/\\/g, "/").trim();
  while (p.startsWith("./")) p = p.slice(2);
  return p.replace(/\/+$/, "");
}

let allEvents = [];

// how a file changed: "added", "deleted", or "modified" (anything else counts as an edit, like in describeEvent)
const fileChange = (e) => (e.detail === "added" || e.detail === "deleted" ? e.detail : "modified");

function renderTimeline() {
  const form = new FormData($("#timeline-filters"));
  const path = normalisePath(form.get("path"));
  const branch = form.get("branch");
  const kind = form.get("kind");
  const rows = allEvents
    .filter((e) => !path || e.path === path || (e.path || "").startsWith(path + "/"))
    .filter((e) => !branch || e.branch === branch)
    .filter((e) => !kind || (kind.startsWith("file:") ? e.kind === "file_change" && fileChange(e) === kind.slice(5) : e.kind === kind));
  const list = $("#timeline-list");
  if (!rows.length) {
    if (allEvents.length) return list.replaceChildren(empty("Nothing matches these filters."));
    return list.replaceChildren(el("div", { class: "empty" },
      el("p", {}, "No changes recorded yet."),
      el("p", { class: "small" }, "Run this in a terminal and leave it open. It records file changes, commits and branch switches:"),
      command(`memos --repo ${repoPath ? quote(repoPath) : "."} watch`)));
  }
  const groups = [];
  for (const e of rows) {
    const h = dayHeading(e.created_at);
    if (!groups.length || groups.at(-1).h !== h) groups.push({ h, items: [] });
    groups.at(-1).items.push(e);
  }
  list.replaceChildren(...groups.map((g) => el("div", { class: "day" },
    el("h4", { class: "day-title" }, g.h, el("span", { class: "muted small" }, ` · ${plural(g.items.length, "change")}`)),
    ...g.items.map((e) => eventRow(e)))));
}

async function loadTimeline() {
  try {
    allEvents = await api(`/api/events?limit=${TIMELINE_FETCH}`); // newest first
    const select = $("#timeline-filters [name=branch]");
    const current = select.value;
    const branches = [...new Set(allEvents.map((e) => e.branch).filter(Boolean))].sort();
    select.replaceChildren(el("option", { value: "" }, "All branches"), ...branches.map((b) => el("option", { value: b }, b)));
    select.value = branches.includes(current) ? current : "";
    renderTimeline();
  } catch (err) {
    allEvents = [];
    $("#timeline-list").replaceChildren(empty("Could not load the changes."));
    showMessage(err.message, "error");
  }
}

// ---- review queue --------------------------------------------------------
function setReviewCount(n) {
  $("#review-count").textContent = n ? String(n) : "";
}

async function resolveReview(m, action, textarea, buttons) {
  if (action === "reject" && !confirm("Discard this note? The next assistant will no longer see it. It stays in the history as \"Rejected\".")) return;
  const body = { action };
  const edited = textarea.value.trim();
  if (action === "approve" && edited && edited !== m.content) body.content = edited;
  buttons.forEach((b) => (b.disabled = true));
  try {
    const res = await api(`/api/review/${m.id}`, { method: "POST", body: JSON.stringify(body) });
    const redacted = res.redacted?.length ? ` A secret in your text was removed (${res.redacted.join(", ")}).` : "";
    showMessage(action === "approve"
      ? `Thanks! The note is now Confirmed, and the next assistant will rely on it.${redacted}`
      : "Discarded. The next assistant will not see this note.", "ok");
    await loadReview(false);
  } catch (e) {
    showMessage(e.message, "error");
    buttons.forEach((b) => (b.disabled = false));
  }
}

async function loadReview(clearMessage = true) {
  const list = $("#review-list");
  try {
    const rows = await api("/api/review");
    setReviewCount(rows.length);
    if (clearMessage) showMessage("");
    if (!rows.length) return list.replaceChildren(empty("Nothing to check right now.", "When an assistant saves a note it is unsure about, it will show up here."));
    list.replaceChildren(...rows.map((m) => {
      const t = TYPES[m.type] || { one: m.type, icon: "dot" };
      const textarea = el("textarea", { "aria-label": "The note (you can correct it before approving)" });
      textarea.value = m.content;
      const approve = el("button", { class: "primary", type: "button" }, icon("check"), "Yes, this is right");
      const reject = el("button", { class: "danger", type: "button" }, icon("x"), "No, discard it");
      approve.addEventListener("click", () => resolveReview(m, "approve", textarea, [approve, reject]));
      reject.addEventListener("click", () => resolveReview(m, "reject", textarea, [approve, reject]));
      return el("article", { class: "card review" },
        el("header", { class: "memory-head" },
          el("span", { class: `kind kind-${m.type}` }, icon(t.icon), t.one),
          el("span", { class: "muted small" }, `saved by ${who(m.source)}, ${ago(m.created_at)}`)),
        el("p", { class: "small muted" }, "Is this correct? You can fix the text before you approve it."),
        textarea,
        el("div", { class: "actions" }, approve, reject),
      );
    }));
  } catch (e) {
    list.replaceChildren(empty("Could not load the notes to check."));
    showMessage(e.message, "error");
  }
}

// ---- handoff brief ---------------------------------------------------------
let briefText = "";

// Tiny, safe Markdown view: headings, bullet points, `code`, **bold**. Text only, no innerHTML.
function inline(text) {
  const out = [];
  for (const part of text.split(/(`[^`]+`|\*\*[^*]+\*\*|(?<![\w])_[^_]+_(?![\w]))/)) {
    if (/^`[^`]+`$/.test(part)) out.push(el("code", {}, part.slice(1, -1)));
    else if (/^\*\*[^*]+\*\*$/.test(part)) out.push(el("b", {}, part.slice(2, -2)));
    else if (/^_[^_]+_$/.test(part)) out.push(el("i", {}, part.slice(1, -1)));
    else if (part) out.push(part);
  }
  return out;
}

function renderMarkdown(md) {
  const nodes = [];
  let ul = null;
  for (const line of md.split(/\r?\n/)) {
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    const li = line.match(/^\s*[-*]\s+(.*)$/);
    if (li) { if (!ul) nodes.push(ul = el("ul")); ul.append(el("li", {}, inline(li[1]))); continue; }
    ul = null;
    if (h) nodes.push(el(`h${Math.min(h[1].length + 2, 6)}`, {}, inline(h[2])));
    else if (line.trim()) nodes.push(el("p", {}, inline(line)));
  }
  return nodes;
}

async function loadHandoff() {
  const task = (new FormData($("#handoff-form")).get("task") || "").trim();
  const box = $("#handoff-brief");
  box.replaceChildren(el("p", { class: "muted" }, "Building the brief…"));
  try {
    const r = await api(`/api/handoff${task ? `?task=${encodeURIComponent(task)}` : ""}`);
    briefText = r.markdown;
    $("#handoff-stats").textContent = `About ${r.est_tokens} tokens long (a token is about ¾ of a word). `
      + (r.auto ? `Size limit ${r.max_tokens}: it starts at 1500 and grows by 1500 when more notes need room, up to ${r.ceiling}. `
                : `Size limit ${r.max_tokens}. `)
      + `It uses ${r.included} of the ${r.candidates} current notes`
      + (r.included < r.candidates ? ", the most important ones first." : ".");
    box.replaceChildren(...renderMarkdown(r.markdown));
  } catch (e) {
    briefText = "";
    $("#handoff-stats").textContent = "";
    box.replaceChildren(empty("Could not build the brief."));
    showMessage(e.message, "error");
  }
}

async function copyBrief() {
  if (!briefText) return;
  try {
    await navigator.clipboard.writeText(briefText);
    showMessage("Copied. Paste it into any assistant (for example ChatGPT) to give it the project context.", "ok");
  } catch {
    showMessage("Your browser blocked copying. Select the text and copy it by hand.", "error");
  }
}

// ---- help ---------------------------------------------------------------------
// Each assistant's logo (files in logos/, see logos/README.md). If a file is missing, the first letter is shown instead.
function assistantLogo(a) {
  const box = el("span", { class: "logo" });
  const letter = () => { box.className = "logo letter"; box.textContent = a.name[0]; };
  if (!a.logo) { letter(); return box; }
  const img = el("img", { src: `logos/${a.logo}.svg`, alt: "", width: 26, height: 26, loading: "lazy" });
  img.addEventListener("error", letter);
  box.append(img);
  return box;
}

function loadHelp() {
  const box = $("#glossary");
  if (box.childElementCount) return;
  $("#assistants").replaceChildren(...ASSISTANTS.map((a) => el("div", { class: "assistant" },
    el("div", { class: "a-head" }, assistantLogo(a), el("b", {}, a.name)), el("span", {}, a.how),
    el("span", { class: "mono" }, "set up with: ", el("code", {}, a.setup)),
    a.free ? el("span", { class: "mono free" }, "free option") : null)));
  box.replaceChildren(...GLOSSARY.map(([name, term, text]) => el("div", { class: "term card" },
    el("dt", {}, icon(name), term), el("dd", {}, text))));
}

// ---- projects ---------------------------------------------------------------
// A project card: click it (or "Show this project") to open it; "Remove" asks first, inside the card.
function projectCard(p) {
  const on = p.id === project;
  const show = () => { selectProject(p.id).then(() => openTab("home")); };
  const facts = p.exists
    ? [plural(p.open_tasks, "open task"), plural(p.memories, "current note"),
       p.to_check ? `${p.to_check} to check` : "", p.last_activity ? `active ${ago(p.last_activity)}` : "no activity yet"]
    : ["The folder no longer exists, so there is nothing to show. You can remove it from the list."];
  const card = el("div", { class: "project-card" + (on ? " on" : "") + (p.exists ? "" : " missing"), "data-id": p.id },
    el("button", { type: "button", class: "open-area", disabled: p.exists ? undefined : "", "aria-pressed": String(on),
                   "aria-label": `Show ${p.name}`, onclick: show },
      el("span", { class: "project-title" }, icon("folder"), p.name, on ? el("span", { class: "badge conf-confirmed" }, "showing") : null),
      el("span", { class: "muted small mono" }, p.path),
      el("span", { class: "project-facts" }, facts.filter(Boolean).join(" · ")),
      p.to_check ? el("span", { class: "badge conf-needs_review" }, "needs your check") : null),
    el("div", { class: "card-actions" },
      el("button", { type: "button", class: "primary", disabled: on || !p.exists ? "" : undefined, onclick: show },
        on ? "Showing now" : "Show this project"),
      el("button", { type: "button", class: "danger", "aria-label": `Remove ${p.name} from MEM-OS`,
                     onclick: () => swapCard(card, confirmCard(p), ".cancel") }, "Remove")));
  return card;
}

// The same card, now asking "are you sure?" in plain words.
function confirmCard(p) {
  const others = projects.some((x) => x.exists && x.id !== p.id);
  const card = el("div", { class: "project-card asking" + (p.id === project ? " on" : ""), "data-id": p.id, role: "group",
                           "aria-label": `Remove ${p.name}?` },
    el("div", { class: "confirm-text" },
      el("span", { class: "muted small mono" }, p.path),
      el("h3", {}, `Remove ${p.name} from MEM-OS?`),
      el("ul", {},
        el("li", { class: "no" }, el("i", { "aria-hidden": "true" }, "✗"), el("span", {}, "It leaves this dashboard's project list.")),
        el("li", { class: "yes" }, el("i", { "aria-hidden": "true" }, "✓"),
          el("span", {}, "Its memories are ", el("b", {}, "not deleted"), ". They stay in its ", el("code", {}, ".memos"), " folder.")),
        el("li", { class: "yes" }, el("i", { "aria-hidden": "true" }, "✓"),
          el("span", {}, "To bring it back, run ", el("code", {}, "memos init"), " in that folder.")),
        p.default ? el("li", {}, el("i", { "aria-hidden": "true" }, "!"),
          el("span", {}, "MEM-OS was started from this folder, so it comes back the next time MEM-OS starts there.")) : null,
        p.id === project ? el("li", {}, el("i", { "aria-hidden": "true" }, "→"),
          el("span", {}, others ? "The dashboard will switch to your other project." : "This is your last project, so the dashboard will be empty.")) : null)),
    el("div", { class: "card-actions" },
      el("button", { type: "button", class: "danger", onclick: (e) => removeProject(p, card, e.currentTarget) }, "Yes, remove"),
      el("button", { type: "button", class: "primary cancel", onclick: () => swapCard(card, projectCard(p), ".danger") }, "Cancel")));
  return card;
}

function swapCard(oldCard, newCard, focus) {
  oldCard.replaceWith(newCard);
  newCard.querySelector(focus)?.focus();
}

async function removeProject(p, card, button) {
  button.disabled = true;
  try {
    await api(`/api/projects/${encodeURIComponent(p.id)}`, { method: "DELETE" });
  } catch (e) {
    button.disabled = false;
    return showMessage(e.message, "error");
  }
  const wasShowing = p.id === project;
  card.classList.add("leaving");
  await new Promise((r) => setTimeout(r, REDUCED.matches ? 0 : 300));
  if (wasShowing) {
    const next = projects.find((x) => x.exists && x.id !== p.id);
    if (next) await selectProject(next.id);
    else { project = ""; try { localStorage.removeItem("memos-project"); } catch {} await checkHealth(); }
  } else {
    await checkHealth();
  }
  await loadProjects();
  showMessage(`${p.name} was removed from the list. Its memories are safe in its .memos folder.`, "ok",
    { label: "Undo", run: () => restoreProject(p, wasShowing) });
}

async function restoreProject(p, show) {
  try {
    const { restored } = await api(`/api/projects/${encodeURIComponent(p.id)}/restore`, { method: "POST" });
    if (show) await selectProject(restored.id); else await checkHealth();
    await loadProjects();
    showMessage(`${restored.name} is back in the list.`, "ok");
  } catch (e) {
    showMessage(e.message, "error");
  }
}

async function loadProjects() {
  const list = $("#project-list");
  try {
    projects = await api("/api/projects");
    renderProjectPicker();
    animateCount($("#project-count"), projects.length);
    list.replaceChildren(...(projects.length ? projects.map(projectCard)
      : [el("div", { class: "empty" }, el("p", {}, "No projects yet."),
          el("p", { class: "small" }, "Open a terminal inside your project folder and run:"), command("memos init"))]));
  } catch (e) {
    list.replaceChildren(el("div", { class: "empty" }, el("p", {}, "MEM-OS is not running, so there are no projects to show."),
      el("p", { class: "small" }, "Start it in a terminal and keep that window open:"), command("memos api")));
    showMessage(e.message, "error");
  }
}

function renderProjectPicker() {
  const select = $("#project-select");
  select.replaceChildren(...projects.filter((p) => p.exists).map((p) => el("option", { value: p.id }, p.name)));
  select.value = project;
  select.closest("label").hidden = projects.length < 1;
}

// Show another project: every tab reloads with that project's data only.
async function selectProject(id) {
  if (!id || id === project) return;
  project = id;
  try { localStorage.setItem("memos-project", id); } catch {}
  const url = new URL(location.href);
  url.searchParams.set("project", id);
  history.replaceState(null, "", url);
  memoryType = "";
  memoryRows = [];
  allEvents = [];
  briefText = "";
  $("#handoff-brief").replaceChildren();
  $("#handoff-stats").textContent = "";
  $("#timeline-filters [name=path]").value = "";
  $("#handoff-form [name=task]").value = "";
  $("#project-select").value = id;
  return checkHealth();
}

// ---- start -----------------------------------------------------------------
async function checkHealth() {
  const box = $("#api-status");
  $("#api-addr").textContent = API;
  try {
    projects = await api("/api/projects");
    connected = true;
    const usable = projects.filter((p) => p.exists);
    if (!usable.some((p) => p.id === project)) {
      project = (usable.find((p) => p.default) || usable[0] || {}).id || "";
    }
    renderProjectPicker();
    if (!project) {
      repoPath = "";
      $("#project-name").textContent = "none yet";
      $("#status-text").textContent = "Running · no projects yet";
      box.className = "status ok";
      return false;
    }
    const h = await api("/api/health");
    repoPath = h.repo || "";
    $("#project-name").textContent = h.project;
    $("#project-path").textContent = h.repo;
    $("#status-text").textContent = usable.length > 1 ? `Running · ${usable.length} projects` : `Running · ${h.project}`;
    document.title = `${h.project} · MEM-OS`;
    box.className = "status ok";
    api("/api/review").then((r) => setReviewCount(r.length)).catch(() => {});
    return true;
  } catch (e) {
    connected = false;
    $("#project-name").textContent = "not connected";
    $("#status-text").textContent = "MEM-OS is not running";
    box.className = "status bad";
    showMessage(e.message, "error");
    return false;
  }
}

function currentTab() {
  return document.querySelector("[role=tab][aria-selected=true]")?.dataset.tab || "home";
}

document.querySelectorAll("[role=tab]").forEach((b) => {
  if (b.dataset.icon) b.prepend(icon(b.dataset.icon));
  b.addEventListener("click", () => openTab(b.dataset.tab));
});
$("#project-select").addEventListener("change", async (e) => {
  await selectProject(e.target.value);
  openTab(currentTab());
});
$("#projects-refresh").addEventListener("click", loadProjects);
$("#memory-filters").addEventListener("submit", (e) => e.preventDefault());
$("#memory-filters").addEventListener("change", (e) => { if (e.target.name !== "q") loadMemories(); });
$("#memory-filters [name=q]").addEventListener("input", renderMemories);
$("#timeline-filters").addEventListener("submit", (e) => e.preventDefault());
$("#timeline-filters").addEventListener("input", renderTimeline);
$("#handoff-form").addEventListener("submit", (e) => { e.preventDefault(); loadHandoff(); });
$("#copy-brief").addEventListener("click", copyBrief);
document.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => {
  openTab(b.dataset.go);
  window.scrollTo({ top: 0, behavior: REDUCED.matches ? "auto" : "smooth" });
}));

// ---- light / dark theme ------------------------------------------------------------
function applyTheme(theme) {
  const dark = theme === "dark";
  if (dark) document.documentElement.dataset.theme = "dark";
  else delete document.documentElement.dataset.theme;
  const btn = $("#theme-toggle");
  btn.setAttribute("aria-pressed", String(dark));
  btn.setAttribute("aria-label", dark ? "Dark mode is on. Switch to light mode" : "Light mode is on. Switch to dark mode");
  btn.replaceChildren(icon(dark ? "sun" : "moon"), el("span", { class: "tt-text" }, dark ? "Light mode" : "Dark mode"));
}
applyTheme(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
$("#theme-toggle").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(next);
  try { localStorage.setItem("memos-theme", next); } catch {}
});

let startTab = "home";
try { startTab = localStorage.getItem("memos-tab") || startTab; } catch {}
startTab = new URLSearchParams(location.search).get("tab") || startTab; // deep link, e.g. ?tab=review
// Beginners land on Overview: its checklist says what is missing, even when MEM-OS is not running.
checkHealth().then((ok) => openTab(ok && loaders[startTab] ? startTab : "home"));
