"""Shared loaders for the Arena Blockout Package PREFLIGHT-CORRECTION round
(work performed 04-08-2026, real date; filed under the inherited 2026-08-05
package folder, per Tessa's standing instruction not to rename it).

This preflight round corrects seven problems found in the prior AMENDMENT
pass (see ARENA-BLOCKOUT-PACKAGE-RECORD.md's AMENDMENT section). It does NOT
touch game/src/, game/data/, game/assets/, index.html or css. Additive
game/tools/ scripts + package-folder files only. $0 spend.

Reuses amend_common.py / amend_geometry.py (already-filed, already-reviewed
independent geometry/collision code) rather than re-deriving the same
algorithm a third time — this is loading the SAME shared plumbing the
amendment scripts already used, not the code-under-test for any oracle in
this round (item 2's corrected oracle is a NEW independent script, see
preflight_negative_controls.py's own docstring for why that one stays
independent).
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]            # game/
PROJECT = ROOT.parent                                          # Brawl & Seek/
PACKAGE_DIR = PROJECT / "Art" / "2026-08-05 - Arena Blockout Package"
APPROVED_TRACE = PACKAGE_DIR / "01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt"
SOURCE_IMAGE = (
    PROJECT / "Art" / "2026-08-05 - Layout Decision Packet assets"
    / "04-acid-lakes-layout-reference-brawlify-current-rotation.png"
)
A2_MANIFEST = PACKAGE_DIR / "A2-trace-reproduction-manifest.json"
A2B_VOTES = PACKAGE_DIR / "A2b-per-cell-classifier-votes.json"
A3_TABLE = PACKAGE_DIR / "A3-unresolved-decision-table.json"
PROP_TABLE = PACKAGE_DIR / "05-prop-decision-table.json"

COLS, ROWS = 50, 27
MAP_TILES = 61
TILE_CHAR = {"wall": "#", "bush": "b", "water": "~", "floor": "."}
CHAR_TILE = {v: k for k, v in TILE_CHAR.items()}
CHAR_COLOUR = {  # display swatches only — NOT the classifier's real anchors
    "#": (150, 150, 178), "~": (60, 160, 224), "b": (60, 150, 90), ".": (150, 140, 168),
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


def load_unresolved_coords() -> list[tuple[int, int]]:
    txt = APPROVED_TRACE.read_text(encoding="utf-8")
    m = re.search(r"UNRESOLVED cells.*?:\n(.*?)\n\n", txt, re.S)
    return [(int(c), int(r)) for c, r in re.findall(r"\((\d+),(\d+)\)", m.group(1))]


def load_obscured_coords() -> list[tuple[int, int]]:
    txt = APPROVED_TRACE.read_text(encoding="utf-8")
    m = re.search(r"OBSCURED-RECOVERABLE cells.*?:\n(.*?)\n\n", txt, re.S)
    if not m:
        return []
    return [(int(c), int(r)) for c, r in re.findall(r"\((\d+),(\d+)\)", m.group(1))]


def context_3x3(grid: list[str], c: int, r: int) -> list[list[str | None]]:
    out = []
    for dr in (-1, 0, 1):
        row = []
        for dc in (-1, 0, 1):
            cc, rr = c + dc, r + dr
            row.append(grid[rr][cc] if 0 <= cc < COLS and 0 <= rr < ROWS else None)
        out.append(row)
    return out
