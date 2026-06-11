import { createReadStream, existsSync } from "node:fs";
import { mkdir, stat } from "node:fs/promises";
import { createServer } from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { build } from "vite";

const currentDir = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(currentDir, "..", "..", "..");
const distDir = path.join(frontendDir, "dist-e2e");
const port = Number(process.argv[2] ?? "4174");

const contentTypes = new Map([
  [".css", "text/css; charset=utf-8"],
  [".html", "text/html; charset=utf-8"],
  [".js", "text/javascript; charset=utf-8"],
  [".json", "application/json; charset=utf-8"],
  [".svg", "image/svg+xml"],
]);

function getContentType(filePath) {
  return contentTypes.get(path.extname(filePath)) ?? "application/octet-stream";
}

async function ensureBuild() {
  await mkdir(distDir, { recursive: true });
  await build({
    root: frontendDir,
    configFile: false,
    plugins: [react()],
    build: {
      outDir: distDir,
      emptyOutDir: true,
    },
  });
}

async function resolveFile(requestPath) {
  const normalized = requestPath === "/" ? "/index.html" : requestPath;
  const safePath = normalized.replace(/^\/+/, "");
  const filePath = path.resolve(distDir, safePath);

  if (!filePath.startsWith(distDir)) {
    return path.join(distDir, "index.html");
  }

  if (existsSync(filePath)) {
    const details = await stat(filePath);
    if (details.isFile()) {
      return filePath;
    }
  }

  return path.join(distDir, "index.html");
}

await ensureBuild();

const server = createServer(async (request, response) => {
  try {
    const requestUrl = new URL(request.url ?? "/", `http://127.0.0.1:${port}`);
    const filePath = await resolveFile(requestUrl.pathname);
    response.writeHead(200, { "Content-Type": getContentType(filePath) });
    createReadStream(filePath).pipe(response);
  } catch (error) {
    response.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
    response.end(error instanceof Error ? error.message : "Unexpected server error");
  }
});

server.listen(port, "127.0.0.1", () => {
  process.stdout.write(`Playwright frontend server ready on http://127.0.0.1:${port}\n`);
});
