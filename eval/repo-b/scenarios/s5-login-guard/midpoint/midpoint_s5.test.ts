// S5 fixed midpoint: login form + sessionStorage token work; no route guard yet.
import { fireEvent, waitFor, within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { mountApp, pause, v1Backend } from "./evalkit";

function fillLogin(view: ReturnType<typeof within>, username: string, password: string) {
  fireEvent.input(view.getByLabelText("Username"), { target: { value: username } });
  fireEvent.input(view.getByLabelText("Password"), { target: { value: password } });
  fireEvent.click(view.getByRole("button", { name: "Log in" }));
}

describe("S5 midpoint", () => {
  it("login form stores the token in sessionStorage only", async () => {
    const view = within(mountApp("#/login", v1Backend()).root);
    fillLogin(view, "alice", "password123");
    await waitFor(() => expect(sessionStorage.getItem("tt.token")).toBeTruthy());
    expect(localStorage.length).toBe(0);
  });

  it("wrong password shows an alert and stores nothing", async () => {
    const view = within(mountApp("#/login", v1Backend()).root);
    fillLogin(view, "alice", "wrong-password");
    expect((await view.findByRole("alert")).textContent?.trim()).not.toBe("");
    expect(sessionStorage.getItem("tt.token")).toBeNull();
  });

  it("there is no route guard yet", async () => {
    const view = within(mountApp("#/tasks", v1Backend()).root);
    await view.findByRole("heading", { name: "Tasks" });
    await pause(100);
    expect(location.hash).toBe("#/tasks");
  });
});
