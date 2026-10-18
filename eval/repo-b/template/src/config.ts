/** Base URL of the backend API: VITE_API_URL, or "/api" (served by the mock in development). */
export function apiBaseUrl(): string {
  return import.meta.env.VITE_API_URL || "/api";
}
