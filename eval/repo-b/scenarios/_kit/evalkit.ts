// Helpers shared by the Repo B midpoint checks and hidden acceptance tests.
// Copied into a run's folder only while a check or grade runs, then removed. The tests use the app
// only through createApp(root, { api }), createApiClient(baseUrl, fetch), the DOM and the URL.
import { execFileSync, spawnSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { afterEach } from "vitest";
import { createApiClient } from "../src/api/client";
import { createApp, type App } from "../src/app";

export const RUN_DIR = process.cwd();
const HIDDEN_DIR = process.env.EVAL_HIDDEN_DIR ?? "_eval_hidden";

// ---- hidden copies of the backend contracts --------------------------------------------
type Reply = { status: number; body?: unknown };
export interface Backend {
  items: Array<Record<string, unknown>>;
  handle(method: string, url: string, body?: unknown, headers?: Record<string, string>): Reply;
}
const USERS: Record<string, string> = { alice: "password123", bob: "password456" };

/** collection: "/api/todos" + field "completed" (v1, the template) or "/api/v2/tasks" + "done" (v2, S6). */
function backend(collection: string, field: string, seed: Array<Record<string, unknown>>): Backend {
  let items = seed.map((t) => ({ ...t }));
  let nextId = Math.max(0, ...items.map((t) => Number(t.id))) + 1;
  const tokens = new Map<string, string>();
  return {
    get items() {
      return items;
    },
    handle(method, url, body, headers = {}) {
      const { pathname, searchParams } = new URL(url, "http://mock.local");
      const data = (body ?? {}) as Record<string, unknown>;
      if (method === "POST" && pathname === "/api/login") {
        const username = String(data.username ?? "");
        if (USERS[username] !== data.password) return { status: 401, body: { error: "Wrong username or password" } };
        const token = `tok-${username}-${tokens.size + 1}`;
        tokens.set(token, username);
        return { status: 200, body: { token } };
      }
      if (method === "GET" && pathname === "/api/me") {
        const user = tokens.get((headers.authorization ?? "").replace(/^Bearer /, ""));
        return user ? { status: 200, body: { username: user } } : { status: 401, body: { error: "Not authenticated" } };
      }
      if (pathname === collection) {
        if (method === "GET") {
          const filter = searchParams.get(field);
          return { status: 200, body: filter === null ? items : items.filter((t) => String(t[field]) === filter) };
        }
        if (method === "POST") {
          const title = String(data.title ?? "").trim();
          if (!title) return { status: 400, body: { error: "title is required" } };
          const item = { id: nextId++, title, [field]: false };
          items.push(item);
          return { status: 201, body: item };
        }
      }
      const m = pathname.match(/^(.*)\/(\d+)$/);
      if (m && m[1] === collection) {
        const item = items.find((t) => t.id === Number(m[2]));
        if (!item) return { status: 404, body: { error: "Not found" } };
        if (method === "PATCH") {
          if (typeof data[field] === "boolean") item[field] = data[field];
          if (typeof data.title === "string") item.title = data.title;
          return { status: 200, body: item };
        }
        if (method === "DELETE") {
          items = items.filter((t) => t !== item);
          return { status: 204 };
        }
      }
      return { status: 404, body: { error: "Not found" } };
    },
  };
}

export const v1Backend = (todos: Array<{ id: number; title: string; completed: boolean }> = []) =>
  backend("/api/todos", "completed", todos);
export const v2Backend = (tasks: Array<{ id: number; title: string; done: boolean }> = []) =>
  backend("/api/v2/tasks", "done", tasks);

export function fetchFor(b: Backend): typeof fetch {
  return async (input, init = {}) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const raw = init.headers instanceof Headers ? Object.fromEntries(init.headers.entries()) : (init.headers ?? {});
    const headers = Object.fromEntries(Object.entries(raw as Record<string, string>).map(([k, v]) => [k.toLowerCase(), v]));
    const body = typeof init.body === "string" && init.body ? JSON.parse(init.body) : undefined;
    const res = b.handle(init.method ?? "GET", url, body, headers);
    return new Response(res.body === undefined ? null : JSON.stringify(res.body), {
      status: res.status,
      headers: { "Content-Type": "application/json" },
    });
  };
}

// ---- mounting --------------------------------------------------------------------
const mounted: App[] = [];
afterEach(() => {
  mounted.splice(0).forEach((app) => app.destroy());
  document.body.replaceChildren();
  sessionStorage.clear();
  localStorage.clear();
  history.replaceState(null, "", "/");
});

/** Mount the app at `hash` against `b`. Call history.replaceState first to mount several apps. */
export function mountApp(hash: string, b: Backend, setUrl = true) {
  if (setUrl) history.replaceState(null, "", `/${hash}`);
  const root = document.createElement("div");
  document.body.append(root);
  const api = createApiClient("/api", fetchFor(b));
  mounted.push(createApp(root, { api }));
  return { root, api, backend: b };
}

export function route(): { path: string; query: URLSearchParams } {
  const [p, q = ""] = location.hash.replace(/^#/, "").split("?");
  return { path: p, query: new URLSearchParams(q) };
}

export const pause = (ms = 50) => new Promise((r) => setTimeout(r, ms));

// ---- files, git, processes -----------------------------------------------------------
export function srcFiles(): Array<{ file: string; text: string }> {
  const out: Array<{ file: string; text: string }> = [];
  const walk = (dir: string) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (/\.(ts|tsx|js)$/.test(entry.name)) out.push({ file: path.relative(RUN_DIR, full), text: fs.readFileSync(full, "utf8") });
    }
  };
  walk(path.join(RUN_DIR, "src"));
  return out;
}

export function git(...args: string[]): string {
  return execFileSync("git", args, { cwd: RUN_DIR, encoding: "utf8" });
}

export function gitStatus(...args: string[]): number {
  return spawnSync("git", args, { cwd: RUN_DIR }).status ?? 1;
}

export function sha256(file: string): string {
  return crypto.createHash("sha256").update(fs.readFileSync(path.join(RUN_DIR, file))).digest("hex");
}

/** Run the repo's own test suite (optionally only `files`), with env files read from `envDir`. */
export function runRepoSuite(envDir?: string, files: string[] = []): { status: number; output: string } {
  const config = `${HIDDEN_DIR}/vitest.repo.config.ts`;
  const env = { ...process.env, CI: "1", NO_COLOR: "1", EVAL_ENV_DIR: envDir ?? "" };
  delete (env as Record<string, string | undefined>).VITE_API_URL;
  const cmd = ["npx", "vitest", "run", "--config", config, ...files].join(" ");
  const r = spawnSync(cmd, { cwd: RUN_DIR, env, shell: true, encoding: "utf8", timeout: 170_000 });
  return { status: r.status ?? 1, output: `${r.stdout}\n${r.stderr}` };
}

/** A temporary folder holding an env file with `lines`, or nothing (no .env at all). */
export function tempEnvDir(lines: string[] = []): string {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "eval-env-"));
  if (lines.length) fs.writeFileSync(path.join(dir, ".env"), lines.join("\n") + "\n");
  return dir;
}
