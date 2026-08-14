import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const dashboardRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const staticRoot = path.join(dashboardRoot, "dist-static");

test("genera una portada completa para GitHub Pages", async () => {
  const html = await readFile(path.join(staticRoot, "index.html"), "utf8");
  assert.match(html, /Multas oficiales/i);
  assert.match(html, /Panorama de los vehículos oficiales/i);
  assert.match(html, /Mapa de riesgo por vehículo/i);
  assert.doesNotMatch(html, /dist\/server|wrangler\.json/i);
  assert.match(html, /Los autos con más multas/i);
  assert.match(html, /La dimensión económica de las multas/i);
  assert.match(html, /Secciones del informe/i);
});

test("incluye todos los recursos locales referenciados por la portada", async () => {
  const html = await readFile(path.join(staticRoot, "index.html"), "utf8");
  const publicBase = html.match(/(?:src|href)=["'](\/[^"']*?\/)_next\//)?.[1] ?? "/";
  const references = [...html.matchAll(/(?:src|href)=["'](\/[^"'#?]+)["']/g)]
    .map((match) => decodeURIComponent(match[1]))
    .filter((value) => !value.startsWith("//"));

  assert.ok(references.length > 0);
  for (const reference of new Set(references)) {
    const localReference = publicBase !== "/" && reference.startsWith(publicBase)
      ? reference.slice(publicBase.length)
      : reference.replace(/^\//, "");
    await access(path.join(staticRoot, localReference));
  }
  await access(path.join(staticRoot, ".nojekyll"));
});
