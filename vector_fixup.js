/* Run before map init: point vector source at TileJSON (resolved at runtime). */
(function () {
  function patchConfig() {
    const el = document.getElementById("llmaps-config");
    if (!el) return;
    let cfg;
    try {
      cfg = JSON.parse(el.textContent);
    } catch (e) {
      return;
    }
    const src = cfg.sources && cfg.sources.settlements;
    if (!src || src.type !== "vector") return;
    const raw = src.tiles || (src.tiles_url ? [src.tiles_url] : []);
    const first = raw[0];
    if (!src.url && typeof first === "string" && /\.json(?:[?#]|$)/i.test(first)) {
      src.url = first;
      delete src.tiles;
      delete src.tiles_url;
    }
    el.textContent = JSON.stringify(cfg);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", patchConfig);
  } else {
    patchConfig();
  }
})();
