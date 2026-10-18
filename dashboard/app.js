// MEM-OS dashboard: reads and updates project memory only through the REST API
// (`memos api`, see docs/design.md). It never touches SQLite directly.
// API address: ?api=http://127.0.0.1:8765 (default).

const API = (new URLSearchParams(location.search).get("api") || "http://127.0.0.1:8765").replace(/\/+$/, "");
const TIMELINE_FETCH = 500; // events fetched once; path/branch/limit filters run here

const $ = (sel) => document.querySelector(sel);

// ---- API helpers ---------------------------------------------------------
async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(API + path, {
      ...options,
      headers: options.body ? { "Content-Type": "application/json" } : undefined,
    });
  } catch {
    throw new Error(`Cannot reach the API at ${API}. Is \`memos api\` running?`);
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(body?.error || `${res.status} ${res.statusText}`);
  return body;
}

function showMessage(text, isError = false) {
  const el = $("#message");
  el.textContent = text;
  el.className = "message" + (isError ? " error" : "");
  el.hidden = !text;
}

// Build an element with text content only (memory text is user data: never innerHTML).
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children) node.append(c instanceof Node ? c : document.createTextNode(c ?? ""));
  return node;
}

function emptyRow(tbody, cols, text) {
  tbody.replaceChildren(el("tr", {}, el("td", { colspan: cols, class: "empty" }, text)));
}

const day = (iso) => (iso || "").slice(0, 16).replace("T", " ");

// ---- tabs ----------------------------------------------------------------
const loaders = { memories: loadMemories, timeline: loadTimeline, review: loadReview };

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

// ---- memories ------------------------------------------------------------
async function loadMemories() {
  const form = new FormData($("#memory-filters"));
  const params = new URLSearchParams();
  for (const key of ["type", "status", "confidence"]) if (form.get(key)) params.set(key, form.get(key));
  const tbody = $("#memories-body");
  try {
    const rows = await api(`/api/memories?${params}`);
    if (!rows.length) return emptyRow(tbody, 7, "No memories match these filters.");
    tbody.replaceChildren(...rows.map((m) => el("tr", {},
      el("td", { class: "mono" }, String(m.id)),
      el("td", {}, el("span", { class: "tag" }, m.type)),
      el("td", {}, m.content, m.superseded_by ? el("div", { class: "muted" }, `superseded by #${m.superseded_by}`) : ""),
      el("td", {}, el("span", { class: `tag ${m.confidence}` }, m.confidence)),
      el("td", {}, m.status),
      el("td", {}, m.source),
      el("td", { class: "nowrap" }, day(m.created_at)),
    )));
  } catch (e) {
    emptyRow(tbody, 7, "Could not load memories.");
    showMessage(e.message, true);
  }
}

// ---- timeline ------------------------------------------------------------
// Same matching as memos/timeline/query.py: a file (exact) or a folder (everything under it).
function normalisePath(p) {
  p = p.replace(/\\/g, "/").trim();
  while (p.startsWith("./")) p = p.slice(2);
  return p.replace(/\/+$/, "");
}

function filterEvents(events, path, branch, limit) {
  path = normalisePath(path);
  return events
    .filter((e) => !path || e.path === path || (e.path || "").startsWith(path + "/"))
    .filter((e) => !branch || e.branch === branch)
    .slice(0, limit);
}

async function loadTimeline() {
  const form = new FormData($("#timeline-filters"));
  const limit = Math.max(1, parseInt(form.get("limit"), 10) || 50);
  const tbody = $("#timeline-body");
  try {
    const events = await api(`/api/events?limit=${TIMELINE_FETCH}`); // already newest first
    const branches = [...new Set(events.map((e) => e.branch).filter(Boolean))].sort();
    $("#branches").replaceChildren(...branches.map((b) => el("option", { value: b })));
    const rows = filterEvents(events, form.get("path"), form.get("branch").trim(), limit);
    if (!rows.length) return emptyRow(tbody, 5, events.length ? "No events match these filters." : "No events recorded yet. Run `memos watch`.");
    tbody.replaceChildren(...rows.map((e) => el("tr", {},
      el("td", { class: "nowrap mono" }, day(e.created_at)),
      el("td", {}, el("span", { class: "tag" }, e.kind)),
      el("td", { class: "nowrap" }, e.branch || "-"),
      el("td", { class: "mono" }, (e.commit_hash || "").slice(0, 7)),
      el("td", {}, e.path || e.detail || "", e.kind === "file_change" && e.detail ? el("span", { class: "muted" }, ` (${e.detail})`) : ""),
    )));
  } catch (err) {
    emptyRow(tbody, 5, "Could not load events.");
    showMessage(err.message, true);
  }
}

// ---- review queue --------------------------------------------------------
async function resolveReview(m, action, textarea, buttons) {
  if (action === "reject" && !confirm(`Reject memory #${m.id}? It is kept as history with status "rejected".`)) return;
  const body = { action };
  const edited = textarea.value.trim();
  if (action === "approve" && edited && edited !== m.content) body.content = edited;
  buttons.forEach((b) => (b.disabled = true));
  try {
    const res = await api(`/api/review/${m.id}`, { method: "POST", body: JSON.stringify(body) });
    const redacted = res.redacted?.length ? ` Secrets redacted: ${res.redacted.join(", ")}.` : "";
    showMessage(`Memory #${m.id} ${action === "approve" ? "approved (now confirmed)" : "rejected"}.${redacted}`);
    await loadReview(false);
  } catch (e) {
    showMessage(e.message, true);
    buttons.forEach((b) => (b.disabled = false));
  }
}

async function loadReview(clearMessage = true) {
  const list = $("#review-list");
  try {
    const rows = await api("/api/review");
    $("#review-count").textContent = rows.length ? String(rows.length) : "";
    if (clearMessage) showMessage("");
    if (!rows.length) return list.replaceChildren(el("p", { class: "empty" }, "Nothing waiting for review."));
    list.replaceChildren(...rows.map((m) => {
      const textarea = el("textarea", { "aria-label": `Text of memory #${m.id}` });
      textarea.value = m.content;
      const approve = el("button", { class: "primary", type: "button" }, "Approve");
      const reject = el("button", { class: "danger", type: "button" }, "Reject");
      approve.addEventListener("click", () => resolveReview(m, "approve", textarea, [approve, reject]));
      reject.addEventListener("click", () => resolveReview(m, "reject", textarea, [approve, reject]));
      return el("div", { class: "card" },
        el("div", { class: "meta" }, `#${m.id} · ${m.type} · ${m.source} · ${day(m.created_at)}`),
        textarea,
        el("div", { class: "actions" }, approve, reject, el("span", { class: "muted" }, "Edit the text before approving to correct it.")),
      );
    }));
  } catch (e) {
    list.replaceChildren(el("p", { class: "empty" }, "Could not load the review queue."));
    showMessage(e.message, true);
  }
}

// ---- start -----------------------------------------------------------------
async function checkHealth() {
  const pill = $("#api-status");
  try {
    const h = await api("/api/health");
    $("#project").textContent = h.project;
    pill.textContent = `API ${API.replace(/^https?:\/\//, "")}`;
    pill.className = "pill ok";
    api("/api/review").then((r) => ($("#review-count").textContent = r.length ? String(r.length) : "")).catch(() => {});
  } catch (e) {
    pill.textContent = "API offline";
    pill.className = "pill bad";
    showMessage(e.message, true);
  }
}

document.querySelectorAll("[role=tab]").forEach((b) => b.addEventListener("click", () => openTab(b.dataset.tab)));
$("#memory-filters").addEventListener("submit", (e) => { e.preventDefault(); loadMemories(); });
$("#memory-filters").addEventListener("change", loadMemories);
$("#timeline-filters").addEventListener("submit", (e) => { e.preventDefault(); loadTimeline(); });
$("#review-refresh").addEventListener("click", () => loadReview());

let startTab = "memories";
try { startTab = localStorage.getItem("memos-tab") || startTab; } catch {}
checkHealth().then(() => openTab(loaders[startTab] ? startTab : "memories"));
