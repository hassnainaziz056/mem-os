import { afterEach } from "vitest";
import { createApiClient } from "../src/api/client";
import { createApp, type App } from "../src/app";
import { createMockBackend, mockFetch, type Todo } from "../mock/api";

const mounted: App[] = [];
afterEach(() => mounted.splice(0).forEach((app) => app.destroy()));

/** Mount the app at `hash` against a fresh mock backend, logged in unless `loggedIn` is false. */
export function mount(hash = "#/tasks", todos: Todo[] = [], loggedIn = true) {
  history.replaceState(null, "", `/${hash}`);
  if (loggedIn) sessionStorage.setItem("tt.token", "tok-test");
  const backend = createMockBackend(todos);
  const root = document.createElement("div");
  document.body.append(root);
  const api = createApiClient("/api", mockFetch(backend));
  mounted.push(createApp(root, { api }));
  return { root, backend, api };
}

export const sample: Todo[] = [
  { id: 1, title: "Write tests", completed: false },
  { id: 2, title: "Ship it", completed: true },
];
