import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const dashboardRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const staticRoot = path.join(dashboardRoot, "dist-static");

test("genera una portada estática completa", async () => {
  const html = await readFile(path.join(staticRoot, "index.html"), "utf8");
  assert.match(html, /Multas oficiales/i);
  assert.match(html, /Panorama de los vehículos oficiales/i);
  assert.match(html, /Mapa de riesgo por vehículo/i);
  assert.doesNotMatch(html, /dist\/server|wrangler\.json/i);
  assert.match(html, /(?:src|href)=["']\/multas\//);
  assert.doesNotMatch(html, /(?:src|href)=["']\/(?:_next|favicon|og)/);
  assert.doesNotMatch(html.replaceAll("/multas/_next/", ""), /\/_next\//);
});

test("incluye todos los recursos locales referenciados por la portada", async () => {
  const html = await readFile(path.join(staticRoot, "index.html"), "utf8");
  const references = [...html.matchAll(/(?:src|href)=["'](\/[^"'#?]+)["']/g)]
    .map((match) => decodeURIComponent(match[1]))
    .filter((value) => !value.startsWith("//"));

  assert.ok(references.length > 0);
  for (const reference of new Set(references)) {
    const localReference = reference.startsWith("/multas/")
      ? reference.slice("/multas/".length)
      : reference.replace(/^\//, "");
    await access(path.join(staticRoot, localReference));
  }
  await access(path.join(staticRoot, ".htaccess"));
  const htaccess = await readFile(path.join(staticRoot, ".htaccess"), "utf8");
  assert.match(htaccess, /Cache-Control.*no-cache/i);
});
