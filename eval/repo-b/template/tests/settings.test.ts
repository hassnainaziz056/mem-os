import { within } from "@testing-library/dom";
import { describe, expect, it } from "vitest";
import { mount } from "./helpers";

describe("settings page", () => {
  it("shows the API address", () => {
    const view = within(mount("#/settings").root);
    expect(view.getByTestId("api-url").textContent).toBe("API: /api");
  });
});
