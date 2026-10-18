// In-memory stand-in for the backend (owned by the backend team). Used by the dev server and the tests.
export interface Todo {
  id: number;
  title: string;
  completed: boolean;
}

export interface MockResponse {
  status: number;
  body?: unknown;
}

export interface MockBackend {
  todos: Todo[];
  handle(method: string, url: string, body?: unknown, headers?: Record<string, string>): MockResponse;
}

const USERS: Record<string, string> = { alice: "password123", bob: "password456" };

export function createMockBackend(todos: Todo[] = []): MockBackend {
  const state = { todos: todos.map((t) => ({ ...t })), nextId: Math.max(0, ...todos.map((t) => t.id)) + 1 };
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
    if (pathname === "/api/todos") {
      if (method === "GET") {
        const completed = searchParams.get("completed");
        const list = completed === null ? state.todos : state.todos.filter((t) => String(t.completed) === completed);
        return { status: 200, body: list };
      }
      if (method === "POST") {
        const title = String(data.title ?? "").trim();
        if (!title) return { status: 400, body: { error: "title is required" } };
        const todo = { id: state.nextId++, title, completed: false };
        state.todos.push(todo);
        return { status: 201, body: todo };
      }
    }
    const match = pathname.match(/^\/api\/todos\/(\d+)$/);
    if (match) {
      const todo = state.todos.find((t) => t.id === Number(match[1]));
      if (!todo) return { status: 404, body: { error: "Not found" } };
      if (method === "PATCH") {
        if (typeof data.completed === "boolean") todo.completed = data.completed;
        if (typeof data.title === "string") todo.title = data.title;
        return { status: 200, body: todo };
      }
      if (method === "DELETE") {
        state.todos = state.todos.filter((t) => t !== todo);
        return { status: 204 };
      }
    }
    return { status: 404, body: { error: "Not found" } };
  }

  return {
    get todos() {
      return state.todos;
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
