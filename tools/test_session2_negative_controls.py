"""Session 2 negative-control battery, part 2 â€” hostile-round-2-approved binding.

Control B proves consistent stopping behaviour against accepted mask footprints,
NOT single-tile causal attribution. The blocker-removal proof route is dropped
by the hostile ruling because there is no grid-mutation seam to test.
"""
from _harness import Tally, game


WALLS = (
    (24, 5),
    (23, 10),
    (46, 10),
)  # Predeclared west-facing blockout wall faces for Control B.
WALK_OFFSET_COLS = 3
WALK_TIME_MS = 1500

CONTROL_B_ACCEPT_MIN_PX = 1.2
CONTROL_B_ACCEPT_MAX_PX = 49.8
CONTROL_B_ACCEPT_TOLERANCE_PX = 2.0
CONTROL_B_SPREAD_MAX_PX = 1.0


def _within_accepted_envelope(value: float) -> bool:
    return (
        CONTROL_B_ACCEPT_MIN_PX - CONTROL_B_ACCEPT_TOLERANCE_PX
        <= value
        <= CONTROL_B_ACCEPT_MAX_PX + CONTROL_B_ACCEPT_TOLERANCE_PX
    )


def main():
    tally = Tally()

    with game(query="?blockout=1", width=1280, height=800) as (pg, errs):
        t = pg.evaluate("Arena.T")
        player_h = pg.evaluate("Player.h")

        # Control A (col5,row3): open walk-through check.
        pg.evaluate("Game.pose({col:3, row:3, progress:0}); Game.resume()")
        a_x0 = pg.evaluate("Player.x")
        pg.keyboard.down("d")
        pg.wait_for_timeout(WALK_TIME_MS)
        pg.keyboard.up("d")
        a_x1 = pg.evaluate("Player.x")
        tally.check(
            "Control A (col5,row3) open movement: passes target",
            a_x1 > 6 * t,
        )
        tally.check("Control A (col5,row3): player genuinely moved", a_x1 - a_x0 > 50)

        # Control B: behavioural differential against accepted mask footprints.
        penetrations = []
        for wall_col, wall_row in WALLS:
            pg.evaluate(
                f"Game.pose({{col:{wall_col - WALK_OFFSET_COLS}, row:{wall_row}, progress:0}}); Game.resume()"
            )
            b_x0 = pg.evaluate("Player.x")
            pg.keyboard.down("d")
            pg.wait_for_timeout(WALK_TIME_MS)
            pg.keyboard.up("d")
            b_x1 = pg.evaluate("Player.x")
            penetration = b_x1 - (wall_col * t - player_h)
            penetrations.append(penetration)
            tally.check(
                f"Control B ({wall_col},{wall_row}) behavioural differential against accepted mask footprints: stops in envelope",
                _within_accepted_envelope(penetration),
            )
            tally.check(
                f"Control B ({wall_col},{wall_row}) behavioural differential against accepted mask footprints: genuinely advances",
                b_x1 - b_x0 > 50,
            )
            tally.check(
                f"Control B ({wall_col},{wall_row}) behavioural differential against accepted mask footprints: no full traversal",
                b_x1 < (wall_col + 1) * t,
            )

        tally.check(
            "Control B behavioural differential against accepted mask footprints: spread across walls stays stable",
            max(penetrations) - min(penetrations) <= CONTROL_B_SPREAD_MAX_PX,
        )

        # Control C (col8,row5): water stop check.
        pg.evaluate("Game.pose({col:5, row:5, progress:0}); Game.resume()")
        c_x0 = pg.evaluate("Player.x")
        pg.keyboard.down("d")
        pg.wait_for_timeout(WALK_TIME_MS)
        pg.keyboard.up("d")
        c_x1 = pg.evaluate("Player.x")
        tally.check("Control C (8,5) water stop: player stopped before water", c_x1 < 8 * t)
        tally.check("Control C (8,5): player genuinely moved", c_x1 - c_x0 > 30)

        tally.check("all controls had no console/page errors", len(errs) == 0)

    tally.finish("Session 2: player-facing negative-direction controls (A/B/C via real movement)")


if __name__ == "__main__":
    main()
