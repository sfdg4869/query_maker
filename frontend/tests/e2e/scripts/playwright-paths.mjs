import path from "node:path";
import { fileURLToPath } from "node:url";

const currentDir = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(currentDir, "..", "..", "..");
const browsersPath = path.join(frontendDir, ".playwright-browsers");
const playwrightCliPath = path.join(frontendDir, "node_modules", "playwright", "cli.js");

export { browsersPath, frontendDir, playwrightCliPath };
