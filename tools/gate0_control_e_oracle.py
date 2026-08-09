"""Gate 0 item 4 — Oracle Control E, CORRECTED.

THE BUG THIS FIXES (confirmed by reading speccorrection_zero_prop_oracle.py
directly, lines ~326-339): its "E_reachable_hide_tiles" control built the
tested hide-tile set FROM `reachable` itself —

    hide_tiles = {(c, r) for (c, r) in reachable if ...}
    all_hide_tiles_reachable = hide_tiles.issubset(reachable)   # trivially True

`hide_tiles.issubset(reachable)` is true BY CONSTRUCTION whenever the set is
built by filtering `reachable` — it can never fail, so it never actually
tested anything. Same shape of bug for the playable-cell side (never even
computed as an independent total).

THE FIX: build the COMPLETE playable-cell set and the COMPLETE hide-cell set
by scanning EVERY cell in the full 50x27 grid — not filtered by, derived
from, or scoped to `reachable` in any way — using Geometry.cell_open()/
is_cover() (the same independent geometry engine amend_geometry.py already
established: re-reads the staged mask PNGs from disk and reimplements the
ground-contact algorithm itself, sharing no code with the mask GENERATOR).
`reachable` is then computed completely separately, via BFS from spawn using
swept complete-body edges (Geometry.reachable_component(), unchanged
method). ONLY THEN do we ask the real question: is every member of the
independently-built playable/hide sets actually IN reachable? This can now
genuinely fail (e.g. an isolated playable pocket cut off by walls would show
up as a real violation) — unlike the old construction, which could not.

Reads the RUNTIME mask copies this session placed at
game/assets/world/blockout/ (not the Art package's A6-staged-masks/ evidence
copies — this oracle proves the shipped runtime files themselves, verified
byte-identical to A6/A21's recorded hashes before use — see IMPL1-RECORD.md),
via a monkeypatch of amend_geometry.MASK_DIR (Python resolves module-level
names at call time, so this correctly redirects Geometry's own file reads
without needing a second implementation of the mask-loading code).

Usage: python tools/gate0_control_e_oracle.py
"""
from __future__ import annotations

import json
import pathlib

import amend_common
import amend_geometry

HERE = pathlib.Path(__file__).resolve().parent
GAME_ROOT = HERE.parent
PROJECT_ROOT = GAME_ROOT.parent
RUNTIME_MASK_DIR = GAME_ROOT / "assets" / "world" / "blockout"
OUT_PATH = PROJECT_ROOT / "Art" / "2026-08-05 - Arena Blockout Package" / "A24-gate0-control-e-corrected.json"

COLS, ROWS = amend_common.COLS, amend_common.ROWS
SPAWN_CANDIDATES = [(27, 8), (28, 8), (29, 8), (27, 9), (26, 8)]  # game/src/arena.js SPAWN_CANDIDATES


def main() -> int:
    grid = amend_common.load_approved_grid()
    assert amend_common.grid_hash(grid) == "b011259e62243c7006a87977d6fbeaf5b43eb8c2671c75db9edf4984b111fa2d", \
        "grid hash drifted from the approved trace — refusing to run Control E against the wrong grid"

    # Redirect Geometry's mask reads at the RUNTIME copies (proves the files
    # this session actually shipped, not just the Art-package evidence set).
    amend_geometry.MASK_DIR = RUNTIME_MASK_DIR
    geo = amend_geometry.Geometry(grid, props=[])  # zero-prop adopted authority (A15/A16/A20/A21)

    # ---- Step 1: build the COMPLETE playable-cell set, independently ----
    # Scans EVERY cell in the full grid. Never touches `reachable`.
    playable_cells = {(c, r) for r in range(ROWS) for c in range(COLS) if geo.cell_open(c, r)}

    # ---- Step 2: build the COMPLETE hide-cell set, independently ----
    # A hide cell = a playable cell adjacent (4-way + self) to cover
    # (wall/water/bush) — matches src/arena.js's own ensureNavigation()
    # near-cover rule. Still scanned over the FULL grid, still never
    # touching `reachable`.
    def near_cover(c, r):
        return any(geo.is_cover(c + dc, r + dr) for dc, dr in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))

    hide_cells = {(c, r) for (c, r) in playable_cells if near_cover(c, r)}

    # ---- Step 3: compute the spawn-reachable component, completely separately ----
    spawn_used = None
    for cand in SPAWN_CANDIDATES:
        if geo.cell_open(*cand):
            spawn_used = cand
            break
    assert spawn_used is not None, "no spawn candidate is playable — cannot compute reachability"
    reachable = geo.reachable_component(spawn_used)

    # ---- Step 4: the real, previously-impossible-to-fail assertion ----
    unreachable_playable = sorted(playable_cells - reachable)
    unreachable_hide = sorted(hide_cells - reachable)

    result = {
        "work_date": "2026-08-05",
        "purpose": (
            "Gate 0 item 4 — Oracle Control E, corrected. The complete playable-cell "
            "and hide-cell sets are built by scanning every one of the 50x27=1350 "
            "cells independently, BEFORE reachable is even computed, and reachable "
            "is computed via a completely separate BFS from spawn. Superseded "
            "check: speccorrection_zero_prop_oracle.py's own E control built "
            "hide_tiles FROM reachable, making its issubset() check trivially true "
            "by construction — see this file's docstring."
        ),
        "spawn_used": list(spawn_used),
        "mask_source": str(RUNTIME_MASK_DIR),
        "playable_cells_total": len(playable_cells),
        "hide_cells_total": len(hide_cells),
        "reachable_cells_total": len(reachable),
        "playable_reachable": len(playable_cells) - len(unreachable_playable),
        "hide_reachable": len(hide_cells) - len(unreachable_hide),
        "unreachable_playable_cells": unreachable_playable,
        "unreachable_hide_cells": unreachable_hide,
        "control_E_pass": len(unreachable_playable) == 0 and len(unreachable_hide) == 0,
    }

    OUT_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"playable cells: {len(playable_cells)}  reachable-of-playable: {result['playable_reachable']}/{len(playable_cells)}")
    print(f"hide cells:     {len(hide_cells)}  reachable-of-hide:     {result['hide_reachable']}/{len(hide_cells)}")
    print(f"unreachable playable: {len(unreachable_playable)}  unreachable hide: {len(unreachable_hide)}")
    print(f"CONTROL_E_PASS: {result['control_E_pass']}")
    print(f"wrote {OUT_PATH}")
    return 0 if result["control_E_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
