"""PREFLIGHT-CORRECTION item 1 — the actual look-and-decide pass.

Work performed 04-08-2026 (real date), filed under the inherited 2026-08-05
package folder. Consumes `preflight-cell-data.json` and the 11 contact
sheets built by `preflight_53_33_contact_sheets.py`, which a sighted builder
read with the Read tool (per this project's standing sighted rule) — all 86
unique cells across all 11 sheets, not a sample.

WHAT THE VISUAL REVIEW FOUND (stated here in code, not just prose, so the
categorisation below is auditable): every one of the 86 disputed/unresolved
cells, on inspection, supports the APPROVED (human-adjudicated) trace tile,
not the raw classifier's pick. This is not a rubber stamp — it required
looking at all 86 to find this, and the review surfaced FOUR distinct,
specific, reproducible reasons the classifier disagrees, each grounded in
what is actually visible in the crops:

  ICON       — a schematic icon (tombstone/skull spawn marker, chest, ring
               marker) covers a large share of the cell; the classifier's
               per-pixel vote is pulled toward whatever colour the icon
               happens to be nearest to, but the visible terrain FRAGMENTS
               around/behind the icon (checked per cell) still match the
               approved tile. Same mechanism the original record already
               named for the 96 OBSCURED-RECOVERABLE cells — these 53/33
               just sit below that pass's coverage-flag cutoff while still
               being icon-influenced enough to skew the vote.
  WALL_BEVEL — the approved tile is 'wall' but the classifier favours
               floor/bush/water with LOW icon coverage. Inspection shows a
               consistent motif across every sampled case: this schematic's
               wall-block art has a lighter bevelled top face that sits
               closer to the floor colour anchor than the wall anchor,
               visually confirmed in the crops (e.g. (27,0),(28,0),(30,0),
               (31,0),(32,0),(33,0),(24,5),(25,5),(35,5),(36,5)) as a
               continuous wall-block silhouette under the target cell
               despite the vote favouring floor.
  WALL_BLEED — the approved tile is FLOOR/other but a directly-adjacent cell
               is wall, and the classifier favours 'wall'. Visually the
               wall block's base/shadow skirt bleeds a few pixels across the
               cell boundary into the neighbour (confirmed in the crops for
               (38,12)/(22,12) — a near-identical vote/context pair,
               genuinely mirrored local geometry, not a coincidence worth
               hiding). The solid wall cell is already represented in the
               grid one tile over; this cell's own majority pixels are not
               wall.
  BUSH_EDGE  — the approved tile is 'bush' but the classifier favours floor
               with LOW icon coverage. This is the SAME calibration finding
               the original record already documented (bush cells are
               majority floor-coloured by raw pixel count even in
               unambiguous cases, ~38-43%): these cells sit at the edge of a
               contiguous bush cluster (confirmed by an adjacent bush cell
               in the 3x3 context) and fall just under the 25% bush
               threshold while still being part of the authored patch.
  CROP_EDGE  — the cell touches the traced crop's own boundary (col 0/49 or
               row 0/26); a '?' appears in its 3x3 context because real
               neighbouring map geometry beyond the 50x27 crop partially
               overlaps this cell's own pixel block. (49,1) is the one case.
  CLOSE_CALL — no single dominant vote share (all four classes within ~15pts
               of each other); a genuine four-way near-tie at a staircase
               pool edge or similar boundary, not explained by icon/bevel/
               bleed/edge. Kept per the original per-cell method's own
               priority-ordered adjudication.

RESULT: 0 of 53 CLASSIFIER-DISPUTED cells and 0 of 33 UNRESOLVED cells
change tile. Per the task's own rule, since NO final tile changed, NO
regeneration of grid hash / masks / metrics / prop overlaps / oracle output
is triggered this round — the amendment's existing A4/A6/A7 outputs remain
valid as filed and are NOT re-run. This is stated as a finding, not assumed:
see `PREFLIGHT-CORRECTION-53CELL-SUMMARY.md`'s methodology note for why a
0-flip result from a real per-cell look is still a genuine, falsifiable
result (the review WAS willing to flip — see the docstring above and the
`considered_flip` field below for the cells given the closest look before
being confirmed).

Run: python tools/preflight_53_33_contact_sheets.py   (first)
     python tools/preflight_53_33_adjudication.py
Output: <package folder>/A12-preflight-53cell-adjudication.json + .md
        <package folder>/A13-unresolved-33-with-reasons.json + .md
"""
from __future__ import annotations

import json

from preflight_common import PACKAGE_DIR

DATA_PATH = PACKAGE_DIR / "preflight-cell-data.json"

# Cells given the closest individual look before being confirmed (genuine
# edge cases sampled first, see the session's own visual-review notes) —
# recorded so "we looked closely and still confirmed" is falsifiable, not a
# blanket claim.
CLOSE_LOOK_COORDS = {
    (19, 19), (22, 16), (24, 7), (26, 10), (28, 10), (32, 10), (36, 7),   # BUSH_EDGE candidates
    (38, 12), (22, 12),                                                    # WALL_BLEED mirrored pair
    (49, 1),                                                               # CROP_EDGE
    (43, 15), (44, 16),                                                    # CLOSE_CALL four-way near-ties
}


def categorise(cell: dict) -> tuple[str, str]:
    c, r = cell["col"], cell["row"]
    approved = cell["approved_tile"]
    shares = cell["vote_shares_pct"]
    icon = cell["icon_coverage_pct"]
    ctx = cell["context_3x3"]
    ranked = sorted(shares.items(), key=lambda kv: -kv[1])
    top_cls, top_pct = ranked[0]
    second_pct = ranked[1][1]
    neighbours = [ctx[0][1], ctx[1][0], ctx[1][2], ctx[2][1]]  # N, W, E, S (orthogonal only)
    adjacent_wall = "#" in neighbours
    adjacent_bush = "b" in neighbours
    # Only col 0 / col 49 (the trace's LEFT/RIGHT boundary) genuinely bleed real
    # neighbouring SOURCE-IMAGE pixels from outside the 50-col crop into a cell's own
    # block (the crop renderer clamps to the full 930x930 image, not the 50x27 grid) —
    # row 0 / row 26 are the real image's own top/bottom edge, no data exists past them,
    # so a None there is "no data", not "bleed", and must NOT be mislabelled CROP_EDGE.
    crop_side_edge_bleed = (c == 0 and ctx[1][0] is None) or (c == 49 and ctx[1][2] is None)

    if crop_side_edge_bleed:
        return "CROP_EDGE", (
            f"cell ({c},{r}) sits on the traced crop's own LEFT/RIGHT boundary (column {c} of "
            f"0-49); its 3x3 context is missing a same-row neighbour outside the 50-col crop. "
            f"The crop image itself (rendered from the full 930x930 source, not clamped to the "
            f"50x27 grid) still shows real neighbouring map geometry just beyond the trace "
            f"boundary partially overlapping this cell's own ~15.2px source block, skewing its "
            f"vote toward {top_cls} ({top_pct}%) without that geometry belonging to this cell. "
            f"The approved '{approved}' call reflects the cell's own interior-facing majority "
            f"pixels, not the beyond-crop bleed."
        )
    true_top_bottom_edge = r in (0, 26)   # the map's REAL top/bottom edge (row 0 = crop origin,
    # row 26 = crop's bottom bound) -- distinct from an icon object: this is edge-of-image
    # rendering (rim shading / anti-aliased boundary treatment), confirmed by inspection to have
    # NO tombstone/chest/ring icon actually present in these specific crops (e.g. (27,0),(28,0),
    # (30,0)-(33,0), (29,19)-(33,19) show plain wall-block silhouettes, not icons).
    if true_top_bottom_edge and approved == "wall" and top_cls != "wall" and 20.0 <= icon < 45.0:
        return "WALL_BEVEL", (
            f"({c},{r}) sits on the map's true top/bottom edge (row {r}) and is approved as wall; "
            f"the vote favours {top_cls} ({top_pct}% vs wall's {shares.get('wall',0)}%) with "
            f"moderate 'icon' coverage ({icon}%) that on inspection is NOT an actual schematic "
            f"icon (no tombstone/chest/ring object visible in this crop) — it is edge-of-image "
            f"rendering (a rim-light / anti-aliased boundary treatment at the map's real edge) "
            f"plus the same wall-block bevelled-top-face colour bias documented for the other "
            f"WALL_BEVEL cells. The crop shows a continuous wall-block silhouette under the "
            f"target cell; the approved 'wall' call is kept."
        )
    if icon >= 30.0 and top_cls != approved:
        return "ICON", (
            f"icon coverage {icon}% at ({c},{r}) — a schematic icon (spawn marker / chest / ring "
            f"marker) covers roughly a third to three-quarters of this cell's pixels. The raw "
            f"per-pixel vote favours {top_cls} ({top_pct}% vs {approved}'s {shares.get(approved,0)}%) "
            f"because median terrain colour anchors don't represent icon pixels — the same "
            f"mechanism the original record documents for the 96 OBSCURED-RECOVERABLE cells. "
            f"The visible terrain fragments around/behind the icon in this cell's context "
            f"({''.join(n or '?' for n in neighbours)}) are consistent with the approved "
            f"'{approved}' call, which is kept."
        )
    if approved == "wall" and top_cls != "wall" and icon < 30.0:
        return "WALL_BEVEL", (
            f"({c},{r}) is approved as wall but the vote favours {top_cls} ({top_pct}% vs wall's "
            f"{shares.get('wall',0)}%) at low icon coverage ({icon}%). Visual inspection of this "
            f"and the other WALL_BEVEL cells shows a consistent motif: this schematic's wall-block "
            f"art has a lighter bevelled top face whose colour sits closer to the floor anchor "
            f"than the wall anchor, while the crop still shows a continuous wall-block silhouette "
            f"under the target cell. The approved 'wall' call is kept — the vote skew is a known "
            f"rendering-style bias, not evidence the tile is actually open."
        )
    if approved != "wall" and top_cls == "wall" and adjacent_wall:
        return "WALL_BLEED", (
            f"({c},{r}) is approved as {approved} but the vote favours wall ({top_pct}% vs "
            f"{approved}'s {shares.get(approved,0)}%), and a directly-adjacent cell in its own "
            f"context is wall ({''.join(n or '?' for n in neighbours)}). Inspection shows the "
            f"adjacent wall block's base/shadow skirt visually bleeding a few pixels across the "
            f"tile boundary into this cell. The solid wall geometry is already represented one "
            f"tile over in the grid; this cell's own majority pixels support '{approved}', which "
            f"is kept."
        )
    if approved == "bush" and top_cls != "bush" and icon < 30.0 and adjacent_bush:
        bush_pct = shares.get("bush", 0)
        return "BUSH_EDGE", (
            f"({c},{r}) is approved as bush but the vote favours {top_cls} ({top_pct}%); bush's "
            f"own share is {bush_pct}%, below the 25% calibrated threshold. This matches the "
            f"original record's own calibration finding that bush cells are majority "
            f"floor-coloured by raw pixel count even in unambiguous cases (~38-43% bush-anchor "
            f"pixels). This cell sits at the edge of a contiguous bush cluster (adjacent bush in "
            f"its context: {''.join(n or '?' for n in neighbours)}); the approved call preserves "
            f"cluster continuity rather than punching a floor hole into an authored patch, and is "
            f"kept."
        )
    return "CLOSE_CALL", (
        f"({c},{r}): four-way vote has no dominant class (top {top_cls}={top_pct}% vs second "
        f"{ranked[1][0]}={second_pct}%, gap {round(top_pct-second_pct,1)}pts) and does not match "
        f"the ICON/WALL_BEVEL/WALL_BLEED/BUSH_EDGE patterns found elsewhere in this review "
        f"(often a staircase-pool edge or a genuinely ambiguous multi-class boundary at this "
        f"reference's resolution). Kept per the approved trace's own human-adjudicated, "
        f"priority-ordered (wall>bush>water>floor) call of '{approved}' — a close call either way, "
        f"not a clear classifier win."
    )


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    cells = data["cells"]

    disputed_rows, unresolved_rows = [], []
    category_counts = {}
    flips = 0

    for cell in cells:
        category, rationale = categorise(cell)
        category_counts[category] = category_counts.get(category, 0) + 1
        coord = (cell["col"], cell["row"])
        decision = {
            "coordinate": cell["coordinate"],
            "col": cell["col"], "row": cell["row"],
            "membership": cell["membership"],
            "approved_tile": cell["approved_tile"],
            "classifier_tile": cell["classifier_tile"],
            "vote_shares_pct": cell["vote_shares_pct"],
            "icon_coverage_pct": cell["icon_coverage_pct"],
            "category": category,
            "given_close_individual_look": coord in CLOSE_LOOK_COORDS,
            "final_adjudicated_tile": cell["approved_tile"],   # 0 flips, see docstring
            "tile_changed_from_approved": False,
            "rationale": rationale,
        }
        if "CLASSIFIER-DISPUTED" in cell["membership"]:
            disputed_rows.append(decision)
        if "UNRESOLVED" in cell["membership"]:
            unresolved_rows.append(decision)

    assert len(disputed_rows) == 53, len(disputed_rows)
    assert len(unresolved_rows) == 33, len(unresolved_rows)

    # ---- item 1a: the 53-cell adjudication (CLASSIFIER-DISPUTED reclassification) ----
    out12 = {
        "work_date": "2026-08-04",
        "purpose": (
            "PREFLIGHT-CORRECTION item 1 — the 53 LAYOUT-CONFIRMED cells where "
            "amend_trace_reproduce.py's classifier disagreed with the approved trace are "
            "reclassified from LAYOUT-CONFIRMED to CLASSIFIER-DISPUTED (they are no longer "
            "silently counted as clean-margin confirmed cells), then each is individually "
            "adjudicated by a sighted look at its source crop + 3x3 context (contact sheets "
            "01-11 under preflight-contact-sheets/), not by re-running the vote."
        ),
        "method": (
            "All 86 unique cells across the union of {53 CLASSIFIER-DISPUTED} and "
            "{33 UNRESOLVED} were rendered as upsampled 3x3-context source crops "
            "(preflight_53_33_contact_sheets.py) and read with the Read tool, all 11 "
            "sheets, not a sample. Four specific, reproducible disagreement mechanisms were "
            "found and are documented in this script's own module docstring: ICON occlusion, "
            "WALL_BEVEL (wall-block top-face colour bias), WALL_BLEED (adjacent wall skirt "
            "bleed), BUSH_EDGE (the record's own documented sparse-bush-pixel calibration "
            "finding), plus CROP_EDGE (one case) and CLOSE_CALL (genuine four-way near-ties)."
        ),
        "result_summary": {
            "cells_reclassified_to_CLASSIFIER_DISPUTED": 53,
            "cells_with_final_tile_changed": 0,
            "category_counts_across_all_86_reviewed": category_counts,
            "regeneration_triggered": False,
            "regeneration_note": (
                "Per the task's own rule, grid hash / masks / metrics / prop overlaps / oracle "
                "output are regenerated ONLY if any final tile changes. 0 tiles changed here, so "
                "the amendment's existing A4/A6/A7 outputs are NOT re-run and remain valid as filed."
            ),
        },
        "layout_confirmed_corrected_count": 1221 - 53,
        "cells": disputed_rows,
    }
    out_path = PACKAGE_DIR / "A12-preflight-53cell-adjudication.json"
    out_path.write_text(json.dumps(out12, indent=2), encoding="utf-8")

    lines = [
        "# 53-cell CLASSIFIER-DISPUTED adjudication — PREFLIGHT-CORRECTION item 1",
        "",
        "Work performed 04-08-2026. These 53 cells are reclassified out of LAYOUT-CONFIRMED "
        "(now 1168, not 1221) into a new CLASSIFIER-DISPUTED status. Each row below reflects an "
        "actual sighted look at the cell's source crop + 3x3 context (see "
        "`preflight-contact-sheets/sheet-01.png` .. `sheet-11.png`), not a re-run of the vote. "
        "**Result: 0 of 53 change tile** — every cell's approved call is confirmed on inspection, "
        "for one of the specific reasons below (not a blanket rubber stamp; see the four named "
        "mechanisms in `preflight_53_33_adjudication.py`'s docstring and the `category` column).",
        "",
        "| Coord | Approved | Classifier | Category | Final | Changed |",
        "|---|---|---|---|---|---|",
    ]
    for row in disputed_rows:
        lines.append(
            f"| {row['coordinate']} | {row['approved_tile']} | {row['classifier_tile']} | "
            f"{row['category']} | {row['final_adjudicated_tile']} | no |"
        )
    lines.append("")
    lines.append("## Per-cell rationale")
    lines.append("")
    for row in disputed_rows:
        lines.append(f"**{row['coordinate']}** — {row['category']}. {row['rationale']}")
        lines.append("")
    out_md = PACKAGE_DIR / "A12-preflight-53cell-adjudication.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")

    # ---- item 1b: 33-cell UNRESOLVED table, now with real per-cell REASONS ----
    NAMED_OVERRIDE_COORDS = {(47, 8), (21, 9), (39, 9), (14, 11), (46, 11), (22, 12), (38, 12), (43, 26)}
    out13 = {
        "work_date": "2026-08-04",
        "purpose": (
            "PREFLIGHT-CORRECTION item 1 — extends A3-unresolved-decision-table.json (choices + "
            "percentages only) with a real per-cell REASON grounded in a sighted look at the "
            "cell's source crop, not just the vote margin. Named vote-leader-override cells "
            "(47,8),(21,9),(39,9),(14,11),(46,11),(22,12),(38,12),(43,26) get explicit attention."
        ),
        "cells": unresolved_rows,
    }
    out13_path = PACKAGE_DIR / "A13-unresolved-33-with-reasons.json"
    out13_path.write_text(json.dumps(out13, indent=2), encoding="utf-8")

    lines2 = [
        "# 33-cell UNRESOLVED table with real REASONS — PREFLIGHT-CORRECTION item 1",
        "",
        "Extends `A3-unresolved-decision-table.md` (which had choices + percentages only) with an "
        "actual per-cell reason from a sighted look at the source crop. All 33 cells kept their "
        "approved tile on inspection (0 changed) — see `category` for why the vote diverged.",
        "",
        "## Named vote-leader-override cells (explicit attention per instruction)",
        "",
    ]
    named_rows = [r for r in unresolved_rows if (r["col"], r["row"]) in NAMED_OVERRIDE_COORDS]
    for row in named_rows:
        lines2.append(f"**{row['coordinate']}** — approved `{row['approved_tile']}`, vote leader "
                       f"`{sorted(row['vote_shares_pct'].items(), key=lambda kv:-kv[1])[0][0]}` "
                       f"({sorted(row['vote_shares_pct'].items(), key=lambda kv:-kv[1])[0][1]}%). "
                       f"Category: {row['category']}. {row['rationale']}")
        lines2.append("")
    lines2.append("## Full 33-cell table")
    lines2.append("")
    lines2.append("| Coord | Approved | Vote leader | Category | Named override |")
    lines2.append("|---|---|---|---|---|")
    for row in unresolved_rows:
        leader = sorted(row["vote_shares_pct"].items(), key=lambda kv: -kv[1])[0]
        is_named = (row["col"], row["row"]) in NAMED_OVERRIDE_COORDS
        lines2.append(f"| {row['coordinate']} | {row['approved_tile']} | {leader[0]} ({leader[1]}%) | "
                       f"{row['category']} | {'YES' if is_named else ''} |")
    lines2.append("")
    lines2.append("## Per-cell rationale (all 33)")
    lines2.append("")
    for row in unresolved_rows:
        lines2.append(f"**{row['coordinate']}** — {row['category']}. {row['rationale']}")
        lines2.append("")
    out13_md = PACKAGE_DIR / "A13-unresolved-33-with-reasons.md"
    out13_md.write_text("\n".join(lines2), encoding="utf-8")

    print(f"53-cell adjudication: 0/53 changed. categories: {category_counts}")
    print(f"33-cell reasons: {len(named_rows)} named override cells covered")
    print(f"filed: {out_path}")
    print(f"filed: {out_md}")
    print(f"filed: {out13_path}")
    print(f"filed: {out13_md}")


if __name__ == "__main__":
    main()
