import { within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { mount, sample } from "./helpers";

describe("header", () => {
  it("shows the number of open tasks", async () => {
    const view = within(mount("#/tasks", sample).root);
    expect(await view.findByText("1 open tasks")).toBeTruthy();
  });

  it("shows zero for an empty project", async () => {
    const view = within(mount("#/tasks", []).root);
    expect(await view.findByText("0 open tasks")).toBeTruthy();
  });
});

describe("stats page", () => {
  it("shows the number of completed tasks", async () => {
    const view = within(mount("#/stats", sample).root);
    expect(await view.findByText("1 done")).toBeTruthy();
  });
});

describe("routing", () => {
  it("shows Not found for unknown pages", () => {
    const view = within(mount("#/nope").root);
    expect(view.getByRole("heading", { name: "Not found" })).toBeTruthy();
  });

  it("opens the tasks page by default", async () => {
    const view = within(mount("").root);
    expect(await view.findByRole("heading", { name: "Tasks" })).toBeTruthy();
  });
});
