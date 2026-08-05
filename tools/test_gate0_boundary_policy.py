"""A18 §C2's two explicitly-required boundary-policy tests, run for real
against the live runtime (not just read off the source).

1. Row-0 bush walkable under blockout (decorativeRows:0), and confirmed
   STILL excluded under the ordinary bundle (decorativeRows:3) — proving the
   policy actually reaches isDecorative/isPlayableBody, not just that the
   BOUNDARY constant exists.
2. A complete body can never exit true world bounds, regardless of policy:
   for BOTH bundles, every cell in the runtime's own computed Arena.freeTiles
   is checked against the real world bounds (W, H) and the policy's own
   PLAYABLE_TOP — decorativeRows only ever participates in the TOP edge term,
   never the other three.

Usage: python tools/test_gate0_boundary_policy.py
"""
from _harness import game, Tally


def check_row0_bush(pg, tally, label, expect_walkable):
    # Candidate grid (c,r)=(1,0) is 'b' (bush) — verified this session by
    # parsing 01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt directly.
    is_decorative = pg.evaluate("Arena.isDecorative(1, 0)")
    tally.check(f"{label}: isDecorative(1,0) == {not expect_walkable}", is_decorative == (not expect_walkable))
    T = pg.evaluate("Arena.T")
    playable = pg.evaluate(f"Arena.isPlayableBody(1*{T}+{T}/2, 0*{T}+{T}/2)")
    tally.check(f"{label}: isPlayableBody at (1,0) centre == {expect_walkable}", playable == expect_walkable)


def check_bounds_invariant(pg, tally, label):
    W = pg.evaluate("Arena.W")
    H = pg.evaluate("Arena.H")
    T = pg.evaluate("Arena.T")
    playable_top = pg.evaluate("Arena.PLAYABLE_TOP")
    decorative_rows = pg.evaluate("Arena.boundaryPolicy.decorativeRows")
    r = pg.evaluate("CFG.playerRadius * Arena.T")
    free = pg.evaluate("Arena.freeTiles")
    eps = 0.0099  # matches arena.js's own EPS=0.01, with float slack
    bad = []
    for t in free:
        cx, cy = t["c"] * T + T / 2, t["r"] * T + T / 2
        ok = (cx - r >= eps and cx + r <= W - eps
              and cy - r >= playable_top + eps and cy + r <= H - eps)
        if not ok:
            bad.append(t)
    tally.check(
        f"{label}: every free tile ({len(free)}) respects true world bounds "
        f"[EPS,{W}-EPS]x[PLAYABLE_TOP={playable_top}+EPS,{H}-EPS] — 0 violations",
        len(bad) == 0,
    )
    # Real numeric assertion (was a literal `True` twice, PM-caught 05-08-2026):
    # decorativeRows and T are read independently from Arena.boundaryPolicy /
    # Arena.T, decorativeRows*T computed here in the test, then compared
    # against the runtime's own exposed Arena.PLAYABLE_TOP. This genuinely
    # exercises the exposed value against the input it should be derived
    # from — falsifiable if the two ever drift (verified below by monkey-
    # patching Arena.PLAYABLE_TOP live and watching this exact check go red;
    # see IMPL1-RECORD.md Session 1 corrections appendix for the transcript).
    expected_playable_top = decorative_rows * T
    tally.check(
        f"{label}: PLAYABLE_TOP == decorativeRows*T "
        f"({decorative_rows}*{T}={expected_playable_top}, actual={playable_top})",
        playable_top == expected_playable_top,
    )


def main():
    tally = Tally()

    with game(query="") as (pg, errs):
        check_row0_bush(pg, tally, "ordinary bundle (decorativeRows:3)", expect_walkable=False)
        check_bounds_invariant(pg, tally, "ordinary bundle")
        tally.check("ordinary: zero console/page errors", len(errs) == 0)

    with game(query="?blockout=1") as (pg, errs):
        check_row0_bush(pg, tally, "blockout bundle (decorativeRows:0)", expect_walkable=True)
        check_bounds_invariant(pg, tally, "blockout bundle")
        tally.check("blockout: zero console/page errors", len(errs) == 0)

    tally.finish("A18 §C2: boundary-policy required tests")


if __name__ == "__main__":
    main()
