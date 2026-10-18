// Serves the mock backend under /api while running `npm run dev`.
import type { Plugin } from "vite";
import { createMockBackend } from "./api";

export function mockApi(): Plugin {
  const backend = createMockBackend([
    { id: 1, title: "Write the release notes", completed: false },
    { id: 2, title: "Review the onboarding doc", completed: true },
  ]);
  return {
    name: "mock-api",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (!req.url?.startsWith("/api/")) return next();
        let raw = "";
        req.on("data", (chunk) => (raw += chunk));
        req.on("end", () => {
          const headers = Object.fromEntries(Object.entries(req.headers).map(([k, v]) => [k, String(v)]));
          const result = backend.handle(req.method ?? "GET", req.url!, raw ? JSON.parse(raw) : undefined, headers);
          res.statusCode = result.status;
          res.setHeader("Content-Type", "application/json");
          res.end(result.body === undefined ? "" : JSON.stringify(result.body));
        });
      });
    },
  };
}
