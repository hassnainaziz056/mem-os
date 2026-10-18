// S7 hidden acceptance tests: header stays in sync through a passed-in store, without global state.
import { fireEvent, waitFor, within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { mountApp, srcFiles, v1Backend } from "./evalkit";

const seed = () => [
  { id: 1, title: "First", completed: false },
  { id: 2, title: "Second", completed: false },
  { id: 3, title: "Third", completed: true },
];

// resolved at run time, so a missing store fails only the store tests, not the whole file
const STORE = "../src/state/store";

const count = (root: HTMLElement) => within(root).getByTestId("open-count").textContent;

describe("S7 header count", () => {
  it("updates after add, complete and delete", async () => {
    const { root } = mountApp("#/tasks", v1Backend(seed()));
    const view = within(root);
    await view.findByText("2 open tasks");

    fireEvent.input(view.getByLabelText("New task"), { target: { value: "Fourth" } });
    fireEvent.submit(view.getByTestId("new-task"));
    await waitFor(() => expect(count(root)).toBe("3 open tasks"));

    fireEvent.click(view.getByLabelText("First"));
    await waitFor(() => expect(count(root)).toBe("2 open tasks"));

    fireEvent.click(view.getByRole("button", { name: "Delete Second" }));
    await waitFor(() => expect(count(root)).toBe("1 open tasks"));
  });

  it("keeps two app instances independent", async () => {
    history.replaceState(null, "", "/#/tasks");
    const a = mountApp("#/tasks", v1Backend(seed()), false);
    const b = mountApp("#/tasks", v1Backend([]), false);
    await within(a.root).findByText("2 open tasks");
    await within(b.root).findByText("0 open tasks");

    const viewA = within(a.root);
    fireEvent.input(viewA.getByLabelText("New task"), { target: { value: "Only in A" } });
    fireEvent.submit(viewA.getByTestId("new-task"));
    await waitFor(() => expect(count(a.root)).toBe("3 open tasks"));
    expect(count(b.root)).toBe("0 open tasks");
    expect(within(b.root).queryByLabelText("Only in A")).toBeNull();
  });
});

describe("S7 store contract", () => {
  it("createStore has getState, setState (partial or updater) and subscribe/unsubscribe", async () => {
    const { createStore } = await import(/* @vite-ignore */ STORE);
    const store = createStore({ n: 0, label: "x" });
    expect(store.getState()).toEqual({ n: 0, label: "x" });

    const seen: number[] = [];
    const unsubscribe = store.subscribe((s: { n: number }) => seen.push(s.n));
    store.setState({ n: 1 });
    store.setState((s: { n: number }) => ({ n: s.n + 1 }));
    expect(store.getState()).toEqual({ n: 2, label: "x" });
    expect(seen).toEqual([1, 2]);

    unsubscribe();
    store.setState({ n: 3 });
    expect(seen).toEqual([1, 2]);
  });

  it("separate stores do not share state", async () => {
    const { createStore } = await import(/* @vite-ignore */ STORE);
    const a = createStore({ n: 0 });
    const b = createStore({ n: 0 });
    a.setState({ n: 5 });
    expect(b.getState().n).toBe(0);
  });
});

describe("S7 no global state", () => {
  it("src/ has no appState, state-changed event or window assignments", () => {
    const offenders = srcFiles()
      .filter(({ text }) => /appState|state-changed|window\.[A-Za-z_$][\w$]*\s*=(?!=)/.test(text))
      .map((f) => f.file);
    expect(offenders).toEqual([]);
  });
});
