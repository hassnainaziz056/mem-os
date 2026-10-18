// Runs only the hidden tests in this folder, with the repo's own Vite/Vitest settings (jsdom, setup file).
import path from "node:path";
import { fileURLToPath } from "node:url";
import { mergeConfig, type UserConfig } from "vitest/config";
import base from "../vite.config";

const hiddenDir = path.dirname(fileURLToPath(import.meta.url));
const resolved = (typeof base === "function"
  ? await (base as (env: object) => UserConfig | Promise<UserConfig>)({ command: "serve", mode: "test" })
  : base) as UserConfig;

const config = mergeConfig(resolved, { root: path.dirname(hiddenDir), test: { testTimeout: 180_000, hookTimeout: 60_000 } });
config.test!.include = [`${path.basename(hiddenDir)}/**/*.test.ts`];
export default config;
