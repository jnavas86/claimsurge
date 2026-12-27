"""The storm's path: a home is in it when it is within damage_half_width_km of the storm's center line."""

import json
import math
from functools import cache
from pathlib import Path

STORM = Path(__file__).parents[1] / "data" / "storm.json"


@cache
def load() -> dict:
    return json.loads(STORM.read_text(encoding="utf-8"))


def km_from_center(lat: float, lon: float, storm: dict) -> float:
    start, end = storm["center_line"]
    # A flat map around the storm, accurate enough for one county. The made-up data was measured the same way.
    km_per_lat, km_per_lon = 110.57, 111.32 * math.cos(math.radians((start["lat"] + end["lat"]) / 2))
    px, py = (lon - start["lon"]) * km_per_lon, (lat - start["lat"]) * km_per_lat
    dx, dy = (end["lon"] - start["lon"]) * km_per_lon, (end["lat"] - start["lat"]) * km_per_lat
    along = max(0.0, min(1.0, (px * dx + py * dy) / (dx * dx + dy * dy)))
    return round(math.hypot(px - along * dx, py - along * dy), 2)


def in_path(home: dict, storm: dict) -> bool:
    return km_from_center(home["lat"], home["lon"], storm) <= storm["damage_half_width_km"]
