"""C9B independent complete-body collision and swept-edge proof.

All expectations in this suite are sourced from:
- A20 zero-prop authority (1,162 cells),
- promoted blockout grid + staged masks in `game/assets/world/blockout`.
"""

from __future__ import annotations

import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import c9b_oracle as c9b_oracle  # noqa: E402
import blockout_oracle as oracle  # noqa: E402
from _harness import game, Tally  # noqa: E402


EXPECTED_FROZEN_SDF_SHA = (
    "9838ec991763da89d1fe79fcbf4bc973f5930e8baaa34fa67bc54783c3ba77f1"
)


with game(width=1920, height=1080, query="?v=56-c9b-collision") as (page, errors):
    tally = Tally()
    radius = page.evaluate("CFG.playerRadius * Arena.T")
    # Source: A20 zero-prop + blockout authority, player-radius shared constant.
    tally.check(
        "independent and runtime player radii agree",
        abs(radius - oracle.PLAYER_RADIUS) < 1e-9,
    )

    # Compare every authored cell centre against the raw-source oracle. This is
    # deliberately broader than semantic sampling: floor centres near source
    # lake silhouettes and wall cells whose coarse symbol covers visible floor
    # are resolved by the ordered physical categories.
    centre_cases = []
    for row in range(oracle.ROWS):
        for col in range(oracle.COLS):
            x, y = oracle.centre(col, row)
            centre_cases.append(
                [x, y, oracle.body_playable(x, y), col, row]
            )
    centre_results = page.evaluate(
        """([cases,radius]) => cases.map(([x,y]) =>
          Arena.isPlayableBody(x,y,radius))""",
        [centre_cases, radius],
    )
    centre_mismatches = [
        {
            "cell": [case[3], case[4]],
            "expected": case[2],
            "runtime": actual,
            "category": oracle.body_category(case[0], case[1]),
        }
        for case, actual in zip(centre_cases, centre_results)
        if case[2] != actual
    ]
    print(
        f"  complete-body centre inventory={len(centre_cases)} "
        f"mismatches={len(centre_mismatches)} first={centre_mismatches[:5]}"
    )
    # Source: independent oracle over all authored centres (A20 / blockout masks).
    tally.check(
        "all 1,350 authored centres match the independent ordered authority",
        not centre_mismatches,
    )

    # Every four-neighbour edge is judged at 2-world-pixel increments by the
    # independent oracle, then compared with the runtime swept-body predicate.
    edge_cases = []
    for row in range(oracle.ROWS):
        for col in range(oracle.COLS):
            for dc, dr in ((1, 0), (0, 1)):
                next_col, next_row = col + dc, row + dr
                if next_col >= oracle.COLS or next_row >= oracle.ROWS:
                    continue
                start = oracle.centre(col, row)
                end = oracle.centre(next_col, next_row)
                edge_cases.append(
                    [
                        start[0],
                        start[1],
                        end[0],
                        end[1],
                        oracle.swept_body_valid(*start, *end),
                        col,
                        row,
                        next_col,
                        next_row,
                    ]
                )
    edge_results = page.evaluate(
        """([cases,radius]) => cases.map(([x0,y0,x1,y1]) =>
          Arena.sweptPlayableEdge(x0,y0,x1,y1,radius))""",
        [edge_cases, radius],
    )
    edge_mismatches = [
        {
            "edge": [case[5:7], case[7:9]],
            "expected": case[4],
            "runtime": actual,
        }
        for case, actual in zip(edge_cases, edge_results)
        if case[4] != actual
    ]
    print(
        f"  four-neighbour swept edges={len(edge_cases)} "
        f"mismatches={len(edge_mismatches)} first={edge_mismatches[:5]}"
    )
    # Source: independent 4-neighbour swept-body oracle over blockout authority.
    tally.check(
        "every four-neighbour edge matches the independent swept-body oracle",
        not edge_mismatches,
    )

    # Move from every independently reachable centre in four cardinal
    # directions. The result may slide or stop, but it may never finish inside
    # a blocker; an independently free destination must receive real movement.
    reachable = oracle.reachable_component((27, 8))
    move_cases = []
    step = 6.0
    for col, row in sorted(reachable):
        x, y = oracle.centre(col, row)
        for dx, dy in ((step, 0), (-step, 0), (0, step), (0, -step)):
            move_cases.append(
                [
                    x,
                    y,
                    dx,
                    dy,
                    oracle.body_playable(x + dx, y + dy),
                ]
            )
    move_results = page.evaluate(
        """([cases,radius]) => cases.map(([x,y,dx,dy]) => {
          const p=Arena.collide(x,y,dx,dy,radius);
          return [p.x,p.y];
        })""",
        [move_cases, radius],
    )
    clip_examples = []
    stuck_examples = []
    for case, result in zip(move_cases, move_results):
        x, y, dx, dy, independently_free = case
        rx, ry = result
        if not oracle.body_playable(rx, ry):
            clip_examples.append([case, result, oracle.body_category(rx, ry)])
        if independently_free and abs(rx - x) + abs(ry - y) < step * 0.5:
            stuck_examples.append([case, result])
    print(
        f"  movement cases={len(move_cases)} clips={len(clip_examples)} "
        f"false blockers={len(stuck_examples)} "
        f"first_clip={clip_examples[:3]} first_stuck={stuck_examples[:3]}"
    )
    # Source: independent complete-body sampler; movement must never return blocked end state.
    tally.check("movement never ends inside a complete-body blocker", not clip_examples)
    tally.check(
        "every independently free cardinal move receives movement",
        not stuck_examples,
    )

    # Source: A20 + blockout boundary policy and zero-prop mask authority.
    # The real top boundary is body-based, not a symbolic destination rule.
    # Decorative-row exclusion is removed for this promoted world.
    top_y = oracle.PLAYABLE_TOP + radius + 0.02
    top_x = oracle.centre(*oracle.ROW0_BUSH_TILE)[0]
    top_result = page.evaluate(
        """([x,y,radius]) => Arena.collide(x,y,0,-20,radius)""",
        [top_x, top_y, radius],
    )
    tally.check(
        "complete body cannot cross the true outer top boundary",
        top_result["y"] - radius >= oracle.PLAYABLE_TOP - 1e-6,
    )
    tally.check(
        "traced row-0 bush remains walkable under promoted boundary policy",
        oracle.body_playable(*oracle.centre(*oracle.ROW0_BUSH_TILE)),
    )
    tally.check(
        "runtime does not force row-0 decorative exclusion",
        not page.evaluate(
            "([c,r])=>Arena.isSolid(c,r)",
            list(oracle.ROW0_BUSH_TILE),
        ),
    )

    # C8's field stays byte-frozen as historical evidence, but it is no longer
    # allowed to override the C9B ordered composite.
    field_sha = hashlib.sha256(c9b_oracle.FIELD_PATH.read_bytes()).hexdigest()
    tally.check("historical D028B SDF bytes remain frozen", field_sha == EXPECTED_FROZEN_SDF_SHA)

    tally.finish("collision", errors)
