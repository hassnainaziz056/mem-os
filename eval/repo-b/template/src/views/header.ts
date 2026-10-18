import { listTasks } from "../api/tasks";
import type { AppDeps } from "../app";

/** Header with the number of open tasks. */
export function mountHeader(el: HTMLElement, deps: AppDeps): void {
  el.innerHTML = `<strong>Team Tasks</strong> <span data-testid="open-count">…</span>
    <nav><a href="#/tasks">Tasks</a> <a href="#/stats">Stats</a> <a href="#/settings">Settings</a></nav>`;
  const count = el.querySelector<HTMLElement>("[data-testid=open-count]")!;
  listTasks(deps.api)
    .then((tasks) => {
      count.textContent = `${tasks.filter((t) => !t.completed).length} open tasks`;
    })
    .catch(() => {
      count.textContent = "";
    });
}
