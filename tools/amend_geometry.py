"""Independent collision geometry for the Arena Blockout Package amendment
(work performed 04-08-2026, filed under the inherited 2026-08-05 package
folder).

STANDING RULE this module exists to honour (game/CLAUDE.md): a verification
oracle must be independent of the code under test. `amend_generate_masks.py`
is the code under test here — this module does NOT import it or share any of
its drawing logic. It re-reads the staged PNGs as raw pixels from disk and
independently reconstructs the SAME seven-source-pixel wall/fence
ground-contact algorithm game/src/arena.js's sourceMaskData() and
game/tools/c9b_oracle.py both implement (reproducing a documented, spec'd
algorithm independently is not the same thing as sharing code with the
generator under test — c9b_oracle.py does exactly this against the shipped
masks and is the project's own established pattern for this).

Boundary policy applied here is the AMENDMENT's adopted default (blocker 3):
no blanket rows-0-2 decorative exclusion, true outer world bounds only.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image

from amend_common import (
    COLS, EPS, PACKAGE_DIR, PLAYER_RADIUS, ROWS, SOURCE_TILE, TILE,
    is_bush, is_wall, is_water, load_approved_grid,
)

MASK_DIR = PACKAGE_DIR / "A6-staged-masks"
WORLD_W = COLS * TILE
WORLD_H = ROWS * TILE
PLAYABLE_TOP = 0.0   # AMENDMENT boundary policy: no decorative-row exclusion


def read_gray(path) -> np.ndarray:
    img = Image.open(path).convert("L")
    return np.asarray(img)


def read_alpha(path) -> np.ndarray:
    img = Image.open(path).convert("RGBA")
    return np.asarray(img)[:, :, 3]


def build_wall_contact_band(grid: list[str], wall_px: np.ndarray, foliage_alpha: np.ndarray) -> np.ndarray:
    """Independently reproduces the seven-source-pixel ground-contact band:
    for every authored '#' cell, scan each source column for its bottommost
    non-foliage-owned solid pixel, then mark a 7px band ending there."""
    h, w = wall_px.shape
    contact = np.zeros_like(wall_px, dtype=bool)
    for r, row in enumerate(grid):
        y0, y1 = r * SOURCE_TILE, min(h, (r + 1) * SOURCE_TILE)
        if y0 >= h:
            break
        for c, ch in enumerate(row):
            if ch != "#":
                continue
            x0, x1 = c * SOURCE_TILE, min(w, (c + 1) * SOURCE_TILE)
            if x0 >= w:
                continue
            for sx in range(x0, x1):
                col = wall_px[y0:y1, sx]
                fol = foliage_alpha[y0:y1, sx]
                on = np.flatnonzero((col > 20) & (fol <= 16))
                if on.size == 0:
                    continue
                bottom = y0 + int(on[-1])
                ys = np.arange(max(y0, bottom - 6), bottom + 1)
                keep = foliage_alpha[ys, sx] <= 16
                contact[ys[keep], sx] = True
    return contact


class Geometry:
    def __init__(self, grid: list[str], props: list[dict]):
        self.grid = grid
        self.props = props   # [{id,x,y,radius}] in WORLD px (TILE-scale), already-KEEP-filtered
        self.wall_px = read_gray(MASK_DIR / "blockout-mask-wall.png")
        self.lake_px = read_gray(MASK_DIR / "blockout-mask-lake.png")
        self.foliage_alpha = read_alpha(MASK_DIR / "blockout-mask-foliage.png")
        assert self.wall_px.shape == self.lake_px.shape == self.foliage_alpha.shape, \
            "staged masks are not one shared resolution"
        self.lake_solid = self.lake_px > 20
        self.wall_contact = build_wall_contact_band(grid, self.wall_px, self.foliage_alpha)

    def _circle_hits(self, mask: np.ndarray, x: float, y: float, radius: float) -> bool:
        sx = x * SOURCE_TILE / TILE
        sy = y * SOURCE_TILE / TILE
        sr = radius * SOURCE_TILE / TILE
        x0 = max(0, int(math.floor(sx - sr))); x1 = min(mask.shape[1] - 1, int(math.ceil(sx + sr)))
        y0 = max(0, int(math.floor(sy - sr))); y1 = min(mask.shape[0] - 1, int(math.ceil(sy + sr)))
        if x0 > x1 or y0 > y1:
            return True
        yy, xx = np.ogrid[y0:y1 + 1, x0:x1 + 1]
        dx = np.maximum(0, np.abs(xx + 0.5 - sx) - 0.5)
        dy = np.maximum(0, np.abs(yy + 0.5 - sy) - 0.5)
        inside = dx ** 2 + dy ** 2 <= sr ** 2
        return bool(np.any(mask[y0:y1 + 1, x0:x1 + 1] & inside))

    def body_category(self, x: float, y: float, radius: float = PLAYER_RADIUS,
                       extra_blocker: tuple[float, float, float] | None = None) -> str:
        if x - radius < EPS or x + radius > WORLD_W - EPS or \
           y - radius < PLAYABLE_TOP + EPS or y + radius > WORLD_H - EPS:
            return "playable-boundary"
        if self._circle_hits(self.lake_solid, x, y, radius):
            return "lake-contact"
        if self._circle_hits(self.wall_contact, x, y, radius):
            return "wall/fence-contact"
        for p in self.props:
            if math.hypot(x - p["x"], y - p["y"]) < radius + p["radius"] - EPS:
                return f"prop:{p['id']}"
        if extra_blocker:
            bx, by, br = extra_blocker
            if math.hypot(x - bx, y - by) < radius + br - EPS:
                return "negative-control-blocker"
        return "walkable"

    def body_playable(self, x: float, y: float, radius: float = PLAYER_RADIUS, **kw) -> bool:
        return self.body_category(x, y, radius, **kw) == "walkable"

    def swept_body_valid(self, x0, y0, x1, y1, radius=PLAYER_RADIUS, step=2.0, **kw) -> bool:
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(math.ceil(d / step)))
        return all(
            self.body_playable(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, radius, **kw)
            for i in range(n + 1)
        )

    @staticmethod
    def centre(c: int, r: int) -> tuple[float, float]:
        return c * TILE + TILE / 2, r * TILE + TILE / 2

    def cell_open(self, c: int, r: int, extra_blocker=None) -> bool:
        if not (0 <= c < COLS and 0 <= r < ROWS):
            return False
        return self.body_playable(*self.centre(c, r), extra_blocker=extra_blocker)

    def edge_open(self, c: int, r: int, nc: int, nr: int, extra_blocker=None) -> bool:
        if abs(nc - c) + abs(nr - r) != 1:
            return False
        if not self.cell_open(c, r, extra_blocker) or not self.cell_open(nc, nr, extra_blocker):
            return False
        return self.swept_body_valid(*self.centre(c, r), *self.centre(nc, nr), extra_blocker=extra_blocker)

    def reachable_component(self, start: tuple[int, int], extra_blocker=None) -> set[tuple[int, int]]:
        if not self.cell_open(*start, extra_blocker=extra_blocker):
            return set()
        seen = {start}
        queue = [start]
        for c, r in queue:
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = (c + dc, r + dr)
                if nxt in seen or not self.edge_open(c, r, *nxt, extra_blocker=extra_blocker):
                    continue
                seen.add(nxt)
                queue.append(nxt)
        return seen

    def is_cover(self, c: int, r: int) -> bool:
        return is_wall(self.grid, c, r) or is_water(self.grid, c, r) or is_bush(self.grid, c, r)
