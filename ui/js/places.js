// The map card of Chat. The model only names the places. Where they are is looked up, because models make up coordinates.
// Every piece of the map comes through the app (harness/maps.py): the window itself never goes online.
import { h, icon, toast } from "./util.js";
import { post, state } from "./state.js";

const SATELLITE = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg", STYLE = "https://tiles.openfreemap.org/styles/dark";
const SEEN = '<a href="https://s2maps.eu" target="_blank" rel="noreferrer">Sentinel-2 cloudless</a> by <a href="https://eox.at" target="_blank" rel="noreferrer">EOX</a> (Copernicus Sentinel data 2016)';
let library = null, kind = "map";
const through = (address) => (address.startsWith("https://") ? { url: `${location.origin}/api/map-piece?u=${encodeURIComponent(address)}`, credentials: "same-origin" } : { url: address });

function load() {
  library ||= (async () => {
    document.head.append(h("link", { rel: "stylesheet", href: "/maplibre/maplibre-gl.css" }));
    const all = await import("/maplibre/maplibre-gl.js");
    all.setWorkerUrl(`${location.origin}/maplibre/maplibre-gl-worker.js`);
    all.setWorkerCount(1);
    return all;
  })();
  library.catch(() => { library = null; });
  return library;
}

const found = new Map(), boxes = new Map();                      // what was looked up, and the maps that were drawn: drawing a chat again must not start them again
const shown = new Set();
/** A browser keeps only a few 3D pictures, so a map that nobody can see is put away. */
function tidy() { for (const one of shown) if (!one.node.isConnected) { one.map?.remove(); one.map = null; one.started = false; shown.delete(one); } }

/** Our own colours on the dark map, which is nearly black by itself. On the satellite picture only the names stay. */
function dress(map) {
  const sky = kind === "satellite", paint = (id, name, value) => { try { map.setPaintProperty(id, name, value); } catch { /* this layer has none */ } };
  for (const l of map.getStyle().layers) {
    if (l.id === "satellite") { map.setLayoutProperty(l.id, "visibility", sky ? "visible" : "none"); continue; }
    const about = `${l.id} ${l["source-layer"] || ""}`;
    if (l.type === "symbol") { paint(l.id, "text-color", sky ? "#ffffff" : "#b5afa4"); paint(l.id, "text-halo-color", sky ? "#000000b0" : "#1b1a18"); paint(l.id, "text-halo-width", 1.2); continue; }
    map.setLayoutProperty(l.id, "visibility", sky ? "none" : "visible");
    if (l.type === "background") paint(l.id, "background-color", "#211f1d");
    else if (/water/.test(about)) paint(l.id, l.type === "line" ? "line-color" : "fill-color", "#14232b");
    else if (l.type === "line" && /transport|road|highway|motorway|rail/.test(about)) paint(l.id, "line-color", /motorway|trunk|major|primary/.test(l.id) ? "#6b6152" : "#46413a");
    else if (l.type === "fill" && /building/.test(about)) paint(l.id, "fill-color", "#2b2926");
    else if (l.type === "fill" && /park|wood|grass|landcover/.test(about)) { paint(l.id, "fill-pattern", undefined); paint(l.id, "fill-color", "#222a21"); }
  }
}

/** places: [{ name, note }]. Answers a node with the map and a list below it. */
export function placeMap(key, places) {
  if (boxes.has(key)) { const old = boxes.get(key); queueMicrotask(() => setTimeout(old.wake, 60)); return old.node; }
  const one = { node: null, map: null, started: false, wake: null };
  const view = h("div", { class: "map-view", role: "region", "aria-label": "Map" }), list = h("ol", { class: "map-list small" }), said = h("div", { class: "map-said small", role: "status" }, "Looking up the places…");
  const switcher = h("div", { class: "segments small map-kinds", role: "group", "aria-label": "Kind of map" });
  const bigger = h("button", { class: "icon map-big", title: "Bigger", "aria-label": "Bigger", onclick: () => grow() }, icon("full"));
  const frame = h("div", { class: "map-frame" }, view, said, switcher, bigger);
  one.node = h("div", { class: "map-box" }, frame, list);
  let spots = [], pins = [], all = null;
  const tell = (text) => { said.textContent = text; said.hidden = !text; };
  function grow(to = !frame.classList.contains("big")) {
    frame.classList.toggle("big", to); bigger.title = to ? "Smaller" : "Bigger"; bigger.setAttribute("aria-label", bigger.title);
    document.removeEventListener("keydown", escape, true); if (to) document.addEventListener("keydown", escape, true);
    one.map?.resize();
  }
  function escape(event) { if (event.key === "Escape") { event.stopPropagation(); grow(false); } }
  function choose(which) {
    kind = which;
    switcher.replaceChildren(...[["map", "Map"], ["satellite", "Satellite"]].map(([k, name]) => h("button", { "aria-pressed": String(k === kind), onclick: () => choose(k) }, name)));
    if (one.map?.getLayer("satellite")) dress(one.map);
  }
  function fit(slow = false) {
    if (spots.length === 1) return spots[0].box && slow === false ? one.map.fitBounds(spots[0].box, { padding: 60, maxZoom: 15, animate: false }) : one.map.jumpTo({ center: [spots[0].lon, spots[0].lat], zoom: 13 });
    const area = new all.LngLatBounds(); for (const s of spots) area.extend([s.lon, s.lat]);
    one.map.fitBounds(area, { padding: { top: 70, bottom: 50, left: 60, right: 60 }, maxZoom: 15, animate: slow });
  }
  function drawList() {
    list.replaceChildren(...places.map((p, i) => { const s = spots.find((x) => x.i === i);
      return h("li", {}, h("button", { class: "map-place", disabled: !s, title: s ? "Show it on the map" : "", onclick: () => { one.map?.flyTo({ center: [s.lon, s.lat], zoom: Math.max(one.map.getZoom(), 14), offset: [0, frame.offsetHeight / 4], duration: 900 }); for (const pin of pins) if (pin.getPopup().isOpen() !== (pin.i === i)) pin.togglePopup(); } },
        h("b", {}, p.name), p.note && h("span", {}, p.note), h("span", { class: "faint" }, s ? s.address : found.has(key) ? "Not found on the map" : "")));
    }));
  }
  async function start() {
    if (one.started || !one.node.isConnected) return;
    one.started = true; shown.add(one); drawList(); choose(kind);
    try {
      if (!found.has(key)) { const answer = await post("map-find", { places: places.map((p) => p.where) }); if (!answer) { one.started = false; return tell("The places could not be looked up. Maps need the internet."); } found.set(key, answer.places); }
      spots = found.get(key).map((s, i) => s && { ...s, i }).filter(Boolean);
      drawList();
      if (!spots.length) return tell("None of these places was found.");
      tell("Drawing the map…");
      all = await load();
      if (!one.node.isConnected) { one.started = false; return; }
      const map = new all.Map({ container: view, style: STYLE, transformRequest: through, center: [spots[0].lon, spots[0].lat], zoom: 11, attributionControl: false, cooperativeGestures: false, scrollZoom: false, fadeDuration: 150, pixelRatio: Math.min(devicePixelRatio, 2) });
      one.map = map; pins = [];
      map.addControl(new all.AttributionControl({ compact: true }), "bottom-right");
      map.addControl(new all.NavigationControl({ showCompass: false }), "bottom-left");
      fit();
      // turning the wheel over a map in the middle of a chat goes on scrolling the chat, until the map was clicked
      map.once("mousedown", () => map.scrollZoom.enable());
      map.on("load", () => {
        map.addSource("satellite", { type: "raster", tiles: [SATELLITE], tileSize: 256, maxzoom: 14, attribution: SEEN });
        map.addLayer({ id: "satellite", type: "raster", source: "satellite", layout: { visibility: "none" } }, map.getStyle().layers.find((l) => l.type === "symbol")?.id);
        dress(map);
        tell("");
      });
      let told = false;
      map.on("error", (event) => { console.warn("map", event.error?.message); if (!told && !map.loaded()) { told = true; tell("Parts of the map are missing. Is there a connection?"); } });
      for (const s of spots) {
        const p = places[s.i], open = `https://www.openstreetmap.org/?mlat=${s.lat}&mlon=${s.lon}#map=16/${s.lat}/${s.lon}`;
        const popup = new all.Popup({ offset: 30, maxWidth: "260px", closeButton: false, focusAfterOpen: false }).setDOMContent(h("div", { class: "map-popup" }, h("b", {}, p.name), p.note && h("div", {}, p.note), s.address && h("div", { class: "faint small" }, s.address), h("a", { class: "small", href: open, target: "_blank", rel: "noreferrer noopener" }, "Open in OpenStreetMap")));
        const pin = new all.Marker({ element: h("button", { class: "map-pin", title: p.name, "aria-label": p.name }, h("span", {}, String(s.i + 1))), anchor: "bottom" }).setLngLat([s.lon, s.lat]).setPopup(popup).addTo(map);
        pin.i = s.i; pins.push(pin);
      }
    } catch (error) { console.error(error); one.started = false; tell("The map could not be drawn here."); }
  }
  one.wake = () => { tidy(); if (one.node.isConnected) { if (!one.started) start(); else one.map?.resize(); } };
  new IntersectionObserver((seen) => { if (seen.some((s) => s.isIntersecting)) one.wake(); }, { rootMargin: "200px" }).observe(one.node);
  boxes.set(key, one);
  if (boxes.size > 30) { const [oldest, gone] = boxes.entries().next().value; if (!gone.node.isConnected) { gone.map?.remove(); boxes.delete(oldest); } }
  return one.node;
}
