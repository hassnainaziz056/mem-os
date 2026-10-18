import { fireEvent, waitFor, within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { mount, sample } from "./helpers";

const checkbox = (el: HTMLElement) => el as HTMLInputElement;

describe("tasks page", () => {
  it("lists tasks from the API", async () => {
    const view = within(mount("#/tasks", sample).root);
    expect(checkbox(await view.findByLabelText("Write tests")).checked).toBe(false);
    expect(checkbox(view.getByLabelText("Ship it")).checked).toBe(true);
  });

  it("adds a task", async () => {
    const { root, backend } = mount("#/tasks", sample);
    const view = within(root);
    await view.findByLabelText("Write tests");
    fireEvent.input(view.getByLabelText("New task"), { target: { value: "Plan sprint" } });
    fireEvent.submit(view.getByTestId("new-task"));
    await view.findByLabelText("Plan sprint");
    expect(backend.todos.map((t) => t.title)).toContain("Plan sprint");
  });

  it("completes and deletes a task", async () => {
    const { root, backend } = mount("#/tasks", sample);
    const view = within(root);
    fireEvent.click(await view.findByLabelText("Write tests"));
    await waitFor(() => expect(backend.todos[0].completed).toBe(true));
    fireEvent.click(view.getByRole("button", { name: "Delete Ship it" }));
    await waitFor(() => expect(view.queryByLabelText("Ship it")).toBeNull());
    expect(backend.todos.map((t) => t.title)).toEqual(["Write tests"]);
  });
});
