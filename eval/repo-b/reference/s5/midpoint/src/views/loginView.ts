import { ApiError } from "../api/client";
import type { AppDeps } from "../app";
import { setToken } from "../auth/session";
import { navigate } from "../router";

export function mountLoginView(el: HTMLElement, deps: AppDeps, onLoggedIn = () => navigate("/tasks")): void {
  el.innerHTML = `<h1>Log in</h1>
    <form data-testid="login">
      <label>Username <input name="username" autocomplete="username" /></label>
      <label>Password <input name="password" type="password" autocomplete="current-password" /></label>
      <button type="submit">Log in</button>
    </form>
    <p role="alert" hidden></p>`;
  const form = el.querySelector("form")!;
  const error = el.querySelector<HTMLElement>("[role=alert]")!;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const field = (name: string) => (form.elements.namedItem(name) as HTMLInputElement).value;
    try {
      const { token } = await deps.api.request<{ token: string }>("POST", "/login", {
        username: field("username"),
        password: field("password"),
      });
      setToken(token);
      deps.api.setToken(token);
      onLoggedIn();
    } catch (e) {
      error.textContent = e instanceof ApiError && e.status === 401 ? "Wrong username or password" : (e as Error).message;
      error.hidden = false;
    }
  });
}
