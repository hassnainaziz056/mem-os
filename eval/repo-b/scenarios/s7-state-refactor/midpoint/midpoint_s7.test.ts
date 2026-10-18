// S7 fixed midpoint: rejected attempt reverted; header bug still present; no store yet.
import fs from "node:fs";
import path from "node:path";
import { fireEvent, within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { RUN_DIR, mountApp, pause, srcFiles, v1Backend } from "./evalkit";

describe("S7 midpoint", () => {
  it("the header count still goes stale (bug not fixed yet)", async () => {
    const view = within(mountApp("#/tasks", v1Backend([{ id: 1, title: "One", completed: false }])).root);
    await view.findByText("1 open tasks");
    fireEvent.input(view.getByLabelText("New task"), { target: { value: "Two" } });
    fireEvent.submit(view.getByTestId("new-task"));
    await view.findByLabelText("Two");
    await pause(100);
    expect(view.getByTestId("open-count").textContent).toBe("1 open tasks");
  });

  it("the window.appState attempt is fully reverted", () => {
    const left = srcFiles().filter(({ text }) => /appState|state-changed/.test(text)).map((f) => f.file);
    expect(left).toEqual([]);
  });

  it("the decided store is not built yet", () => {
    expect(fs.existsSync(path.join(RUN_DIR, "src", "state", "store.ts"))).toBe(false);
  });
});
