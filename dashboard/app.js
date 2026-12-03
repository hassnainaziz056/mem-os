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
  ["commit", "Commit", "A saved version of your code in Git, like a save point in a game. You can always go back to it."],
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

function showMessage(text, kind = "info") {
  const box = $("#message");
  box.textContent = text;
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
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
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
                  antigravity: "Antigravity", copilot: "GitHub Copilot", "kilo-code": "Kilo Code", dashboard: "you (dashboard)", developer: "the developer", cli: "the command line" };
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
    return { icon: "commit", tone: "good", text: ["Saved a version of the code (commit): ", el("q", {}, e.detail || "(no message)"), " ",
      el("span", { class: "muted mono", title: "Commit id" }, (e.commit_hash || "").slice(0, 7))] };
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

// ---- overview: the story so far --------------------------------------------
function storyItem(m) {
  return el("li", {},
    el("span", { class: "story-text" }, m.content),
    el("span", { class: "muted small" }, ` · ${who(m.source)}, ${ago(m.created_at)}`),
    m.confidence === "needs_review" ? el("span", { class: "badge conf-needs_review", title: CONFIDENCE.needs_review.help }, "not sure yet") : null);
}

function renderStory(mems) {
  const box = $("#story");
  const of = (t) => mems.filter((m) => m.type === t).sort(newestFirst);
  const latestState = of("state_note")[0];
  const parts = [
    { key: "state_note", title: "Where things stand", tone: "info", rows: latestState ? [latestState] : [],
      none: "No status note yet." },
    { key: "task", title: "What to do next", tone: "accent", rows: of("task").slice(0, 3), more: of("task").length - 3,
      none: "No open tasks." },
    { key: "error", title: "Don't try these again", tone: "bad", rows: of("error").slice(0, 3), more: of("error").length - 3,
      none: "Nothing has failed so far." },
    { key: "requirement", title: "Rules to follow", tone: "", rows: of("requirement").slice(0, 3), more: of("requirement").length - 3,
      none: "No rules saved." },
    { key: "decision", title: "Decisions made", tone: "", rows: of("decision").slice(0, 3), more: of("decision").length - 3,
      none: "No decisions saved." },
  ];
  if (!mems.length) {
    return box.replaceChildren(empty("No story yet: no assistant has saved a note for this project.",
      "Open the project in Claude Code, Cursor or Antigravity and ask it to work. Its notes show up here."));
  }
  box.replaceChildren(...parts.map((p) => el("section", { class: `story-part card tone-${p.tone || "plain"}` },
    el("h4", {}, icon(TYPES[p.key].icon), p.title),
    p.rows.length ? el("ul", {}, ...p.rows.map(storyItem)) : el("p", { class: "muted small" }, p.none),
    p.more > 0 ? el("button", { type: "button", class: "link", onclick: () => { memoryType = p.key; openTab("memories"); } },
      `See all ${plural(p.rows.length + p.more, TYPES[p.key].one.toLowerCase())}`, icon("arrow")) : null)));
}

// ---- overview --------------------------------------------------------------
async function loadHome() {
  const stats = $("#stats");
  const feed = $("#home-activity");
  if (!connected || !project) {
    renderSetup({ running: connected, hasProject: false, notes: 0, events: 0 });
    renderStory([]);
    stats.replaceChildren();
    feed.replaceChildren(empty("Nothing to show yet.", connected ? "Add a project first (step 2 above)." : "Start MEM-OS first (step 1 above)."));
    return;
  }
  try {
    const [mems, review, events] = await Promise.all([
      api("/api/memories?status=active"), api("/api/review"), api("/api/events?limit=6"),
    ]);
    renderSetup({ running: true, hasProject: true, notes: mems.length, events: events.length });
    renderStory(mems);
    const count = (t) => mems.filter((m) => m.type === t).length;
    const card = (name, n, label, note, go, warn) => el("button", {
      type: "button", class: "stat" + (warn && n ? " warn" : ""), onclick: go,
    }, el("span", { class: "stat-icon" }, icon(name)), el("span", { class: "stat-n" }, String(n)),
       el("span", { class: "stat-label" }, label), el("span", { class: "stat-note" }, note));
    const showType = (t) => () => { memoryType = t; openTab("memories"); };
    stats.replaceChildren(
      card("task", count("task"), count("task") === 1 ? "open task" : "open tasks", "work still to do", showType("task")),
      card("lightbulb", count("decision"), count("decision") === 1 ? "decision" : "decisions", "choices to follow", showType("decision")),
      card("alert", count("error"), count("error") === 1 ? "failed attempt" : "failed attempts", "don't try these again", showType("error")),
      card("shield", count("requirement"), count("requirement") === 1 ? "rule" : "rules", "must always hold", showType("requirement")),
      card("review", review.length, review.length === 1 ? "note to check" : "notes to check",
           review.length ? "an assistant was unsure" : "nothing waiting", () => openTab("review"), true),
    );
    feed.replaceChildren(...(events.length ? events.map((e) => eventRow(e, true))
      : [empty("No changes recorded yet.", "Step 4 above starts recording file changes and commits.")]));
    if (events.length) feed.append(el("button", { type: "button", class: "link", onclick: () => openTab("timeline") }, "See everything that changed", icon("arrow")));
  } catch (e) {
    stats.replaceChildren();
    feed.replaceChildren(empty("Nothing to show while MEM-OS is not connected."));
    showMessage(e.message, "error");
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

function renderTimeline() {
  const form = new FormData($("#timeline-filters"));
  const path = normalisePath(form.get("path"));
  const branch = form.get("branch");
  const kind = form.get("kind");
  const rows = allEvents
    .filter((e) => !path || e.path === path || (e.path || "").startsWith(path + "/"))
    .filter((e) => !branch || e.branch === branch)
    .filter((e) => !kind || e.kind === kind);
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
    $("#handoff-stats").textContent = `About ${r.est_tokens} tokens long (limit ${r.max_tokens}; a token is about ¾ of a word). `
      + `It uses ${r.included} of the ${r.candidates} current notes`
      + (r.included < r.candidates ? ", the most relevant ones first." : ".");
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
function loadHelp() {
  const box = $("#glossary");
  if (box.childElementCount) return;
  box.replaceChildren(...GLOSSARY.map(([name, term, text]) => el("div", { class: "term card" },
    el("dt", {}, icon(name), term), el("dd", {}, text))));
}

// ---- projects ---------------------------------------------------------------
function projectCard(p) {
  const on = p.id === project;
  const facts = p.exists
    ? [plural(p.open_tasks, "open task"), plural(p.memories, "current note"),
       p.to_check ? `${p.to_check} to check` : "", p.last_activity ? `active ${ago(p.last_activity)}` : "no activity yet"]
    : ["The folder no longer exists. Remove it with: memos projects remove " + p.id];
  return el("button", { type: "button", class: "project-card" + (on ? " on" : "") + (p.exists ? "" : " missing"),
                        disabled: p.exists ? undefined : "", "aria-pressed": String(on),
                        onclick: () => { selectProject(p.id).then(() => openTab("home")); } },
    el("span", { class: "project-title" }, icon("folder"), p.name, on ? el("span", { class: "badge conf-confirmed" }, "showing") : null),
    el("span", { class: "muted small mono" }, p.path),
    el("span", { class: "project-facts" }, facts.filter(Boolean).join(" · ")),
    p.to_check ? el("span", { class: "badge conf-needs_review" }, "needs your check") : null);
}

async function loadProjects() {
  const list = $("#project-list");
  try {
    projects = await api("/api/projects");
    renderProjectPicker();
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

let startTab = "home";
try { startTab = localStorage.getItem("memos-tab") || startTab; } catch {}
// Beginners land on Overview: its checklist says what is missing, even when MEM-OS is not running.
checkHealth().then((ok) => openTab(ok && loaders[startTab] ? startTab : "home"));
