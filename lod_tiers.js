/* Population thresholds by zoom (MapLibre layers + ring overlay). */
window.RUSSIA_MAP_LOD = [
  { untilZoom: 3.2, minPop: 100000 },
  { untilZoom: 4.5, minPop: 50000 },
  { untilZoom: 7.8, minPop: 20000 },
  { untilZoom: 8.8, minPop: 5000 },
  { untilZoom: 10, minPop: 1000 },
  { untilZoom: 11, minPop: 500 },
  { untilZoom: 12.5, minPop: 100 },
  { untilZoom: 24, minPop: 0 },
];

window.russiaMinPopForZoom = function russiaMinPopForZoom(z) {
  const tiers = window.RUSSIA_MAP_LOD;
  for (let i = 0; i < tiers.length; i++) {
    if (z < tiers[i].untilZoom) return tiers[i].minPop;
  }
  return 0;
};
