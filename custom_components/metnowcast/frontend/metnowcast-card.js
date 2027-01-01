/** Met.no Nowcast precipitation card. Plain JavaScript, no build step. */

const CARD_TYPE = "metnowcast-card";
const MINUTE = 60000;
const WINDOW_MINUTES = 90;
const SCALE_STEPS = [4, 6, 10, 20, 30, 40, 60, 80, 100];

const ENGLISH = {
  rain: "Rain",
  sleet: "Sleet",
  snow: "Snow",
  startsIn: (kind, minutes) => `${kind} in ${minutes} min`,
  stopsIn: (minutes) => `Stops in ${minutes} min`,
  wet: (kind, minutes) => `${kind} for the next ${minutes} minutes`,
  dry: (minutes) => `No precipitation next ${minutes} minutes`,
  noData: "No forecast data",
  incomplete: "Forecast incomplete",
  title: "Precipitation",
  noEntity: "No entity selected",
  notFound: "Entity not found",
  unavailable: "Forecast unavailable",
  radar: "Radar unavailable",
  coverage: {},
  now: "Now",
  unit: "mm/h",
  chart: "Precipitation in mm/h. Use the arrow keys to read values.",
  table: "Precipitation forecast",
  missing: "No data",
};

const NORWEGIAN = {
  rain: "Regn",
  sleet: "Sludd",
  snow: "Snø",
  startsIn: (kind, minutes) => `${kind} om ${minutes} min`,
  stopsIn: (minutes) => `Gir seg om ${minutes} min`,
  wet: (kind, minutes) => `${kind} de neste ${minutes} minuttene`,
  dry: (minutes) => `Ingen nedbør neste ${minutes} minutter`,
  noData: "Ingen varseldata",
  incomplete: "Ufullstendig varsel",
  title: "Nedbør",
  noEntity: "Ingen entitet valgt",
  notFound: "Fant ikke entiteten",
  unavailable: "Varselet er utilgjengelig",
  radar: "Radar utilgjengelig",
  coverage: {
    "temporarily unavailable": "midlertidig utilgjengelig",
    "no coverage": "ingen dekning",
  },
  now: "Nå",
  unit: "mm/t",
  chart: "Nedbør i mm/t. Bruk piltastene for å lese verdier.",
  table: "Nedbørsvarsel",
  missing: "Ingen data",
};

function textsFor(language) {
  return /^(nb|nn|no)\b/.test(language) ? NORWEGIAN : ENGLISH;
}

/** Parse the entity's forecast_json into sorted {time, rate} points. */
export function parseForecast(json) {
  let data;
  try {
    data = JSON.parse(json);
  } catch {
    return [];
  }
  if (!Array.isArray(data)) return [];
  return data
    .map((item) => ({
      time: Date.parse(item?.datetime),
      rate: Number.isFinite(item?.precipitation) ? item.precipitation : null,
    }))
    .filter((point) => Number.isFinite(point.time))
    .sort((a, b) => a.time - b.time);
}

/** Limit points to the next 90 minutes, interpolating the value at each edge. */
export function upcoming(points, now) {
  const end = now + WINDOW_MINUTES * MINUTE;
  const inside = points.filter((point) => point.time >= now && point.time <= end);
  return [rateAt(points, now), ...inside, rateAt(points, end)].filter(Boolean);
}

/** Interpolate between two points, or nothing if a side is missing. */
function rateAt(points, time) {
  const next = points.findIndex((point) => point.time >= time);
  const before = points[next - 1];
  const after = points[next];
  if (!before || after.time === time || before.rate === null || after.rate === null)
    return undefined;
  const share = (time - before.time) / (after.time - before.time);
  return { time, rate: before.rate + (after.rate - before.rate) * share };
}

/** Summarise upcoming points. Missing data is never reported as dry. */
export function headline(points, now, condition, language) {
  const texts = textsFor(language);
  const kind = precipitationKind(condition, texts);
  if (!points.some((point) => point.rate !== null)) return texts.noData;
  const wet = points[0].rate > 0;
  const change = points.find((point) => point.rate === null || point.rate > 0 !== wet);
  if (change?.rate === null) return texts.incomplete;
  if (change) {
    const minutes = Math.max(1, Math.round((change.time - now) / MINUTE));
    return wet ? texts.stopsIn(minutes) : texts.startsIn(kind, minutes);
  }
  const last = points[points.length - 1].time;
  const span = Math.max(5, Math.round((last - now) / MINUTE / 5) * 5);
  return wet ? texts.wet(kind, span) : texts.dry(span);
}

/** Top of the value axis. The minimum keeps drizzle looking like drizzle. */
export function scaleMax(points) {
  const max = Math.max(0, ...points.map((point) => point.rate ?? 0));
  return SCALE_STEPS.find((step) => step >= max) ?? Math.ceil(max / 100) * 100;
}

/**
 * SVG path for a rounded curve through [x, y] points (monotone cubic).
 * It never overshoots the values, so it cannot dip below zero or invent peaks.
 */
export function smoothPath(points) {
  const slopes = points
    .slice(1)
    .map(([x, y], i) => (y - points[i][1]) / (x - points[i][0]));
  const tangents = points.map((point, i) => {
    const before = slopes[i - 1] ?? slopes[i];
    const after = slopes[i] ?? slopes[i - 1];
    // Flat at peaks, valleys and the edges of dry periods.
    return before * after > 0 ? (2 * before * after) / (before + after) : 0;
  });
  let path = `M${points[0].join(",")}`;
  for (let i = 1; i < points.length; i++) {
    const [x0, y0] = points[i - 1];
    const [x1, y1] = points[i];
    const third = (x1 - x0) / 3;
    path +=
      `C${x0 + third},${y0 + tangents[i - 1] * third}` +
      ` ${x1 - third},${y1 - tangents[i] * third} ${x1},${y1}`;
  }
  return path;
}

function isNowcastEntity(entity) {
  return entity?.platform === "metnowcast" && entity.entity_id.startsWith("weather.");
}

function precipitationKind(condition, texts) {
  if (condition === "snowy") return texts.snow;
  if (condition === "snowy-rainy") return texts.sleet;
  return texts.rain;
}

const SVG_NS = "http://www.w3.org/2000/svg";

function svgElement(name, attributes, text) {
  const element = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attributes))
    element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

const TEMPLATE = `
<style>
  :host { display: block; height: 100%; --rain: #257de0; }
  :host([dark]) { --rain: #338ced; }
  ha-card { box-sizing: border-box; height: 100%; padding: 16px; }
  .title { color: var(--secondary-text-color); font-size: 14px; line-height: 20px; }
  .demo {
    margin-inline-start: 4px; padding: 1px 6px; border-radius: 4px;
    border: 1px solid currentColor; font-size: 12px;
  }
  .headline {
    display: block; width: 100%; padding: 0; margin: 0 0 8px; border: 0;
    background: none; color: var(--primary-text-color); font: inherit;
    font-size: 20px; line-height: 28px; text-align: start; cursor: pointer;
  }
  .headline:focus-visible, svg:focus-visible {
    outline: 2px solid var(--primary-color); outline-offset: 2px; border-radius: 4px;
  }
  .plot { position: relative; height: 160px; }
  svg { display: block; width: 100%; height: 100%; touch-action: pan-y; }
  text { fill: var(--secondary-text-color); font-size: 12px; }
  .grid { stroke: var(--divider-color); stroke-width: 1; }
  .area { fill: var(--rain); fill-opacity: 0.25; }
  .line { fill: none; stroke: var(--rain); stroke-width: 2; stroke-linejoin: round; }
  .hair { stroke: var(--secondary-text-color); stroke-width: 1; }
  .dot {
    fill: var(--rain); stroke-width: 2;
    stroke: var(--ha-card-background, var(--card-background-color));
  }
  .message {
    display: flex; height: 100%; align-items: center; justify-content: center;
    color: var(--secondary-text-color); text-align: center;
  }
  .tooltip {
    position: absolute; top: 0; padding: 4px 8px; border-radius: 4px;
    background: var(--primary-text-color);
    color: var(--ha-card-background, var(--card-background-color));
    font-size: 12px; line-height: 16px; white-space: nowrap; pointer-events: none;
  }
  .visually-hidden {
    position: absolute; width: 1px; height: 1px; overflow: hidden;
    clip-path: inset(50%); white-space: nowrap;
  }
  [hidden] { display: none !important; }
</style>
<ha-card>
  <div class="title"><span class="name"></span> <span class="demo" hidden>Demo</span></div>
  <button class="headline" type="button"></button>
  <div class="plot">
    <div class="chart"></div>
    <div class="tooltip" role="status" hidden></div>
  </div>
</ha-card>`;

const MARGIN = { top: 22, right: 12, bottom: 22, left: 34 };

class MetnowcastCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML = TEMPLATE;
    this._title = this.shadowRoot.querySelector(".name");
    this._demo = this.shadowRoot.querySelector(".demo");
    this._headline = this.shadowRoot.querySelector(".headline");
    this._plot = this.shadowRoot.querySelector(".plot");
    this._chart = this.shadowRoot.querySelector(".chart");
    this._chart.style.height = "100%";
    this._tooltip = this.shadowRoot.querySelector(".tooltip");
    this._headline.addEventListener("click", () => this._openEntity());
    this._resizeObserver = new ResizeObserver(() => {
      if (this._plot.clientWidth !== this._width) this._render();
    });
  }

  static getConfigForm() {
    return {
      schema: [
        {
          name: "entity",
          required: true,
          selector: {
            entity: { filter: { domain: "weather", integration: "metnowcast" } },
          },
        },
        { name: "title", selector: { text: {} } },
      ],
    };
  }

  static getStubConfig(hass) {
    const entry = Object.values(hass.entities ?? {}).find(isNowcastEntity);
    return { entity: entry?.entity_id ?? "" };
  }

  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    const previous = this._hass;
    this._hass = hass;
    const entity = this._config?.entity;
    if (
      !previous ||
      previous.states[entity] !== hass.states[entity] ||
      previous.themes !== hass.themes ||
      previous.locale !== hass.locale
    )
      this._render();
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  connectedCallback() {
    this._resizeObserver.observe(this._plot);
    // Time moves on between forecast updates.
    this._timer = setInterval(() => {
      if (this._tooltip.hidden) this._render();
    }, MINUTE);
    this._render();
  }

  disconnectedCallback() {
    this._resizeObserver.disconnect();
    clearInterval(this._timer);
    clearTimeout(this._hideTimer);
  }

  get _language() {
    return this._hass.locale?.language ?? this._hass.language;
  }

  get _texts() {
    return textsFor(this._language);
  }

  _openEntity() {
    if (!this._hass?.states[this._config.entity]) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        bubbles: true,
        composed: true,
        detail: { entityId: this._config.entity },
      }),
    );
  }

  _render() {
    if (!this._config || !this._hass || !this.isConnected) return;
    this._width = this._plot.clientWidth;
    this._tooltip.hidden = true;
    this.toggleAttribute("dark", Boolean(this._hass.themes?.darkMode));

    const texts = this._texts;
    const { entity, title } = this._config;
    const state = this._hass.states[entity];
    this._title.textContent =
      title || state?.attributes.friendly_name || texts.title;
    this._demo.hidden = (state?.attributes.demo_data ?? "off") === "off";

    if (!entity) return this._showMessage(texts.noEntity);
    if (!state) return this._showMessage(texts.notFound, entity);
    if (state.state === "unavailable") return this._showMessage(texts.unavailable);
    if (!state.attributes.radar_online) {
      const coverage = state.attributes.radar_coverage;
      return this._showMessage(
        texts.radar,
        coverage && `Met.no: ${texts.coverage[coverage] ?? coverage}`,
      );
    }

    const now = Date.now();
    const points = upcoming(parseForecast(state.attributes.forecast_json), now);
    const summary = headline(points, now, state.state, this._language);
    if (!points.some((point) => point.rate !== null)) return this._showMessage(summary);
    this._headline.textContent = summary;
    if (this._width > 0) this._drawChart(points, now, summary);
  }

  _showMessage(summary, detail = "") {
    this._headline.textContent = summary;
    const message = document.createElement("div");
    message.className = "message";
    message.textContent = detail;
    this._chart.replaceChildren(message);
  }

  _drawChart(points, now, summary) {
    const width = this._width;
    const height = this._plot.clientHeight;
    const right = width - MARGIN.right;
    const bottom = height - MARGIN.bottom;
    const end = now + WINDOW_MINUTES * MINUTE;
    const max = scaleMax(points);
    const x = (time) =>
      MARGIN.left + ((time - now) / (end - now)) * (right - MARGIN.left);
    const y = (rate) => bottom - (rate / max) * (bottom - MARGIN.top);

    const svg = svgElement("svg", {
      viewBox: `0 0 ${width} ${height}`,
      role: "img",
      tabindex: "0",
      "aria-label": `${summary}. ${this._texts.chart}`,
    });

    for (const value of [0, max / 2, max]) {
      svg.append(
        svgElement("line", {
          class: "grid", x1: MARGIN.left, x2: right, y1: y(value), y2: y(value),
        }),
        svgElement(
          "text",
          { x: MARGIN.left - 8, y: y(value) + 4, "text-anchor": "end" },
          value,
        ),
      );
    }
    svg.append(
      svgElement("text", { x: MARGIN.left, y: MARGIN.top - 8 }, this._texts.unit),
    );
    // A narrow card only has room for the first and last label.
    const labelStep = width < 270 ? WINDOW_MINUTES : 30;
    for (let minutes = 0; minutes <= WINDOW_MINUTES; minutes += labelStep) {
      const position = x(now + minutes * MINUTE);
      const anchor =
        minutes === 0 ? "start" : right - position < 20 ? "end" : "middle";
      svg.append(
        svgElement(
          "text",
          { x: position, y: height - 4, "text-anchor": anchor },
          minutes === 0 ? this._texts.now : `+${minutes} min`,
        ),
      );
    }

    // Missing values split the series, leaving a visible gap.
    const segments = [[]];
    for (const point of points) {
      if (point.rate === null) segments.push([]);
      else segments[segments.length - 1].push(point);
    }
    for (const segment of segments.filter((item) => item.length)) {
      const line = smoothPath(segment.map((p) => [x(p.time), y(p.rate)]));
      const first = x(segment[0].time);
      const last = x(segment[segment.length - 1].time);
      svg.append(
        svgElement("path", {
          class: "area", d: `${line} L${last},${bottom} L${first},${bottom} Z`,
        }),
        svgElement("path", { class: "line", d: line }),
      );
    }

    const hair = svgElement("line", { class: "hair", y1: MARGIN.top, y2: bottom });
    const dot = svgElement("circle", { class: "dot", r: 5 });
    const marker = svgElement("g", { visibility: "hidden" });
    marker.append(hair, dot);
    svg.append(marker);

    const known = points.filter((point) => point.rate !== null);
    let selected = -1;
    const hide = () => {
      selected = -1;
      marker.setAttribute("visibility", "hidden");
      this._tooltip.hidden = true;
    };
    const select = (index) => {
      clearTimeout(this._hideTimer);
      selected = index;
      const point = known[index];
      const position = x(point.time);
      hair.setAttribute("x1", position);
      hair.setAttribute("x2", position);
      dot.setAttribute("cx", position);
      dot.setAttribute("cy", y(point.rate));
      marker.setAttribute("visibility", "visible");
      this._tooltip.textContent = `${this._formatTime(point.time)} · ${this._formatRate(point.rate)}`;
      this._tooltip.hidden = false;
      const tooltipWidth = this._tooltip.offsetWidth;
      const left =
        position + 10 + tooltipWidth > width ? position - 10 - tooltipWidth : position + 10;
      this._tooltip.style.left = `${Math.max(0, left)}px`;
    };
    const selectNearest = (event) => {
      const pointer = event.clientX - svg.getBoundingClientRect().left;
      const distance = (point) => Math.abs(x(point.time) - pointer);
      select(
        known.reduce((best, p, i) => (distance(p) < distance(known[best]) ? i : best), 0),
      );
    };
    svg.addEventListener("pointermove", selectNearest);
    svg.addEventListener("pointerdown", selectNearest);
    svg.addEventListener("pointerleave", (event) => {
      if (event.pointerType === "mouse") hide();
      // Leave a tapped value readable after the finger lifts.
      else this._hideTimer = setTimeout(hide, 3000);
    });
    svg.addEventListener("blur", hide);
    svg.addEventListener("keydown", (event) => {
      if (event.key === "Escape") return hide();
      const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      if (!step) return;
      event.preventDefault();
      select(Math.min(known.length - 1, Math.max(0, selected + step)));
    });

    this._chart.replaceChildren(svg, this._table(points));
  }

  /** The same values for screen readers. */
  _table(points) {
    const wrapper = document.createElement("div");
    wrapper.className = "visually-hidden";
    const table = document.createElement("table");
    table.createCaption().textContent = this._texts.table;
    for (const point of points) {
      const row = table.insertRow();
      row.insertCell().textContent = this._formatTime(point.time);
      row.insertCell().textContent =
        point.rate === null ? this._texts.missing : this._formatRate(point.rate);
    }
    wrapper.append(table);
    return wrapper;
  }

  _formatRate(rate) {
    const language = this._hass.locale?.language;
    const value = rate.toLocaleString(language, { maximumFractionDigits: 1 });
    return `${value} ${this._texts.unit}`;
  }

  _formatTime(time) {
    const { language, time_format: format, time_zone: zone } = this._hass.locale ?? {};
    const options = { hour: "2-digit", minute: "2-digit" };
    if (format === "12") options.hour12 = true;
    if (format === "24") options.hourCycle = "h23";
    if (zone === "server") options.timeZone = this._hass.config.time_zone;
    return new Date(time).toLocaleTimeString(
      format === "system" ? undefined : language,
      options,
    );
  }
}

if (!customElements.get(CARD_TYPE)) {
  customElements.define(CARD_TYPE, MetnowcastCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD_TYPE,
    name: "Met.no Nowcast precipitation",
    description: "Graph of precipitation for the next 90 minutes.",
    preview: true,
    documentationURL: "https://github.com/toringer/home-assistant-metnowcast",
    // Lists the card under "By entity" when adding to a dashboard.
    getEntitySuggestion: (hass, entityId) =>
      isNowcastEntity(hass.entities?.[entityId])
        ? { config: { type: `custom:${CARD_TYPE}`, entity: entityId } }
        : null,
  });
}
