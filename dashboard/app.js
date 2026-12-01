// MEM-OS dashboard: reads and updates project memory only through the REST API
// (`memos api`, see docs/design.md). It never touches SQLite directly.
// API address: ?api=http://127.0.0.1:8765 (default).
// Everything is worded for a person who has never seen MEM-OS before.

const API = (new URLSearchParams(location.search).get("api") || "http://127.0.0.1:8765").replace(/\/+$/, "");
const TIMELINE_FETCH = 500; // events fetched once; filters run here

const $ = (sel) => document.querySelector(sel);

// ---- plain-language labels ----------------------------------------------
const TYPES = {
  decision:    { label: "Decisions",       one: "Decision",       icon: "💡", help: "Choices that were made, and why. The next assistant should follow them." },
  task:        { label: "Tasks",           one: "Task",           icon: "📋", help: "Work that still has to be done (or was finished)." },
  requirement: { label: "Rules",           one: "Rule",           icon: "📏", help: "Things the project must always do or never do." },
  error:       { label: "Failed attempts", one: "Failed attempt", icon: "⚠️", help: "Approaches that were tried and did not work, so nobody wastes time trying them again." },
  state_note:  { label: "Status notes",    one: "Status note",    icon: "📍", help: "Where the work currently stands: what is half-done, what works, what is broken." },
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

// ---- API helpers ---------------------------------------------------------
// The project being shown. Every call except /api/projects asks for that project's data only.
let project = new URLSearchParams(location.search).get("project") || "";
try { project = project || localStorage.getItem("memos-project") || ""; } catch {}
let projects = [];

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
  const names = { "claude-code": "Claude Code", cursor: "Cursor", chatgpt: "ChatGPT", antigravity: "Antigravity",
                  dashboard: "you (dashboard)", developer: "the developer", cli: "the command line" };
  return source.replace(/^[a-z-]+/, (w) => names[w] || w);
}

// ---- tabs ----------------------------------------------------------------
const loaders = { projects: loadProjects, home: loadHome, memories: loadMemories, timeline: loadTimeline, review: loadReview, handoff: loadHandoff };

function openTab(name) {
  for (const btn of document.querySelectorAll("[role=tab]")) {
    const on = btn.dataset.tab === name;
    btn.setAttribute("aria-selected", on);
    $(`#tab-${btn.dataset.tab}`).hidden = !on;
  }
  try { localStorage.setItem("memos-tab", name); } catch {}
  showMessage("");
  loaders[name]();
}

// ---- shared: one event as a sentence --------------------------------------
function describeEvent(e) {
  if (e.kind === "file_change") {
    const verb = { added: "Created", modified: "Edited", deleted: "Deleted" }[e.detail] || "Changed";
    const icon = { added: "🆕", modified: "✏️", deleted: "🗑️" }[e.detail] || "✏️";
    return { icon, text: [verb + " ", el("code", {}, e.path || "a file")] };
  }
  if (e.kind === "commit") {
    return { icon: "✅", text: ["Saved a commit: ", el("q", {}, e.detail || "(no message)"), " ",
      el("span", { class: "muted mono" }, (e.commit_hash || "").slice(0, 7))] };
  }
  if (e.kind === "branch_switch") {
    const from = (e.detail || "").replace(/^from\s+/, "");
    return { icon: "🔀", text: ["Switched to branch ", el("b", {}, e.branch || "?"),
      from && from !== "None" ? ` (was on ${from})` : ""] };
  }
  return { icon: "•", text: [e.kind, e.path ? ` ${e.path}` : "", e.detail ? ` ${e.detail}` : ""] };
}

function eventRow(e, showDay = false) {
  const { icon, text } = describeEvent(e);
  return el("div", { class: "event" },
    el("span", { class: "event-icon", "aria-hidden": "true" }, icon),
    el("div", { class: "event-body" },
      el("div", {}, text),
      el("div", { class: "muted small" },
        e.branch && e.kind !== "branch_switch" ? `on branch ${e.branch} · ` : "",
        el("time", { datetime: e.created_at, title: fullTime(e.created_at) }, showDay ? ago(e.created_at) : clock(e.created_at)))),
  );
}

// ---- overview --------------------------------------------------------------
async function loadHome() {
  const stats = $("#stats");
  const feed = $("#home-activity");
  try {
    const [mems, review, events] = await Promise.all([
      api("/api/memories?status=active"), api("/api/review"), api("/api/events?limit=6"),
    ]);
    const count = (t) => mems.filter((m) => m.type === t).length;
    const card = (icon, n, label, note, go, warn) => el("button", {
      type: "button", class: "stat" + (warn && n ? " warn" : ""), onclick: go,
    }, el("span", { class: "stat-icon", "aria-hidden": "true" }, icon), el("span", { class: "stat-n" }, String(n)),
       el("span", { class: "stat-label" }, label), el("span", { class: "stat-note" }, note));
    const showType = (t) => () => { memoryType = t; openTab("memories"); };
    stats.replaceChildren(
      card("📋", count("task"), "open tasks", "work still to do", showType("task")),
      card("💡", count("decision"), "decisions", "choices to follow", showType("decision")),
      card("⚠️", count("error"), "failed attempts", "don't try these again", showType("error")),
      card("📏", count("requirement"), "rules", "must always hold", showType("requirement")),
      card("🔎", review.length, review.length === 1 ? "note to check" : "notes to check",
           review.length ? "an assistant was unsure" : "nothing waiting", () => openTab("review"), true),
    );
    feed.replaceChildren(...(events.length ? events.map((e) => eventRow(e, true))
      : [empty("No activity recorded yet.", "Run `memos watch` in a terminal to start recording file changes and commits.")]));
    if (events.length) feed.append(el("button", { type: "button", class: "link", onclick: () => openTab("timeline") }, "See all activity →"));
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
  const chips = [["", { label: "All", icon: "🗂️" }], ...Object.entries(TYPES)].map(([key, t]) =>
    el("button", { type: "button", class: "chip", "aria-pressed": String(memoryType === key),
                   onclick: () => { memoryType = key; loadMemories(); } },
      `${t.icon} ${t.label}`, el("span", { class: "chip-n" }, String(key ? counts[key] || 0 : counts.all))));
  $("#type-chips").replaceChildren(...chips);
  $("#type-help").textContent = memoryType ? TYPES[memoryType].help
    : "All kinds of notes. Pick a kind above to narrow the list.";
}

function memoryCard(m) {
  const t = TYPES[m.type] || { one: m.type, icon: "•" };
  const c = CONFIDENCE[m.confidence] || { label: m.confidence, help: "" };
  const old = m.status !== "active";
  return el("article", { class: "memory card" + (old ? " old" : "") },
    el("header", { class: "memory-head" },
      el("span", { class: `kind kind-${m.type}` }, `${t.icon} ${t.one}`),
      el("span", { class: `badge conf-${m.confidence}`, title: c.help }, c.label),
      old ? el("span", { class: `badge status-${m.status}` }, STATUS[m.status] || m.status) : null,
      el("span", { class: "muted small id" }, `#${m.id}`)),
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
    return list.replaceChildren(allEvents.length
      ? empty("Nothing matches these filters.")
      : empty("No activity recorded yet.", "Run `memos watch` in a terminal; it records file changes, commits and branch switches."));
  }
  const groups = [];
  for (const e of rows) {
    const h = dayHeading(e.created_at);
    if (!groups.length || groups.at(-1).h !== h) groups.push({ h, items: [] });
    groups.at(-1).items.push(e);
  }
  list.replaceChildren(...groups.map((g) => el("div", { class: "day" },
    el("h4", { class: "day-title" }, g.h, el("span", { class: "muted small" }, ` · ${plural(g.items.length, "event")}`)),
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
    $("#timeline-list").replaceChildren(empty("Could not load the activity."));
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
    if (!rows.length) return list.replaceChildren(empty("✅ Nothing to check right now.", "When an assistant saves a note it is unsure about, it will show up here."));
    list.replaceChildren(...rows.map((m) => {
      const t = TYPES[m.type] || { one: m.type, icon: "•" };
      const textarea = el("textarea", { "aria-label": "The note (you can correct it before approving)" });
      textarea.value = m.content;
      const approve = el("button", { class: "primary", type: "button" }, "✓ Yes, this is right");
      const reject = el("button", { class: "danger", type: "button" }, "✕ No, discard it");
      approve.addEventListener("click", () => resolveReview(m, "approve", textarea, [approve, reject]));
      reject.addEventListener("click", () => resolveReview(m, "reject", textarea, [approve, reject]));
      return el("article", { class: "card review" },
        el("header", { class: "memory-head" },
          el("span", { class: `kind kind-${m.type}` }, `${t.icon} ${t.one}`),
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
    $("#handoff-stats").textContent = `About ${r.est_tokens} tokens long (limit ${r.max_tokens}). `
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

// ---- projects ---------------------------------------------------------------
function projectCard(p) {
  const on = p.id === project;
  const facts = p.exists
    ? [plural(p.open_tasks, "open task"), `${p.memories} current notes`,
       p.to_check ? `${p.to_check} to check` : "", p.last_activity ? `active ${ago(p.last_activity)}` : "no activity yet"]
    : ["The folder no longer exists. Remove it with: memos projects remove " + p.id];
  return el("button", { type: "button", class: "project-card" + (on ? " on" : "") + (p.exists ? "" : " missing"),
                        disabled: p.exists ? undefined : "", "aria-pressed": String(on),
                        onclick: () => { selectProject(p.id); openTab("home"); } },
    el("span", { class: "project-title" }, "📁 ", p.name, on ? el("span", { class: "badge conf-confirmed" }, "showing") : null),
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
      : [empty("No projects yet.", "Run `memos init` inside a project folder, or `memos projects add <folder>`.")]));
  } catch (e) {
    list.replaceChildren(empty("Could not load the projects."));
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
function selectProject(id) {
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
    const usable = projects.filter((p) => p.exists);
    if (!usable.some((p) => p.id === project)) {
      project = (usable.find((p) => p.default) || usable[0] || {}).id || "";
    }
    renderProjectPicker();
    if (!project) {
      $("#project-name").textContent = "none yet";
      $("#status-text").textContent = "Connected · no projects yet";
      box.className = "status ok";
      return false;
    }
    const h = await api("/api/health");
    $("#project-name").textContent = h.project;
    $("#project-path").textContent = h.repo;
    $("#status-text").textContent = usable.length > 1 ? `Connected · ${usable.length} projects` : `Connected to ${h.project}`;
    document.title = `${h.project} · MEM-OS`;
    box.className = "status ok";
    api("/api/review").then((r) => setReviewCount(r.length)).catch(() => {});
    return true;
  } catch (e) {
    $("#project-name").textContent = "not connected";
    $("#status-text").textContent = "Not connected";
    box.className = "status bad";
    showMessage(e.message, "error");
    return false;
  }
}

function currentTab() {
  return document.querySelector("[role=tab][aria-selected=true]")?.dataset.tab || "home";
}

document.querySelectorAll("[role=tab]").forEach((b) => b.addEventListener("click", () => openTab(b.dataset.tab)));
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
checkHealth().then((ok) => openTab(!ok ? "projects" : loaders[startTab] ? startTab : "home"));
