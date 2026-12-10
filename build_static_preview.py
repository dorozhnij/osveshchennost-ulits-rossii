"""Static PNG preview of Russia settlements by street-lighting share (test)."""

from __future__ import annotations

import json
import os
from pathlib import Path

# Matplotlib needs a writable config dir in sandboxed runs
os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parent / ".mplconfig"))

import matplotlib.pyplot as plt
import numpy as np

DATA_PATH = Path(__file__).resolve().parent / "data" / "points.geojson"
OUT_PATH = Path(__file__).resolve().parent / "preview_russia.png"


def main() -> None:
    if not DATA_PATH.is_file():
        raise SystemExit("Run prepare_data.py first.")

    with DATA_PATH.open(encoding="utf-8") as f:
        fc = json.load(f)

    lons, lats, colors, sizes = [], [], [], []
    for ft in fc["features"]:
        lon, lat = ft["geometry"]["coordinates"]
        p = ft["properties"]
        pct = p.get("light_pct")
        pop = max(float(p.get("pop") or 0), 1.0)
        lons.append(lon)
        lats.append(lat)
        if pct is None:
            colors.append("#3a3a3a")
        else:
            t = max(0.0, min(100.0, float(pct))) / 100.0
            colors.append((0.15 + 0.85 * t, 0.12 + 0.76 * t, 0.02, 0.55))
        sizes.append(0.15 + 2.2 * np.sqrt(pop / 1_000_000))

    fig, ax = plt.subplots(figsize=(14, 8), facecolor="#0a0a0a")
    ax.set_facecolor("#0a0a0a")
    ax.scatter(lons, lats, c=colors, s=sizes, linewidths=0, rasterized=True)
    ax.set_xlim(19, 180)
    ax.set_ylim(41, 82)
    ax.set_aspect(1.8)
    ax.axis("off")
    ax.set_title(
        "Освещённость улиц населённых пунктов России (тест)\n"
        "цвет и яркость — доля освещённых улиц, размер — население",
        color="#f5f5f5",
        fontsize=13,
        loc="left",
        pad=12,
    )
    fig.tight_layout()
    fig.savefig(OUT_PATH, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved {OUT_PATH}")


if __name__ == "__main__":
    main()