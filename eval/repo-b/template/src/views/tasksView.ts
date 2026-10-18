import { createTask, deleteTask, listTasks, setCompleted, type Task } from "../api/tasks";
import type { AppDeps } from "../app";

export function mountTasksView(el: HTMLElement, deps: AppDeps): void {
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
  let tasks: Task[] = [];

  function showError(message: string) {
    error.textContent = message;
    error.hidden = false;
  }

  function render() {
    list.replaceChildren(
      ...tasks.map((task) => {
        const li = document.createElement("li");
        const label = document.createElement("label");
        const box = document.createElement("input");
        box.type = "checkbox";
        box.checked = task.completed;
        box.addEventListener("change", async () => {
          try {
            const updated = await setCompleted(deps.api, task.id, box.checked);
            tasks = tasks.map((t) => (t.id === task.id ? updated : t));
            render();
          } catch (e) {
            showError((e as Error).message);
          }
        });
        label.append(box, ` ${task.title}`);
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = "Delete";
        remove.setAttribute("aria-label", `Delete ${task.title}`);
        remove.addEventListener("click", async () => {
          try {
            await deleteTask(deps.api, task.id);
            tasks = tasks.filter((t) => t.id !== task.id);
            render();
          } catch (e) {
            showError((e as Error).message);
          }
        });
        li.append(label, remove);
        return li;
      }),
    );
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = form.elements.namedItem("title") as HTMLInputElement;
    const title = input.value.trim();
    if (!title) return;
    try {
      tasks = [...tasks, await createTask(deps.api, title)];
      input.value = "";
      render();
    } catch (e) {
      showError((e as Error).message);
    }
  });

  listTasks(deps.api)
    .then((loaded) => {
      tasks = loaded;
      render();
    })
    .catch((e) => showError((e as Error).message));
}
