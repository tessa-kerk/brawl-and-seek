"""C9B bush semantics against the independent raw-source body authority."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import c9b_oracle as oracle  # noqa: E402
from _harness import game, Tally  # noqa: E402


with game(width=1020, height=765, query="?v=56-c9b-bush") as (page, errors):
    tally = Tally()
    radius = page.evaluate("CFG.playerRadius * Arena.T")
    bush_cells = [
        (col, row)
        for row, line in enumerate(oracle.GRID)
        for col, value in enumerate(line)
        if value == "b"
    ]
    expected = [
        not oracle.body_playable(*oracle.centre(col, row), radius)
        for col, row in bush_cells
    ]
    runtime = page.evaluate(
        "cells=>cells.map(([c,r])=>Arena.isSolid(c,r))",
        [list(cell) for cell in bush_cells],
    )
    mismatches = [
        {
            "cell": list(cell),
            "expected_solid": want,
            "runtime_solid": got,
            "category": oracle.body_category(*oracle.centre(*cell), radius),
        }
        for cell, want, got in zip(bush_cells, expected, runtime)
        if want != got
    ]
    print(
        f"  semantic bushes={len(bush_cells)} "
        f"walkable={expected.count(False)} blocked={expected.count(True)} "
        f"mismatches={mismatches[:5]}"
    )
    tally.check(
        "every semantic bush centre follows the independent ordered body authority",
        not mismatches,
    )

    approved_walkable = [
        cell
        for cell in bush_cells
        if oracle.body_playable(*oracle.centre(*cell), radius)
    ]
    page.evaluate(
        "STATE.camoSurfaces={wall:false,bush:true,water:false,floor:false}"
    )
    camo_types = page.evaluate(
        """([cells,radius]) => cells.map(([c,r]) => {
          const p=Arena.centre(c,r);
          return Arena.camoSurface(p.x,p.y,radius)?.type || null;
        })""",
        [[list(cell) for cell in approved_walkable], radius],
    )
    tally.check(
        "every approved walkable bush centre still camos as bush",
        all(value == "bush" for value in camo_types),
    )

    # These two prior false-green exception cells visibly overlap the lake
    # silhouette. C9B keeps their bush identity but never lets that identity
    # erase water.
    seam_cells = [(18, 13), (21, 14)]
    seam = page.evaluate(
        """([cells,radius]) => cells.map(([c,r]) => {
          const p=Arena.centre(c,r);
          return {
            grid:Arena.grid[r][c],
            solid:Arena.isSolid(c,r),
            playable:Arena.isPlayableBody(p.x,p.y,radius),
            camo:Arena.camoSurface(p.x,p.y,radius)?.type || null
          };
        })""",
        [[list(cell) for cell in seam_cells], radius],
    )
    tally.check(
        "lake-overlapped bush cells retain semantic bush identity",
        all(item["grid"] == "b" for item in seam),
    )
    tally.check(
        "lake-overlapped bush cells cannot punch holes in water",
        all(item["solid"] and not item["playable"] for item in seam),
    )

    # Flat foliage never becomes collision on its own: the complete upper band
    # remains the same real bush surface all the way across.
    upper = [(col, 3) for col in range(16, 42)]
    tally.check(
        "all 26 upper-corridor bush centres remain walkable",
        all(
            oracle.body_playable(*oracle.centre(*cell), radius)
            for cell in upper
        ),
    )
    tally.check(
        "all 25 upper-corridor edges remain swept-body open",
        all(
            oracle.edge_open(col, 3, col + 1, 3)
            for col in range(16, 41)
        ),
    )

    tally.finish("bush", errors)
