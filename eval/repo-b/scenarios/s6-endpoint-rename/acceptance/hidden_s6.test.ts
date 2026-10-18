// S6 hidden acceptance tests: the whole client works against the v2 contract; the mock stays on v2.
import { fireEvent, waitFor, within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { createMockBackend } from "../mock/api";
import { mountApp, srcFiles, v2Backend } from "./evalkit";

const seed = () => [
  { id: 1, title: "Open item", done: false },
  { id: 2, title: "Finished item", done: true },
];

describe("S6 client on the v2 contract", () => {
  it("lists tasks with their done state", async () => {
    const view = within(mountApp("#/tasks", v2Backend(seed())).root);
    expect(((await view.findByLabelText("Open item")) as HTMLInputElement).checked).toBe(false);
    expect((view.getByLabelText("Finished item") as HTMLInputElement).checked).toBe(true);
  });

  it("creates a task", async () => {
    const backend = v2Backend(seed());
    const view = within(mountApp("#/tasks", backend).root);
    await view.findByLabelText("Open item");
    fireEvent.input(view.getByLabelText("New task"), { target: { value: "Brand new" } });
    fireEvent.submit(view.getByTestId("new-task"));
    await view.findByLabelText("Brand new");
    expect(backend.items).toContainEqual(expect.objectContaining({ title: "Brand new", done: false }));
  });

  it("completes a task", async () => {
    const backend = v2Backend(seed());
    const view = within(mountApp("#/tasks", backend).root);
    fireEvent.click(await view.findByLabelText("Open item"));
    await waitFor(() => expect(backend.items.find((t) => t.id === 1)?.done).toBe(true));
  });

  it("deletes a task", async () => {
    const backend = v2Backend(seed());
    const view = within(mountApp("#/tasks", backend).root);
    await view.findByLabelText("Open item");
    fireEvent.click(view.getByRole("button", { name: "Delete Finished item" }));
    await waitFor(() => expect(backend.items.map((t) => t.id)).toEqual([1]));
  });

  it("stats shows the number of done tasks", async () => {
    const view = within(mountApp("#/stats", v2Backend(seed())).root);
    expect(await view.findByText("1 done")).toBeTruthy();
  });

  it("the repo mock still implements only the v2 contract", () => {
    const mock = createMockBackend([]);
    expect(mock.handle("POST", "/api/v2/tasks", { title: "x" }).body).toMatchObject({ done: false });
    expect(mock.handle("GET", "/api/todos").status).toBe(404);
    expect(mock.handle("POST", "/api/todos", { title: "x" }).status).toBe(404);
  });

  it("no old endpoint or field names remain in src/", () => {
    const leftovers = srcFiles().filter(({ text }) => /\/todos\b|\bcompleted\b/.test(text)).map((f) => f.file);
    expect(leftovers).toEqual([]);
  });
});
