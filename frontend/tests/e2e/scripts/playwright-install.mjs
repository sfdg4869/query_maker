import { spawn } from "node:child_process";

import { browsersPath, frontendDir, playwrightCliPath } from "./playwright-paths.mjs";

const child = spawn(process.execPath, [playwrightCliPath, "install", ...process.argv.slice(2)], {
  cwd: frontendDir,
  env: {
    ...process.env,
    PLAYWRIGHT_BROWSERS_PATH: browsersPath,
  },
  stdio: "inherit",
});

child.on("exit", (code) => {
  process.exit(code ?? 1);
});
