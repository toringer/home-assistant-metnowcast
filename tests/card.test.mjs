import assert from "node:assert/strict";
import { test } from "node:test";

// The card module defines a custom element on import.
globalThis.HTMLElement = class {};
globalThis.customElements = { get: () => undefined, define: () => {} };
globalThis.window = {};
const {
  amount, blocks, headline, intensity, locationName, parseForecast, scaleMax,
  smoothPath, upcoming,
} = await import(
  "../custom_components/metnowcast/frontend/metnowcast-card.js"
);

const MIN = 60000;
const now = Date.parse("2027-01-01T12:00:00Z");
const series = (...rates) =>
  rates.map((rate, i) => ({ time: now + i * 5 * MIN, rate }));
const fill = (n, rate) => Array(n).fill(rate);

test("parseForecast reads rates and keeps missing ones as null", () => {
  const json = JSON.stringify([
    { datetime: "2027-01-01T12:05:00Z" },
    { datetime: "2027-01-01T12:00:00Z", precipitation: 0 },
    { datetime: "2027-01-01T12:10:00Z", precipitation: null },
    { datetime: "nonsense", precipitation: 1 },
  ]);
  assert.deepEqual(parseForecast(json), series(0, null, null));
});

test("parseForecast returns no points for unusable input", () => {
  for (const bad of [undefined, null, "", "{", "{}", {}, "[null]"])
    assert.deepEqual(parseForecast(bad), []);
});

test("upcoming drops past points and interpolates the value now", () => {
  const points = series(0, 2, 4);
  assert.deepEqual(upcoming(points, now + 7.5 * MIN), [
    { time: now + 7.5 * MIN, rate: 3 },
    { time: now + 10 * MIN, rate: 4 },
  ]);
});

test("upcoming does not interpolate across missing data", () => {
  assert.deepEqual(upcoming(series(null, 2), now + MIN), series(null, 2).slice(1));
});

test("upcoming is empty once the whole forecast has passed", () => {
  assert.deepEqual(upcoming(series(1, 1), now + 60 * MIN), []);
});

test("upcoming ends exactly 90 minutes from now", () => {
  const points = upcoming(series(...fill(18, 0), 1, 3, 3), now + 2.5 * MIN);
  assert.deepEqual(points.at(-1), { time: now + 92.5 * MIN, rate: 2 });
  assert.equal(
    headline(upcoming(series(...fill(23, 0)), now + MIN), now + MIN),
    "No precipitation next 90 minutes",
  );
});

test("headline: dry", () => {
  assert.equal(
    headline(series(...fill(19, 0)), now),
    "No precipitation next 90 minutes",
  );
});

test("headline: starts and stops", () => {
  assert.equal(headline(series(0, 0, 0, 1, 0), now), "Rain in 15 min");
  assert.equal(headline(series(1, 1, 1, 1, 0), now), "Stops in 20 min");
  assert.equal(headline(series(...fill(19, 1)), now), "Rain for the next 90 minutes");
});

test("headline: names snow and sleet", () => {
  assert.equal(headline(series(0, 1), now, "snowy"), "Snow in 5 min");
  assert.equal(headline(series(0, 1), now, "snowy-rainy"), "Sleet in 5 min");
});

test("headline: missing data is not reported as dry", () => {
  assert.equal(headline([], now), "No forecast data");
  assert.equal(headline(series(null, null), now), "No forecast data");
  assert.equal(headline(series(0, null, 0), now), "Forecast incomplete");
  assert.equal(headline(series(0, null, 1), now), "Forecast incomplete");
  assert.equal(headline(series(1, null, 0), now), "Forecast incomplete");
});

test("scaleMax keeps a minimum range and grows for heavy rain", () => {
  assert.equal(scaleMax(series(0, 0.3)), 4);
  assert.equal(scaleMax(series(4)), 4);
  assert.equal(scaleMax(series(4.1, null)), 6);
  assert.equal(scaleMax(series(73)), 80);
  assert.equal(scaleMax(series(250)), 300);
});

test("smoothPath passes through every value without overshooting", () => {
  const points = [[0, 50], [3, 90], [10, 50], [20, 90], [30, 0], [40, 0], [50, 20]];
  const path = smoothPath(points);
  const curves = path.split("C").slice(1).map((part) => part.split(/[ ,]/).map(Number));
  assert.ok(path.startsWith("M0,50"));
  assert.equal(curves.length, points.length - 1);
  curves.forEach(([, y1, , y2, x, y], i) => {
    assert.deepEqual([x, y], points[i + 1]);
    const low = Math.min(points[i][1], y);
    const high = Math.max(points[i][1], y);
    for (const control of [y1, y2])
      assert.ok(control >= low - 1e-9 && control <= high + 1e-9);
  });
});

test("smoothPath handles one and two points", () => {
  assert.equal(smoothPath([[1, 2]]), "M1,2");
  assert.ok(!smoothPath([[0, 0], [3, 3]]).includes("NaN"));
});

test("the card is suggested only for this integration's weather entities", () => {
  const [card] = window.customCards;
  const hass = {
    entities: {
      "weather.nowcast": { entity_id: "weather.nowcast", platform: "metnowcast" },
      "weather.other": { entity_id: "weather.other", platform: "met" },
      "sensor.nowcast": { entity_id: "sensor.nowcast", platform: "metnowcast" },
    },
  };
  assert.deepEqual(card.getEntitySuggestion(hass, "weather.nowcast"), {
    config: { type: "custom:metnowcast-card", entity: "weather.nowcast" },
  });
  for (const id of ["weather.other", "sensor.nowcast", "weather.unregistered"])
    assert.equal(card.getEntitySuggestion(hass, id), null);
});

test("headline follows the language of the user", () => {
  const nb = (...rates) => headline(series(...rates), now, "rainy", "nb");
  assert.equal(nb(0, 1), "Regn om 5 min");
  assert.equal(nb(1, 1, 0), "Gir seg om 10 min");
  assert.equal(nb(...fill(19, 1)), "Regn de neste 90 minuttene");
  assert.equal(nb(...fill(19, 0)), "Ingen nedbør neste 90 minutter");
  assert.equal(nb(null), "Ingen varseldata");
  assert.equal(headline(series(0, 1), now, "snowy", "nn"), "Snø om 5 min");
  assert.equal(headline(series(0, 1), now, "rainy", "de"), "Rain in 5 min");
});

test("blocks: one for every five minutes, starting now", () => {
  const result = blocks(series(0, 0, 3, ...fill(16, 0)), now);
  assert.equal(result.length, 18);
  assert.deepEqual(result[2], {
    start: now + 10 * MIN, end: now + 15 * MIN, rate: 3,
  });
  assert.equal(result.filter((block) => block.rate > 0).length, 1);
});

test("blocks: rain that is falling now shows in the first block", () => {
  const at = now + 2 * MIN;
  const result = blocks(upcoming(series(3, ...fill(22, 0)), at), at);
  assert.ok(result[0].rate > 0);
  assert.equal(result[1].rate, 0);
});

test("blocks: missing data is not dry", () => {
  const result = blocks(series(0, null, 0), now);
  assert.deepEqual(result.slice(0, 4).map((block) => block.rate), [0, null, 0, null]);
});

test("amount adds up the rate over the period", () => {
  // 90 minutes of 2 mm/h
  assert.ok(Math.abs(amount(series(...fill(19, 2)), now) - 3) < 1e-9);
  assert.equal(amount(series(...fill(19, 0)), now), 0);
});

test("amount is unknown when part of the period is missing", () => {
  assert.equal(amount(series(1, null, ...fill(17, 1)), now), null);
  assert.equal(amount(series(1, 1, 1), now), null);
  assert.equal(amount([], now), null);
});

test("intensity has a level for none, light, moderate, heavy and very heavy", () => {
  const levels = [0, 0.1, 0.5, 1.9, 2, 4.9, 5, 50].map(intensity);
  assert.deepEqual(levels, [0, 1, 2, 2, 3, 3, 4, 4]);
  assert.equal(intensity(null), null);
});

test("locationName leaves out the name of the integration", () => {
  assert.equal(locationName("Met.no Nowcast: Kongsberg"), "Kongsberg");
  // A name chosen by the user is kept as it is.
  assert.equal(locationName("Cabin: rain"), "Cabin: rain");
  assert.equal(locationName(undefined), undefined);
});
