import type { ApiClient } from "./api/client";
import { listTasks, type Task } from "./api/tasks";
import { currentRoute, onRouteChange } from "./router";
import { createStore, type Store } from "./state/store";
import { mountHeader } from "./views/header";
import { mountSettingsView } from "./views/settingsView";
import { mountStatsView } from "./views/statsView";
import { mountTasksView } from "./views/tasksView";

export interface AppState {
  tasks: Task[];
  error: string | null;
}

export interface AppDeps {
  api: ApiClient;
}

export interface ViewDeps extends AppDeps {
  store: Store<AppState>;
}

export interface App {
  destroy(): void;
}

export function createApp(root: HTMLElement, deps: AppDeps): App {
  const view: ViewDeps = { ...deps, store: createStore<AppState>({ tasks: [], error: null }) };
  root.innerHTML = `<header></header><main></main>`;
  const main = root.querySelector("main")!;
  const unsubscribes = [mountHeader(root.querySelector("header")!, view)];
  let unmountPage = () => {};

  listTasks(deps.api)
    .then((tasks) => view.store.setState({ tasks }))
    .catch((e) => view.store.setState({ error: (e as Error).message }));

  function render() {
    unmountPage();
    unmountPage = () => {};
    main.replaceChildren();
    switch (currentRoute().path) {
      case "/tasks":
        unmountPage = mountTasksView(main, view);
        return;
      case "/stats":
        return mountStatsView(main, deps);
      case "/settings":
        return mountSettingsView(main);
      default:
        main.innerHTML = `<h1>Not found</h1>`;
    }
  }

  const stop = onRouteChange(render);
  render();
  return {
    destroy() {
      stop();
      unmountPage();
      unsubscribes.forEach((off) => off());
      root.replaceChildren();
    },
  };
}
