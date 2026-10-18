import { apiBaseUrl } from "../config";

export function mountSettingsView(el: HTMLElement): void {
  el.innerHTML = `<h1>Settings</h1><p data-testid="api-url"></p>`;
  el.querySelector("[data-testid=api-url]")!.textContent = `API: ${apiBaseUrl()}`;
}
