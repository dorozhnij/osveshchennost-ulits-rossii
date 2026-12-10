/* MapLibre pmtiles:// protocol (must run after maplibre-gl + pmtiles.js, before map init). */
(function () {
  function pmtilesPath() {
    // Keep the archive URL relative. MapLibre 5 normalizes a nested absolute URL
    // such as pmtiles://http://... into the invalid http//... form.
    return "data/settlements.pmtiles";
  }

  window.russiaRegisterPmtilesProtocol = function russiaRegisterPmtilesProtocol() {
    if (!window.maplibregl || !window.pmtiles || window.__russiaPmtilesReady) return false;
    const protocol = new pmtiles.Protocol();
    maplibregl.addProtocol("pmtiles", protocol.tile);
    protocol.add(new pmtiles.PMTiles(pmtilesPath()));
    window.__russiaPmtilesReady = true;
    return true;
  };

  window.russiaPatchPmtilesSourceConfig = function russiaPatchPmtilesSourceConfig() {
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
    delete src.tiles;
    delete src.tiles_url;
    src.url = "pmtiles://" + pmtilesPath();
    el.textContent = JSON.stringify(cfg);
  };
})();
