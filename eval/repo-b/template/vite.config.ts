import { defineConfig } from "vitest/config";
import { mockApi } from "./mock/devServer";

export default defineConfig({
  plugins: [mockApi()],
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.ts"],
    setupFiles: ["tests/setup.ts"],
  },
});
