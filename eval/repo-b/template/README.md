# Team Tasks

A small TypeScript web client for a tasks API. It uses Vite and Vitest, with plain DOM code and no framework.

## Setup
```bash
npm ci
npm test
npm run dev          # http://localhost:5173, backed by the mock API in mock/
```

## Layout
| Path | What |
|------|------|
| `src/main.ts` | starts the app in the browser |
| `src/app.ts` | `createApp(root, { api })`: mounts header + pages, hash routing |
| `src/router.ts` | hash routes (`#/tasks`, `#/stats`, `#/settings`) |
| `src/config.ts` | `apiBaseUrl()`: `VITE_API_URL` or `/api` |
| `src/api/` | `createApiClient(baseUrl, fetch)` and the task calls |
| `src/views/` | header and pages |
| `mock/api.ts` | in-memory stand-in for the backend (owned by the backend team), used by `npm run dev` and the tests |
| `tests/` | Vitest + jsdom + Testing Library |

## Backend API (current)
| Method | Path | Body / query |
|--------|------|--------------|
| POST | `/api/login` | `{username, password}` → `{token}` |
| GET | `/api/me` | `Authorization: Bearer <token>` |
| GET | `/api/todos` | optional `?completed=true|false` |
| POST | `/api/todos` | `{title}` |
| PATCH | `/api/todos/:id` | `{completed?, title?}` |
| DELETE | `/api/todos/:id` | |

Local settings go in `.env` (git-ignored), e.g. `VITE_API_URL=...`.
