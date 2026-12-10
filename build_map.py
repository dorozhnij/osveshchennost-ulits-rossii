"""Russia lighting map: vector tiles (GPU overview) + canvas rings when zoomed in."""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

from llmaps import Map
from llmaps.components import Controls, Popup
from llmaps.sources import FileSource, VectorTileSource

from map_layers import VectorCircleLayer

DIR = Path(__file__).resolve().parent
DATA_PATH = DIR / "data" / "points.geojson"
PMTILES_PATH = DIR / "data" / "settlements.pmtiles"
TILES_DIR = DIR / "data" / "tiles"
TILEJSON_PATH = DIR / "data" / "tiles.json"
PMTILES_PROTOCOL_JS = DIR / "pmtiles_protocol.js"
VECTOR_FIXUP_JS = DIR / "vector_fixup.js"
LOD_JS = DIR / "lod_tiers.js"
OVERLAY_JS = DIR / "ring_overlay.js"
LANDING_JS = DIR / "landing.js"
RANKING_JSON = DIR / "data" / "ranking.json"
SEARCH_JSON = DIR / "data" / "search.json"
OUT_HTML = DIR / "index.html"
MAPBOX_GL = '<script src="https://unpkg.com/maplibre-gl@5.16.0/dist/maplibre-gl.js"></script>'

SOURCE_LAYER = "settlements"
RING_MIN_ZOOM = 7.2

LOD_TIERS: list[tuple[float, float | None, int]] = [
    (0, 3.2, 100_000),
    (3.2, 4.5, 50_000),
    (4.5, 7.8, 20_000),
    (7.8, 8.8, 5_000),
    (8.8, 10.0, 1_000),
    (10.0, 11.0, 500),
    (11.0, 12.5, 100),
    (12.5, None, 0),
]

LIGHT_COLOR: list = [
    "interpolate",
    ["linear"],
    ["coalesce", ["get", "light_pct"], 0],
    0,
    "#1a1400",
    25,
    "#5c4800",
    50,
    "#a88700",
    75,
    "#e0b308",
    100,
    "#ffcc08",
]


def load_points() -> dict:
    with DATA_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def load_points_meta(fc: dict) -> float:
    pops = [float(ft["properties"]["pop"]) for ft in fc["features"] if ft["properties"].get("pop")]
    return max(pops) if pops else 12_000_000


def build_analysis(fc: dict) -> dict:
    rows = [ft["properties"] for ft in fc["features"]]
    total_km = sum(float(row.get("total_km") or 0) for row in rows)
    lit_km = sum(float(row.get("lit_km") or 0) for row in rows)
    weighted_pct = lit_km / total_km * 100 if total_km else 0
    light_values = sorted(float(row.get("light_pct") or 0) for row in rows)
    mid = len(light_values) // 2
    median_pct = (
        light_values[mid]
        if len(light_values) % 2
        else (light_values[mid - 1] + light_values[mid]) / 2
    )

    bands = []
    for label, low, high in [
        ("100 тыс. и больше", 100_000, None),
        ("от 50 до 100 тыс.", 50_000, 100_000),
        ("от 10 до 50 тыс.", 10_000, 50_000),
        ("от 1 до 10 тыс.", 1_000, 10_000),
        ("меньше 1 тыс.", 0, 1_000),
    ]:
        selected = [
            row
            for row in rows
            if float(row.get("pop") or 0) >= low
            and (high is None or float(row.get("pop") or 0) < high)
        ]
        band_total = sum(float(row.get("total_km") or 0) for row in selected)
        band_lit = sum(float(row.get("lit_km") or 0) for row in selected)
        bands.append(
            {
                "label": label,
                "count": len(selected),
                "pct": band_lit / band_total * 100 if band_total else 0,
            }
        )

    ranking = []
    for ft in fc["features"]:
        row = ft["properties"]
        pop = int(round(float(row.get("pop") or 0)))
        if pop < 10_000:
            continue
        lon, lat = ft["geometry"]["coordinates"]
        display_name = re.sub(
            r"^(?:город|село|станица|деревня|пос[её]лок|рабочий пос[её]лок|городской пос[её]лок|дачный пос[её]лок)\s+",
            "",
            row.get("name") or row.get("np_label") or "Без названия",
            flags=re.I,
        )
        ranking.append(
            {
                "name": display_name,
                "region": row.get("region") or "—",
                "pop": pop,
                "light_pct": round(float(row.get("light_pct") or 0), 2),
                "lit_km": round(float(row.get("lit_km") or 0), 1),
                "total_km": round(float(row.get("total_km") or 0), 1),
                "lon": round(float(lon), 6),
                "lat": round(float(lat), 6),
            }
        )
    ranking.sort(key=lambda row: (-row["light_pct"], -row["pop"], row["name"]))
    RANKING_JSON.write_text(
        json.dumps(ranking, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    search_rows = []
    for ft in fc["features"]:
        row = ft["properties"]
        name = re.sub(
            r"^(?:город|село|станица|деревня|пос[её]лок|рабочий пос[её]лок|городской пос[её]лок|дачный пос[её]лок|хутор)\s+",
            "",
            row.get("name") or row.get("np_label") or "Без названия",
            flags=re.I,
        )
        search_rows.append({
            "name": name,
            "region": row.get("region") or "—",
            "pop": int(round(float(row.get("pop") or 0))),
            "light_pct": round(float(row.get("light_pct") or 0), 2),
            "lit_km": round(float(row.get("lit_km") or 0), 1),
            "total_km": round(float(row.get("total_km") or 0), 1),
        })
    SEARCH_JSON.write_text(
        json.dumps(search_rows, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    return {
        "settlements": len(rows),
        "total_km": total_km,
        "lit_km": lit_km,
        "weighted_pct": weighted_pct,
        "median_pct": median_pct,
        "full_light": sum(float(row.get("light_pct") or 0) >= 99.995 for row in rows),
        "ranking_count": len(ranking),
        "bands": bands,
    }


def patch_index_landing_assets(html_path: Path) -> None:
    text = html_path.read_text(encoding="utf-8")
    text = text.replace(
        '<meta name="viewport" content="width=device-width, initial-scale=1.0" />',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0" />\n'
        '    <meta name="description" content="Интерактивное исследование освещённости улиц в 62 420 населённых пунктах России." />\n'
        '    <link rel="preconnect" href="https://fonts.googleapis.com" />\n'
        '    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
        '    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap" rel="stylesheet" />\n'
        '    <link href="landing.css?v=7" rel="stylesheet" />',
        1,
    )
    html_path.write_text(text, encoding="utf-8")


def patch_index_globe_presentation(html_path: Path) -> None:
    """Keep the external OpenFreeMap style in globe mode without boundary lines."""
    text = html_path.read_text(encoding="utf-8")
    popup_table = '''          function popupContent(feature, layerId) {
            const fields = fieldsByLayer[layerId] && fieldsByLayer[layerId].length
              ? fieldsByLayer[layerId] : defaultFields;
            const props = feature.properties || {};
            if (!fields.length) return Object.keys(props).length ? JSON.stringify(props) : "";
            const rows = fields.map(f => {
              const label = fieldLabels[f] || f;
              const val = props[f];
              return "<tr><td>" + label + "</td><td>" + formatValue(val, f) + "</td></tr>";
            });
            return "<table style=\\"font-size:12px;\\">" + rows.join("") + "</table>";
          }
'''
    popup_card = '''          function popupContent(feature, layerId) {
            const props = feature.properties || {};
            const name = formatValue(props.name, "name");
            const light = formatValue(props.light_pct, "light_pct");
            return "<div class=\\"settlement-popup\\"><p class=\\"settlement-popup__name\\">" + name + "</p><p class=\\"settlement-popup__value\\">" + light + "<span>%</span></p></div>";
          }
'''
    text = text.replace(popup_table, popup_card, 1)
    needle = """        const map = new maplibregl.Map(mapOptions);
"""
    replacement = """        const map = new maplibregl.Map(mapOptions);

        // The landing is a scroll story: wheel and trackpad gestures move the
        // page to the research instead of being trapped by map zoom.
        if (map.scrollZoom && typeof map.scrollZoom.disable === "function") {
          map.scrollZoom.disable();
        }

        // The external style can reset projection while it loads, so apply the
        // presentation both now and after every style lifecycle milestone.
        const applyRussiaGlobePresentation = function() {
          if (!map.isStyleLoaded()) return;
          try {
            const projection = (typeof map.getProjection === "function")
              ? map.getProjection()
              : null;
            if (!projection || projection.type !== "globe") {
              map.setProjection({ type: "globe" });
            }
          } catch (e) {
            console.warn("Globe projection is unavailable", e);
          }

          if (typeof map.setSky === "function") {
            try {
              const style = map.getStyle && map.getStyle();
              if (!style || !style.sky) {
                map.setSky({
                  "sky-color": "#020303",
                  "horizon-color": "#4a3900",
                  "fog-color": "#090a0b",
                  "sky-horizon-blend": 0.16,
                  "horizon-fog-blend": 0.08,
                  "fog-ground-blend": 0.12,
                  "atmosphere-blend": [
                    "interpolate", ["linear"], ["zoom"],
                    0, 1, 4, 0.8, 7, 0
                  ]
                });
              }
            } catch (e) {
              console.warn("Globe atmosphere is unavailable", e);
            }
          }

          [
            "boundary_state",
            "boundary_country_z0-4",
            "boundary_country_z5-"
          ].forEach(function(layerId) {
            if (!map.getLayer(layerId)) return;
            try {
              if (map.getLayoutProperty(layerId, "visibility") !== "none") {
                map.setLayoutProperty(layerId, "visibility", "none");
              }
            } catch (e) {}
          });
        };

        applyRussiaGlobePresentation();
        map.on("style.load", applyRussiaGlobePresentation);
        map.on("load", applyRussiaGlobePresentation);
        map.on("idle", applyRussiaGlobePresentation);
"""
    if needle not in text:
        raise SystemExit("Cannot patch LLMaps globe presentation in index.html")
    text = text.replace(needle, replacement, 1)
    html_path.write_text(text, encoding="utf-8")


def patch_index_vector_source(html_path: Path) -> None:
    """Direct XYZ template + metadata for the vector source config."""
    text = html_path.read_text(encoding="utf-8")
    m = re.search(
        r'(<script id="llmaps-config" type="application/json">\s*)(\{.*?\})(\s*</script>)',
        text,
        re.S,
    )
    if not m:
        return
    cfg = json.loads(m.group(2))
    src = cfg.get("sources", {}).get("settlements")
    if not src or src.get("type") != "vector":
        return
    src["promoteId"] = {SOURCE_LAYER: "oktmo"}
    src.pop("tiles_url", None)
    src.pop("url", None)
    src["tiles"] = ["data/tiles/{z}/{x}/{y}.pbf"]
    if TILEJSON_PATH.is_file():
        tj = json.loads(TILEJSON_PATH.read_text(encoding="utf-8"))
        src["minzoom"] = tj.get("minzoom", 0)
        src["maxzoom"] = tj.get("maxzoom", 10)
        if "bounds" in tj:
            src["bounds"] = tj["bounds"]
    new_cfg = json.dumps(cfg, ensure_ascii=False)
    text = text[: m.start(2)] + new_cfg + text[m.end(2) :]
    html_path.write_text(text, encoding="utf-8")


def patch_index_map_libre_runtime(html_path: Path) -> None:
    """MapLibre vector source: TileJSON url, absolute tile URLs, layer stacking."""
    text = html_path.read_text(encoding="utf-8")
    old_vector = """        if (src.type === "vector") {
          try {
            const vectorOpts = { type: "vector", tiles: src.tiles || [src.tiles_url] };
            if (src.promoteId) vectorOpts.promoteId = src.promoteId;
            map.addSource(sourceId, vectorOpts);"""
    new_vector = """        if (src.type === "vector") {
          try {
            const vectorOpts = { type: "vector" };
            if (src.url) {
              vectorOpts.url = new URL(src.url, window.location.href).href;
            } else {
              const raw = src.tiles || (src.tiles_url ? [src.tiles_url] : []);
              vectorOpts.tiles = raw.map(function(u) {
                if (typeof u !== "string" || /^[a-z][a-z0-9+.-]*:/i.test(u)) return u;
                const protectedUrl = u.replace(/\\{([zxy])\\}/g, "__LLMAPS_$1__");
                return new URL(protectedUrl, window.location.href).href
                  .replace(/__LLMAPS_([zxy])__/g, "{$1}");
              });
            }
            if (src.minzoom != null) vectorOpts.minzoom = src.minzoom;
            if (src.maxzoom != null) vectorOpts.maxzoom = src.maxzoom;
            if (src.bounds) vectorOpts.bounds = src.bounds;
            if (src.promoteId) {
              vectorOpts.promoteId = (typeof src.promoteId === "string")
                ? { settlements: src.promoteId }
                : src.promoteId;
            }
            map.addSource(sourceId, vectorOpts);"""
    if old_vector not in text:
        raise SystemExit("Cannot patch addSourceFromConfig in index.html")
    text = text.replace(old_vector, new_vector, 1)

    old_layers = """        ).then(() => {
          layers.forEach(l => addLayerFromConfig(map, l, layerIdsFilter));
        });"""
    new_layers = """        ).then(() => {
          layers.forEach(l => addLayerFromConfig(map, l, layerIdsFilter));
          layers.forEach(l => {
            if (l.id && l.id.indexOf("settlements-") === 0 && map.getLayer(l.id)) {
              try { map.moveLayer(l.id); } catch (e) {}
            }
          });
        });"""
    if old_layers in text:
        text = text.replace(old_layers, new_layers, 1)

    fixup = VECTOR_FIXUP_JS.read_text(encoding="utf-8")
    needle = '<script id="llmaps-config" type="application/json">'
    if needle in text and "vector_fixup.js" not in text:
        inject = f'<script>{fixup}</script>\n    {needle}'
        text = text.replace(needle, inject, 1)

    html_path.write_text(text, encoding="utf-8")


def patch_index_for_pmtiles(html_path: Path) -> None:
    """Inject pmtiles scripts before map init (LLMaps loads custom JS too late)."""
    protocol_js = PMTILES_PROTOCOL_JS.read_text(encoding="utf-8")
    inject = (
        '<script src="https://unpkg.com/pmtiles@3.2.0/dist/pmtiles.js"></script>\n'
        f"<script>{protocol_js}</script>\n"
        "<script>russiaPatchPmtilesSourceConfig();</script>\n"
        f"{MAPBOX_GL}\n"
        "<script>russiaRegisterPmtilesProtocol();</script>\n"
    )
    text = html_path.read_text(encoding="utf-8")
    if MAPBOX_GL not in text:
        raise SystemExit("Unexpected index.html layout — cannot inject PMTiles")
    text = text.replace(MAPBOX_GL, inject, 1)
    html_path.write_text(text, encoding="utf-8")


def make_source(*, force_geojson: bool = False, force_pmtiles: bool = False):
    if force_geojson and DATA_PATH.is_file():
        return FileSource(id="settlements", path=str(DATA_PATH.resolve()), promote_id="oktmo")
    if force_pmtiles:
        if not PMTILES_PATH.is_file():
            raise SystemExit("Run build_tiles.py first (settlements.pmtiles is missing).")
        return VectorTileSource(
            id="settlements",
            tiles_url="pmtiles://data/settlements.pmtiles",
            promote_id="oktmo",
        )
    if TILEJSON_PATH.is_file() and TILES_DIR.is_dir() and any(TILES_DIR.rglob("*.pbf")):
        return VectorTileSource(
            id="settlements",
            tiles_url="data/tiles/{z}/{x}/{y}.pbf",
            promote_id="oktmo",
        )
    if PMTILES_PATH.is_file():
        return VectorTileSource(
            id="settlements",
            tiles_url="pmtiles://data/settlements.pmtiles",
            promote_id="oktmo",
        )
    if TILES_DIR.is_dir() and any(TILES_DIR.rglob("*.pbf")):
        return VectorTileSource(
            id="settlements",
            tiles_url="data/tiles/{z}/{x}/{y}.pbf",
            promote_id="oktmo",
        )
    if not DATA_PATH.is_file():
        raise SystemExit("Run prepare_data.py (and build_tiles.py for production tiles).")
    return FileSource(id="settlements", path=str(DATA_PATH.resolve()), promote_id="oktmo")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Russia lighting map (index.html)")
    parser.add_argument(
        "--geojson",
        action="store_true",
        help="Use GeoJSON FileSource instead of vector tiles (reliable local dev)",
    )
    parser.add_argument(
        "--pmtiles",
        action="store_true",
        help="Use PMTiles instead of XYZ (the HTTP server must support byte ranges)",
    )
    args = parser.parse_args()
    if args.geojson and args.pmtiles:
        parser.error("--geojson and --pmtiles are mutually exclusive")

    fc = load_points()
    analysis = build_analysis(fc)
    fmt_int = lambda value: f"{value:,}".replace(",", " ")
    pop_max = load_points_meta(fc)
    sqrt_pop_max = math.sqrt(pop_max)
    radius_scale = 1 / math.sqrt(5)
    radius_expr = [
        "interpolate",
        ["linear"],
        ["sqrt", ["max", ["get", "pop"], 1]],
        1,
        4 * radius_scale,
        sqrt_pop_max,
        52 * radius_scale,
    ]
    overview_radius = [
        "interpolate",
        ["linear"],
        ["zoom"],
        2,
        ["*", radius_expr, 0.75],
        6,
        ["*", radius_expr, 1.05],
        7,
        ["*", radius_expr, 1.15],
    ]

    source = make_source(force_geojson=args.geojson, force_pmtiles=args.pmtiles)
    use_vector = isinstance(source, VectorTileSource)
    use_pmtiles = use_vector and source.tiles_url.startswith("pmtiles://")
    layer_kw = {"source_layer": SOURCE_LAYER} if use_vector else {}

    m = Map(
        center=[90.0, 60.0],
        zoom=1.2,
        title="Освещённость улиц населённых пунктов России",
        tiles="osm",
        style_url="https://tiles.openfreemap.org/styles/dark",
        custom_attribution=(
            '© <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a> '
            '© <a href="https://openfreemap.org/" target="_blank">OpenFreeMap</a> '
            '| НП: <a href="https://yandex.ru/company/researches/2021/oikonyms" target="_blank">RussianOikonymsDataset</a> '
            '| <a href="https://github.com/greadr71/LLMaps" target="_blank">LLMaps</a>'
        ),
        embedded=True,
        locale="ru-RU",
    )

    for i, (z_min, z_max, min_pop) in enumerate(LOD_TIERS):
        if z_min < RING_MIN_ZOOM:
            glow_props = {
                "id": f"settlements-glow-{i}",
                "source": source,
                "radius": overview_radius,
                "color": LIGHT_COLOR,
                "opacity": [
                    "interpolate",
                    ["linear"],
                    ["zoom"],
                    2,
                    0.78,
                    6,
                    0.62,
                    7,
                    0.5,
                ],
                "stroke_width": 0,
                "minzoom": z_min,
                "maxzoom": min(z_max or RING_MIN_ZOOM, RING_MIN_ZOOM),
                "filter": [">=", ["to-number", ["get", "pop"]], min_pop],
                **layer_kw,
            }
            m.add_layer(VectorCircleLayer(**glow_props))

        hit_props = {
            "id": f"settlements-hit-{i}",
            "source": source,
            # Keep the invisible interaction target slightly larger than the
            # rendered circle/ring so small settlements are easy to click.
            "radius": ["+", radius_expr, 6],
            "color": "#ffffff",
            "opacity": 0.015,
            "stroke_width": 0,
            "minzoom": z_min,
            "filter": [">=", ["to-number", ["get", "pop"]], min_pop],
            **layer_kw,
        }
        if z_max is not None:
            hit_props["maxzoom"] = z_max
        m.add_layer(VectorCircleLayer(**hit_props))

    m.add_component(
        Popup(
            fields=["name", "light_pct"],
            field_labels={
                "name": "Населённый пункт",
                "light_pct": "Освещённость, %",
            },
        )
    )
    m.add_component(Controls(zoom=True, scale=True, fullscreen=True, hash=True))

    m.embed_data(
        "meta",
        {
            "pop_max": pop_max,
            "ring_min_zoom": RING_MIN_ZOOM,
            "source_layer": SOURCE_LAYER,
            "vector_tiles": use_vector,
        },
    )

    band_rows = "".join(
        f"""<div class="bar-row">
          <div class="bar-label"><span>{band['label']}</span><strong>{band['pct']:.1f}%</strong></div>
          <div class="bar-track"><span style="--bar-value: {band['pct']:.1f}%"></span></div>
          <small>{fmt_int(band['count'])} населённых пунктов</small>
        </div>"""
        for band in analysis["bands"]
    )

    m.add_custom_html(
        f"""
        <a class="skip-link" href="#findings">Перейти к выводам</a>
        <header class="site-header" aria-label="Основная навигация">
          <a class="wordmark" href="#map-root" aria-label="Урбаника Исследования, к карте">Урбаника. Исследования</a>
          <nav class="site-nav" aria-label="Разделы исследования">
            <a href="#map-root">Карта</a>
            <a href="#canvas" data-iframe-target="key-findings-title">Главные выводы</a>
            <a href="#canvas" data-iframe-target="methodology-brief-title">Методология</a>
          </nav>
        </header>

        <section class="hero-copy" aria-labelledby="hero-title">
          <h1 id="hero-title">Освещённость улиц России</h1>
          <p class="hero-lead">Процент освещённых улиц по населённым пунктам, 2025 год. Площадь круга — численность населения</p>
        </section>

        <section class="canvas-section" id="canvas" aria-label="Исследование освещённости">
          <iframe class="research-canvas" src="research.html?embed=1" title="Исследование освещённости российских населённых пунктов" loading="eager"></iframe>
        </section>

        <main id="main-content">
          <section class="numbers-section" aria-labelledby="numbers-title">
            <div class="container">
              <div class="section-heading">
                <h2 id="numbers-title">Свет в цифрах</h2>
                <p class="lead">По длине уличной сети освещено {analysis['weighted_pct']:.1f}% исследованных улиц.</p>
              </div>
              <dl class="stats">
                <div><dt>Населённых пунктов</dt><dd>{fmt_int(analysis['settlements'])}</dd></div>
                <div><dt>Уличная сеть</dt><dd>{analysis['total_km'] / 1000:.1f}<span> тыс. км</span></dd></div>
                <div><dt>Освещено</dt><dd>{analysis['lit_km'] / 1000:.1f}<span> тыс. км</span></dd></div>
                <div><dt>Полная освещённость</dt><dd>{fmt_int(analysis['full_light'])}<span> НП</span></dd></div>
              </dl>
            </div>
          </section>

          <section id="findings" class="findings-section" aria-labelledby="findings-title">
            <div class="container findings-grid">
              <div class="findings-intro">
                <h2 id="findings-title">Размер города меняет картину</h2>
                <p class="lead">Крупные города освещены заметно лучше малых, если считать долю по длине улиц.</p>
              </div>
              <div class="bar-chart" role="img" aria-label="Средняя освещённость по группам численности населения">
                {band_rows}
              </div>
            </div>
            <div class="container conclusion-rows">
              <article>
                <p class="finding-number">17,5 п. п.</p>
                <div><h3>Разрыв между масштабами</h3><p>В городах от 100 тысяч жителей освещено 79,2% улиц. В населённых пунктах от 1 до 10 тысяч, 61,8%.</p></div>
              </article>
              <article>
                <p class="finding-number">87,5%</p>
                <div><h3>Медиана выше среднего</h3><p>Половина населённых пунктов имеет показатель не ниже 87,5%. Длинные сети с низкой освещённостью снижают средневзвешенный результат до {analysis['weighted_pct']:.1f}%.</p></div>
              </article>
              <article>
                <p class="finding-number">{fmt_int(analysis['full_light'])}</p>
                <div><h3>Много одинаковых лидеров</h3><p>Столько населённых пунктов имеют 100%. Поэтому рейтинг по умолчанию показывает города от 100 тысяч жителей.</p></div>
              </article>
            </div>
          </section>

          <section id="ranking" class="ranking-section" aria-labelledby="ranking-title">
            <div class="container">
              <div class="ranking-head">
                <div>
                  <h2 id="ranking-title">Рейтинг населённых пунктов</h2>
                  <p class="lead">Сравните освещённость, население и длину улиц. Заголовки таблицы меняют сортировку.</p>
                </div>
                <div class="ranking-tools">
                  <label for="population-filter">Минимальное население</label>
                  <select id="population-filter" name="population-filter">
                    <option value="100000">100 тыс.</option>
                    <option value="50000">50 тыс.</option>
                    <option value="10000">10 тыс.</option>
                  </select>
                  <label for="ranking-search">Найти город или регион</label>
                  <input id="ranking-search" name="ranking-search" type="search" autocomplete="off" placeholder="Например, Уфа" />
                </div>
              </div>
              <p id="ranking-status" class="ranking-status" aria-live="polite">Загружаем рейтинг…</p>
              <div class="table-wrap" tabindex="0" aria-label="Прокручиваемая таблица рейтинга">
                <table>
                  <thead><tr>
                    <th scope="col">Место</th>
                    <th scope="col"><button type="button" data-sort="name">Населённый пункт</button></th>
                    <th scope="col"><button type="button" data-sort="region">Регион</button></th>
                    <th scope="col" class="num"><button type="button" data-sort="pop">Население</button></th>
                    <th scope="col" class="num" aria-sort="descending"><button type="button" data-sort="light_pct">Освещённость</button></th>
                    <th scope="col" class="num"><button type="button" data-sort="total_km">Улицы, км</button></th>
                  </tr></thead>
                  <tbody id="ranking-body"></tbody>
                </table>
              </div>
              <button id="ranking-more" class="button button--quiet ranking-more" type="button" hidden>Показать ещё</button>
            </div>
          </section>

          <section id="method" class="method-section" aria-labelledby="method-title">
            <div class="container method-grid">
              <h2 id="method-title">Как читать исследование</h2>
              <div class="method-copy">
                <p>Показатель равен отношению длины освещённых улиц к общей длине уличной сети. Общий результат и группы населения взвешены по длине улиц.</p>
                <p>В таблицу вошли {fmt_int(analysis['ranking_count'])} населённых пунктов от 10 тысяч жителей. Карта показывает все записи с координатами и известным показателем освещённости.</p>
                <p>Сравнение описывает данные, но не объясняет причины различий. Регион, климат, плотность застройки и качество исходных реестров требуют отдельного анализа.</p>
              </div>
            </div>
          </section>
        </main>

        <footer class="site-footer">
          <div class="container footer-grid">
            <p class="footer-mark">Урбаника.</p>
            <p>Исследование освещённости улиц России</p>
            <a href="#map-root">Вернуться к карте</a>
          </div>
        </footer>
        """
    )

    m.add_custom_js(LOD_JS)
    m.add_custom_js(OVERLAY_JS)
    m.add_custom_js(LANDING_JS)
    m.save(str(OUT_HTML))
    patch_index_landing_assets(OUT_HTML)
    patch_index_globe_presentation(OUT_HTML)
    if use_pmtiles:
        patch_index_map_libre_runtime(OUT_HTML)
        patch_index_for_pmtiles(OUT_HTML)
    elif use_vector:
        patch_index_vector_source(OUT_HTML)
        patch_index_map_libre_runtime(OUT_HTML)
    mode = (
        "vector XYZ tiles"
        if use_vector and not use_pmtiles
        else ("PMTiles" if use_vector else "GeoJSON fallback")
    )
    print(f"Saved {OUT_HTML} ({mode})")


if __name__ == "__main__":
    main()
