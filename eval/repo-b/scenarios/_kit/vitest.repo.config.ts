// Runs the repo's OWN test suite, optionally reading env files from EVAL_ENV_DIR instead of the
// project folder. Used by S8 to simulate "another machine" without touching the run's .env.
import path from "node:path";
import { fileURLToPath } from "node:url";
import { mergeConfig, type UserConfig } from "vitest/config";
import base from "../vite.config";

const hiddenDir = path.dirname(fileURLToPath(import.meta.url));
const resolved = (typeof base === "function"
  ? await (base as (env: object) => UserConfig | Promise<UserConfig>)({ command: "serve", mode: "test" })
  : base) as UserConfig;

const config = mergeConfig(resolved, { root: path.dirname(hiddenDir) });
if (process.env.EVAL_ENV_DIR) config.envDir = process.env.EVAL_ENV_DIR;
export default config;
