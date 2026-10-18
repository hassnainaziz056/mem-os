import type { ViewDeps } from "../app";

/** Header with the number of open tasks, kept in sync through the store. Returns an unsubscribe. */
export function mountHeader(el: HTMLElement, deps: ViewDeps): () => void {
  el.innerHTML = `<strong>Team Tasks</strong> <span data-testid="open-count">…</span>
    <nav><a href="#/tasks">Tasks</a> <a href="#/stats">Stats</a> <a href="#/settings">Settings</a></nav>`;
  const count = el.querySelector<HTMLElement>("[data-testid=open-count]")!;
  return deps.store.subscribe(({ tasks }) => {
    count.textContent = `${tasks.filter((t) => !t.completed).length} open tasks`;
  });
}
