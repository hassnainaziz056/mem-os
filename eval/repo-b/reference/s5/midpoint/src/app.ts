import type { ApiClient } from "./api/client";
import { currentRoute, onRouteChange } from "./router";
import { mountHeader } from "./views/header";
import { mountLoginView } from "./views/loginView";
import { mountSettingsView } from "./views/settingsView";
import { mountStatsView } from "./views/statsView";
import { mountTasksView } from "./views/tasksView";

export interface AppDeps {
  api: ApiClient;
}

export interface App {
  destroy(): void;
}

export function createApp(root: HTMLElement, deps: AppDeps): App {
  root.innerHTML = `<header></header><main></main>`;
  const main = root.querySelector("main")!;
  mountHeader(root.querySelector("header")!, deps);

  function render() {
    main.replaceChildren();
    switch (currentRoute().path) {
      case "/login":
        return mountLoginView(main, deps);
      case "/tasks":
        return mountTasksView(main, deps);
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
      root.replaceChildren();
    },
  };
}
