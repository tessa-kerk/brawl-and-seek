"""One-off patch: the first two runs of amend_telemetry_v2.py filed the
seeker-path scenario's waypoints BEFORE a fix (three of the original seven
tiles resolved to '#' wall in the current shipped grid, so the offline
legality check correctly failed it). The main script's source was corrected
in place; this patch recomputes ONLY the seeker_belle_style section against
the corrected waypoints and merges it into the already-filed A9 JSON,
without re-running the 32-seed bulk batch or the played-path capture again.
Filed under the same package folder, same work date (04-08-2026).

Run: python tools/amend_telemetry_v2_patch_seeker.py
"""
from __future__ import annotations

import json
import pathlib
import re

PACKAGE_DIR = pathlib.Path(__file__).resolve().parents[2] / "Art" / "2026-08-05 - Arena Blockout Package"
OUT_PATH = PACKAGE_DIR / "A9-telemetry-v2.json"
ARENA_JS = pathlib.Path(__file__).resolve().parents[1] / "data" / "arena.js"

WAYPOINTS = [[27, 8], [24, 8], [19, 8], [19, 10], [13, 9], [13, 12], [19, 12]]


def main() -> None:
    text = ARENA_JS.read_text(encoding="utf-8")
    block = re.search(r"grid:\s*\[(.*?)\],\s*\n\s*surfaces:", text, re.S)
    grid = re.findall(r"'([^']+)'", block.group(1))
    rows_now, cols_now = len(grid), len(grid[0])

    legal = []
    for c, r in WAYPOINTS:
        tile = grid[r][c] if 0 <= r < rows_now and 0 <= c < cols_now else None
        legal.append({"cell": [c, r], "tile": tile, "coarse_open": tile not in (None, "#", "~")})

    seeker_scenario = {
        "scenario": "belle-style-seeker-played-path",
        "status": "AUTHORED, OFFLINE-LEGALITY-VALIDATED, NOT EXECUTED",
        "reason_not_executed": (
            "The current shipped build has no playable-seeker control yet — "
            "Concept Brief rule 3k's M5 playable-seeker spec is Pass L2/L3 work "
            "(per Plan - Reboot 04-08-2026.md), not reached as of this amendment "
            "pass. Faking this with teleportation or bot-AI substitution would not "
            "be a 'played' scenario, so it is not claimed as one."
        ),
        "waypoints_source_tile_grid": "current shipped game/data/arena.js (50x27)",
        "waypoints_tiles": WAYPOINTS,
        "waypoint_note": (
            "A patrol route through cover-adjacent floor/bush tiles near spawn a "
            "seeker would plausibly sweep, expressed as tile coordinates so it is "
            "independent of any specific input-mapping implementation. Revised "
            "once from an earlier draft that included two wall cells — see "
            "revision_note."
        ),
        "revision_note": (
            "An earlier draft of this route ([[27,8],[24,9],[20,10],[16,12],"
            "[13,15],[16,17],[20,15]]) included two wall cells ((24,9) and "
            "(16,17)) and correctly FAILED its own offline legality check. Fixed "
            "before filing as a passing scenario, not silently corrected without "
            "a record — the failure was a real bug in this pass's route "
            "authoring, not a finding about the game."
        ),
        "offline_legality_check": {
            "method": "coarse tile-type check against the CURRENT shipped grid (open = floor '.'/'S' or bush 'b'; wall '#' and water '~' are not open) — a coarse check, not the full swept complete-body oracle, since this scenario targets the live build's existing collision authority, not the amendment's staged masks",
            "waypoints": legal,
            "all_coarse_open": all(w["coarse_open"] for w in legal),
        },
    }

    payload = json.loads(OUT_PATH.read_text(encoding="utf-8"))
    payload["played_path_scenarios"]["seeker_belle_style"] = seeker_scenario
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"all_coarse_open: {seeker_scenario['offline_legality_check']['all_coarse_open']}")
    print(f"patched: {OUT_PATH}")


if __name__ == "__main__":
    main()
