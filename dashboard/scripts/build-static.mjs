import { cp, lstat, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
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
  // Vite prepends "/" to entries in its lazy preload dependency lists.
  const chunks = path.join(outputDir, "_next/static/chunks");
  for (const name of await readdir(chunks)) {
    if (!name.endsWith(".js")) continue;
    const file = path.join(chunks, name);
    const js = await readFile(file, "utf8");
    const fixed = js.replaceAll('"_next/static/', '"' + publicBase.slice(1) + '_next/static/');
    if (fixed !== js) await writeFile(file, fixed);
  }
  html = html.replaceAll(/(?<![\w/])\/(favicon\.svg|og\.png)/g, publicBase + "$1");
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
await writeFile(path.join(outputDir, ".nojekyll"), "", "utf8");

const outputHtml = await readFile(path.join(outputDir, "index.html"), "utf8");
console.log(`Sitio para GitHub Pages generado en ${outputDir}`);
console.log(`Ruta pública: ${publicBase}`);
console.log(`index.html: ${outputHtml.length.toLocaleString("es-AR")} caracteres`);
