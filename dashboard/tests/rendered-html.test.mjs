import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

async function render() {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);
  return worker.fetch(new Request("http://localhost/", { headers: { accept: "text/html" } }), {
    ASSETS: { fetch: async () => new Response("Not found", { status: 404 }) },
  }, { waitUntil() {}, passThroughOnException() {} });
}

test("renderiza el explorador de multas", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);
  const html = await response.text();
  assert.match(html, /Multas oficiales — informe preliminar/i);
  assert.match(html, /¿Qué cuentan las multas de los vehículos oficiales\?/i);
  assert.match(html, /49\.648/);
  assert.match(html, /Mapa de riesgo por vehículo/i);
  assert.match(html, /La dimensión económica de las multas/i);
  assert.match(html, /Más multas, más monto/i);
  assert.match(html, /Los vehículos con actas por más de 140 km\/h/i);
  assert.match(html, /Vehículos oficiales que cruzaron con luz roja/i);
  assert.match(html, /Qué días concentran más actas/i);
  assert.match(html, /No es posible analizar horarios/i);
  assert.match(html, /Vehículos porteños, infracciones bonaerenses/i);
  assert.match(html, /Jurisdicción identificable más distante/i);
  assert.doesNotMatch(html, /Your site is taking shape|Building your site/i);
});

test("el export agregado conserva las invariantes principales", async () => {
  const payload = JSON.parse(await readFile(new URL("../app/data/dashboard-data.json", import.meta.url), "utf8"));
  const primaryTotal = payload.primaryGroups.reduce((sum, item) => sum + item.acts, 0);
  const vehicleTotal = payload.vehicles.reduce((sum, item) => sum + item.acts, 0);
  assert.equal(primaryTotal, payload.kpis.currentCabaActs);
  assert.equal(vehicleTotal, payload.kpis.currentCabaActs);
  assert.equal(new Set(payload.vehicles.map((item) => item.plate)).size, payload.vehicles.length);
  assert.ok(payload.vehicles.every((item) => item.riskShare >= 0 && item.riskShare <= 100));
  assert.ok(payload.vehicles.every((item) => item.newActs <= item.acts));
  assert.ok(payload.vehicles.every((item) => item.make && item.model && item.ministry));
  assert.ok(payload.ministries.every((item) => item.fullName && item.authority?.name && item.authority?.role));
  assert.equal(payload.fleetByMinistry.reduce((sum, item) => sum + item.vehicles, 0), payload.kpis.fleetVehicles);
  assert.equal(payload.fleetAgeOverall.vehicles, payload.kpis.fleetVehicles);
  assert.ok(payload.fleetAgeOverall.mean > 0);
  assert.ok(payload.fleetAgeByMinistry.every((item) => item.q1 <= item.median && item.median <= item.q3));
  assert.ok(payload.fleetAgeByMinistry.flatMap((item) => item.outliers).every((item) => item.plate && item.make && item.model));
  assert.ok(payload.findings.length >= 8);
  assert.ok(payload.findings.every((item) => item.title && item.number !== null && item.data && item.finding));
  assert.equal(payload.weekdays.length, 7);
  assert.equal(payload.weekdays.reduce((sum, item) => sum + item.acts, 0), payload.kpis.currentCabaActs);
  assert.equal(payload.temporalSummary.weekendActs, payload.weekdays.filter((item) => item.sortOrder >= 6).reduce((sum, item) => sum + item.acts, 0));
  assert.equal(payload.temporalSummary.hourIsReliable, false);
  assert.equal(payload.temporalSummary.reportedTimes.length, 1);
  assert.ok(payload.weekendByMinistry.every((item) => item.weekendShare >= 0 && item.weekendShare <= 100));
  assert.ok(payload.repeatedDaySummary.vehicles > 0);
  assert.ok(payload.repeatedVehicleDays.every((item) => item.acts > 1 && item.plate && item.ministryFullName));
  assert.equal(payload.speedTiers.reduce((sum, item) => sum + item.acts, 0), payload.speedSummary.acts);
  assert.equal(payload.speedTiers.filter((item) => item.severe).reduce((sum, item) => sum + item.acts, 0), payload.speedSummary.severeActs);
  assert.equal(payload.speedSummary.over140Acts, payload.over140Vehicles.reduce((sum, item) => sum + item.acts, 0));
  assert.equal(payload.speedSummary.over140Vehicles, payload.over140Vehicles.length);
  assert.ok(payload.over140Vehicles.every((item) => item.plate && item.make && item.model && item.ministryFullName && item.dates.length === item.acts));
  assert.equal(payload.redLightMinistries.reduce((sum, item) => sum + item.acts, 0), payload.redLightSummary.acts);
  assert.ok(payload.redLightSummary.repeatActs > payload.redLightSummary.repeatVehicles);
  assert.ok(payload.redLightSummary.repeatShare > 0 && payload.redLightSummary.repeatShare <= 100);
  assert.ok(payload.redLightVehicles.every((item) => item.plate && item.make && item.model && item.ministryFullName && item.dates.length === item.acts));
  assert.ok(payload.redLightVehicles.every((item, index, values) => index === 0 || values[index - 1].acts >= item.acts));
  assert.equal(payload.amountByMinistry.reduce((sum, item) => sum + item.acts, 0), payload.amountSummary.acts);
  assert.equal(payload.amountByMinistry.reduce((sum, item) => sum + item.actsWithAmount, 0), payload.amountSummary.actsWithAmount);
  assert.equal(payload.amountByGroup.reduce((sum, item) => sum + item.acts, 0), payload.amountSummary.acts);
  assert.ok(Math.abs(payload.amountByMinistry.reduce((sum, item) => sum + item.amount, 0) - payload.amountSummary.amount) < 0.1);
  assert.ok(Math.abs(payload.amountByGroup.reduce((sum, item) => sum + item.amount, 0) - payload.amountSummary.amount) < 0.1);
  assert.ok(payload.amountSummary.amount > 0 && payload.amountSummary.coverageShare > 0 && payload.amountSummary.coverageShare <= 100);
  assert.equal(payload.outsideSummary.acts, payload.kpis.currentOutsideActs);
  assert.equal(payload.outsideJurisdictions.reduce((sum, item) => sum + item.acts, 0), payload.kpis.currentOutsideActs);
  assert.equal(payload.outsideGroups.reduce((sum, item) => sum + item.acts, 0), payload.kpis.currentOutsideActs);
  assert.equal(payload.outsideMinistries.reduce((sum, item) => sum + item.acts, 0), payload.kpis.currentOutsideActs);
  assert.equal(payload.outsideSummary.farthestJurisdiction.name, "Berisso");
  assert.ok(payload.outsideSummary.farthestJurisdiction.distanceKm > 60);
  assert.ok(payload.outsideVehicles.every((item) => item.plate && item.make && item.model && item.ministryFullName));
});
