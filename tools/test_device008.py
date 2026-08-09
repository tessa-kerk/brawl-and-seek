"""Directive 008 independent device-truth spot checks.

The legacy barrel-collider checks are replaced with zero-prop staged-mask
negative controls because the promoted default keeps all 29 props parked.
Authority source is the A20 zero-prop accepted oracle, derived from the
50x27 promoted blockout grid and `game/assets/world/blockout` masks.
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import blockout_oracle as oracle
from _harness import game, Tally


with game(width=844, height=390, mobile=True) as (pg, errs):
    t = Tally()
    pg.evaluate("Game.skipHide();Game.pause();document.getElementById('banner').style.display='none'")

    # Derivation: CFG build stamp + runtime ARENA metadata must agree with current arena build.
    t.check(
        "V60 device stamp is live",
        pg.evaluate(
            """(() => {
              const build = CFG.BUILD;
              const stamp = (document.querySelector('.stamp')?.innerText || '');
              return stamp.includes('V' + build.n) && stamp.includes(build.milestone);
            })()"""
        ),
    )

    # Derivation: walkable floor samples from A20 blockout authority (source grid + staged masks).
    for tile in oracle.SOURCE_AUTHORITY_FLOOR_TILES:
        c, r = tile
        t.check(
            f"source-authority floor tile {c},{r} remains walkable",
            not pg.evaluate("([c,r]) => Arena.isSolid(c,r)", [c, r]),
        )

    # Derivation: blocked sample from A20 blockout source+mask authority.
    t.check(
        "source-authority wall-contact tile remains solid",
        pg.evaluate(
            "([c,r]) => Arena.isSolid(c,r)",
            list(oracle.NEGATIVE_CONTROL_WALL_TILE),
        ),
    )

    pg.evaluate("Game.pose({col:18,row:4.5,moving:false});Game.resume()")
    box = pg.locator("#stage").bounding_box()
    bx = box["x"] + max(78, box["width"] * 0.15)
    by = box["y"] + box["height"] - max(120, box["height"] * 0.17)
    cdp = pg.context.new_cdp_session(pg)
    cdp.send(
        "Input.dispatchTouchEvent",
        {"type": "touchStart", "touchPoints": [{"x": bx, "y": by, "id": 1}]},
    )
    cdp.send(
        "Input.dispatchTouchEvent",
        {"type": "touchMove", "touchPoints": [{"x": bx - 60, "y": by, "id": 1}]},
    )

    # The heavier native leaf compositor changes wall-clock frame throughput but
    # not gameplay distance. Wait for the audited contact itself instead of a
    # fixed 2.1 seconds; timeout is a failure bound.
    pg.wait_for_function("Player.dbg && Player.dbg.blockedX", timeout=8000)
    west = pg.evaluate(
        "({x:Player.x/Arena.T,blocked:!!Player.dbg?.blockedX})"
    )
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    print("west_route=", west)
    # Derivation: direct runtime source-contact sample from zero-prop promoted authority.
    t.check(
        "west route crosses open segment and stops at source contact",
        west["x"] < 18.5 and west["blocked"],
    )

    # Derivation: props are parked under promoted default, so replace barrel-base checks
    # with mask-authority negative controls from A20 blockout data.
    radius = pg.evaluate("CFG.playerRadius*Arena.T")
    wall_sample = oracle.tile_to_world_center(*oracle.NEGATIVE_CONTROL_WALL_TILE)
    walk_sample = oracle.tile_to_world_center(*oracle.NEGATIVE_CONTROL_WALK_TILE)
    t.check(
        "mask-authority negative control fails at blocked sample",
        pg.evaluate(
            "([x,y,r])=>Arena.isSolidAt(x,y,r)",
            [wall_sample[0], wall_sample[1], radius],
        ),
    )
    t.check(
        "mask-authority negative control restores when sample is shifted to walkable tile",
        not pg.evaluate(
            "([x,y,r])=>Arena.isSolidAt(x,y,r)",
            [walk_sample[0], walk_sample[1], radius],
        ),
    )

    t.finish("device008", errs)
