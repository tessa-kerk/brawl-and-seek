"""Amendment blocker 4 — the final prop plan, honestly redone.

Work performed 04-08-2026, filed under the inherited 2026-08-05 package
folder. ADDITIVE, analysis-only — does not edit game/data/arena.js.

The original package's REPOSITION recommendation ("nudge to nearest walkable
cell") is REJECTED per the amendment: this pass's default is to PARK all 7
conflicting props instead (assets untouched, positions set aside in this
package, not deleted, not silently nudged) and reintroduce a prop only where
this pass has actual supporting evidence (the layout reference or footage of
this section). This pass found no NEW per-prop evidence beyond what already
shipped, so all 7 stay PARKED — 0 reintroduced this pass.

Evidence honesty (also required by the amendment): the 22 RETAIN/KEEP props
are inherited from the existing, already-shipped, byte-frozen C8/C9B plate
art (`game/data/arena.js`'s own header: "Hand-traced collision bases for
every barrel and hollow tree stump baked into the approved source-atlas
plate"). That header asserts a footage basis in general terms but this
project's records do not contain a per-prop frame citation (which exact
timestamp/frame each of the 29 props was traced from). This pass did NOT
newly verify each KEEP prop against footage — it only reconciled EXISTING
prop colliders against the NEW grid's tile types. The record's original "0
invented placements" line is accurate for what it claims (no prop was
invented in that pass), but this pass explicitly does NOT extend that to
imply per-prop footage verification exists for all 22 KEEPs — flagged here,
not silently carried forward as stronger evidence than it is.

For the 7 PARKed props, this script also computes an INFORMATIONAL nearest-
walkable-cell coordinate (what the rejected "nudge" default would have
produced) purely for transparency/comparison in the overlay image — this
value is explicitly NOT adopted.

Run: python tools/amend_generate_masks.py   (first, if not already run)
     python tools/amend_prop_plan.py
Output: <package folder>/A5-prop-plan-final.json
         <package folder>/A5-prop-plan-overlay.png
"""
from __future__ import annotations

import json
from collections import deque

import numpy as np
from PIL import Image, ImageDraw

from amend_common import COLS, PACKAGE_DIR, ROWS, SOURCE_TILE, TILE, load_approved_grid, load_props_source
from amend_geometry import Geometry

PARK_IDS = {"stump-06", "stump-11", "stump-13", "barrel-01", "barrel-02", "barrel-05", "barrel-06"}


def to_world(x_source: float) -> float:
    return x_source * TILE / SOURCE_TILE


def nearest_walkable_cell(geo: Geometry, c0: int, r0: int) -> tuple[int, int] | None:
    seen = {(c0, r0)}
    q = deque([(c0, r0)])
    while q:
        c, r = q.popleft()
        if geo.cell_open(c, r):
            return (c, r)
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = c + dc, r + dr
            if 0 <= nc < COLS and 0 <= nr < ROWS and (nc, nr) not in seen:
                seen.add((nc, nr))
                q.append((nc, nr))
    return None


def main() -> None:
    grid = load_approved_grid()
    props = load_props_source()

    keep_props_for_geometry = [
        {"id": p["id"], "x": to_world(p["x"]), "y": to_world(p["y"]), "radius": to_world(p["radius"])}
        for p in props if p["decision"] == "RETAIN"
    ]
    geo = Geometry(grid, keep_props_for_geometry)

    plan = []
    for p in props:
        park = p["id"] in PARK_IDS
        entry = {
            "id": p["id"], "kind": p["kind"],
            "old_x": p["x"], "old_y": p["y"], "radius": p["radius"],
            "old_cell": [p["cell_col"], p["cell_row"]],
            "old_cell_tile": p["new_tile"],   # tile type at old coords under the NEW grid
            "status": "PARK" if park else "KEEP",
        }
        if park:
            entry["evidence"] = (
                "none newly found this pass — parked, not deleted, not nudged. Original "
                "coordinates preserved here for a future evidence-supported reintroduction."
            )
            informational = nearest_walkable_cell(geo, p["cell_col"], p["cell_row"])
            entry["informational_nearest_walkable_cell_NOT_ADOPTED"] = list(informational) if informational else None
        else:
            entry["evidence"] = (
                "inherited from the existing, already-shipped, byte-frozen C8/C9B plate art "
                "(game/data/arena.js header: 'Hand-traced collision bases for every barrel and "
                "hollow tree stump baked into the approved source-atlas plate'). This pass "
                "reconciled the collider against the NEW grid's tile type only; no new "
                "per-prop footage frame was checked this pass."
            )
        plan.append(entry)

    n_keep = sum(1 for e in plan if e["status"] == "KEEP")
    n_park = sum(1 for e in plan if e["status"] == "PARK")

    out = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name)",
        "purpose": "Amendment blocker 4 — final prop plan (KEEP vs PARK), honest evidence labelling.",
        "rejected_default": "nudge REPOSITION props to nearest walkable cell (the original package's recommendation)",
        "adopted_default": "PARK conflicting props (assets untouched, positions parked in this package, not deleted); reintroduce only with new supporting evidence",
        "reintroduced_this_pass": 0,
        "counts": {"total": len(plan), "keep": n_keep, "park": n_park},
        "note_on_0_invented_placements": (
            "The original record's '0 invented placements' claim is accurate for what it "
            "asserts (no NEW prop was invented). It should NOT be read as '22 props are "
            "individually footage-verified' -- no per-prop frame citation exists in this "
            "project's records; the 22 KEEPs are inherited approved-plate positions "
            "reconciled by geometry only. Stated explicitly here per the amendment's "
            "instruction not to let that implication stand unqualified."
        ),
        "props": plan,
    }
    out_path = PACKAGE_DIR / "A5-prop-plan-final.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"KEEP: {n_keep}  PARK: {n_park}  reintroduced: 0")
    print(f"filed: {out_path}")

    # ---- overlay image: grid tiles + KEEP (green ring) / PARK (red X) markers ----
    scale = 20
    W, H = COLS * scale, ROWS * scale
    img = Image.new("RGB", (W, H), (10, 10, 20))
    draw = ImageDraw.Draw(img)
    colours = {"#": (107, 111, 184), "~": (62, 212, 90), "b": (46, 156, 160), ".": (42, 33, 64)}
    for r in range(ROWS):
        for c in range(COLS):
            ch = grid[r][c]
            draw.rectangle([c * scale, r * scale, (c + 1) * scale - 1, (r + 1) * scale - 1], fill=colours[ch])
    for e in plan:
        cx = e["old_x"] * scale / SOURCE_TILE
        cy = e["old_y"] * scale / SOURCE_TILE
        if e["status"] == "KEEP":
            draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], outline=(255, 200, 0), width=2)
        else:
            draw.line([cx - 6, cy - 6, cx + 6, cy + 6], fill=(255, 60, 60), width=2)
            draw.line([cx - 6, cy + 6, cx + 6, cy - 6], fill=(255, 60, 60), width=2)
            nw = e.get("informational_nearest_walkable_cell_NOT_ADOPTED")
            if nw:
                ncx, ncy = (nw[0] + 0.5) * scale, (nw[1] + 0.5) * scale
                draw.ellipse([ncx - 4, ncy - 4, ncx + 4, ncy + 4], outline=(255, 60, 60), width=1)
                draw.line([cx, cy, ncx, ncy], fill=(255, 60, 60), width=1)
    overlay_path = PACKAGE_DIR / "A5-prop-plan-overlay.png"
    img.save(overlay_path)
    print(f"filed: {overlay_path}  (yellow ring=KEEP at original coords; red X=PARK at original coords, "
          f"thin red ring+line=informational NOT-adopted nudge target)")


if __name__ == "__main__":
    main()
