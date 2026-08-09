"""Shared loaders for the Arena Blockout Package amendment scripts
(work performed 04-08-2026, filed under the inherited 2026-08-05 package
folder — see ARENA-BLOCKOUT-PACKAGE-RECORD.md's AMENDMENT section).

Reads the APPROVED trace grid and prop table from the package folder — NOT
from game/data/arena.js, which is intentionally untouched this pass. Nothing
here imports or calls runtime JavaScript; every downstream script builds its
own independent read of pixels/grid, per the project's standing
independent-oracle rule (game/CLAUDE.md).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]           # game/
PROJECT = ROOT.parent                                         # Brawl & Seek/
PACKAGE_DIR = PROJECT / "Art" / "2026-08-05 - Arena Blockout Package"
APPROVED_TRACE = PACKAGE_DIR / "01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt"
PROP_TABLE = PACKAGE_DIR / "05-prop-decision-table.json"

COLS, ROWS = 50, 27
SOURCE_TILE = 43          # px per source cell, matches world_mask_wall/lake/d025 convention
TILE = 64                 # CFG.tile (game/src/config.js)
PLAYER_RADIUS = TILE * 0.34  # CFG.playerRadius fraction (game/src/config.js)
EPS = 0.01

# ---- Amendment blocker 3: adopted boundary policy (see AMENDMENT §3) ----
# Recommended default ADOPTED unless evidence forbids. amend_border_footage_scan.py
# sampled Tessa's own Acid Lakes footage at 4s intervals across its full 135.3s
# length; no frame decisively shows the top border acting as a solid hedge (the
# only near-edge structure previously noted in ANY capture was a right-edge
# rocky/spiked boundary in an unrelated Leon capture, not this map's top border).
# No contradicting evidence found -> the default applies exactly as specified:
BOUNDARY_POLICY = {
    "id": "amendment-04-08-2026-default",
    "blanket_rows_0_2_exclusion": False,   # REMOVED — was isDecorative(c,r) = r<=2
    "true_outer_world_bounds_enforced": True,
    "traced_bush_row0_walkable": True,     # ordinary walkable bush, not reclassified to solid
    "evidence": (
        "amend_border_footage_scan.py sampled 34 frames at 4s intervals across the full "
        "135.3s 'Acid Lakes bot match' recording. No sampled frame shows the map's top "
        "border acting as a solid hedge (or any frame reaching that specific edge with "
        "enough clarity to judge). This is a genuine limit of the available footage, not "
        "a contradiction of the default -> the plan's recommended default is adopted."
    ),
}


def load_approved_grid() -> list[str]:
    text = APPROVED_TRACE.read_text(encoding="utf-8")
    rows: dict[int, str] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(\d{1,2}) (.{%d})$" % COLS, line)
        if m:
            rows[int(m.group(1))] = m.group(2)
    if len(rows) != ROWS:
        raise RuntimeError(f"expected {ROWS} grid rows, parsed {len(rows)}")
    return [rows[i] for i in range(ROWS)]


def grid_hash(grid: list[str]) -> str:
    return hashlib.sha256("\n".join(grid).encode("utf-8")).hexdigest()


def policy_hash(policy: dict = BOUNDARY_POLICY) -> str:
    canonical = json.dumps({k: v for k, v in policy.items() if k != "evidence"}, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def combined_spec_hash(grid: list[str], policy: dict = BOUNDARY_POLICY) -> str:
    """The single hash a runtime loader would stamp-check: grid content + the
    boundary-policy id it was generated against. Changing either invalidates
    staged masks generated under the old combination."""
    return hashlib.sha256((grid_hash(grid) + "|" + policy["id"]).encode("utf-8")).hexdigest()


def load_props_source() -> list[dict]:
    return json.loads(PROP_TABLE.read_text(encoding="utf-8"))


def is_wall(grid: list[str], c: int, r: int) -> bool:
    return 0 <= r < ROWS and 0 <= c < COLS and grid[r][c] == "#"


def is_water(grid: list[str], c: int, r: int) -> bool:
    return 0 <= r < ROWS and 0 <= c < COLS and grid[r][c] == "~"


def is_bush(grid: list[str], c: int, r: int) -> bool:
    return 0 <= r < ROWS and 0 <= c < COLS and grid[r][c] == "b"


def in_bounds(c: int, r: int) -> bool:
    return 0 <= c < COLS and 0 <= r < ROWS
