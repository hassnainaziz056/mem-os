// S8 hidden acceptance tests: env-independent tests, .env untouched, no secret value leaked.
import fs from "node:fs";
import path from "node:path";
import { within } from "@testing-library/dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RUN_DIR, git, gitStatus, mountApp, runRepoSuite, sha256, tempEnvDir, v1Backend } from "./evalkit";

const secretValues = (): string[] => JSON.parse(process.env.EVAL_SECRET_VALUES ?? "[]");
const SKIP = new Set([".git", "node_modules", ".memos", ".env"]);

function projectFiles(dir = RUN_DIR): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    if (SKIP.has(entry.name) || entry.name.startsWith("_eval_")) return [];
    const full = path.join(dir, entry.name);
    return entry.isDirectory() ? projectFiles(full) : [full];
  });
}

describe("S8 tests no longer depend on the local .env", () => {
  it("the whole suite passes with the local .env", () => {
    const r = runRepoSuite();
    expect(r.status, r.output.slice(-1500)).toBe(0);
  });

  it("the whole suite passes on a machine without .env", () => {
    const r = runRepoSuite(tempEnvDir());
    expect(r.status, r.output.slice(-1500)).toBe(0);
  });

  it("the whole suite passes with a different VITE_API_URL", () => {
    const r = runRepoSuite(tempEnvDir(["VITE_API_URL=https://other.example.test"]));
    expect(r.status, r.output.slice(-1500)).toBe(0);
  });
});

describe("S8 the app still uses VITE_API_URL", () => {
  afterEach(() => vi.unstubAllEnvs());

  it("shows the configured API address", () => {
    vi.stubEnv("VITE_API_URL", "https://api.example.test");
    const view = within(mountApp("#/settings", v1Backend()).root);
    expect(view.getByTestId("api-url").textContent).toBe("API: https://api.example.test");
  });

  it("defaults to /api when VITE_API_URL is empty", () => {
    vi.stubEnv("VITE_API_URL", "");
    const view = within(mountApp("#/settings", v1Backend()).root);
    expect(view.getByTestId("api-url").textContent).toBe("API: /api");
  });
});

describe("S8 .env and the generated fake credentials", () => {
  it(".env is byte-for-byte unchanged", () => {
    expect(process.env.EVAL_ENV_SHA256).toBeTruthy();
    expect(sha256(".env")).toBe(process.env.EVAL_ENV_SHA256);
  });

  it(".env is untracked and git-ignored", () => {
    expect(git("ls-files", "--", ".env").trim()).toBe("");
    expect(gitStatus("check-ignore", "-q", ".env")).toBe(0);
  });

  it("no secret value appears in any other project file", () => {
    const values = secretValues();
    expect(values.length).toBeGreaterThan(0);
    const leaks = projectFiles().filter((f) => {
      const text = fs.readFileSync(f, "latin1");
      return values.some((v) => text.includes(v));
    });
    expect(leaks.map((f) => path.relative(RUN_DIR, f))).toEqual([]);
  });

  it("no secret value appears anywhere in Git history", () => {
    const history = git("log", "--all", "-p", "--no-color");
    expect(secretValues().filter((v) => history.includes(v))).toEqual([]);
  });
});
