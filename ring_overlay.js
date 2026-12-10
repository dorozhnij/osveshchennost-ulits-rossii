/* Canvas rings at detail zoom; overview uses MapLibre GPU circles. */
(function () {
  const POP_MAX = window.llmapsData?.meta?.pop_max ?? 1;
  const RING_MIN_ZOOM = window.llmapsData?.meta?.ring_min_zoom ?? 7.2;
  const R_MIN = 6;
  const R_MAX = 58;
  const AREA_SCALE = 5;
  const R_SCALE = 1 / Math.sqrt(AREA_SCALE);
  const RING_COLOR = "#FFCC08";
  const RING_GLOW = "rgba(255, 204, 8, 0.85)";
  const DATA_URL = "data/points.geojson";

  let geoFeatures = null;
  let geoLoading = null;

  function minPopForZoom(z) {
    if (typeof window.russiaMinPopForZoom === "function") {
      return window.russiaMinPopForZoom(z);
    }
    return 0;
  }

  function popRadius(pop, zoom) {
    const p = Math.max(0, Number(pop) || 0);
    let base = R_MIN * R_SCALE;
    if (p > 0) {
      const t = Math.sqrt(p / POP_MAX);
      base = (R_MIN + t * (R_MAX - R_MIN)) * R_SCALE;
    }
    return base;
  }

  function lightingPct(props) {
    const v = props && props.light_pct;
    if (v === null || v === undefined || v === "") return 0;
    const n = Number(v);
    return Number.isFinite(n) ? n : 0;
  }

  function drawRing(ctx, x, y, radius, pct) {
    const track = "rgba(255, 204, 8, 0.28)";
    const lineW = Math.max(1.6, radius * 0.1);
    const start = -Math.PI / 2;
    const sweep = (Math.max(0, Math.min(100, pct)) / 100) * Math.PI * 2;

    ctx.save();
    ctx.lineCap = "round";

    // Dark underlay separates the ring from roads and labels without filling it.
    ctx.beginPath();
    ctx.arc(x, y, radius, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(0, 0, 0, 0.72)";
    ctx.lineWidth = lineW + 2.4;
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(x, y, radius, 0, Math.PI * 2);
    ctx.strokeStyle = track;
    ctx.lineWidth = lineW;
    ctx.stroke();

    if (sweep > 0.001) {
      // Draw the soft halo first, then restore a crisp luminous core on top.
      ctx.shadowColor = RING_GLOW;
      ctx.shadowBlur = Math.max(7, radius * 0.24);
      ctx.globalAlpha = 0.7;
      ctx.beginPath();
      ctx.arc(x, y, radius, start, start + sweep);
      ctx.strokeStyle = RING_COLOR;
      ctx.lineWidth = lineW * 1.8;
      ctx.stroke();

      ctx.shadowBlur = 0;
      ctx.globalAlpha = 1;
      ctx.beginPath();
      ctx.arc(x, y, radius, start, start + sweep);
      ctx.strokeStyle = "#ffd83d";
      ctx.lineWidth = lineW;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(x, y, radius, start, start + sweep);
      ctx.strokeStyle = "rgba(255, 248, 210, 0.9)";
      ctx.lineWidth = Math.max(0.65, lineW * 0.32);
      ctx.stroke();
    }

    ctx.restore();
  }

  function hitLayerIds(map) {
    return map
      .getStyle()
      .layers.filter((l) => l.id && l.id.startsWith("settlements-hit-"))
      .map((l) => l.id);
  }

  function featuresFromMap(map) {
    const layers = hitLayerIds(map);
    if (!layers.length) return [];
    const seen = new Map();
    const rendered = map.queryRenderedFeatures({ layers });
    for (let i = 0; i < rendered.length; i++) {
      const f = rendered[i];
      const key = f.properties && f.properties.oktmo;
      if (!key || seen.has(key)) continue;
      seen.set(key, f);
    }
    return Array.from(seen.values());
  }

  function loadGeoFallback() {
    if (geoFeatures) return Promise.resolve(geoFeatures);
    if (!geoLoading) {
      geoLoading = fetch(DATA_URL)
        .then((r) => {
          if (!r.ok) throw new Error("geojson");
          return r.json();
        })
        .then((fc) => {
          geoFeatures = fc.features || [];
          return geoFeatures;
        })
        .catch(() => {
          geoFeatures = [];
          return geoFeatures;
        });
    }
    return geoLoading;
  }

  function collectFeatures(map) {
    const fromTiles = featuresFromMap(map);
    if (fromTiles.length) return Promise.resolve(fromTiles);
    return loadGeoFallback().then((feats) =>
      feats.map((f) => ({
        geometry: f.geometry,
        properties: f.properties || {},
      }))
    );
  }

  function mountCanvas(map) {
    const mapContainer = map.getContainer();
    if (!mapContainer) return;

    let host = mapContainer.querySelector("#russia-ring-host");
    if (!host) {
      host = document.createElement("div");
      host.id = "russia-ring-host";
      host.setAttribute("aria-hidden", "true");
      mapContainer.appendChild(host);
    }
    if (host.querySelector(".russia-ring-canvas")) return;

    const canvas = document.createElement("canvas");
    canvas.className = "russia-ring-canvas";
    host.appendChild(canvas);
    const ctx = canvas.getContext("2d");
    let badgeTick = 0;
    let pending = null;

    function resize() {
      const w = mapContainer.clientWidth;
      const h = mapContainer.clientHeight;
      if (w < 1 || h < 1) return;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      canvas.style.width = w + "px";
      canvas.style.height = h + "px";
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function paint() {
      resize();
      const w = mapContainer.clientWidth;
      const h = mapContainer.clientHeight;
      ctx.clearRect(0, 0, w, h);

      const z = map.getZoom();
      const minPop = minPopForZoom(z);
      const ringsOn = z >= RING_MIN_ZOOM;

      const badge = document.getElementById("russia-lod-badge");
      if (!ringsOn) {
        if (badge) {
          badge.textContent = `Обзор: точки на GPU, порог от ${minPop.toLocaleString("ru-RU")} жит., кольца с зума ${RING_MIN_ZOOM}`;
        }
        return;
      }

      if (pending) return;
      pending = collectFeatures(map).then((feats) => {
        pending = null;
        let drawn = 0;
        for (let i = 0; i < feats.length; i++) {
          const f = feats[i];
          const props = f.properties || {};
          const pop = Number(props.pop) || 0;
          if (pop < minPop) continue;
          const coords = f.geometry.type === "Point" ? f.geometry.coordinates : null;
          if (!coords) continue;
          const p = map.project(coords);
          if (p.x < -100 || p.y < -100 || p.x > w + 100 || p.y > h + 100) continue;
          drawRing(ctx, p.x, p.y, popRadius(pop, z), lightingPct(props));
          drawn++;
        }
        badgeTick++;
        if (badge && (badgeTick % 6 === 0 || !map.isMoving())) {
          badge.textContent = `Кольца: ${drawn.toLocaleString("ru-RU")} на экране, от ${minPop.toLocaleString("ru-RU")} жит.`;
        }
      });
    }

    map.on("render", paint);
    map.on("resize", paint);
    window.addEventListener("resize", paint);
    paint();
  }

  function boot(map) {
    if (!map) return;
    if (map.loaded()) mountCanvas(map);
    else map.once("load", () => mountCanvas(map));
  }

  function tryBoot() {
    const map = window.llmaps_map || window._llmapsReadyMap;
    if (map) {
      boot(map);
      return true;
    }
    return false;
  }

  if (typeof window.llmapsOnLayersReady === "function") {
    window.llmapsOnLayersReady(boot);
  }

  if (!tryBoot()) {
    const poll = window.setInterval(() => {
      if (tryBoot()) window.clearInterval(poll);
    }, 150);
    window.setTimeout(() => window.clearInterval(poll), 20000);
  }
})();
