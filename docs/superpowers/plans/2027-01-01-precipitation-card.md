# Precipitation card: implementation plan

**Goal:** a dashboard card, shipped in the integration, that graphs the precipitation nowcast.
**Spec:** `docs/superpowers/specs/2027-01-01-precipitation-card-design.md`
**Stack:** plain JavaScript custom element with SVG; no build step, no dependencies.

## Review focus
- Forecast is minutes old: drop past points and count from now.
- Missing rates: a gap in the graph, never zero, and never reported as dry.
- Radar down, entity unavailable or entity missing: say so, no flat line.
- Snow or sleet: the headline does not say "Rain".
- User-supplied title: inserted as text, never as HTML.

## Tasks
- [x] 1. Forecast logic in `custom_components/metnowcast/frontend/metnowcast-card.js`:
  `parseForecast(json)`, `upcoming(points, now)`, `headline(points, now, kind)`, `scaleMax(points)`.
  Tests: `tests/card.test.mjs`, run with `node --test tests/card.test.mjs`.
- [x] 2. The `metnowcast-card` element in the same file: graph, axes, tooltip, messages, picker entry, editor form.
- [x] 3. `__init__.py`: `async_setup` serves `/metnowcast/metnowcast-card.js` and loads it in the frontend.
  `manifest.json`: depend on `frontend` and `http`.
- [x] 4. README section and screenshot.
- [x] 5. Verify in a running Home Assistant with a browser: light, dark, dry, rain, radar down, narrow.
