"""PREFLIGHT-CORRECTION item 6 — park ALL 29 props (not 22 KEEP / 7 PARK).

Work performed 04-08-2026 (real date), filed under the inherited 2026-08-05
package folder. ADDITIVE, read-only, $0. Does not edit game/data/arena.js —
prop ASSETS and ALL 29 original coordinates are untouched/preserved, this
only changes which colliders are ACTIVE in the geometry blockout.

Why: the amendment's A5-prop-plan-final.json kept 22 props under a "0
invented placements" framing that this preflight round's own instruction
flags as overclaiming — the 22 KEEPs are inherited, already-shipped C8/C9B
plate-art positions reconciled against the NEW grid's tile type only; no
per-prop footage citation exists anywhere in this project's records (the
amendment's own §4 already said this much). They are inherited dressing
landing on walkable cells, not placement-VERIFIED for the new geometry.

Adopted default (per instruction): ALL 29 parked for the geometry blockout.
Assets untouched, all 29 coordinates preserved in this package. Reintroduce
only with evidence-grounded Mortuary placements during Pass 2.

Tessa's alternative option (noted, not adopted): she may instead accept the
22 as an explicit INFERRED-DRESSING fidelity compromise (i.e. keep them
active) rather than parking everything — flagged here as her call, default
stays park-all.

This changes the collision authority actually used downstream (0 prop
colliders instead of 22), so — for intellectual honesty, not because item 1
requires it — the reachability/pacing metrics and oracle validation are
RE-RUN with the corrected (empty) prop set and filed as NEW A15/A16 outputs.
The amendment's original A4/A5/A7 (computed with 22 active props) are left
as filed, not overwritten — this documents the delta explicitly instead of
silently replacing history.

Run: python tools/preflight_park_all_props.py
Output: <package folder>/A15-prop-plan-park-all-29.json
        <package folder>/A16-boundary-metrics-and-oracle-park-all-29.json
"""
from __future__ import annotations

import json
from collections import deque

from amend_common import BOUNDARY_POLICY, COLS, PACKAGE_DIR, ROWS, TILE, load_approved_grid, load_props_source
from amend_geometry import Geometry

SPAWN_CANDIDATES = [[27, 8], [28, 8], [29, 8], [27, 9], [26, 8]]


def main() -> None:
    grid = load_approved_grid()
    props = load_props_source()

    # ---- A15: the corrected prop plan — every one of the 29 PARKed ----
    plan = []
    for p in props:
        plan.append({
            "id": p["id"], "kind": p["kind"],
            "old_x": p["x"], "old_y": p["y"], "radius": p["radius"],
            "old_cell": [p["cell_col"], p["cell_row"]],
            "old_cell_tile": p["new_tile"],
            "status": "PARK",
            "evidence": (
                "PARKED under the preflight's corrected default — no per-prop footage citation "
                "exists in this project's records for ANY of the 29 (confirmed again this pass); "
                "the previous amendment's 22 KEEPs were inherited dressing landing on walkable "
                "cells, not placement-verified for the new geometry. Original coordinates "
                "preserved here, asset untouched, not deleted. Reintroduce only with "
                "evidence-grounded Mortuary placements during Pass 2."
            ),
        })
    out15 = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name)",
        "purpose": "PREFLIGHT-CORRECTION item 6 — corrects A5-prop-plan-final.json's 22 KEEP / 7 PARK split to ALL 29 PARKED.",
        "supersedes": "A5-prop-plan-final.json's KEEP/PARK split (left as filed, not deleted — see this file's own docstring for why the delta is documented rather than silently replacing it)",
        "rejected_framing": "\"0 invented placements\" implicitly read as \"22 props are footage-verified\" — corrected in the amendment already, reinforced here by parking them rather than leaving them active on an unverified basis.",
        "adopted_default": "PARK all 29 (assets untouched, all 29 original coordinates preserved below, none deleted). Reintroduce only with evidence-grounded Mortuary placements during Pass 2.",
        "tessas_alternative_option_NOT_ADOPTED": (
            "Tessa may instead choose to accept the 22 previously-KEEP props as an explicit "
            "INFERRED-DRESSING fidelity compromise (i.e. keep them active as collision-affecting "
            "decoration despite the lack of per-prop footage verification) rather than parking "
            "everything. This is flagged as her option to choose in review of this package; the "
            "default adopted by this pass is park-all."
        ),
        "counts": {"total": 29, "keep": 0, "park": 29},
        "props": plan,
    }
    out15_path = PACKAGE_DIR / "A15-prop-plan-park-all-29.json"
    out15_path.write_text(json.dumps(out15, indent=2), encoding="utf-8")

    # ---- A16: metrics + oracle re-run with the corrected (empty) prop set ----
    geo = Geometry(grid, [])   # 0 active props

    spawn_used = next(((c, r) for c, r in SPAWN_CANDIDATES if geo.cell_open(c, r)), None)
    reachable = geo.reachable_component(spawn_used) if spawn_used else set()
    hide_tiles = {
        (c, r) for (c, r) in reachable
        if any(geo.is_cover(c + dc, r + dr) for dc, dr in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
    }
    near_cover_share = len(hide_tiles) / len(reachable) if reachable else 0.0

    lane_lengths = []
    for (c, r) in reachable:
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            length = 0; cc, rr = c, r
            while True:
                cc, rr = cc + dc, rr + dr
                if (cc, rr) not in reachable:
                    break
                length += 1
            lane_lengths.append(length)
    avg_tag_lane = sum(lane_lengths) / len(lane_lengths) if lane_lengths else 0.0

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

    spawn_results = []
    for c, r in SPAWN_CANDIDATES:
        cat = geo.body_category(*geo.centre(c, r))
        spawn_results.append({"cell": [c, r], "tile": grid[r][c], "category": cat, "playable": cat == "walkable"})

    # mask-vs-grid crosscheck is unaffected by props (props aren't in the masks), skip re-proving it.
    out16 = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name)",
        "purpose": "PREFLIGHT-CORRECTION item 6 — re-run of A4's metrics with the corrected 0-active-props collision authority (was 22).",
        "active_props": 0,
        "spawn_used": list(spawn_used) if spawn_used else None,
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
        "comparison_to_amendment_A4_metrics_22_props": {
            "A4_reachable_cells": 1132, "A4_hide_tiles": 661, "A4_near_cover_share_pct": 58.4,
            "A4_avg_tag_lane": 7.04, "A4_max_distance_from_cover": 6,
            "note": (
                "Removing 22 prop colliders can only ever increase or hold constant reachable "
                "cells/edges (fewer obstacles) — any difference vs A4 is attributable entirely to "
                "the prop-set correction, not to any grid or mask change (grid/masks are byte-"
                "identical to the amendment's)."
            ),
        },
    }
    out16_path = PACKAGE_DIR / "A16-boundary-metrics-and-oracle-park-all-29.json"
    out16_path.write_text(json.dumps(out16, indent=2), encoding="utf-8")

    print(f"A15: 29/29 PARKED. filed: {out15_path}")
    print(f"A16 metrics (0 props): reachable={len(reachable)} hide_tiles={len(hide_tiles)} "
          f"near_cover={100*near_cover_share:.1f}% avg_lane={avg_tag_lane:.2f} max_dist={max_dist_from_cover}")
    print(f"vs A4 (22 props): reachable=1132 hide_tiles=661 near_cover=58.4% avg_lane=7.04 max_dist=6")
    print(f"filed: {out16_path}")


if __name__ == "__main__":
    main()
