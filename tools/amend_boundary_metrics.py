"""Amendment blocker 3 — boundary policy resolved FIRST, metrics recomputed
from it. Work performed 04-08-2026, filed under the inherited 2026-08-05
package folder. ADDITIVE, read-only.

Policy adopted: see amend_common.BOUNDARY_POLICY (the plan's recommended
default; amend_border_footage_scan.py found no footage evidence forbidding
it). Every metric below is recomputed from: the FINAL policy (no blanket
rows-0-2 exclusion, true outer world bounds) + the staged blockout masks
(amend_generate_masks.py) + the FINAL prop plan (amend_prop_plan.py, 22 KEEP
props only). The package's earlier numbers (858/1162/1039 reachable etc.) do
NOT carry forward, per the amendment's explicit instruction.

Metric definitions are stated here IN CODE because the original record's own
cover/pacing numbers were never traceable to a filed formula (flagged
honestly by that same record when comparing itself to Tessa's quoted prior
estimates). This pass's numbers are independent of and not directly
comparable to either the original package's numbers OR Tessa's quoted
priors -- a fresh, documented method, consistent with this project's
"state the method, don't just state a number" standard.

Run: python tools/amend_generate_masks.py   (first)
     python tools/amend_prop_plan.py        (first)
     python tools/amend_boundary_metrics.py
Output: <package folder>/A4-boundary-policy-and-recomputed-metrics.json
"""
from __future__ import annotations

import json
from collections import deque

from amend_common import BOUNDARY_POLICY, COLS, PACKAGE_DIR, ROWS, TILE, load_approved_grid, load_props_source
from amend_geometry import Geometry

SPAWN_CANDIDATES = [[27, 8], [28, 8], [29, 8], [27, 9], [26, 8]]  # game/src/arena.js SPAWN_CANDIDATES


def to_world(x_source: float) -> float:
    return x_source * TILE / 43.0


def main() -> None:
    grid = load_approved_grid()
    props = load_props_source()
    keep_props = [
        {"id": p["id"], "x": to_world(p["x"]), "y": to_world(p["y"]), "radius": to_world(p["radius"])}
        for p in props if p["decision"] == "RETAIN"
    ]
    geo = Geometry(grid, keep_props)

    # ---- reachability from the first working spawn candidate ----
    spawn_used = None
    for c, r in SPAWN_CANDIDATES:
        if geo.cell_open(c, r):
            spawn_used = (c, r)
            break
    reachable = geo.reachable_component(spawn_used) if spawn_used else set()

    # ---- hide tiles: reachable cells 4-adjacent (or self) to cover (wall/water/bush) ----
    hide_tiles = set()
    for (c, r) in reachable:
        near_cover = any(
            geo.is_cover(c + dc, r + dr)
            for dc, dr in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
        )
        if near_cover:
            hide_tiles.add((c, r))
    near_cover_share = len(hide_tiles) / len(reachable) if reachable else 0.0

    # ---- avg uninterrupted wall-free "Tag lane": for every reachable cell, the
    # longest straight run of consecutive REACHABLE, non-wall cells in each of
    # the 4 cardinal directions starting at that cell; averaged over all
    # (cell, direction) pairs. A fresh, explicit definition (see module docstring). ----
    lane_lengths = []
    for (c, r) in reachable:
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            length = 0
            cc, rr = c, r
            while True:
                cc, rr = cc + dc, rr + dr
                if (cc, rr) not in reachable:
                    break
                length += 1
            lane_lengths.append(length)
    avg_tag_lane = sum(lane_lengths) / len(lane_lengths) if lane_lengths else 0.0

    # ---- max distance from cover: BFS multi-source from every cover-adjacent
    # reachable cell (hide_tiles) over the REACHABLE graph only ----
    dist = {t: 0 for t in hide_tiles}
    q = deque(hide_tiles)
    while q:
        c, r = q.popleft()
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (c + dc, r + dr)
            if nxt in reachable and nxt not in dist:
                dist[nxt] = dist[(c, r)] + 1
                q.append(nxt)
    max_dist_from_cover = max(dist.values()) if dist else 0

    # ---- spawn candidate validation ----
    spawn_results = []
    for c, r in SPAWN_CANDIDATES:
        cat = geo.body_category(*geo.centre(c, r))
        spawn_results.append({"cell": [c, r], "tile": grid[r][c], "category": cat, "playable": cat == "walkable"})

    out = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name)",
        "purpose": "Amendment blocker 3 — boundary policy resolved first, then every metric recomputed from it.",
        "adopted_boundary_policy": BOUNDARY_POLICY,
        "inputs": {
            "grid": "01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt (unchanged by policy -- policy affects COLLISION/reachability rules, not tile content)",
            "masks": "A6-staged-masks/ (amend_generate_masks.py)",
            "props": f"A5-prop-plan-final.json — {len(keep_props)} KEEP props active, 7 PARKed props excluded from collision entirely",
        },
        "spawn_used_for_reachability": list(spawn_used) if spawn_used else None,
        "spawn_candidate_validation": spawn_results,
        "all_spawn_candidates_playable": all(s["playable"] for s in spawn_results),
        "metrics": {
            "reachable_cells": len(reachable),
            "total_cells": COLS * ROWS,
            "hide_tiles_cover_adjacent": len(hide_tiles),
            "near_cover_share_pct": round(100 * near_cover_share, 1),
            "avg_uninterrupted_wall_free_tag_lane_tiles": round(avg_tag_lane, 2),
            "max_distance_from_cover_tiles": max_dist_from_cover,
        },
        "method_note": (
            "Tag-lane and max-distance-from-cover use fresh definitions stated in this "
            "script's docstring/code (not a re-derivation of the original package's or "
            "Tessa's quoted prior undocumented formulas). Not directly numerically "
            "comparable to either — methodologically independent, per this project's "
            "'state the method' standard."
        ),
    }
    out_path = PACKAGE_DIR / "A4-boundary-policy-and-recomputed-metrics.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"spawn used: {spawn_used}")
    print(f"reachable: {len(reachable)}/{COLS*ROWS}")
    print(f"hide tiles: {len(hide_tiles)}  near-cover share: {100*near_cover_share:.1f}%")
    print(f"avg tag lane: {avg_tag_lane:.2f} tiles")
    print(f"max distance from cover: {max_dist_from_cover} tiles")
    print(f"all spawn candidates playable: {all(s['playable'] for s in spawn_results)}")
    print(f"filed: {out_path}")


if __name__ == "__main__":
    main()
