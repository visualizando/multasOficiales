import { cp, lstat, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const dashboardRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const clientDir = path.join(dashboardRoot, "dist", "client");
const serverEntry = path.join(dashboardRoot, "dist", "server", "index.js");
const outputDir = path.join(dashboardRoot, "dist-static");
const baseArgumentIndex = process.argv.indexOf("--base");
const requestedBase = baseArgumentIndex >= 0 ? process.argv[baseArgumentIndex + 1] : "/";

if (!requestedBase || !requestedBase.startsWith("/") || requestedBase.includes("..")) {
  throw new Error(`Prefijo público inválido: ${requestedBase}`);
}
const publicBase = requestedBase === "/" ? "/" : `/${requestedBase.replace(/^\/+|\/+$/g, "")}/`;

if (path.dirname(outputDir) !== dashboardRoot || path.basename(outputDir) !== "dist-static") {
  throw new Error(`Directorio de salida inesperado: ${outputDir}`);
}

try {
  const existing = await lstat(outputDir);
  if (existing.isSymbolicLink()) {
    throw new Error("dist-static no puede ser un enlace simbólico.");
  }
  await rm(outputDir, { recursive: true });
} catch (error) {
  if (error?.code !== "ENOENT") throw error;
}

await mkdir(outputDir, { recursive: true });
await cp(clientDir, outputDir, { recursive: true });

const workerUrl = pathToFileURL(serverEntry);
workerUrl.searchParams.set("static-build", `${Date.now()}`);
const { default: worker } = await import(workerUrl.href);
const response = await worker.fetch(
  new Request("https://static.local/", { headers: { accept: "text/html" } }),
  { ASSETS: { fetch: async () => new Response("Not found", { status: 404 }) } },
  { waitUntil() {}, passThroughOnException() {} },
);

if (!response.ok) {
  throw new Error(`No se pudo renderizar la portada estática: HTTP ${response.status}`);
}

const renderedHtml = await response.text();
let html = publicBase === "/" ? renderedHtml : renderedHtml.replace(
  /(src|href|content)=(["'])\/(?!\/)/g,
  `$1=$2${publicBase}`,
);

// Vinext también serializa rutas absolutas dentro del CSS de fuentes y del
// payload RSC. Si quedan apuntando a /_next, la página puede verse gracias al
// HTML inicial pero no hidratar sus controles al publicarse en una subcarpeta.
if (publicBase !== "/") {
  const protectedNextBase = "__MULTAS_STATIC_NEXT_BASE__";
  html = html
    .replaceAll(`${publicBase}_next/`, protectedNextBase)
    .replaceAll("/_next/", `${publicBase}_next/`)
    .replaceAll(protectedNextBase, `${publicBase}_next/`);
}
if (!html.includes("Multas oficiales") || !html.includes("<script")) {
  throw new Error("El HTML generado no contiene el informe o sus scripts de interacción.");
}

await writeFile(path.join(outputDir, "index.html"), html, "utf8");
await writeFile(
  path.join(outputDir, ".htaccess"),
  [
    "Options -Indexes",
    "DirectoryIndex index.html",
    "<IfModule mod_headers.c>",
    "  <Files \"index.html\">",
    "    Header set Cache-Control \"no-cache, no-store, must-revalidate\"",
    "  </Files>",
    "</IfModule>",
    "",
  ].join("\n"),
  "utf8",
);

const outputHtml = await readFile(path.join(outputDir, "index.html"), "utf8");
console.log(`Sitio estático generado en ${outputDir}`);
console.log(`Ruta pública: ${publicBase}`);
console.log(`index.html: ${outputHtml.length.toLocaleString("es-AR")} caracteres`);
