"""LLMaps circle layer with optional vector-tile source-layer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from llmaps.layers import CircleLayer


@dataclass
class VectorCircleLayer(CircleLayer):
    """CircleLayer that sets MapLibre ``source-layer`` for vector tile sources."""

    source_layer: str = ""

    def to_dict(self) -> dict[str, Any]:
        out = super().to_dict()
        if self.source_layer:
            out["source-layer"] = self.source_layer
        return out