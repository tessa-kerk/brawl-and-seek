"""Independent zero-prop oracle for the promoted blockout authority.

Derived from:
- approved 50×27 blockout trace (`01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt`)
- staged mask assets from `game/assets/world/blockout` (wall/lake/foliage)
- A20 zero-prop authority output (`A20-zero-prop-oracle-final-authority.json`),
  which states the adopted reachable component size (1,162) for the promoted
  zero-prop policy.
"""

from __future__ import annotations

import json
from pathlib import Path

import amend_common
import amend_geometry

PROJECT_ROOT = Path(__file__).resolve().parents[1]  # Brawl & Seek/game

BOUNDARY_POLICY_ID = amend_common.BOUNDARY_POLICY["id"]
ROWS = amend_common.ROWS
COLS = amend_common.COLS
TILE = amend_common.TILE
PLAYER_RADIUS = amend_common.PLAYER_RADIUS
WORLD_W = COLS * TILE
WORLD_H = ROWS * TILE
PLAYABLE_TOP = amend_geometry.PLAYABLE_TOP

GRID = amend_common.load_approved_grid()
GRID_SHA256 = amend_common.grid_hash(GRID)
A20_AUTHORITY = json.loads(
    (amend_common.PACKAGE_DIR / "A20-zero-prop-oracle-final-authority.json").read_text(
        encoding="utf-8"
    )
)
A20_REACHABLE_CELLS = A20_AUTHORITY["reachable_cells"]

BLOCKOUT_MASK_DIR = PROJECT_ROOT / "assets/world/blockout"
MASK_MANIFEST = json.loads((BLOCKOUT_MASK_DIR / "manifest.json").read_text(encoding="utf-8"))
STAGED_MASK_HASHES = {
    "wall_sha": MASK_MANIFEST["images"]["wall"]["sha256"],
    "lake_sha": MASK_MANIFEST["images"]["lake"]["sha256"],
    "foliage_sha": MASK_MANIFEST["images"]["foliage"]["sha256"],
    "input_spec_sha": MASK_MANIFEST.get("input_spec_hash"),
}

# Use the same zero-prop collision implementation as amendment proofs,
# but pointed at the promoted blockout masks that runtime reads from
# `game/assets/world/blockout` when the bundle is blockout/zero-prop.
amend_geometry.MASK_DIR = BLOCKOUT_MASK_DIR
_ORACLE = amend_geometry.Geometry(GRID, [])


def centre(col: int, row: int) -> tuple[float, float]:
    return _ORACLE.centre(col, row)


def body_category(x: float, y: float, radius: float = PLAYER_RADIUS, **kwargs) -> str:
    return _ORACLE.body_category(x, y, radius, **kwargs)


def body_playable(x: float, y: float, radius: float = PLAYER_RADIUS, **kwargs) -> bool:
    return _ORACLE.body_playable(x, y, radius, **kwargs)


def swept_body_valid(x0: float, y0: float, x1: float, y1: float, radius: float = PLAYER_RADIUS, **kwargs) -> bool:
    return _ORACLE.swept_body_valid(x0, y0, x1, y1, radius, **kwargs)


def reachable_component(start: tuple[int, int]) -> set[tuple[int, int]]:
    return _ORACLE.reachable_component(start)


def cell_open(col: int, row: int) -> bool:
    return _ORACLE.cell_open(col, row)


def edge_open(col: int, row: int, next_col: int, next_row: int) -> bool:
    return _ORACLE.edge_open(col, row, next_col, next_row)


def is_cover(col: int, row: int) -> bool:
    return _ORACLE.is_cover(col, row)


def tile_to_world_center(col: int, row: int) -> tuple[float, float]:
    return centre(col, row)


def _in_bounds(col: int, row: int) -> bool:
    return 0 <= col < COLS and 0 <= row < ROWS


def _first_row0_walkable_bush() -> tuple[int, int]:
    for col in range(COLS):
        if _ORACLE.grid[0][col] == "b" and body_playable(*centre(col, 0)):
            return col, 0
    raise RuntimeError("no row-0 walkable bush tile found in blockout grid")


def _first_open_cells_for_audit() -> tuple[tuple[int, int], tuple[int, int]]:
    spawn_candidates = [(27, 8), (28, 8), (29, 8), (27, 9), (26, 8)]
    floor_tiles: list[tuple[int, int]] = []
    for c, r in spawn_candidates:
        if cell_open(c, r):
            floor_tiles.append((c, r))
    if len(floor_tiles) < 2:
        raise RuntimeError("insufficient open spawn-adjacent tiles in blockout grid")
    return floor_tiles[0], floor_tiles[1]


def _discover_negative_control_pair() -> tuple[tuple[int, int], tuple[int, int]]:
    for row in range(ROWS):
        for col in range(COLS):
            if not cell_open(col, row):
                continue
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nc, nr = col + dc, row + dr
                if not _in_bounds(nc, nr) or cell_open(nc, nr):
                    continue
                return (col, row), (nc, nr)
    raise RuntimeError("could not find a walkable tile with a blocked neighbour in blockout grid")


def _discover_spawn() -> tuple[int, int]:
    for candidate in [(27, 8), (28, 8), (29, 8), (27, 9), (26, 8)]:
        if cell_open(*candidate):
            return candidate
    raise RuntimeError("no candidate spawn tile is walkable in promoted blockout grid")


ROW0_BUSH_TILE = _first_row0_walkable_bush()
SOURCE_AUTHORITY_FLOOR_TILES = _first_open_cells_for_audit()
NEGATIVE_CONTROL_WALK_TILE, NEGATIVE_CONTROL_WALL_TILE = _discover_negative_control_pair()
SPAWN_TILE = _discover_spawn()
REACHABLE_COMPONENT = _ORACLE.reachable_component(SPAWN_TILE)
