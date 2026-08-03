"""Independent Directive 028AG-C9B movement oracle.

This module reads the authored grid, primary wall/lake masks, accepted C8
foliage alpha and prop ledger directly. It never imports runtime JavaScript or
the shipped SDF. Tests use it to judge the complete body authority rather than
repeating Arena.isPlayableBody().
"""

from __future__ import annotations

from functools import lru_cache
import hashlib
import math
from pathlib import Path
import re

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
TILE = 64.0
SOURCE_TILE = 43.0
PLAYER_RADIUS = TILE * 0.34
PLAYABLE_TOP = TILE * 3
EPS = 0.01


def _grid() -> list[str]:
    text = (ROOT / "data/arena.js").read_text(encoding="utf-8")
    block = re.search(r"grid:\s*\[(.*?)\],\s*\n\s*surfaces:", text, re.S)
    if not block:
        raise RuntimeError("Could not read the authored arena grid")
    return re.findall(r"'([^']+)'", block.group(1))


def _props() -> list[dict]:
    text = (ROOT / "data/arena.js").read_text(encoding="utf-8")
    found = re.findall(
        r"\{\s*id:\s*'([^']+)',\s*kind:\s*'([^']+)',\s*"
        r"x:\s*([\d.]+),\s*y:\s*([\d.]+),\s*radius:\s*([\d.]+)\s*\}",
        text,
    )
    return [
        {
            "id": item_id,
            "kind": kind,
            "x": float(x) * TILE / SOURCE_TILE,
            "y": float(y) * TILE / SOURCE_TILE,
            "radius": float(radius) * TILE / SOURCE_TILE,
        }
        for item_id, kind, x, y, radius in found
    ]


GRID = _grid()
ROWS = len(GRID)
COLS = len(GRID[0])
WORLD_W = COLS * TILE
WORLD_H = ROWS * TILE
PROPS = _props()

WALL_PATH = ROOT / "assets/world/d003-mask-wall.png"
LAKE_PATH = ROOT / "assets/world/d003-mask-lake.png"
FOLIAGE_PATH = (
    ROOT / "assets/world/v55-d028ag-repaired-foreground-2150x1161-c8-v2.png"
)
FIELD_PATH = ROOT / "assets/world/v55-d028b-collision-field.png"

WALL = cv2.imread(str(WALL_PATH), cv2.IMREAD_GRAYSCALE)
LAKE = cv2.imread(str(LAKE_PATH), cv2.IMREAD_GRAYSCALE)
FOLIAGE = cv2.imread(str(FOLIAGE_PATH), cv2.IMREAD_UNCHANGED)
FIELD = cv2.imread(str(FIELD_PATH), cv2.IMREAD_UNCHANGED)
if WALL is None or LAKE is None or FOLIAGE is None or FIELD is None:
    raise RuntimeError("One or more C9B primary collision sources are missing")
if FOLIAGE.shape[:2] != WALL.shape or LAKE.shape != WALL.shape:
    raise RuntimeError("C9B collision sources do not share one source resolution")

FOLIAGE_ALPHA = FOLIAGE[:, :, 3]
LAKE_SOLID = LAKE > 20
WALL_CONTACT = np.zeros_like(LAKE_SOLID)
FIELD_DISTANCE = (
    ((FIELD[:, :, 2].astype(np.uint16) << 8) | FIELD[:, :, 1].astype(np.uint16))
    .astype(np.float64)
    / 16.0
)

# Independently rebuild the authorised seven-source-pixel wall/fence contact
# band. Only authored # cells may contribute. Complete accepted-C8 foliage
# pixels are subtracted before the band is formed; lakes are not involved here.
for row, line in enumerate(GRID):
    if (row + 1) * int(SOURCE_TILE) > WALL.shape[0]:
        break
    for col, value in enumerate(line):
        if value != "#" or (col + 1) * int(SOURCE_TILE) > WALL.shape[1]:
            continue
        x0, x1 = col * 43, (col + 1) * 43
        y0, y1 = row * 43, (row + 1) * 43
        for source_x in range(x0, x1):
            candidates = np.flatnonzero(
                (WALL[y0:y1, source_x] > 20)
                & (FOLIAGE_ALPHA[y0:y1, source_x] <= 16)
            )
            if candidates.size == 0:
                continue
            bottom = y0 + int(candidates[-1])
            ys = np.arange(max(y0, bottom - 6), bottom + 1)
            keep = FOLIAGE_ALPHA[ys, source_x] <= 16
            WALL_CONTACT[ys[keep], source_x] = True


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tile_value(col: int, row: int) -> str | None:
    if row < 0 or row >= ROWS or col < 0 or col >= COLS:
        return None
    return GRID[row][col]


def decorative(col: int, row: int) -> bool:
    return 0 <= col < COLS and 0 <= row <= 2


def _circle_hits(mask: np.ndarray, x: float, y: float, radius: float) -> bool:
    source_x = x * SOURCE_TILE / TILE
    source_y = y * SOURCE_TILE / TILE
    source_radius = radius * SOURCE_TILE / TILE
    x0 = max(0, int(math.floor(source_x - source_radius)))
    x1 = min(mask.shape[1] - 1, int(math.ceil(source_x + source_radius)))
    y0 = max(0, int(math.floor(source_y - source_radius)))
    y1 = min(mask.shape[0] - 1, int(math.ceil(source_y + source_radius)))
    if x0 > x1 or y0 > y1:
        return True
    yy, xx = np.ogrid[y0 : y1 + 1, x0 : x1 + 1]
    dx = np.maximum(0, np.abs(xx + 0.5 - source_x) - 0.5)
    dy = np.maximum(0, np.abs(yy + 0.5 - source_y) - 0.5)
    inside = dx**2 + dy**2 <= source_radius**2
    return bool(np.any(mask[y0 : y1 + 1, x0 : x1 + 1] & inside))


def body_category(
    x: float,
    y: float,
    radius: float = PLAYER_RADIUS,
    *,
    ignore_lake: bool = False,
    extra_blocker: tuple[float, float, float] | None = None,
) -> str:
    if (
        x - radius < EPS
        or x + radius > WORLD_W - EPS
        or y - radius < PLAYABLE_TOP + EPS
        or y + radius > WORLD_H - EPS
    ):
        return "playable-boundary"
    if not ignore_lake and _circle_hits(LAKE_SOLID, x, y, radius):
        return "lake-contact"
    if _circle_hits(WALL_CONTACT, x, y, radius):
        return "wall/fence-contact"
    for prop in PROPS:
        if math.hypot(x - prop["x"], y - prop["y"]) < (
            radius + prop["radius"] - EPS
        ):
            return f"prop:{prop['id']}"
    if extra_blocker:
        bx, by, br = extra_blocker
        if math.hypot(x - bx, y - by) < radius + br - EPS:
            return "negative-control-corridor-blocker"
    return "walkable"


def body_playable(
    x: float,
    y: float,
    radius: float = PLAYER_RADIUS,
    **kwargs,
) -> bool:
    return body_category(x, y, radius, **kwargs) == "walkable"


def swept_body_valid(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float = PLAYER_RADIUS,
    *,
    step: float = 2.0,
    **kwargs,
) -> bool:
    distance = math.hypot(x1 - x0, y1 - y0)
    samples = max(1, int(math.ceil(distance / step)))
    return all(
        body_playable(
            x0 + (x1 - x0) * index / samples,
            y0 + (y1 - y0) * index / samples,
            radius,
            **kwargs,
        )
        for index in range(samples + 1)
    )


def centre(col: int, row: int) -> tuple[float, float]:
    return col * TILE + TILE / 2, row * TILE + TILE / 2


@lru_cache(maxsize=None)
def cell_open(col: int, row: int) -> bool:
    if decorative(col, row) or tile_value(col, row) is None:
        return False
    return body_playable(*centre(col, row))


@lru_cache(maxsize=None)
def edge_open(col: int, row: int, next_col: int, next_row: int) -> bool:
    if abs(next_col - col) + abs(next_row - row) != 1:
        return False
    if not cell_open(col, row) or not cell_open(next_col, next_row):
        return False
    return swept_body_valid(*centre(col, row), *centre(next_col, next_row))


def reachable_component(start: tuple[int, int]) -> set[tuple[int, int]]:
    if not cell_open(*start):
        return set()
    seen = {start}
    queue = [start]
    for col, row in queue:
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = col + dc, row + dr
            if nxt in seen or not edge_open(col, row, *nxt):
                continue
            seen.add(nxt)
            queue.append(nxt)
    return seen


def old_field_distance(x: float, y: float) -> float:
    source_x = min(FIELD.shape[1] - 1, max(0.0, x * SOURCE_TILE / TILE))
    source_y = min(FIELD.shape[0] - 1, max(0.0, y * SOURCE_TILE / TILE))
    x0, y0 = int(math.floor(source_x)), int(math.floor(source_y))
    x1, y1 = min(FIELD.shape[1] - 1, x0 + 1), min(FIELD.shape[0] - 1, y0 + 1)
    tx, ty = source_x - x0, source_y - y0
    top = FIELD_DISTANCE[y0, x0] + (
        FIELD_DISTANCE[y0, x1] - FIELD_DISTANCE[y0, x0]
    ) * tx
    bottom = FIELD_DISTANCE[y1, x0] + (
        FIELD_DISTANCE[y1, x1] - FIELD_DISTANCE[y1, x0]
    ) * tx
    return float(top + (bottom - top) * ty)


def old_field_blocks(x: float, y: float, radius: float = PLAYER_RADIUS) -> bool:
    return old_field_distance(x, y) < radius * SOURCE_TILE / TILE - 0.01
