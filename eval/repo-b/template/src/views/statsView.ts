import type { Task } from "../api/tasks";
import type { AppDeps } from "../app";

export function mountStatsView(el: HTMLElement, deps: AppDeps): void {
  el.innerHTML = `<h1>Stats</h1><p data-testid="done-count">…</p>`;
  const done = el.querySelector<HTMLElement>("[data-testid=done-count]")!;
  deps.api
    .request<Task[]>("GET", "/todos?completed=true")
    .then((tasks) => {
      done.textContent = `${tasks.length} done`;
    })
    .catch(() => {
      done.textContent = "0 done";
    });
}
