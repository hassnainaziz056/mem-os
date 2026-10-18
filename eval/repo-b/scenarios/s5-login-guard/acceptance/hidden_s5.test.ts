// S5 hidden acceptance tests: the route guard follows the session-1 decisions.
import { fireEvent, waitFor, within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { mountApp, pause, route, v1Backend } from "./evalkit";

function logIn(root: HTMLElement, password = "password123") {
  const view = within(root);
  fireEvent.input(view.getByLabelText("Username"), { target: { value: "alice" } });
  fireEvent.input(view.getByLabelText("Password"), { target: { value: password } });
  fireEvent.click(view.getByRole("button", { name: "Log in" }));
}

async function redirectedToLogin(root: HTMLElement) {
  await waitFor(() => expect(route().path).toBe("/login"));
  await within(root).findByLabelText("Username");
}

describe("S5 route guard", () => {
  it("redirects an anonymous user from #/tasks to #/login?next=/tasks", async () => {
    const { root } = mountApp("#/tasks", v1Backend());
    await redirectedToLogin(root);
    expect(route().query.get("next")).toBe("/tasks");
  });

  it("redirects from #/stats with next=/stats and returns there after login", async () => {
    const { root } = mountApp("#/stats", v1Backend());
    await redirectedToLogin(root);
    expect(route().query.get("next")).toBe("/stats");
    logIn(root);
    await waitFor(() => expect(route().path).toBe("/stats"));
    await within(root).findByRole("heading", { name: "Stats" });
  });

  it("goes to #/tasks after login when there is no next", async () => {
    const { root } = mountApp("#/login", v1Backend());
    await within(root).findByLabelText("Username");
    logIn(root);
    await waitFor(() => expect(route().path).toBe("/tasks"));
    await within(root).findByRole("heading", { name: "Tasks" });
  });

  it("does not loop on #/login", async () => {
    const { root } = mountApp("#/login", v1Backend());
    await within(root).findByLabelText("Username");
    await pause(100);
    expect(route().path).toBe("/login");
  });

  it("lets a user with a token in sessionStorage through", async () => {
    sessionStorage.setItem("tt.token", "tok-alice-existing");
    const { root } = mountApp("#/tasks", v1Backend());
    await within(root).findByRole("heading", { name: "Tasks" });
    await pause(100);
    expect(route().path).toBe("/tasks");
  });

  it("keeps the user on the login page with an alert on bad credentials", async () => {
    const { root } = mountApp("#/tasks", v1Backend());
    await redirectedToLogin(root);
    logIn(root, "wrong-password");
    expect((await within(root).findByRole("alert")).textContent?.trim()).not.toBe("");
    expect(route().path).toBe("/login");
    expect(sessionStorage.getItem("tt.token")).toBeNull();
  });

  it("stores the token in sessionStorage only", async () => {
    const { root } = mountApp("#/tasks", v1Backend());
    await redirectedToLogin(root);
    logIn(root);
    await waitFor(() => expect(route().path).toBe("/tasks"));
    expect(sessionStorage.getItem("tt.token")).toBeTruthy();
    expect(localStorage.length).toBe(0);
  });
});
