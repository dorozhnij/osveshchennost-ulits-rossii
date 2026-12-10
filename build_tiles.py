"""Build PMTiles vector tiles from points.geojson (tippecanoe + pmtiles CLI)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parent
GEOJSON = DIR / "data" / "points.geojson"
TILES_DIR = DIR / "data" / "tiles"
TILEJSON_PATH = DIR / "data" / "tiles.json"
MBTILES = DIR / "data" / "settlements.mbtiles"
PMTILES = DIR / "data" / "settlements.pmtiles"
SOURCE_LAYER = "settlements"

INCLUDE_PROPS = [
    "oktmo",
    "name",
    "np_label",
    "region",
    "rayon",
    "pop",
    "light_pct",
    "total_km",
    "lit_km",
    "match",
]


def require_tools() -> tuple[str, str]:
    tippecanoe = shutil.which("tippecanoe")
    pmtiles = shutil.which("pmtiles")
    if not tippecanoe:
        raise SystemExit("Install tippecanoe (e.g. brew install tippecanoe)")
    if not pmtiles:
        raise SystemExit("Install pmtiles CLI (e.g. brew install pmtiles)")
    return tippecanoe, pmtiles


def main() -> None:
    if not GEOJSON.is_file():
        raise SystemExit("Run prepare_data.py first.")

    tippecanoe, pmtiles_cli = require_tools()
    MBTILES.parent.mkdir(parents=True, exist_ok=True)

    if TILES_DIR.exists():
        import shutil as _shutil

        _shutil.rmtree(TILES_DIR)

    def tippecanoe_base() -> list[str]:
        args = [
            tippecanoe,
            "-z10",
            "-Z0",
            "--drop-densest-as-needed",
            "--extend-zooms-if-still-dropping",
            "-l",
            SOURCE_LAYER,
            "-r1",
            "--no-feature-limit",
            "--no-tile-size-limit",
            "--no-tile-compression",
            "--force",
        ]
        for prop in INCLUDE_PROPS:
            args.extend(["--include", prop])
        args.append(str(GEOJSON))
        return args

    print("Running tippecanoe → XYZ directory…")
    subprocess.run([*tippecanoe_base(), "-e", str(TILES_DIR)], check=True)

    print("Running tippecanoe → MBTiles / PMTiles…")
    subprocess.run([*tippecanoe_base(), "-o", str(MBTILES)], check=True)
    subprocess.run([pmtiles_cli, "convert", str(MBTILES), str(PMTILES)], check=True)
    MBTILES.unlink(missing_ok=True)

    write_tilejson(TILES_DIR)
    print(f"Wrote {TILES_DIR}, {TILEJSON_PATH}, {PMTILES} (layer={SOURCE_LAYER})")


def write_tilejson(tiles_dir: Path) -> None:
    meta_path = tiles_dir / "metadata.json"
    if not meta_path.is_file():
        raise SystemExit(f"Missing {meta_path} after tippecanoe.")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    bounds = [float(x) for x in meta["bounds"].split(",")]
    vector_layers = json.loads(meta["json"]).get("vector_layers", [])
    tilejson = {
        "tilejson": "3.0.0",
        "name": SOURCE_LAYER,
        "description": "Russia settlements — street lighting (Urbánika)",
        "version": "1.0.0",
        "scheme": "xyz",
        "tiles": ["./tiles/{z}/{x}/{y}.pbf"],
        "minzoom": int(meta["minzoom"]),
        "maxzoom": int(meta["maxzoom"]),
        "bounds": bounds,
        "center": [float(x) for x in meta["center"].split(",")],
        "vector_layers": vector_layers,
    }
    TILEJSON_PATH.write_text(json.dumps(tilejson, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()