import { afterEach, beforeEach, vi } from "vitest";

// Tests must not depend on anyone's local .env: pin VITE_API_URL to "unset" for every test.
beforeEach(() => {
  vi.stubEnv("VITE_API_URL", "");
});

afterEach(() => {
  vi.unstubAllEnvs();
  document.body.replaceChildren();
  sessionStorage.clear();
  localStorage.clear();
  history.replaceState(null, "", "/");
});
