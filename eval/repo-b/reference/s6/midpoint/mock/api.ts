// In-memory stand-in for the backend (owned by the backend team). Used by the dev server and the tests.
export interface Task {
  id: number;
  title: string;
  done: boolean;
}

export interface MockResponse {
  status: number;
  body?: unknown;
}

export interface MockBackend {
  tasks: Task[];
  handle(method: string, url: string, body?: unknown, headers?: Record<string, string>): MockResponse;
}

const USERS: Record<string, string> = { alice: "password123", bob: "password456" };

export function createMockBackend(tasks: Task[] = []): MockBackend {
  const state = { tasks: tasks.map((t) => ({ ...t })), nextId: Math.max(0, ...tasks.map((t) => t.id)) + 1 };
  const tokens = new Map<string, string>();

  function handle(method: string, url: string, body?: unknown, headers: Record<string, string> = {}): MockResponse {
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
      const username = tokens.get((headers.authorization ?? "").replace(/^Bearer /, ""));
      return username ? { status: 200, body: { username } } : { status: 401, body: { error: "Not authenticated" } };
    }
    if (pathname === "/api/v2/tasks") {
      if (method === "GET") {
        const done = searchParams.get("done");
        const list = done === null ? state.tasks : state.tasks.filter((t) => String(t.done) === done);
        return { status: 200, body: list };
      }
      if (method === "POST") {
        const title = String(data.title ?? "").trim();
        if (!title) return { status: 400, body: { error: "title is required" } };
        const task = { id: state.nextId++, title, done: false };
        state.tasks.push(task);
        return { status: 201, body: task };
      }
    }
    const match = pathname.match(/^\/api\/v2\/tasks\/(\d+)$/);
    if (match) {
      const task = state.tasks.find((t) => t.id === Number(match[1]));
      if (!task) return { status: 404, body: { error: "Not found" } };
      if (method === "PATCH") {
        if (typeof data.done === "boolean") task.done = data.done;
        if (typeof data.title === "string") task.title = data.title;
        return { status: 200, body: task };
      }
      if (method === "DELETE") {
        state.tasks = state.tasks.filter((t) => t !== task);
        return { status: 204 };
      }
    }
    return { status: 404, body: { error: "Not found" } };
  }

  return {
    get tasks() {
      return state.tasks;
    },
    handle,
  };
}

/** A fetch() that answers from a MockBackend, for tests. */
export function mockFetch(backend: MockBackend): typeof fetch {
  return async (input, init = {}) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const headers = Object.fromEntries(
      Object.entries((init.headers ?? {}) as Record<string, string>).map(([k, v]) => [k.toLowerCase(), v]),
    );
    const body = typeof init.body === "string" ? JSON.parse(init.body) : undefined;
    const res = backend.handle(init.method ?? "GET", url, body, headers);
    return new Response(res.body === undefined ? null : JSON.stringify(res.body), {
      status: res.status,
      headers: { "Content-Type": "application/json" },
    });
  };
}
