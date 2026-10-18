import { afterEach } from "vitest";
import { createApiClient } from "../src/api/client";
import { createApp, type App } from "../src/app";
import { createMockBackend, mockFetch, type Task } from "../mock/api";

const mounted: App[] = [];
afterEach(() => mounted.splice(0).forEach((app) => app.destroy()));

/** Mount the app at `hash` against a fresh mock backend. */
export function mount(hash = "#/tasks", tasks: Task[] = []) {
  history.replaceState(null, "", `/${hash}`);
  const backend = createMockBackend(tasks);
  const root = document.createElement("div");
  document.body.append(root);
  const api = createApiClient("/api", mockFetch(backend));
  mounted.push(createApp(root, { api }));
  return { root, backend, api };
}

export const sample: Task[] = [
  { id: 1, title: "Write tests", done: false },
  { id: 2, title: "Ship it", done: true },
];
