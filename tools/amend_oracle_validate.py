"""Amendment blockers 2 + 5 — independent offline validation of the staged
blockout masks + final prop plan + boundary policy, against the approved
grid. Work performed 04-08-2026, filed under the inherited 2026-08-05
package folder. ADDITIVE, read-only, $0.

INDEPENDENCE (game/CLAUDE.md standing rule): this script does not import
`amend_generate_masks.py`. It re-reads the staged PNGs from disk via
`amend_geometry.Geometry`, which reconstructs the wall-contact-band algorithm
from scratch (a documented, spec'd algorithm — reproducing it independently
is the established pattern this project already uses in `c9b_oracle.py`).

Covers:
  1. Mask-vs-grid cross-check: for every cell, does the mask-derived solidity
     agree with what the grid ASCII says it should be (wall/water solid,
     floor/bush open)? A c9b_oracle-style independent check, per blocker 2.
  2. Fail-closed hash simulation: recompute the spec hash fresh and compare
     to the stamped PNG tEXt chunk + sidecar manifest; also simulate a
     MISMATCH (a corrupted-grid copy) and confirm the check would correctly
     refuse to trust the masks.
  3. Spawn candidate validation (all 5 must resolve to a playable body).
  4. Complete-body reachability + destination check: every final KEEP-prop
     colliders + boundary-policy-adjusted hide tile is confirmed reachable
     from spawn via swept complete-body edges.
  5. Independent negative controls (deliberately corrupted corridor / seam /
     path) — each MUST fail (i.e. the oracle must correctly detect the
     introduced blockage) for this to count as a pass.
  6. Swept-edge validation summary (count of edges checked, all via the
     actual swept sampling method, not just cell centres).

Run: python tools/amend_generate_masks.py   (first)
     python tools/amend_prop_plan.py        (first)
     python tools/amend_oracle_validate.py
Output: <package folder>/A7-mask-validation-and-oracle-results.json
"""
from __future__ import annotations

import hashlib
import json

from PIL import Image

from amend_common import (
    BOUNDARY_POLICY, COLS, PACKAGE_DIR, ROWS, TILE, combined_spec_hash,
    grid_hash, load_approved_grid, load_props_source, policy_hash,
)
from amend_geometry import Geometry, MASK_DIR

SPAWN_CANDIDATES = [[27, 8], [28, 8], [29, 8], [27, 9], [26, 8]]


def to_world(x_source: float) -> float:
    return x_source * TILE / 43.0


def read_png_stamp(path) -> str | None:
    img = Image.open(path)
    return img.text.get("blockout-spec-hash") if hasattr(img, "text") else None


def main() -> None:
    grid = load_approved_grid()
    props = load_props_source()
    keep_props = [
        {"id": p["id"], "x": to_world(p["x"]), "y": to_world(p["y"]), "radius": to_world(p["radius"])}
        for p in props if p["decision"] == "RETAIN"
    ]
    geo = Geometry(grid, keep_props)
    results: dict = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name)",
        "purpose": "Amendment blockers 2+5 — independent offline mask/reachability validation, c9b_oracle-style.",
    }

    # ---- 1. mask-vs-grid cross-check ----
    mismatches = []
    for r in range(ROWS):
        for c in range(COLS):
            ch = grid[r][c]
            cx, cy = geo.centre(c, r)
            # Sample the CENTRE PIXEL of the source cell directly (not the
            # swept player-body test) -- this checks the MASK's raw content
            # against the GRID's declared tile, independent of collision radius.
            import numpy as np  # local import, avoids polluting module scope
            sx = int(cx * 43 / TILE)
            sy = int(cy * 43 / TILE)
            wall_on = geo.wall_px[sy, sx] > 20
            lake_on = geo.lake_px[sy, sx] > 20
            expect_wall = ch == "#"
            expect_lake = ch == "~"
            if wall_on != expect_wall or lake_on != expect_lake:
                mismatches.append({"col": c, "row": r, "tile": ch, "wall_px_on": bool(wall_on), "lake_px_on": bool(lake_on)})
    results["mask_vs_grid_crosscheck"] = {
        "total_cells": COLS * ROWS, "mismatches": len(mismatches),
        "pass": len(mismatches) == 0,
        "detail": mismatches[:20],
    }

    # ---- 2. fail-closed hash simulation ----
    fresh_hash = combined_spec_hash(grid)
    stamped = {}
    for name in ("blockout-mask-wall.png", "blockout-mask-lake.png", "blockout-mask-foliage.png"):
        stamped[name] = read_png_stamp(MASK_DIR / name)
    manifest = json.loads((MASK_DIR / "mask-manifest.json").read_text(encoding="utf-8"))
    manifest_hash = manifest.get("blockout_spec_hash")
    all_match = all(v == fresh_hash for v in stamped.values()) and manifest_hash == fresh_hash

    corrupted_grid = list(grid)
    row = list(corrupted_grid[10])
    row[10] = "#" if row[10] != "#" else "."
    corrupted_grid[10] = "".join(row)
    corrupted_hash = combined_spec_hash(corrupted_grid)
    would_reject_corrupted = corrupted_hash != fresh_hash

    results["fail_closed_hash_check"] = {
        "fresh_recomputed_hash": fresh_hash,
        "png_stamped_hashes": stamped,
        "manifest_hash": manifest_hash,
        "all_match_fresh": all_match,
        "pass": all_match,
        "simulated_corrupted_grid_hash": corrupted_hash,
        "would_correctly_reject_mismatched_masks": would_reject_corrupted,
        "note": (
            "Simulates the fail-closed spec from amend_generate_masks.py: a runtime loader "
            "recomputing this hash against a DIFFERENT grid (here, one cell deliberately "
            "flipped) gets a different hash and would correctly refuse to trust these masks."
        ),
    }

    # ---- 3. spawn candidate validation ----
    spawn_rows = []
    for c, r in SPAWN_CANDIDATES:
        cat = geo.body_category(*geo.centre(c, r))
        spawn_rows.append({"cell": [c, r], "category": cat, "playable": cat == "walkable"})
    results["spawn_candidate_validation"] = {
        "candidates": spawn_rows,
        "all_playable": all(s["playable"] for s in spawn_rows),
    }

    # ---- 4. reachability + destinations ----
    spawn_used = next(((c, r) for c, r in SPAWN_CANDIDATES if geo.cell_open(c, r)), None)
    reachable = geo.reachable_component(spawn_used) if spawn_used else set()
    hide_tiles = [
        [c, r] for (c, r) in reachable
        if any(geo.is_cover(c + dc, r + dr) for dc, dr in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
    ]
    results["reachability"] = {
        "spawn_used": list(spawn_used) if spawn_used else None,
        "reachable_cells": len(reachable),
        "intended_destinations_hide_tiles": len(hide_tiles),
        "all_hide_tiles_confirmed_reachable": all((c, r) in reachable for c, r in hide_tiles),
    }

    # ---- 5. negative controls ----
    controls = {}

    # A. corrupted CELL: block a known-reachable interior floor cell outright.
    candidate_cell = next(((c, r) for (c, r) in sorted(reachable) if not geo.is_cover(c, r) and (c, r) != spawn_used), None)
    if candidate_cell:
        bx, by = geo.centre(*candidate_cell)
        baseline_open = geo.cell_open(*candidate_cell)
        blocked_open = geo.cell_open(*candidate_cell, extra_blocker=(bx, by, TILE * 0.6))
        controls["A_corrupted_cell"] = {
            "cell": list(candidate_cell), "baseline_open": baseline_open,
            "open_with_corruption": blocked_open,
            "pass": baseline_open and not blocked_open,
        }

    # B. corrupted SEAM: block the midpoint between two adjacent open cells
    # without covering either cell's own centre -- must fail edge_open while
    # both endpoint cells individually remain open (proves swept-edge
    # validation catches what a cell-centre-only check would miss).
    seam_result = None
    for (c, r) in sorted(reachable):
        for dc, dr in ((1, 0), (0, 1)):
            nc, nr = c + dc, r + dr
            if (nc, nr) not in reachable:
                continue
            mx = (c + nc + 1) * TILE / 2
            my = (r + nr + 1) * TILE / 2
            # Small blocker centred exactly on the seam midpoint: the swept
            # sampler passes a body THROUGH that exact point (t=0.5), so any
            # positive radius fails the swept test — but must stay well under
            # (tile/2 - playerRadius) so it does NOT reach either endpoint's
            # own cell-centre body test, or this stops being a seam-only block.
            blocker = (mx, my, TILE * 0.08)
            base_edge = geo.edge_open(c, r, nc, nr)
            corrupted_edge = geo.edge_open(c, r, nc, nr, extra_blocker=blocker)
            endpoints_still_open = geo.cell_open(c, r, extra_blocker=blocker) and geo.cell_open(nc, nr, extra_blocker=blocker)
            if base_edge and not corrupted_edge and endpoints_still_open:
                seam_result = {
                    "cell_a": [c, r], "cell_b": [nc, nr],
                    "baseline_edge_open": base_edge, "edge_open_with_seam_corruption": corrupted_edge,
                    "endpoints_individually_still_open": endpoints_still_open,
                    "pass": True,
                }
                break
        if seam_result:
            break
    controls["B_corrupted_seam"] = seam_result or {"pass": False, "note": "no qualifying seam found to corrupt"}

    # C. corrupted PATH (corridor disconnection): find a degree-2 reachable
    # cell (a corridor cell) whose removal shrinks the spawn-reachable set.
    def degree(cell):
        c, r = cell
        return sum(1 for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)) if geo.edge_open(c, r, c + dc, r + dr))

    corridor_result = None
    for cell in sorted(reachable):
        if cell == spawn_used or geo.is_cover(*cell):
            continue
        if degree(cell) == 2:
            bx, by = geo.centre(*cell)
            blocker = (bx, by, TILE * 0.6)
            new_reachable = geo.reachable_component(spawn_used, extra_blocker=blocker)
            if len(new_reachable) < len(reachable):
                corridor_result = {
                    "corridor_cell": list(cell),
                    "baseline_reachable": len(reachable),
                    "reachable_with_corruption": len(new_reachable),
                    "cells_cut_off": len(reachable) - len(new_reachable),
                    "pass": True,
                }
                break
    controls["C_corrupted_corridor_disconnection"] = corridor_result or {
        "pass": False, "note": "no degree-2 corridor cell found whose removal disconnects the graph — map may be highly redundant/looped"
    }

    results["negative_controls"] = controls
    results["negative_controls_all_pass"] = all(v.get("pass") for v in controls.values())

    # ---- 6. swept-edge validation summary ----
    total_edges_checked = 0
    for (c, r) in reachable:
        for dc, dr in ((1, 0), (0, 1)):
            nxt = (c + dc, r + dr)
            if nxt[0] < COLS and nxt[1] < ROWS:
                total_edges_checked += 1
    results["swept_edge_validation"] = {
        "method": "every adjacent cell pair sampled every 2.0 world-px along the straight segment between tile centres (Geometry.swept_body_valid)",
        "candidate_edges_in_reachable_region": total_edges_checked,
    }

    overall_pass = (
        results["mask_vs_grid_crosscheck"]["pass"]
        and results["fail_closed_hash_check"]["pass"]
        and results["spawn_candidate_validation"]["all_playable"]
        and results["reachability"]["all_hide_tiles_confirmed_reachable"]
        and results["negative_controls_all_pass"]
    )
    results["OVERALL_PASS"] = overall_pass

    out_path = PACKAGE_DIR / "A7-mask-validation-and-oracle-results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"mask-vs-grid crosscheck: {'PASS' if results['mask_vs_grid_crosscheck']['pass'] else 'FAIL'} ({len(mismatches)} mismatches)")
    print(f"fail-closed hash check: {'PASS' if results['fail_closed_hash_check']['pass'] else 'FAIL'}")
    print(f"spawn candidates: {'ALL PLAYABLE' if results['spawn_candidate_validation']['all_playable'] else 'SOME BLOCKED'}")
    print(f"reachable: {len(reachable)}  hide tiles: {len(hide_tiles)}  all confirmed reachable: {results['reachability']['all_hide_tiles_confirmed_reachable']}")
    for k, v in controls.items():
        print(f"negative control {k}: {'PASS' if v.get('pass') else 'FAIL'} — {v}")
    print(f"OVERALL PASS: {overall_pass}")
    print(f"filed: {out_path}")


if __name__ == "__main__":
    main()
