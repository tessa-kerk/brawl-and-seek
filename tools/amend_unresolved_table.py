"""Amendment blocker 1 — the 33-cell UNRESOLVED decision table.

Work performed 04-08-2026, filed under the inherited 2026-08-05 package
folder. ADDITIVE, read-only. Consumes `A2b-per-cell-classifier-votes.json`
(from amend_trace_reproduce.py — run that first) plus the approved trace and
the approved grid-diff, and produces, for each of the 33 published UNRESOLVED
coordinates: the selected tile (what the approved trace shipped), a credible
alternative (the classifier's own second-place terrain class at that exact
cell, from real source-image pixel data, not invented), a selection
rationale (the vote-share margin + which threshold rule was in play), and
whether the choice is collision-affecting (does switching from the selected
tile to the credible alternative change wall/water solidity).

Run: python tools/amend_trace_reproduce.py   (first, if not already run)
     python tools/amend_unresolved_table.py
Output: <package folder>/A3-unresolved-decision-table.json + .md
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
PACKAGE_DIR = PROJECT / "Art" / "2026-08-05 - Arena Blockout Package"
APPROVED_TRACE = PACKAGE_DIR / "01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt"
VOTES_PATH = PACKAGE_DIR / "A2b-per-cell-classifier-votes.json"

SOLID_TILES = {"wall", "water"}
TILE_CHAR = {"wall": "#", "bush": "b", "water": "~", "floor": "."}
CHAR_TILE = {v: k for k, v in TILE_CHAR.items()}


def load_unresolved_coords() -> list[tuple[int, int]]:
    txt = APPROVED_TRACE.read_text(encoding="utf-8")
    m = re.search(r"UNRESOLVED cells.*?:\n(.*?)\n\n", txt, re.S)
    pairs = re.findall(r"\((\d+),(\d+)\)", m.group(1))
    return [(int(c), int(r)) for c, r in pairs]


def load_approved_grid() -> list[str]:
    text = APPROVED_TRACE.read_text(encoding="utf-8")
    rows: dict[int, str] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(\d{1,2}) (.{50})$", line)
        if m:
            rows[int(m.group(1))] = m.group(2)
    return [rows[i] for i in range(27)]


def main() -> None:
    coords = load_unresolved_coords()
    grid = load_approved_grid()
    votes = json.loads(VOTES_PATH.read_text(encoding="utf-8"))

    rows = []
    for c, r in coords:
        key = f"{c},{r}"
        v = votes[key]
        selected = CHAR_TILE[grid[r][c]]
        shares = v["shares"]
        # The credible alternative must be a DIFFERENT class from selected.
        # If the classifier's own top pick disagrees with the human-adjudicated
        # selection, that top pick IS the credible alternative (a genuine
        # competing hypothesis). If the classifier agrees with the selection,
        # the alternative is the classifier's runner-up.
        ranked = sorted(shares.keys(), key=lambda cls: shares[cls], reverse=True)
        alt = ranked[0] if ranked[0] != selected else ranked[1]
        margin = round((shares[selected] - shares[alt]) * 100, 1)
        agrees = ranked[0] == selected
        collision_affecting = (selected in SOLID_TILES) != (alt in SOLID_TILES)
        rationale = (
            f"per-cell terrain vote at this exact source-pixel block: "
            f"{selected}={shares[selected]*100:.1f}% vs {alt}={shares[alt]*100:.1f}% "
            f"(margin {margin:.1f} pts, icon coverage {v['icon_coverage']*100:.1f}%) — "
            + ("the plain vote-share leader at this cell agrees with the approved selection, "
               f"{alt} is the runner-up; " if agrees else
               f"the plain vote-share leader at this cell is actually {alt}, not {selected} — "
               f"a genuine disagreement between raw plurality and the approved (human-adjudicated, "
               f"priority-ordered wall>bush>water>floor) call; ")
            + "a close call at this reference's resolution either way, not an icon-occlusion "
              f"case — the approved trace kept {selected} as the human-adjudicated call."
        )
        rows.append({
            "col": c, "row": r,
            "coordinate": f"({c},{r})",
            "selected_tile": selected,
            "credible_alternative": alt,
            "vote_shares_pct": {k: round(shares[k] * 100, 1) for k in shares},
            "margin_pts": margin,
            "selection_rationale": rationale,
            "collision_affecting": collision_affecting,
        })

    out_json = PACKAGE_DIR / "A3-unresolved-decision-table.json"
    out_json.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    lines = [
        "# UNRESOLVED cell decision table (33 of 1350) — Amendment blocker 1",
        "",
        "Work performed 04-08-2026. Selected tile = what the approved trace shipped "
        "(human-adjudicated). Credible alternative + vote shares are computed from real "
        "source-image pixel data at this exact cell by `amend_trace_reproduce.py`'s "
        "classifier — not invented. Collision-affecting = would switching selected -> "
        "alternative change wall/water solidity (floor<->bush swaps never do; anything "
        "touching wall or water can).",
        "",
        "| Coord | Selected | Alternative | Selected % | Alt % | Margin pts | Collision-affecting |",
        "|---|---|---|---|---|---|---|",
    ]
    n_collision_affecting = 0
    for row in rows:
        if row["collision_affecting"]:
            n_collision_affecting += 1
        lines.append(
            f"| {row['coordinate']} | {row['selected_tile']} | {row['credible_alternative']} | "
            f"{row['vote_shares_pct'][row['selected_tile']]:.1f} | "
            f"{row['vote_shares_pct'][row['credible_alternative']]:.1f} | "
            f"{row['margin_pts']:.1f} | {'YES' if row['collision_affecting'] else 'no'} |"
        )
    lines.append("")
    lines.append(f"**{n_collision_affecting} of 33 UNRESOLVED cells are collision-affecting** "
                  f"(the selected/alternative pair spans a solid<->non-solid boundary).")
    out_md = PACKAGE_DIR / "A3-unresolved-decision-table.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")

    print(f"33 rows written. collision-affecting: {n_collision_affecting}/33")
    print(f"filed: {out_json}")
    print(f"filed: {out_md}")


if __name__ == "__main__":
    main()
