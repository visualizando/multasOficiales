import assert from "node:assert/strict";
import { access, readFile, readdir } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const dashboardRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const staticRoot = path.join(dashboardRoot, "dist-static");

test("genera una portada completa para GitHub Pages", async () => {
  const html = await readFile(path.join(staticRoot, "index.html"), "utf8");
  assert.match(html, /Multas oficiales/i);
  const events = JSON.parse(await readFile(path.join(staticRoot,"actas/eventos.json"),"utf8"));
  assert.equal(events.length,49648);
  const red = new Map();
  for(const [plate,year,flags,date] of events) if(year>=2024 && flags.includes("R")){
    if(!red.has(plate)) red.set(plate,new Set());
    red.get(plate).add(date);
  }
  assert.equal([...red.values()].filter(days=>days.size>1).length,49);
  assert.match(html, /Secciones del informe/i);
});

test("incluye todos los recursos locales referenciados por la portada", async () => {
  const html = await readFile(path.join(staticRoot, "index.html"), "utf8");
  const publicBase = html.match(/(?:src|href)=["'](\/[^"']*?\/)_next\//)?.[1] ?? "/";
  const references = [...html.matchAll(/(?:src|href)=["'](\/[^"'#?]+)["']/g)]
    .map((match) => decodeURIComponent(match[1]))
    .filter((value) => !value.startsWith("//"));

  assert.ok(references.length > 0);
  const chunks = path.join(staticRoot, "_next/static/chunks");
  for (const file of await readdir(chunks)) {
    if (!file.endsWith(".js")) continue;
    const js = await readFile(path.join(chunks, file), "utf8");
    for (const [, dep] of js.matchAll(/"([^"]*?_next\/static\/[^"]+\.(?:js|css))"/g)) {
      assert.ok(("/" + dep).startsWith(publicBase), dep);
      await access(path.join(staticRoot, dep.slice(publicBase.length - 1)));
    }
  }
  for (const reference of new Set(references)) {
    const localReference = publicBase !== "/" && reference.startsWith(publicBase)
      ? reference.slice(publicBase.length)
      : reference.replace(/^\//, "");
    await access(path.join(staticRoot, localReference));
  }
  await access(path.join(staticRoot, ".nojekyll"));
});
