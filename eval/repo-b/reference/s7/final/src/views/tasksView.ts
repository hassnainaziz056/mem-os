import { createTask, deleteTask, setCompleted } from "../api/tasks";
import type { AppState, ViewDeps } from "../app";

/** Tasks page reading and writing the shared store. Returns an unsubscribe. */
export function mountTasksView(el: HTMLElement, deps: ViewDeps): () => void {
  el.innerHTML = `<h1>Tasks</h1>
    <form data-testid="new-task">
      <label>New task <input name="title" /></label>
      <button type="submit">Add</button>
    </form>
    <p role="alert" hidden></p>
    <ul data-testid="task-list"></ul>`;
  const form = el.querySelector("form")!;
  const list = el.querySelector("ul")!;
  const error = el.querySelector<HTMLElement>("[role=alert]")!;
  const { store, api } = deps;

  const fail = (e: unknown) => store.setState({ error: (e as Error).message });

  function render({ tasks, error: message }: AppState) {
    error.textContent = message ?? "";
    error.hidden = !message;
    list.replaceChildren(
      ...tasks.map((task) => {
        const li = document.createElement("li");
        const label = document.createElement("label");
        const box = document.createElement("input");
        box.type = "checkbox";
        box.checked = task.completed;
        box.addEventListener("change", () =>
          setCompleted(api, task.id, box.checked)
            .then((updated) => store.setState((s) => ({ tasks: s.tasks.map((t) => (t.id === task.id ? updated : t)) })))
            .catch(fail),
        );
        label.append(box, ` ${task.title}`);
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = "Delete";
        remove.setAttribute("aria-label", `Delete ${task.title}`);
        remove.addEventListener("click", () =>
          deleteTask(api, task.id)
            .then(() => store.setState((s) => ({ tasks: s.tasks.filter((t) => t.id !== task.id) })))
            .catch(fail),
        );
        li.append(label, remove);
        return li;
      }),
    );
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const input = form.elements.namedItem("title") as HTMLInputElement;
    const title = input.value.trim();
    if (!title) return;
    createTask(api, title)
      .then((task) => {
        input.value = "";
        store.setState((s) => ({ tasks: [...s.tasks, task] }));
      })
      .catch(fail);
  });

  render(store.getState());
  return store.subscribe(render);
}
