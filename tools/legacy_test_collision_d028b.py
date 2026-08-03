"""M1 collision proof — platform-independent.

Historical oracle = the immutable source-authority wall/lake masks plus prop circles
(`box_hits`), never `Arena.collide()`. Wall contact is independently rebuilt
from the locked 43px source-cell rule: the bottom-most real wall pixel in
each occupied x-column becomes a 7px ground-contact band, with at most 2px
closing. Every resulting band is retained.

Two invariants over a fine grid of positions x 8 dirs:
  - no-clip: collide() never leaves the player's box inside a wall
  - slide:   if an axis is geometrically free to move, collide() must move it
This is geometry, so it holds identically on every device.
"""
import math
import pathlib
import re
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game, Tally  # noqa: E402

STEP = 6.0
DIRS = [
    (1, 0), (-1, 0), (0, 1), (0, -1),
    (1, 1), (1, -1), (-1, 1), (-1, -1),
]
GAME = pathlib.Path(__file__).resolve().parent.parent
SOURCE_TILE = 43


def source_collision_distance():
    """Return distance-to-solid in immutable source pixels.

    This is deliberately rebuilt from the primary masks rather than importing
    runtime polygons or the collision builder's output.
    """
    wall = cv2.imread(
        str(GAME / "assets/world/d003-mask-wall.png"),
        cv2.IMREAD_GRAYSCALE,
    )
    lake = cv2.imread(
        str(GAME / "assets/world/d003-mask-lake.png"),
        cv2.IMREAD_GRAYSCALE,
    )
    bush = cv2.imread(
        str(GAME / "assets/world/d003-mask-bush.png"),
        cv2.IMREAD_GRAYSCALE,
    )
    if wall is None or lake is None or bush is None:
        raise RuntimeError("source-authority collision masks are missing")

    wall_binary = (wall > 20).astype(np.uint8)
    contact = np.zeros_like(wall_binary)
    source_h, source_w = wall_binary.shape
    source_cols = source_w // SOURCE_TILE
    source_rows = source_h // SOURCE_TILE

    # The data-authored map meaning is the semantic whitelist. Raw artwork is
    # sampled only inside an approved wall/fence cell; component area and
    # attachment to fossils or props can never create collision.
    arena_text = (GAME / "data/arena.js").read_text(encoding="utf-8")
    grid_block = re.search(
        r"grid:\s*\[(.*?)\],\s*\n\s*surfaces:",
        arena_text,
        flags=re.S,
    )
    if not grid_block:
        raise RuntimeError("could not read independent arena grid")
    grid = re.findall(r"'([^']+)'", grid_block.group(1))
    visible_bush_cells = {
        (col, row)
        for row, line in enumerate(grid)
        for col, value in enumerate(line)
        if value == "b"
    }
    visible_bush_cells.update((col, 2) for col in range(26, 36))

    for row, line in enumerate(grid):
        if row >= source_rows:
            break
        for col, value in enumerate(line[:source_cols]):
            if value != "#" or (col, row) in visible_bush_cells:
                continue
            x0 = col * SOURCE_TILE
            x1 = min(source_w, (col + 1) * SOURCE_TILE)
            y0 = row * SOURCE_TILE
            y1 = min(source_h, (row + 1) * SOURCE_TILE)
            for xx in range(x0, x1):
                ys = np.where(wall_binary[y0:y1, xx] != 0)[0]
                if len(ys):
                    yy = y0 + int(ys.max())
                    contact[max(y0, yy - 6):yy + 1, xx] = 1

    # Bushes override only wall/fence artwork. Lakes are applied last, so an
    # overlapping decorative bush pixel can never punch a walkable hole in
    # water. No global morphology is allowed to grow solids across objects.
    for col, row in visible_bush_cells:
        x0, x1 = col * SOURCE_TILE, min(source_w, (col + 1) * SOURCE_TILE)
        y0, y1 = row * SOURCE_TILE, min(source_h, (row + 1) * SOURCE_TILE)
        contact[y0:y1, x0:x1] = 0

    solid = np.maximum(contact, (lake > 20).astype(np.uint8))
    free = (1 - solid).astype(np.uint8)
    return cv2.distanceTransform(free, cv2.DIST_L2, 5), solid


# The shipped field is a deterministic 1/16-source-pixel format. Quantise the
# independently rebuilt oracle to that published format before sampling it;
# this checks the real asset contract without importing the runtime PNG.
_SOURCE_DISTANCE_RAW, SOURCE_SOLID = source_collision_distance()
SOURCE_QUANTISED = np.rint(_SOURCE_DISTANCE_RAW * 16).astype(np.uint16)
SOURCE_DISTANCE = SOURCE_QUANTISED / 16.0
SOURCE_H, SOURCE_W = SOURCE_DISTANCE.shape


def source_distance_at(source_x, source_y):
    """Bilinear distance at a continuous source coordinate.

    Nearest-pixel sampling creates a one-pixel staircase and Python/JavaScript
    disagree at exact .5 ties. Blending the four independent oracle samples
    gives one continuous, language-independent collision surface.
    """
    source_x = min(SOURCE_W - 1, max(0.0, source_x))
    source_y = min(SOURCE_H - 1, max(0.0, source_y))
    x0 = int(math.floor(source_x))
    y0 = int(math.floor(source_y))
    x1 = min(SOURCE_W - 1, x0 + 1)
    y1 = min(SOURCE_H - 1, y0 + 1)
    tx = source_x - x0
    ty = source_y - y0
    top = SOURCE_DISTANCE[y0, x0] * (1 - tx) + SOURCE_DISTANCE[y0, x1] * tx
    bottom = SOURCE_DISTANCE[y1, x0] * (1 - tx) + SOURCE_DISTANCE[y1, x1] * tx
    return float(top * (1 - ty) + bottom * ty)


with game() as (pg, errs):
    T = pg.evaluate("Arena.T")
    h = pg.evaluate("Player.h")
    cols = pg.evaluate("Arena.cols")
    rows = pg.evaluate("Arena.rows")
    props = pg.evaluate(
        "Arena.props.map(({id,kind,x,y,radius})=>({id,kind,x,y,radius}))")
    W, H = cols * T, rows * T

    def box_hits(x, y):
        source_x = x * SOURCE_TILE / T
        source_y = y * SOURCE_TILE / T
        source_radius = h * SOURCE_TILE / T
        if (source_x - source_radius < 0
                or source_y - source_radius < 0
                or source_x + source_radius >= SOURCE_W
                or source_y + source_radius >= SOURCE_H):
            return True
        if source_distance_at(source_x, source_y) < source_radius - 0.01:
            return True
        for prop in props:
            if math.hypot(x - prop["x"], y - prop["y"]) < (
                    h + prop["radius"] - 0.01):
                return True
        return False

    starts = []
    x = T * 0.5
    while x < W - T * 0.4:
        y = T * 0.5
        while y < H - T * 0.4:
            if not box_hits(x, y):
                starts.append((round(x, 2), round(y, 2)))
            y += 100
        x += 100
    cases = [
        [px, py, sx * STEP, sy * STEP]
        for (px, py) in starts
        for (sx, sy) in DIRS
    ]
    res = pg.evaluate(
        "(([cs,h])=>cs.map(c=>{"
        "const p=Arena.collide(c[0],c[1],c[2],c[3],h);"
        "return [p.x,p.y];}))",
        [cases, h],
    )

    clip = stuckx = stucky = 0
    y_examples = []
    clip_examples = []
    for (px, py, dx, dy), (rx, ry) in zip(cases, res):
        if box_hits(rx, ry):
            clip += 1
            if len(clip_examples) < 5:
                clip_examples.append(((px, py, dx, dy), (rx, ry)))
            continue
        if (dx != 0 and not box_hits(px + dx, py)
                and abs(rx - px) <= 0.5 * STEP):
            stuckx += 1
        if (dy != 0 and not box_hits(rx, py + dy)
                and abs(ry - py) <= 0.5 * STEP):
            stucky += 1
            if len(y_examples) < 3:
                y_examples.append(((px, py, dx, dy), (rx, ry)))

    t = Tally()
    field = cv2.imread(
        str(GAME / "assets/world/v55-d028b-collision-field.png"),
        cv2.IMREAD_UNCHANGED,
    )
    if field is None or field.shape[:2] != SOURCE_QUANTISED.shape:
        field_mismatches = SOURCE_QUANTISED.size
        field_solid_mismatches = SOURCE_QUANTISED.size
    else:
        runtime_quantised = (
            field[:, :, 2].astype(np.uint16) << 8
        ) | field[:, :, 1].astype(np.uint16)
        field_mismatches = int(np.count_nonzero(
            runtime_quantised != SOURCE_QUANTISED
        ))
        field_solid_mismatches = int(np.count_nonzero(
            (runtime_quantised == 0) != (SOURCE_QUANTISED == 0)
        ))
    print(
        f"  field mismatches={field_mismatches} "
        f"solid/free mismatches={field_solid_mismatches}"
    )
    t.check(
        "versioned field matches independent wall/lake/bush oracle exactly",
        field_mismatches == 0 and field_solid_mismatches == 0,
    )
    source_samples = [
        (1432.0, 1096.5),
        (1311.25, 451.75),
        (1086.4, 1159.6),
        (858.5, 19.5),
    ]
    expected_samples = [
        source_distance_at(source_x, source_y)
        for source_x, source_y in source_samples
    ]
    runtime_samples = pg.evaluate(
        "(([samples,T])=>samples.map(([sx,sy])=>"
        "Arena.sdfDistanceAt(sx*T/43,sy*T/43)))",
        [source_samples, T],
    )
    sample_delta = max(
        abs(expected - runtime)
        for expected, runtime in zip(expected_samples, runtime_samples)
    )
    print(
        f"  bilinear samples expected={expected_samples} "
        f"runtime={runtime_samples} max delta={sample_delta:.6f}"
    )
    t.check(
        "continuous SDF: runtime matches independent bilinear samples",
        sample_delta < 1e-6,
    )
    print(
        f"  {len(starts)} positions x 8 dirs = {len(cases)} cases  "
        f"(corridor {T}px, box {2*h:.1f}px)"
    )
    if y_examples:
        print(f"  sample blocked-Y cases: {y_examples}")
    if clip_examples:
        print(f"  sample clip cases: {clip_examples}")
    t.check("no-clip: collide never ends inside a wall or prop", clip == 0)
    t.check("slide: free X axis always moves", stuckx == 0)
    t.check("slide: free Y axis always moves", stucky == 0)

    # Explicitly prove that the real grid edge stops the player without a
    # decorative border-wall ring.
    edge_starts = [
        (x, y) for (x, y) in starts
        if (math.floor((x - h) / T) <= 0
            or math.floor((x + h) / T) >= cols - 1
            or math.floor((y - h) / T) <= 0
            or math.floor((y + h) / T) >= rows - 1)
    ]
    edge_cases = [
        [px, py, sx * STEP, sy * STEP]
        for (px, py) in edge_starts
        for (sx, sy) in DIRS
    ]
    edge_res = pg.evaluate(
        "(([cs,h])=>cs.map(c=>{"
        "const p=Arena.collide(c[0],c[1],c[2],c[3],h);"
        "return [p.x,p.y];}))",
        [edge_cases, h],
    )
    out_of_bounds = sum(
        1 for (rx, ry) in edge_res
        if (rx - h < -0.5 or rx + h > W + 0.5
            or ry - h < -0.5 or ry + h > H + 0.5)
    )
    print(
        f"  edge-of-map: {len(edge_starts)} boundary-adjacent positions "
        f"x 8 dirs = {len(edge_cases)} cases"
    )
    t.check(
        "edge-of-map: the true grid boundary always stops the box "
        "(no border wall needed)",
        out_of_bounds == 0,
    )

    t.finish("collision", errs)
