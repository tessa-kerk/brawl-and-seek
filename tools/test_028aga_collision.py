"""C9B focused corridor, seam, fossil, contact and negative-control gate."""

from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import c9b_oracle as oracle  # noqa: E402
from _harness import game, Tally  # noqa: E402


def traverse(page, points: list[tuple[float, float]], radius: float) -> dict:
    return page.evaluate(
        """([points,radius]) => {
          let x=points[0][0], y=points[0][1];
          const samples=[[x,y]];
          for(let index=1; index<points.length; index++){
            const target=points[index];
            let guard=0;
            while(Math.hypot(target[0]-x,target[1]-y)>1 && guard++<1000){
              const dx=target[0]-x,dy=target[1]-y,d=Math.hypot(dx,dy);
              const step=Math.min(4,d);
              const p=Arena.collide(x,y,dx/d*step,dy/d*step,radius);
              if(Math.hypot(p.x-x,p.y-y)<.01) break;
              x=p.x;y=p.y;samples.push([x,y]);
            }
          }
          return {x,y,samples};
        }""",
        [[list(point) for point in points], radius],
    )


def route_passes(
    page,
    points: list[tuple[float, float]],
    radius: float,
    *,
    tolerance: float = 3,
) -> tuple[bool, dict]:
    result = traverse(page, points, radius)
    target = points[-1]
    reached = math.hypot(result["x"] - target[0], result["y"] - target[1]) <= tolerance
    independently_safe = all(
        oracle.body_playable(sample[0], sample[1], radius)
        for sample in result["samples"]
    )
    return reached and independently_safe, result


def seam_routes() -> list[dict]:
    routes = []
    for row, line in enumerate(oracle.GRID):
        for col, value in enumerate(line):
            if value != "b":
                continue
            for name, dc, dr in (
                ("right", 1, 0),
                ("left", -1, 0),
                ("down", 0, 1),
                ("up", 0, -1),
            ):
                if oracle.tile_value(col + dc, row + dr) != "~":
                    continue
                cx, cy = oracle.centre(col, row)
                tangent_x, tangent_y = -dr, dc
                tangent = None
                for away in range(0, 29, 4):
                    bx, by = cx - dc * away, cy - dr * away
                    for half_length in range(20, 5, -2):
                        start = (
                            bx - tangent_x * half_length,
                            by - tangent_y * half_length,
                        )
                        end = (
                            bx + tangent_x * half_length,
                            by + tangent_y * half_length,
                        )
                        if oracle.swept_body_valid(*start, *end):
                            tangent = (start, end)
                            break
                    if tangent:
                        break
                if not tangent:
                    raise AssertionError(
                        f"No independent parallel route at bush/lake seam {(col,row,name)}"
                    )
                water = oracle.centre(col + dc, row + dr)
                crossing_start = (cx - dc * 20, cy - dr * 20)
                routes.append(
                    {
                        "bush": (col, row),
                        "lake": (col + dc, row + dr),
                        "toward": name,
                        "parallel": tangent,
                        "crossing": (crossing_start, water),
                        "normal": (dc, dr),
                    }
                )
    return routes


def prop_cases() -> list[dict]:
    cases = []
    for prop in oracle.PROPS:
        reach = oracle.PLAYER_RADIUS + prop["radius"]
        for index in range(64):
            angle = 2 * math.pi * index / 64
            nx, ny = math.cos(angle), math.sin(angle)
            tx, ty = -ny, nx
            start = (prop["x"] + nx * (reach + 8), prop["y"] + ny * (reach + 8))
            normal = (prop["x"] + nx * (reach - 4), prop["y"] + ny * (reach - 4))
            tangent = (start[0] + tx * 6, start[1] + ty * 6)
            if (
                oracle.body_playable(*start)
                and oracle.body_category(*normal) == f"prop:{prop['id']}"
                and oracle.body_playable(*tangent)
            ):
                cases.append(
                    {
                        "id": prop["id"],
                        "start": start,
                        "normal": normal,
                        "tangent": tangent,
                    }
                )
                break
        else:
            raise AssertionError(f"No independent contact case for {prop['id']}")
    return cases


def source_contact_case(category: str) -> dict:
    for y in range(
        int(oracle.PLAYABLE_TOP + oracle.PLAYER_RADIUS + 8),
        int(oracle.WORLD_H - oracle.PLAYER_RADIUS - 8),
        8,
    ):
        for x in range(
            int(oracle.PLAYER_RADIUS + 8),
            int(oracle.WORLD_W - oracle.PLAYER_RADIUS - 8),
            8,
        ):
            if not oracle.body_playable(x, y):
                continue
            for dx, dy in ((8, 0), (-8, 0), (0, 8), (0, -8)):
                if oracle.body_category(x + dx, y + dy) != category:
                    continue
                tangent = (x - dy, y + dx)
                if oracle.body_playable(*tangent):
                    return {
                        "start": (x, y),
                        "normal": (x + dx, y + dy),
                        "tangent": tangent,
                    }
    raise AssertionError(f"No independent contact case for {category}")


with game(width=1920, height=1080, query="?v=56-c9b-focused") as (page, errors):
    tally = Tally()
    radius = page.evaluate("CFG.playerRadius * Arena.T")

    # Exact reproduction of the reviewer findings, resolved category by
    # category rather than with semantic floor or bush exceptions.
    near = []
    body_blocked = []
    for row, line in enumerate(oracle.GRID):
        for col, value in enumerate(line):
            if value not in ".S":
                continue
            x, y = oracle.centre(col, row)
            distance = oracle.old_field_distance(x, y)
            if distance < 20:
                near.append((col, row, oracle.body_category(x, y)))
            if oracle.old_field_blocks(x, y):
                body_blocked.append((col, row, oracle.body_category(x, y)))
    tally.check("all 22 semantic-floor/field disagreements are inventoried", len(near) == 22)
    tally.check("all 11 player-radius old-field blockers are inventoried", len(body_blocked) == 11)
    tally.check(
        "the 11 old-field body blockers resolve to real lake contact",
        all(category == "lake-contact" for _, _, category in body_blocked),
    )

    # Tessa's repeatedly reported upper grass route: one uninterrupted held
    # left/right traversal through the complete row-3 corridor.
    upper_left = oracle.centre(16, 3)
    upper_right = oracle.centre(41, 3)
    forward_ok, forward = route_passes(page, [upper_left, upper_right], radius)
    reverse_ok, reverse = route_passes(page, [upper_right, upper_left], radius)
    print(
        f"  upper corridor forward_end={(forward['x'],forward['y'])} "
        f"reverse_end={(reverse['x'],reverse['y'])}"
    )
    tally.check("upper grass corridor is continuously traversable left-to-right", forward_ok)
    tally.check("upper grass corridor is continuously traversable right-to-left", reverse_ok)

    # Four genuine floor -> bush -> connected bush -> floor routes, with each
    # cardinal direction used for the entry edge.
    crossing_cells = {
        "right": [(31, 4), (32, 4), (33, 4), (33, 5)],
        "left": [(29, 4), (28, 4), (27, 4), (27, 5)],
        "down": [(24, 5), (24, 6), (25, 6), (25, 5)],
        "up": [(29, 4), (29, 3), (30, 3), (30, 4)],
    }
    for name, cells in crossing_cells.items():
        values = [oracle.tile_value(*cell) for cell in cells]
        points = [oracle.centre(*cell) for cell in cells]
        expected = values[0] in ".S" and values[1:3] == ["b", "b"] and values[3] in ".S"
        passed, result = route_passes(page, points, radius)
        tally.check(
            f"{name} floor-bush-connected-bush-floor route is real and traversable",
            expected and passed,
        )

    # Every audited bush/lake adjacency gets a real parallel bush movement and
    # a blocked normal crossing. Runtime samples are judged with the independent
    # source masks, so a semantic bush shortcut cannot false-green this gate.
    seams = seam_routes()
    seam_failures = []
    for seam in seams:
        parallel_ok, parallel = route_passes(page, list(seam["parallel"]), radius)
        crossing = traverse(page, list(seam["crossing"]), radius)
        crossing_safe = all(
            oracle.body_playable(sample[0], sample[1], radius)
            for sample in crossing["samples"]
        )
        lake_target = seam["crossing"][1]
        stopped_before_lake = (
            math.hypot(crossing["x"] - lake_target[0], crossing["y"] - lake_target[1])
            > 3
        )
        if not (parallel_ok and crossing_safe and stopped_before_lake):
            seam_failures.append(
                {
                    "seam": seam,
                    "parallel_end": [parallel["x"], parallel["y"]],
                    "crossing_end": [crossing["x"], crossing["y"]],
                }
            )
    print(f"  bush/lake seams={len(seams)} failures={seam_failures[:3]}")
    tally.check("all 16 bush/lake seams preserve water while allowing parallel bush travel", not seam_failures)

    # Six audited flat-fossil families/instances are crossed from both axes.
    fossil_bboxes = [
        (2, [1050, 187, 19, 33]),
        (3, [1211, 352, 170, 80]),
        (5, [437, 504, 87, 41]),
        (6, [242, 828, 148, 85]),
        (8, [1802, 668, 12, 18]),
        (9, [1573, 1051, 22, 30]),
    ]
    fossil_failures = []
    for fossil_id, (x, y, width, height) in fossil_bboxes:
        world_x = (x + width / 2) * oracle.TILE / oracle.SOURCE_TILE
        world_y = (y + height / 2) * oracle.TILE / oracle.SOURCE_TILE
        x_ok, _ = route_passes(
            page,
            [(world_x - 20, world_y), (world_x + 20, world_y)],
            radius,
        )
        y_ok, _ = route_passes(
            page,
            [(world_x, world_y - 20), (world_x, world_y + 20)],
            radius,
        )
        if not (x_ok and y_ok):
            fossil_failures.append([fossil_id, x_ok, y_ok])
    tally.check("representative flat fossils cross cleanly from both axes", not fossil_failures)

    # One wall/fence and one lake contact plus all 29 authored prop bases:
    # blocked normal, free tangent, and independently playable result.
    contact_failures = []
    for category in ("wall/fence-contact", "lake-contact"):
        case = source_contact_case(category)
        normal = traverse(page, [case["start"], case["normal"]], radius)
        tangent_ok, _ = route_passes(page, [case["start"], case["tangent"]], radius)
        normal_stopped = math.hypot(
            normal["x"] - case["normal"][0],
            normal["y"] - case["normal"][1],
        ) > 1
        if not (
            normal_stopped
            and tangent_ok
            and oracle.body_playable(normal["x"], normal["y"], radius)
        ):
            contact_failures.append(category)
    tally.check("wall/fence and lake contacts block normals but preserve tangents", not contact_failures)

    prop_failures = []
    for case in prop_cases():
        normal = traverse(page, [case["start"], case["normal"]], radius)
        tangent_ok, _ = route_passes(page, [case["start"], case["tangent"]], radius)
        normal_stopped = math.hypot(
            normal["x"] - case["normal"][0],
            normal["y"] - case["normal"][1],
        ) > 1
        if not (
            normal_stopped
            and tangent_ok
            and oracle.body_playable(normal["x"], normal["y"], radius)
        ):
            prop_failures.append(case["id"])
    print(f"  authored prop cases={len(oracle.PROPS)} failures={prop_failures}")
    tally.check("all 29 stump/barrel bases block normals and preserve free tangents", not prop_failures)

    # Independent negative controls must fail before the clean gate can pass.
    corridor_start, corridor_end = oracle.centre(28, 3), oracle.centre(29, 3)
    blocker = (
        (corridor_start[0] + corridor_end[0]) / 2,
        (corridor_start[1] + corridor_end[1]) / 2,
        4,
    )
    tally.check(
        "negative control: a corrupted upper corridor is detected",
        oracle.swept_body_valid(*corridor_start, *corridor_end)
        and not oracle.swept_body_valid(
            *corridor_start,
            *corridor_end,
            extra_blocker=blocker,
        ),
    )
    seam_control = next(
        seam
        for seam in seams
        if oracle.body_playable(*oracle.centre(*seam["lake"]), ignore_lake=True)
    )
    lake_centre = oracle.centre(*seam_control["lake"])
    tally.check(
        "negative control: ignoring a bush/lake seam is detected",
        not oracle.body_playable(*lake_centre)
        and oracle.body_playable(*lake_centre, ignore_lake=True),
    )
    corrupted_path = [(27, 8), (27, 7), (27, 2), (27, 6)]
    tally.check(
        "negative control: a decorative-row bot path is detected",
        any(oracle.decorative(*cell) for cell in corrupted_path),
    )

    tally.finish("028AG C9B movement authority", errors)
