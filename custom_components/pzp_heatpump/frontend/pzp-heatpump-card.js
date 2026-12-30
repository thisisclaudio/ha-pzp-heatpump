/* PZP / Kermi heat pump card.
 *
 * Entities are found through the entity registry (platform + translation key), so the
 * card needs no entity IDs and survives renames. Parts without entity are not drawn.
 */
const PLATFORM = "pzp_heatpump";
const NARROW = 720; // px card width below which the two halves are stacked

const TEXT = {
  en: {
    ground: "Ground", heatpump: "Heat pump", dhw: "Hot water", buffer: "Buffer",
    circuit: "Heating", circuit1: "Circuit 1", circuit2: "Circuit 2", target: "Target", heater: "Heater",
    evaporator: "Evaporator", condenser: "Condenser", expansion: "Expansion valve",
    to_dhw: "→ Hot water", to_buffer: "→ Buffer", mixer: "Mixer", opening: "opening",
    closing: "closing", holding: "holding", outdoor: "Outdoor", override: "Override",
    running: "Pump running", stopped: "Pump off", missing: "No PZP / Kermi heat pump found. Add the integration first.",
    offline: "Heat pump not reachable", fault: "Fault reported by the heat pump",
    service: "Heat pump shows a service warning", lower: "lower", higher: "higher",
    busy: "Transferring …", self: "Heat pump controls", ha: "Home Assistant controls",
  },
  de: {
    ground: "Erdreich", heatpump: "Wärmepumpe", dhw: "Warmwasser", buffer: "Puffer",
    circuit: "Heizkreis", circuit1: "Heizkreis 1", circuit2: "Heizkreis 2", target: "Soll", heater: "E-Stab",
    evaporator: "Verdampfer", condenser: "Verflüssiger", expansion: "Expansionsventil",
    to_dhw: "→ Warmwasser", to_buffer: "→ Puffer", mixer: "Mischer", opening: "öffnet",
    closing: "schließt", holding: "hält", outdoor: "Außen", override: "Übersteuern",
    running: "Pumpe läuft", stopped: "Pumpe aus", missing: "Keine PZP-/Kermi-Wärmepumpe gefunden. Zuerst die Integration hinzufügen.",
    offline: "Wärmepumpe nicht erreichbar", fault: "Die Wärmepumpe meldet eine Störung",
    service: "Die Wärmepumpe zeigt eine Service-Warnung", lower: "niedriger", higher: "höher",
    busy: "Wird übertragen …", self: "Wärmepumpe regelt", ha: "Home Assistant regelt",
  },
};

const STOPS = [[0, [58, 110, 200]], [15, [52, 152, 190]], [28, [226, 170, 60]], [40, [228, 116, 48]], [55, [204, 52, 48]]];
function temperatureColor(t) {
  if (t === null) return "var(--disabled-text-color, #9e9e9e)";
  if (t <= STOPS[0][0]) return `rgb(${STOPS[0][1]})`;
  for (let i = 1; i < STOPS.length; i++) {
    const [hi, b] = STOPS[i];
    const [lo, a] = STOPS[i - 1];
    if (t <= hi) return `rgb(${a.map((v, k) => Math.round(v + ((b[k] - v) * (t - lo)) / (hi - lo)))})`;
  }
  return `rgb(${STOPS[STOPS.length - 1][1]})`;
}

/* ---- static drawing ------------------------------------------------------------- */

const pipe = (id, d) => `
  <path class="casing" d="${d}"/><path class="pipe" id="${id}" d="${d}"/>
  <path class="flow" id="${id}-flow" d="${d}"/>`;
const label = (id, x, y, anchor = "middle", cls = "value") =>
  `<text id="${id}" class="${cls}" x="${x}" y="${y}" text-anchor="${anchor}"></text>`;
const pump = (id, x, y, turn = 0) => `
  <g id="${id}" class="pump" transform="translate(${x} ${y}) rotate(${turn})">
    <circle r="19"/><circle class="ring" r="19"/><path d="M-9 -11 L13 0 L-9 11 Z"/></g>`;
/* Small shapes that drift while their part is active; [x, y, delay in s] each. */
const drift = (id, cls, items, shape) => `<g id="${id}" class="drift ${cls}">${items.map(([x, y, delay]) =>
  `<g transform="translate(${x} ${y})"><g class="mote" style="animation-delay:-${delay}s">${shape}</g></g>`).join("")}</g>`;
const zone = (id, inner) => `<g id="${id}" class="tap" tabindex="0" role="button">${inner}</g>`;

function groundAndHeatPump(t) {
  return `
  <rect x="20" y="200" width="250" height="340" rx="14" fill="url(#soil)"/>
  <path d="M20 214 a14 14 0 0 1 14 -14 H256 a14 14 0 0 1 14 14 Z" class="grass"/>
  <g class="stones"><ellipse cx="215" cy="395" rx="16" ry="8"/><ellipse cx="55" cy="440" rx="11" ry="6"/>
    <ellipse cx="228" cy="480" rx="22" ry="10"/><ellipse cx="190" cy="520" rx="10" ry="5"/></g>
  ${drift("ground-left", "right", [[36, 300, 0], [36, 372, 1.3], [36, 446, 0.6]], '<path d="M0 -6 L7 0 L0 6"/>')}
  ${drift("ground-right", "left", [[204, 402, 0.9], [204, 452, 0.2]], '<path d="M0 -6 L-7 0 L0 6"/>')}
  <text class="name onsoil" x="255" y="525" text-anchor="end">${t.ground}</text>
  <rect class="unit" x="340" y="130" width="260" height="320" rx="18"/>
  <text class="name" x="470" y="122" text-anchor="middle">${t.heatpump}</text>
  ${pipe("brine-in", "M120 505 Q95 505 95 480 V250 H365")}
  ${pipe("brine-out", "M365 330 H145 V480 Q145 505 120 505")}
  ${pump("brine-pump", 300, 330, 180)}
  ${pipe("gas", "M380 220 V175 H560 V220")}
  ${pipe("liquid", "M560 360 V405 H380 V360")}
  <rect class="exchanger" x="362" y="218" width="36" height="144" rx="6"/>
  <path class="zigzag" d="M380 226 l-10 12 l20 16 l-20 16 l20 16 l-20 16 l20 16 l-20 16 l10 14"/>
  <rect class="exchanger" x="542" y="218" width="36" height="144" rx="6"/>
  <path class="zigzag" d="M560 226 l-10 12 l20 16 l-20 16 l20 16 l-20 16 l20 16 l-20 16 l10 14"/>
  <text class="small" x="404" y="230">${t.evaporator}</text>
  <text class="small" x="536" y="380" text-anchor="end">${t.condenser}</text>
  ${zone("compressor", `<circle class="pulse" cx="470" cy="175" r="31"/><circle class="body" cx="470" cy="175" r="31"/>
    <g transform="translate(470 175)"><g class="spin"><path class="blade" d="M0 0 C4 -12 16 -18 20 -8 C14 -8 8 -6 0 0 C12 4 18 16 8 20 C8 14 6 8 0 0 C-4 12 -16 18 -20 8 C-14 8 -8 6 0 0 C-12 -4 -18 -16 -8 -20 C-8 -14 -6 -8 0 0Z"/></g></g>`)}
  <path class="expansion" d="M456 393 L484 417 V393 L456 417 Z"/>
  <text class="small" x="470" y="438" text-anchor="middle">${t.expansion}</text>
  <foreignObject x="402" y="248" width="136" height="70"><div class="state" id="state"></div></foreignObject>
  <g id="heater" class="heater"><rect x="425" y="322" width="90" height="26" rx="13"/>
    <text class="small" x="470" y="340" text-anchor="middle">${t.heater}</text></g>
  ${zone("t-brine-in", label("v-brine-in", 200, 240, "middle", "value onsoil"))}
  ${zone("t-brine-out", label("v-brine-out", 212, 360, "middle", "value onsoil"))}`;
}

function tank(id, x, y, height, name) {
  return zone(`t-${id}`, `
    <rect id="${id}-body" x="${x}" y="${y}" width="110" height="${height}" rx="26" fill="url(#g-${id})" class="tank"/>
    ${drift(`${id}-heat`, "up", [[20, 0, 0], [40, 0, 1.4], [58, 0, 0.7], [76, 0, 2.1], [92, 0, 0.3]].map(([dx, , d]) => [x + dx, y + height - 14, d]), '<circle r="4"/>')}
    <text class="name ontank" x="${x + 55}" y="${y + 32}" text-anchor="middle">${name}</text>
    ${label(`v-${id}`, x + 55, y + height / 2 + 12, "middle", "big ontank")}
    ${label(`s-${id}`, x + 55, y + height / 2 + 38, "middle", "small ontank")}`);
}

const floorPath = (id, d) => `<path class="floor" id="${id}" d="${d}"/><path class="flow thin" id="${id}-flow" d="${d}"/>`;
const floor = (id, y) =>
  floorPath(id, `M1098 ${y} H1176 V${y + 16} H1104 V${y + 32} H1176 V${y + 48} H1098`);

function hydraulics(t, has) {
  const second = has.circuit2 ? `
    ${pipe("c2-flow", "M940 320 V238 H1098")}
    ${pipe("c2-return", "M1098 286 H1072 V490")}
    ${floor("c2-floor", 238)}
    ${zone("t-circuit2", `${pump("c2-pump", 1010, 238)}<text class="small" x="1140" y="226" text-anchor="middle">${t.circuit2}</text>`)}` : "";
  // The mixer is drawn only if the controller has one.
  const mixer = has.mixer ? `
    ${pipe("bypass", "M985 490 V320")}
    ${zone("t-mixer", `<g id="mixer" class="valve" transform="translate(985 320)"><circle r="25"/>
      <path class="on" d="M0 0 L-17 -9 V9 Z"/><path class="on" d="M0 0 L17 -9 V9 Z"/><path class="on" d="M0 0 L-9 17 H9 Z"/></g>
      <path id="mixer-arrow" class="arrow" d="M971 283 A 38 38 0 0 1 1003 285 m-10 -7 l10 7 l-10 6"/>
      <text class="small strong" x="975" y="430" text-anchor="end">${t.mixer}</text>
      ${label("mixer-state", 975, 450, "end", "small")}`)}` : "";
  return `
  ${pipe("tank-return", "M800 490 H745")}
  ${pipe("dhw-return", "M800 200 H745 V490")}
  ${pipe("to-dhw", "M690 250 V90 H800")}
  ${pipe("to-buffer", "M690 250 V340 H800")}
  ${zone("t-valve", `<g id="valve" class="valve" transform="translate(690 250)"><circle r="25"/>
    <path id="way-in" class="on" d="M0 0 L-17 -9 V9 Z"/><path id="way-dhw" d="M0 0 L-9 -17 H9 Z"/>
    <path id="way-buffer" d="M0 0 L-9 17 H9 Z"/></g>
    ${label("valve-state", 757, 265, "start", "small strong")}`)}
  <path class="house" d="M1070 ${has.circuit2 ? 196 : 296} L1137 ${has.circuit2 ? 150 : 250} L1204 ${has.circuit2 ? 196 : 296}
    M1084 ${has.circuit2 ? 190 : 290} V520 H1190 V${has.circuit2 ? 190 : 290}"/>
  ${pipe("c1-return", "M1098 490 H910")}
  ${second}
  ${pipe("c1-hot", has.mixer ? "M910 320 H985" : "M910 320 H1000")}
  ${pipe("c1-flow", (has.mixer ? "M985 320" : "M1000 320") + " H1060 V400 H1098")}
  ${mixer}
  ${floorPath("c1-floor", "M1098 400 H1176 V418 H1104 V436 H1176 V454 H1104 V472 H1176 V490 H1098")}
  ${drift("c1-heat", "warmth", [[1116, 393, 0], [1140, 393, 0.9], [1164, 393, 1.8]], '<path d="M0 0 q-5 -5 0 -10 q5 -5 0 -10"/>')}
  ${zone("t-circuit1", `${pump("c1-pump", 1036, 320)}<text class="small" x="1140" y="508" text-anchor="middle">${has.circuit2 ? t.circuit1 : t.circuit}</text>`)}
  ${zone("t-c1", `${label("v-c1", 1137, has.circuit2 ? 355 : 340)}${label("s-c1", 1137, has.circuit2 ? 375 : 360, "middle", "small")}`)}
  ${tank("dhw", 800, 40, 190, t.dhw)}
  ${tank("buffer", 800, 290, 230, t.buffer)}`;
}

function drawing(narrow, has, t) {
  const a = narrow ? "translate(0 -110)" : "translate(0 0)";
  const b = narrow ? "translate(-620 460)" : "translate(0 0)";
  const link = narrow
    ? pipe("supply", "M578 140 H612 V478 H40 V710 H70") + pipe("return", "M125 950 H15 V455 H590 V230 H578") + pump("hp-pump", 300, 455)
    : pipe("supply", "M578 250 H690") + pipe("return", "M745 490 H640 V330 H578") + pump("hp-pump", 640, 415, -90);
  const flowLabel = narrow ? label("v-flow", 480, 502) : label("v-flow", 632, 238);
  const returnLabel = narrow ? label("v-return", 480, 445) : label("v-return", 628, 320, "middle");
  return `
  <svg viewBox="${narrow ? "0 -14 620 1014" : "0 0 1215 560"}" class="${narrow ? "narrow" : ""}">
    <defs>
      <linearGradient id="soil" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7a5a3c"/><stop offset="1" stop-color="#43301f"/></linearGradient>
      ${["dhw", "buffer"].map((k) => `<linearGradient id="g-${k}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" id="g-${k}-0"/><stop offset="1" id="g-${k}-1"/></linearGradient>`).join("")}
    </defs>
    ${link}
    <g transform="${a}">${groundAndHeatPump(t)}</g>
    <g transform="${b}">${hydraulics(t, has)}</g>
    ${zone("t-flow", flowLabel)}${zone("t-return", returnLabel)}
  </svg>`;
}

const STYLE = `
  :host { display: block; }
  ha-card { padding: 12px 16px 16px; container-type: inline-size; overflow: hidden; }
  header { display: flex; flex-wrap: wrap; gap: 4px 16px; align-items: baseline; margin-bottom: 4px; }
  h2 { font-size: 1.25rem; font-weight: 500; margin: 0; flex: 1 1 auto; }
  .outdoor { color: var(--secondary-text-color); font-variant-numeric: tabular-nums; cursor: pointer; }
  .notice { margin: 6px 0; padding: 8px 12px; border-radius: 8px; background: color-mix(in srgb, var(--warning-color, #ffa600) 18%, transparent); }
  .notice.error { background: color-mix(in srgb, var(--error-color, #db4437) 18%, transparent); }
  .notice:empty { display: none; }
  svg { display: block; width: 100%; height: auto; max-height: 78vh; }
  svg.narrow { max-height: none; }
  .offline svg { opacity: .45; }
  text { fill: var(--primary-text-color); font-family: inherit; }
  .value { font-size: 19px; font-weight: 600; font-variant-numeric: tabular-nums; paint-order: stroke; stroke: var(--ha-card-background, var(--card-background-color, #fff)); stroke-width: 5px; stroke-linejoin: round; }
  .big { font-size: 27px; font-weight: 700; font-variant-numeric: tabular-nums; }
  .name { font-size: 17px; font-weight: 500; }
  .small { font-size: 14px; fill: var(--secondary-text-color); }
  .strong { font-weight: 600; fill: var(--primary-text-color); }
  .narrow .value { font-size: 24px; } .narrow .name { font-size: 20px; } .narrow .small { font-size: 18px; }
  .narrow .ontank.name { font-size: 17px; } .narrow .small.strong { font-size: 16px; }
  .onsoil { fill: #fff; stroke: #4b3725; }
  .name.onsoil { stroke: none; }
  .ontank, .small.ontank { fill: #fff; }
  .grass { fill: #6c9a4b; } .stones { fill: #fff; opacity: .13; }
  .unit { fill: var(--secondary-background-color, #f1f1f1); stroke: var(--divider-color, #ccc); stroke-width: 2; }
  .casing { fill: none; stroke: var(--ha-card-background, var(--card-background-color, #fff)); stroke-width: 16; }
  g .unit ~ .casing { stroke: none; }
  .pipe { fill: none; stroke: #9e9e9e; stroke-width: 9; stroke-linejoin: round; stroke-linecap: round; opacity: .4; transition: stroke 1s, opacity .6s; }
  .pipe.active { opacity: 1; }
  .flow { fill: none; stroke: #fff; stroke-width: 4; stroke-dasharray: 9 17; stroke-linecap: round; stroke-linejoin: round; opacity: 0; transition: opacity .6s; }
  .flow.thin { stroke-width: 2.5; stroke-dasharray: 5 21; }
  .flow.active { opacity: .9; animation: flow .9s linear infinite; }
  @keyframes flow { to { stroke-dashoffset: -26; } }
  .exchanger { fill: var(--ha-card-background, var(--card-background-color, #fff)); stroke: var(--divider-color, #bbb); stroke-width: 2; }
  .zigzag { fill: none; stroke: var(--secondary-text-color); stroke-width: 2.5; stroke-linejoin: round; }
  .expansion { fill: var(--ha-card-background, var(--card-background-color, #fff)); stroke: var(--primary-text-color); stroke-width: 2.5; stroke-linejoin: round; }
  .body, .pump circle, .valve circle { fill: var(--ha-card-background, var(--card-background-color, #fff)); stroke: var(--secondary-text-color); stroke-width: 2.5; }
  .blade, .pump path { fill: var(--secondary-text-color); }
  .active > .body, .active .body, .pump.active circle { stroke: var(--state-active-color, #2e9e5b); stroke-width: 3.5; }
  .active .blade, .pump.active path { fill: var(--state-active-color, #2e9e5b); }
  .active .spin { animation: spin 1.6s linear infinite; }
  .pump .ring { fill: none; stroke: none; }
  .pump.active .ring { stroke: var(--ha-card-background, var(--card-background-color, #fff)); stroke-width: 4; stroke-dasharray: 7 22.85; animation: spin 1.8s linear infinite; }
  .pulse { fill: none; stroke: var(--state-active-color, #2e9e5b); stroke-width: 3; opacity: 0; transform-box: fill-box; transform-origin: center; }
  .active .pulse { animation: pulse 1.8s ease-out infinite; }
  @keyframes pulse { from { opacity: .7; transform: scale(1); } to { opacity: 0; transform: scale(1.4); } }
  .drift { pointer-events: none; }
  .mote { opacity: 0; } .mote circle { fill: #fff; } .mote path { fill: none; stroke: #fff; stroke-width: 3; stroke-linecap: round; stroke-linejoin: round; }
  .right.active .mote { animation: right 2.4s linear infinite; }
  .left.active .mote { animation: left 2.4s linear infinite; }
  .up.active .mote { animation: up 3s ease-in infinite; } #dhw-heat.active .mote { animation-name: up-short; }
  .warmth path { stroke: #e47430; } .warmth.active .mote { animation: warmth 2.7s ease-out infinite; }
  @keyframes right { 30%, 60% { opacity: .75; } to { transform: translateX(38px); } }
  @keyframes left { 30%, 60% { opacity: .75; } to { transform: translateX(-38px); } }
  @keyframes up { 25% { opacity: .5; } 80% { opacity: .3; } to { transform: translateY(-195px); } }
  @keyframes up-short { 25% { opacity: .5; } 80% { opacity: .3; } to { transform: translateY(-155px); } }
  @keyframes warmth { 35% { opacity: .9; } to { transform: translateY(-12px); } }
  @keyframes spin { to { transform: rotate(360deg); } }
  .valve path { fill: var(--divider-color, #bdbdbd); transition: fill .5s; }
  .valve path.on { fill: var(--primary-color, #03a9f4); }
  .arrow { fill: none; stroke: var(--primary-color, #03a9f4); stroke-width: 3.5; stroke-linecap: round; stroke-linejoin: round; opacity: 0; transform-box: fill-box; transform-origin: center; }
  .arrow.opening { opacity: 1; animation: nudge 1s ease-in-out infinite; }
  .arrow.closing { opacity: 1; transform: scaleX(-1); animation: fade 1s ease-in-out infinite; }
  @keyframes nudge { 50% { opacity: .35; } } @keyframes fade { 50% { opacity: .35; } }
  .tank { stroke: var(--divider-color, #bbb); stroke-width: 2; }
  .floor { fill: none; stroke: #9e9e9e; stroke-width: 5; stroke-linejoin: round; opacity: .4; transition: stroke 1s, opacity .6s; }
  .floor.active { opacity: 1; }
  .house { fill: none; stroke: var(--secondary-text-color); stroke-width: 3; stroke-linejoin: round; stroke-linecap: round; }
  .heater rect { fill: none; stroke: var(--divider-color, #bbb); stroke-width: 2; }
  .heater.active rect { fill: #d9482b; stroke: #d9482b; } .heater.active text { fill: #fff; }
  .heater.active rect { animation: fade 1.6s ease-in-out infinite; }
  .state { height: 100%; display: flex; align-items: center; justify-content: center; text-align: center; font-size: 18px; line-height: 1.2; font-weight: 600; color: var(--primary-text-color); }
  .tap { cursor: pointer; outline: none; } .tap:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 3px; border-radius: 6px; }
  .controls { display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 12px; margin-top: 12px; }
  .control { display: grid; grid-template-columns: 1fr auto; gap: 4px 12px; align-items: center; padding: 10px 14px; border: 1px solid var(--divider-color, #ddd); border-radius: 12px; }
  .control.on { border-color: var(--primary-color); }
  .control b { font-weight: 500; } .control small { color: var(--secondary-text-color); display: block; }
  .stepper { grid-column: 1 / -1; display: flex; align-items: center; justify-content: space-between; }
  .stepper output { font-size: 1.4rem; font-weight: 600; font-variant-numeric: tabular-nums; }
  .stepper button { width: 44px; height: 44px; border-radius: 50%; border: 1px solid var(--divider-color, #ccc); background: none; color: var(--primary-text-color); font-size: 1.5rem; line-height: 1; cursor: pointer; }
  .stepper button:disabled { opacity: .35; cursor: default; }
  .stepper button:focus-visible { outline: 3px solid var(--primary-color); }
  @media (prefers-reduced-motion: reduce) { :host(:not([motion="always"])) svg * { animation: none !important; } }
  :host([motion="off"]) svg * { animation: none !important; }
`;

class PzpHeatpumpCard extends HTMLElement {
  static getStubConfig() { return {}; }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "device_id", selector: { device: { integration: PLATFORM } } },
        { name: "animation", selector: { select: { mode: "dropdown", options: ["auto", "always", "off"] } } },
      ],
      computeHelper: (field) => field.name === "animation"
        ? "auto: follows the animation setting of the device. always: moves even if the device has animations turned off." : undefined,
    };
  }

  setConfig(config) {
    this._config = config || {};
    const motion = this._config.animation ?? "auto";
    if (!["auto", "always", "off"].includes(motion)) throw new Error("animation must be auto, always or off");
    this.setAttribute("motion", motion);
    this._shape = null;
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() { return 9; }
  getGridOptions() { return { columns: "full", rows: "auto", min_columns: 6 }; }

  connectedCallback() {
    this._observer = new ResizeObserver(([entry]) => {
      const narrow = entry.contentRect.width < NARROW;
      if (entry.contentRect.width && narrow !== this._narrow) {
        this._narrow = narrow;
        if (this._hass) this._render();
      }
    });
    this._observer.observe(this);
  }

  disconnectedCallback() {
    this._observer?.disconnect();
    clearTimeout(this._timer);
    this._timer = undefined;
    this._pending = null;
  }

  /* --- entity access --- */

  _find() {
    if (this._registry === this._hass.entities) return;
    this._registry = this._hass.entities;
    const mine = Object.values(this._registry || {}).filter((e) => e.platform === PLATFORM);
    const device = this._config.device_id || mine[0]?.device_id;
    this._ids = {};
    for (const e of mine) {
      if (e.device_id === device && e.translation_key) {
        this._ids[`${e.entity_id.split(".")[0]}.${e.translation_key}`] = e.entity_id;
      }
    }
  }

  _state(key) {
    const state = this._hass.states[this._ids[key]];
    return state && state.state !== "unavailable" && state.state !== "unknown" ? state : null;
  }
  _number(key) {
    const value = parseFloat(this._state(`sensor.${key}`)?.state);
    return Number.isFinite(value) ? value : null;
  }
  _on(key) { return this._state(`binary_sensor.${key}`)?.state === "on"; }
  _has(key) { return key in this._ids; }

  _degrees(value) {
    if (value === null) return "–";
    const lang = this._hass.locale?.language || this._hass.language || "en";
    return `${new Intl.NumberFormat(lang, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(value)} °C`;
  }

  /* --- rendering --- */

  _render() {
    this._find();
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const lang = (this._hass.language || "en").split("-")[0];
    const t = (this._t = TEXT[lang] || TEXT.en);
    const has = {
      circuit2: this._has("binary_sensor.circuit_2_pump"),
      mixer: this._has("sensor.mixer_1_temperature"),
    };
    const found = Object.keys(this._ids).length > 0;
    const shape = JSON.stringify([found, has, !!this._narrow, lang, this._config, Object.keys(this._ids).length]);
    if (shape !== this._shape) {
      this._shape = shape;
      this._build(found, has, t);
    }
    if (found) this._update(has);
  }

  _build(found, has, t) {
    const controls = ["buffer", "dhw"].filter((k) => this._has(`number.${k}_setpoint`) && this._has(`switch.${k}_setpoint`));
    // Only constants go into this markup; states and names are set as text below.
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>
      <header><h2></h2>${found ? '<span class="outdoor" id="outdoor"></span>' : ""}</header>
      <div class="notice" id="notice"></div>
      ${found ? drawing(!!this._narrow, has, t) : ""}
      <div class="controls">${found ? controls.map((k) => `
        <div class="control" id="c-${k}">
          <div><b>${t[k]}</b><small id="c-${k}-mode"></small></div>
          <ha-switch id="c-${k}-switch" aria-label="${t[k]}: ${t.override}"></ha-switch>
          <div class="stepper"><button data-step="-1" aria-label="${t[k]} ${t.lower}">−</button><output></output>
            <button data-step="1" aria-label="${t[k]} ${t.higher}">+</button></div>
        </div>`).join("") : ""}</div></ha-card>`;
    this.shadowRoot.querySelector("h2").textContent = this._config.title || t.heatpump;
    if (!found) {
      this._el("notice").textContent = t.missing;
      return;
    }
    this._controls = controls;
    this._pending = {};
    this._busy = {};
    for (const k of controls) {
      const box = this._el(`c-${k}`);
      box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => this._step(k, Number(b.dataset.step))));
      this._el(`c-${k}-switch`).addEventListener("change", (ev) => {
        const on = ev.target.checked;
        this._call(k, "switch", on ? "turn_on" : "turn_off", `switch.${k}_setpoint`);
      });
    }
    const info = {
      "outdoor": "sensor.outdoor_temperature", "compressor": "sensor.operating_state",
      "t-brine-in": "sensor.brine_in", "t-brine-out": "sensor.brine_out",
      "t-flow": "sensor.heat_pump_flow", "t-return": "sensor.heat_pump_return",
      "t-dhw": "sensor.dhw_temperature", "t-buffer": "sensor.buffer_temperature",
      "t-valve": "binary_sensor.valve_dhw", "t-mixer": "sensor.mixer_1_target",
      "t-c1": "sensor.mixer_1_temperature", "t-circuit1": "binary_sensor.circuit_1_pump",
      "t-circuit2": "binary_sensor.circuit_2_pump",
    };
    for (const [id, key] of Object.entries(info)) {
      const el = this._el(id);
      if (!el || !this._ids[key]) continue;
      const open = () => this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: this._ids[key] }, bubbles: true, composed: true }));
      el.addEventListener("click", open);
      el.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); open(); } });
      el.setAttribute("aria-label", this._hass.states[this._ids[key]]?.attributes.friendly_name || key);
    }
  }

  _el(id) { return this.shadowRoot.getElementById(id); }
  _text(id, value) { const el = this._el(id); if (el && el.textContent !== value) el.textContent = value; }
  _active(id, on) { this._el(id)?.classList.toggle("active", on); }
  _pipe(id, temperature, flowing) {
    const el = this._el(id);
    if (!el) return;
    el.style.stroke = temperatureColor(temperature);
    this._active(id, flowing);
    this._active(`${id}-flow`, flowing);
  }

  _update(has) {
    const t = this._t;
    const online = !!this._state("sensor.operating_state");
    this.shadowRoot.querySelector("ha-card").classList.toggle("offline", !online);
    const notice = this._el("notice");
    const fault = this._on("fault");
    notice.classList.toggle("error", !online || fault);
    this._text("notice", !online ? t.offline : fault ? t.fault : this._on("service_due") ? t.service : "");

    const compressor = this._on("compressor");
    const brine = this._on("brine_pump");
    const loop = this._on("heat_pump_circulation");
    const toDhw = this._on("valve_dhw");
    const flow = this._number("heat_pump_flow");
    const back = this._number("heat_pump_return");
    const brineIn = this._number("brine_in");
    const brineOut = this._number("brine_out");
    const dhw = this._number("dhw_temperature");
    const buffer = this._number("buffer_temperature");
    const pump1 = this._on("circuit_1_pump");
    const pump2 = this._on("circuit_2_pump");
    const mixed = has.mixer ? this._number("mixer_1_temperature") : buffer;

    this._text("outdoor", `${t.outdoor} ${this._degrees(this._number("outdoor_temperature"))}`);
    this._text("v-brine-in", this._degrees(brineIn));
    this._text("v-brine-out", this._degrees(brineOut));
    this._text("v-flow", this._degrees(flow));
    this._text("v-return", this._degrees(back));
    const state = this._state("sensor.operating_state");
    this._text("state", state ? this._hass.formatEntityState?.(state) || state.state : "–");

    this._pipe("brine-in", brineIn, brine);
    this._pipe("brine-out", brineOut, brine);
    this._active("brine-pump", brine);
    this._active("ground-left", brine);
    this._active("ground-right", brine);
    this._pipe("gas", flow, compressor);
    this._pipe("liquid", brineOut, compressor);
    this._active("compressor", compressor);
    const heater = this._el("heater");
    heater.style.display = this._has("binary_sensor.electric_heater") ? "" : "none";
    this._active("heater", this._on("electric_heater"));

    this._pipe("supply", flow, loop);
    this._pipe("return", back, loop);
    this._active("hp-pump", loop);
    this._pipe("to-dhw", flow, loop && toDhw);
    this._pipe("dhw-return", back, loop && toDhw);
    this._pipe("to-buffer", flow, loop && !toDhw);
    this._pipe("tank-return", back, loop && !toDhw);
    this._active("dhw-heat", compressor && loop && toDhw);
    this._active("buffer-heat", compressor && loop && !toDhw);
    this._el("way-dhw").classList.toggle("on", online && toDhw);
    this._el("way-buffer").classList.toggle("on", online && !toDhw);
    this._text("valve-state", online ? (toDhw ? t.to_dhw : t.to_buffer) : "");

    for (const [id, value, target] of [["dhw", dhw, "dhw_target"], ["buffer", buffer, "buffer_target"]]) {
      this._text(`v-${id}`, this._degrees(value));
      this._text(`s-${id}`, `${t.target} ${this._degrees(this._number(target))}`);
      this._el(`g-${id}-0`).setAttribute("stop-color", value === null ? "#8a8a8a" : temperatureColor(value));
      this._el(`g-${id}-1`).setAttribute("stop-color", value === null ? "#6f6f6f" : temperatureColor(value - 10));
    }

    this._pipe("c1-hot", buffer, pump1);
    this._pipe("c1-flow", mixed, pump1);
    this._pipe("c1-return", null, pump1);
    this._pipe("bypass", null, pump1);
    this._active("c1-pump", pump1);
    this._floor("c1-floor", mixed, pump1);
    this._active("c1-heat", pump1);
    this._text("v-c1", this._degrees(mixed));
    this._text("s-c1", has.mixer ? `${t.target} ${this._degrees(this._number("mixer_1_target"))}` : "");
    if (has.mixer) {
      const move = this._on("mixer_1_opening") ? "opening" : this._on("mixer_1_closing") ? "closing" : "holding";
      this._text("mixer-state", online ? t[move] : "");
      const arrow = this._el("mixer-arrow");
      arrow.classList.toggle("opening", move === "opening");
      arrow.classList.toggle("closing", move === "closing");
    }
    if (has.circuit2) {
      this._pipe("c2-flow", buffer, pump2);
      this._pipe("c2-return", null, pump2);
      this._active("c2-pump", pump2);
      this._floor("c2-floor", buffer, pump2);
    }
    for (const k of this._controls) this._updateControl(k);
  }

  _floor(id, temperature, on) {
    const el = this._el(id);
    if (!el) return;
    el.style.stroke = temperatureColor(temperature);
    this._active(id, on);
    this._active(`${id}-flow`, on);
  }

  _updateControl(k) {
    const t = this._t;
    const number = this._state(`number.${k}_setpoint`);
    const sw = this._state(`switch.${k}_setpoint`);
    const on = sw?.state === "on";
    const busy = !!this._busy[k];
    this._el(`c-${k}`).classList.toggle("on", on);
    this._text(`c-${k}-mode`, busy ? t.busy : on ? t.ha : t.self);
    const toggle = this._el(`c-${k}-switch`);
    // While a change is under way keep showing what the user asked for.
    if (!busy) toggle.checked = on;
    toggle.disabled = !sw || busy;
    const value = this._pending[k] ?? this._busy[k]?.value ?? (number ? parseFloat(number.state) : null);
    this._el(`c-${k}`).querySelector("output").textContent = this._degrees(value);
    const [minus, plus] = this._el(`c-${k}`).querySelectorAll("button");
    minus.disabled = busy || !number || value <= number.attributes.min;
    plus.disabled = busy || !number || value >= number.attributes.max;
  }

  _step(k, direction) {
    const number = this._state(`number.${k}_setpoint`);
    if (!number) return;
    const { min, max, step } = number.attributes;
    const current = this._pending[k] ?? parseFloat(number.state);
    this._pending[k] = Math.min(max, Math.max(min, Math.round((current + direction * step) / step) * step));
    this._updateControl(k);
    // Collect quick taps into one write.
    clearTimeout(this._timer);
    this._timer = setTimeout(() => this._commit(), 900);
  }

  async _commit() {
    this._timer = undefined;
    const pending = this._pending;
    this._pending = {};
    for (const [k, value] of Object.entries(pending)) {
      await this._call(k, "number", "set_value", `number.${k}_setpoint`, { value });
    }
  }

  async _call(control, domain, service, key, data = {}) {
    this._busy[control] = data;
    this._updateControl(control);
    try {
      await this._hass.callService(domain, service, { entity_id: this._ids[key], ...data });
    } catch (err) {
      this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message: err.message }, bubbles: true, composed: true }));
    }
    delete this._busy[control];
    this._render(); // back to the real state, also after a refused change
  }
}

if (!customElements.get("pzp-heatpump-card")) {
  customElements.define("pzp-heatpump-card", PzpHeatpumpCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "pzp-heatpump-card",
    name: "PZP / Kermi heat pump",
    description: "Live diagram: ground source, compressor, 3-way valve, tanks, mixer.",
  });
}
