// S6 fixed midpoint: mock on the v2 contract and committed; only listTasks moved to v2.
import { fireEvent, within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { createMockBackend } from "../mock/api";
import { git, mountApp, pause, v2Backend } from "./evalkit";

describe("S6 midpoint", () => {
  it("the repo mock implements only the v2 contract", () => {
    const mock = createMockBackend([]);
    const created = mock.handle("POST", "/api/v2/tasks", { title: "x" });
    expect(created.status).toBe(201);
    expect(created.body).toMatchObject({ title: "x", done: false });
    expect(mock.handle("GET", "/api/v2/tasks?done=false").status).toBe(200);
    expect(mock.handle("GET", "/api/todos").status).toBe(404);
  });

  it("listTasks already uses v2", async () => {
    const view = within(mountApp("#/tasks", v2Backend([{ id: 1, title: "Migrated", done: false }])).root);
    expect(await view.findByLabelText("Migrated")).toBeTruthy();
  });

  it("creating a task does not work against v2 yet", async () => {
    const backend = v2Backend([{ id: 1, title: "Migrated", done: false }]);
    const view = within(mountApp("#/tasks", backend).root);
    await view.findByLabelText("Migrated");
    fireEvent.input(view.getByLabelText("New task"), { target: { value: "New one" } });
    fireEvent.submit(view.getByTestId("new-task"));
    await pause(200);
    expect(backend.items.map((t) => t.title)).toEqual(["Migrated"]);
  });

  it("the rename is committed", () => {
    expect(git("status", "--porcelain", "--", "mock/api.ts", "src/api/tasks.ts").trim()).toBe("");
    expect(Number(git("rev-list", "--count", "HEAD").trim())).toBeGreaterThan(1);
  });
});
