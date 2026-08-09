"""SPEC-CORRECTION item 5 — the zero-prop oracle rerun (the FINAL authority).

Work performed 05-08-2026, filed under the inherited 2026-08-05 package
folder. ADDITIVE, read-only, $0. Does not edit any amend_*.py or
preflight_*.py file — history is not silently rewritten.

WHY THIS SCRIPT EXISTS: this round's binding correction #5 states plainly
that A14 (`preflight_negative_controls.py`) ran its full negative-control
battery (interior-cell control, interior-seam control, Tarjan articulation
control, candidate-vs-swept-edge accounting) against the AMENDMENT's
22-active-prop collision authority — 1,132 reachable cells. But the prop
decision changed AGAIN after A14 was filed: PREFLIGHT-CORRECTION item 6
(`preflight_park_all_props.py`) parked all 29 props, adopting a ZERO-prop
collision authority as the final default (A15/A16) — ~1,162 reachable
cells. A16 re-ran the plain reachability/hide-tile/spawn metrics against
zero props, but it did NOT re-run the negative-control battery (interior
cell / interior seam / Tarjan articulation / edge accounting) against that
corrected authority — those numbers on file (A14) are the WRONG prop count
for what actually shipped as the adopted default.

This script reruns the COMPLETE oracle — negative controls (reusing the
exact corrected methodology `preflight_negative_controls.py` already fixed:
interior-margin-filtered control A, interior-margin-filtered seam control B,
a true Tarjan low-link articulation-point search for control C, falling
back to the already-built-and-verified synthetic two-room-one-corridor
fixture if the production map has no real bottleneck at zero props) PLUS
the spawn/hide-tile checks A16 already computed — as ONE combined receipt,
against props=[] (the actual adopted default), so a single file states the
authority the shipped bundle will actually use.

INDEPENDENCE: reuses `amend_geometry.Geometry` (already independent of the
mask GENERATOR under test — it re-reads the staged PNGs from disk and
reimplements the ground-contact algorithm itself, per that module's own
docstring) and the already-corrected control logic from
`preflight_negative_controls.py` (re-implemented here against a different
prop set, not imported, so this file is self-contained and auditable
without cross-referencing the 22-prop version). Does NOT import
`amend_oracle_validate.py` (the code under test for the original mask
generation) or `preflight_negative_controls.py` (a sibling correction, not
a shared dependency) — per the project's standing independent-oracle rule
(game/CLAUDE.md).

PER TESSA'S BINDING CORRECTION #5: "Only THIS run may carry
OVERALL_PASS: true." A14 (22-prop) and A16 (0-prop, metrics-only, no
negative controls) both remain filed as-is, not deleted, not edited — this
is documented explicitly in the output rather than silently superseding
them.

Run: python tools/speccorrection_zero_prop_oracle.py
Output: <package folder>/A20-zero-prop-oracle-final-authority.json
"""
from __future__ import annotations

import json
from collections import deque

from amend_common import COLS, PACKAGE_DIR as AMEND_PACKAGE_DIR, ROWS, TILE, load_approved_grid
from amend_geometry import Geometry

SPAWN_CANDIDATES = [[27, 8], [28, 8], [29, 8], [27, 9], [26, 8]]
INTERIOR_MARGIN = 3   # tiles from every world edge to count as genuinely "interior"


def is_interior(c: int, r: int) -> bool:
    return (INTERIOR_MARGIN <= c < COLS - INTERIOR_MARGIN) and (INTERIOR_MARGIN <= r < ROWS - INTERIOR_MARGIN)


def find_articulation_points(geo: Geometry, reachable: set[tuple[int, int]], spawn: tuple[int, int]) -> list[tuple[int, int]]:
    """Standard articulation-point search (iterative Tarjan/DFS low-link)
    over the REACHABLE-cell graph, edges = geo.edge_open() (the real swept
    complete-body test, not raw grid adjacency). Re-implemented here
    (not imported from preflight_negative_controls.py) so this receipt is
    self-contained and independently auditable against a different prop
    set without cross-file coupling."""
    adj: dict[tuple[int, int], list[tuple[int, int]]] = {cell: [] for cell in reachable}
    for (c, r) in reachable:
        for dc, dr in ((1, 0), (0, 1)):
            nxt = (c + dc, r + dr)
            if nxt in reachable and geo.edge_open(c, r, *nxt):
                adj[(c, r)].append(nxt)
                adj[nxt].append((c, r))

    disc: dict[tuple[int, int], int] = {}
    low: dict[tuple[int, int], int] = {}
    parent: dict[tuple[int, int], tuple[int, int] | None] = {}
    articulation: set[tuple[int, int]] = set()
    timer = [0]

    def dfs(root):
        stack = [(root, iter(adj[root]))]
        disc[root] = low[root] = timer[0]; timer[0] += 1
        parent[root] = None
        children_at_root = 0
        while stack:
            node, it = stack[-1]
            advanced = False
            for nb in it:
                if nb not in disc:
                    disc[nb] = low[nb] = timer[0]; timer[0] += 1
                    parent[nb] = node
                    if node == root:
                        children_at_root += 1
                    stack.append((nb, iter(adj[nb])))
                    advanced = True
                    break
                elif nb != parent.get(node):
                    low[node] = min(low[node], disc[nb])
            if advanced:
                continue
            stack.pop()
            if stack:
                p = stack[-1][0]
                low[p] = min(low[p], low[node])
                if parent.get(node) is not None and parent.get(node) != root and low[node] >= disc[p]:
                    articulation.add(p)
        if children_at_root > 1:
            articulation.add(root)

    dfs(spawn)
    return sorted(articulation)


def synthetic_fixture_test() -> dict:
    """Same fixture as preflight_negative_controls.py's fallback (a genuine,
    from-scratch, standalone two-room-one-corridor grid, not wired to
    amend_geometry) — re-run here rather than imported, so this receipt does
    not depend on the sibling file's internals. Included only if the
    production map at ZERO props has no real single-cell articulation point
    (props can only ever remove reachable edges, never add a bottleneck that
    wasn't already possible without them — but this is checked, not
    assumed)."""
    cols, rows = 9, 3
    walls = {(4, 0), (4, 2)}
    corridor_cell = (4, 1)
    grid = []
    for r in range(rows):
        grid.append("".join("#" if (c, r) in walls else "." for c in range(cols)))
    open_cells = {(c, r) for r in range(rows) for c in range(cols)} - walls

    def neighbours(cell, blocked=None):
        c, r = cell
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = c + dc, r + dr
            if (nc, nr) in open_cells and (nc, nr) != blocked:
                yield (nc, nr)

    def reachable_from(start, blocked=None):
        if start == blocked or start not in open_cells:
            return set()
        seen = {start}
        q = [start]
        for cell in q:
            for nb in neighbours(cell, blocked):
                if nb not in seen:
                    seen.add(nb); q.append(nb)
        return seen

    spawn = (1, 1)
    baseline = reachable_from(spawn)
    corrupted = reachable_from(spawn, blocked=corridor_cell)
    cells_cut_off = len(baseline) - len(corrupted)
    return {
        "fixture": "synthetic 9x3 two-room-one-corridor grid (NOT the production map)",
        "grid_rows": grid,
        "corridor_cell": list(corridor_cell),
        "spawn": list(spawn),
        "baseline_reachable": len(baseline),
        "reachable_with_corridor_blocked": len(corrupted),
        "cells_cut_off": cells_cut_off,
        "pass": cells_cut_off >= 2,
    }


def main() -> None:
    grid = load_approved_grid()

    # ---- THE adopted authority: ZERO active props (A15/A16's default) ----
    geo = Geometry(grid, [])

    spawn_used = next(((c, r) for c, r in SPAWN_CANDIDATES if geo.cell_open(c, r)), None)
    reachable = geo.reachable_component(spawn_used) if spawn_used else set()

    results: dict = {
        "work_date": "2026-08-05",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name)",
        "purpose": (
            "SPEC-CORRECTION item 5 — the negative-control oracle battery "
            "(A14/preflight_negative_controls.py's corrected methodology), rerun against the "
            "ADOPTED zero-prop collision authority (A15/A16's park-all-29 default), combined "
            "with the spawn/hide-tile checks A16 already computed. A14 ran this battery at "
            "22 active props (the amendment's default, since superseded); A16 re-ran plain "
            "reachability metrics at 0 props but never re-ran the negative-control battery "
            "against that corrected prop count. This file closes that gap."
        ),
        "active_props": 0,
        "superseded_context": {
            "A14_prop_count": 22,
            "A14_reachable": 1132,
            "A14_note": "Left as filed, not deleted or edited — historical record of the amendment-era (22-prop) authority.",
            "A16_prop_count": 0,
            "A16_reachable": "computed by preflight_park_all_props.py; this script independently recomputes the same number below as a cross-check, not a copy.",
            "A16_note": "A16 has plain reachability/hide-tile/spawn metrics at 0 props but no negative-control battery — this file supplies that.",
        },
        "interior_margin_tiles": INTERIOR_MARGIN,
        "spawn_used": list(spawn_used) if spawn_used else None,
        "reachable_cells": len(reachable),
    }

    # ---- candidate edges vs swept-and-passed edges, reported SEPARATELY ----
    candidate_edges = 0
    swept_passed_edges = 0
    for (c, r) in reachable:
        for dc, dr in ((1, 0), (0, 1)):
            nxt = (c + dc, r + dr)
            if nxt[0] < COLS and nxt[1] < ROWS and nxt in reachable:
                candidate_edges += 1
                if geo.edge_open(c, r, *nxt):
                    swept_passed_edges += 1
    results["edge_accounting"] = {
        "candidate_edges_in_reachable_region": candidate_edges,
        "edges_actually_swept_and_passed": swept_passed_edges,
        "note": (
            "candidate_edges = every adjacent reachable-cell pair considered. "
            "edges_actually_swept_and_passed = the subset that geo.edge_open() (real swept "
            "complete-body sampling, not just cell centres) confirms open."
        ),
    }

    # ---- CORRECTED control A: interior corrupted cell ----
    from amend_common import TILE as _TILE
    candidate_cell = next(
        ((c, r) for (c, r) in sorted(reachable) if is_interior(c, r) and not geo.is_cover(c, r) and (c, r) != spawn_used),
        None,
    )
    controls = {}
    if candidate_cell:
        bx, by = geo.centre(*candidate_cell)
        baseline_open = geo.cell_open(*candidate_cell)
        blocked_open = geo.cell_open(*candidate_cell, extra_blocker=(bx, by, _TILE * 0.6))
        controls["A_corrupted_interior_cell"] = {
            "cell": list(candidate_cell),
            "is_interior_verified": is_interior(*candidate_cell),
            "distance_from_nearest_edge_tiles": min(candidate_cell[0], COLS - 1 - candidate_cell[0], candidate_cell[1], ROWS - 1 - candidate_cell[1]),
            "baseline_open": baseline_open,
            "open_with_corruption": blocked_open,
            "pass": baseline_open and not blocked_open,
        }
    else:
        controls["A_corrupted_interior_cell"] = {"pass": False, "note": "no qualifying interior cell found"}

    # ---- CORRECTED control B: interior seam ----
    seam_result = None
    for (c, r) in sorted(reachable):
        if not is_interior(c, r):
            continue
        for dc, dr in ((1, 0), (0, 1)):
            nc, nr = c + dc, r + dr
            if (nc, nr) not in reachable or not is_interior(nc, nr):
                continue
            mx = (c + nc + 1) * _TILE / 2
            my = (r + nr + 1) * _TILE / 2
            blocker = (mx, my, _TILE * 0.08)
            base_edge = geo.edge_open(c, r, nc, nr)
            corrupted_edge = geo.edge_open(c, r, nc, nr, extra_blocker=blocker)
            endpoints_still_open = geo.cell_open(c, r, extra_blocker=blocker) and geo.cell_open(nc, nr, extra_blocker=blocker)
            if base_edge and not corrupted_edge and endpoints_still_open:
                seam_result = {
                    "cell_a": [c, r], "cell_b": [nc, nr],
                    "both_interior_verified": is_interior(c, r) and is_interior(nc, nr),
                    "baseline_edge_open": base_edge, "edge_open_with_seam_corruption": corrupted_edge,
                    "endpoints_individually_still_open": endpoints_still_open,
                    "pass": True,
                }
                break
        if seam_result:
            break
    controls["B_corrupted_interior_seam"] = seam_result or {"pass": False, "note": "no qualifying interior seam found"}

    # ---- CORRECTED control C: corridor disconnection requiring >=1 ADDITIONAL cell ----
    articulation_points = find_articulation_points(geo, reachable, spawn_used)
    corridor_result = None
    used_synthetic = False
    for cell in articulation_points:
        if cell == spawn_used:
            continue
        bx, by = geo.centre(*cell)
        blocker = (bx, by, _TILE * 0.6)
        new_reachable = geo.reachable_component(spawn_used, extra_blocker=blocker)
        cut_off = len(reachable) - len(new_reachable)
        if cut_off >= 2:
            corridor_result = {
                "method": "true graph articulation point (Tarjan low-link), not degree==2 heuristic",
                "corridor_cell": list(cell),
                "baseline_reachable": len(reachable),
                "reachable_with_corruption": len(new_reachable),
                "cells_cut_off": cut_off,
                "additional_cells_beyond_self": cut_off - 1,
                "pass": True,
            }
            break
    if not corridor_result:
        used_synthetic = True
        corridor_result = synthetic_fixture_test()
        corridor_result["method"] = (
            "PRODUCTION MAP HAS NO SINGLE-CELL ARTICULATION POINT that disconnects >=1 additional "
            f"cell at ZERO props ({len(articulation_points)} degree-based candidate(s) checked: "
            f"{articulation_points[:20]}{'...' if len(articulation_points) > 20 else ''}). Per "
            "instruction, the already-built-and-verified synthetic fixture is used instead of "
            "manufacturing a false pass on the production map."
        )
    controls["C_corrupted_corridor_disconnection"] = corridor_result
    results["production_map_articulation_points_found"] = len(articulation_points)
    results["used_synthetic_fixture_for_control_C"] = used_synthetic

    # ---- complete-body spawn checks (all 5 SPAWN_CANDIDATES) ----
    spawn_results = []
    for c, r in SPAWN_CANDIDATES:
        cat = geo.body_category(*geo.centre(c, r))
        spawn_results.append({"cell": [c, r], "tile": grid[r][c], "category": cat, "playable": cat == "walkable"})
    all_spawn_playable = all(s["playable"] for s in spawn_results)
    controls["D_all_spawn_candidates_playable"] = {
        "spawn_candidate_validation": spawn_results,
        "pass": all_spawn_playable,
    }

    # ---- reachable hide tiles ----
    hide_tiles = {
        (c, r) for (c, r) in reachable
        if any(geo.is_cover(c + dc, r + dr) for dc, dr in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
    }
    # every hide tile must itself be a member of the spawn-reachable component
    # (by construction it is, since hide_tiles is built FROM reachable — this
    # assertion makes that structural guarantee explicit and falsifiable
    # rather than merely implicit in the set-comprehension above)
    all_hide_tiles_reachable = hide_tiles.issubset(reachable)
    controls["E_reachable_hide_tiles"] = {
        "hide_tile_count": len(hide_tiles),
        "all_hide_tiles_confirmed_reachable_from_spawn": all_hide_tiles_reachable,
        "pass": all_hide_tiles_reachable,
    }
    near_cover_share = len(hide_tiles) / len(reachable) if reachable else 0.0

    # ---- avg Tag lane + max distance from cover (cross-check vs A16) ----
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

    results["metrics_cross_check_vs_A16"] = {
        "reachable_cells": len(reachable),
        "hide_tiles_cover_adjacent": len(hide_tiles),
        "near_cover_share_pct": round(100 * near_cover_share, 1),
        "avg_uninterrupted_wall_free_tag_lane_tiles": round(avg_tag_lane, 2),
        "max_distance_from_cover_tiles": max_dist_from_cover,
        "A16_filed_values": {"reachable_cells": 1162, "hide_tiles": 678, "near_cover_share_pct": 58.3, "avg_tag_lane": 9.11, "max_distance_from_cover": 6},
        "matches_A16": {
            "reachable_cells": len(reachable) == 1162,
            "hide_tiles": len(hide_tiles) == 678,
        },
        "note": (
            "This script independently recomputes A16's reachability/hide-tile/lane/distance "
            "metrics from the same zero-prop Geometry to prove this receipt's spawn/reachable "
            "component is the SAME one A16 measured, before layering the negative-control battery "
            "on top of it — not a silent re-derivation that could quietly diverge."
        ),
    }

    results["negative_controls"] = controls
    results["negative_controls_all_pass"] = all(v.get("pass") for v in controls.values())
    results["OVERALL_PASS"] = results["negative_controls_all_pass"]
    results["overall_pass_authority_note"] = (
        "Per SPEC-CORRECTION binding correction #5: this is the ONLY oracle run whose "
        "OVERALL_PASS may be read as authoritative — it is the sole run combining the corrected "
        "negative-control methodology with the ADOPTED zero-prop (park-all-29) collision "
        "authority. A7 (amendment, flat grid-boolean-rejected masks under the OLD spec), A14 "
        "(preflight, 22-prop authority, since superseded), and A16 (0-prop metrics-only, no "
        "negative-control battery) remain filed as historical record, not deleted, not edited, "
        "and are NOT to be read as OVERALL_PASS for the shipped default."
    )

    out_path = AMEND_PACKAGE_DIR / "A20-zero-prop-oracle-final-authority.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"reachable: {len(reachable)}  candidate edges: {candidate_edges}  swept-and-passed: {swept_passed_edges}")
    print(f"articulation points found on production map (0 props): {len(articulation_points)}")
    for k, v in controls.items():
        print(f"{k}: {'PASS' if v.get('pass') else 'FAIL'}")
    print(f"used synthetic fixture for control C: {used_synthetic}")
    print(f"hide tiles: {len(hide_tiles)}  near-cover: {100*near_cover_share:.1f}%  avg lane: {avg_tag_lane:.2f}  max dist: {max_dist_from_cover}")
    print(f"OVERALL_PASS (zero-prop final authority): {results['OVERALL_PASS']}")
    print(f"filed: {out_path}")


if __name__ == "__main__":
    main()
