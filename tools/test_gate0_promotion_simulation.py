"""Gate 0 item 1 — AUTOMATED PROMOTION SIMULATION.

Proves bundle identity is the SOLE source of truth, per the binding
instruction: "asset loading, validation, collision-mask selection,
procedural rendering and blockoutActive must all follow the SELECTED BUNDLE
IDENTITY — never independently check ?blockout=1." This test flips the
DEFAULT bundle selection to 'blockout' via a test-only seam
(window.__TEST_FORCE_DEFAULT_BUNDLE__, set before any page script runs) with
NO ?blockout=1 anywhere in the URL, then checks that every consumer — asset
fetching, validation, collision-mask selection, and the render-path gate —
followed the PROMOTED DEFAULT it was never told about via the flag. This is
exactly what A18 §C9 promises promotion looks like: a small default-selection
change, with the flag/candidate/validator machinery unedited and still doing
real work.

A second run with no override (still 'ordinary', no flag) proves the
opposite direction: nothing here regresses the ordinary path — same page,
same code, zero blockout-asset network requests, old grid/collision.

Usage: python tools/test_gate0_promotion_simulation.py
"""
from _harness import local_origin, Tally
from playwright.sync_api import sync_playwright


def run_case(pg, url, force_default, tally, label):
    reqs = []
    errs = []
    pg.on("request", lambda r: reqs.append(r.url))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))

    if force_default:
        pg.add_init_script(f"window.__TEST_FORCE_DEFAULT_BUNDLE__ = '{force_default}';")
    pg.goto(url)  # deliberately NO ?blockout=1 anywhere in this URL
    pg.wait_for_function("window.Game && window.Arena && window.ARENA_BUNDLE", timeout=9000)
    pg.wait_for_timeout(500)

    expected_name = force_default or "ordinary"
    is_blockout = expected_name == "blockout"

    bundle = pg.evaluate("window.ARENA_BUNDLE")
    tally.check(f"{label}: bundle.flagPresent is false (no URL flag used)", bundle["flagPresent"] is False)
    tally.check(f"{label}: bundle.name == '{expected_name}'", bundle["name"] == expected_name)
    tally.check(f"{label}: bundle.isBlockout == {is_blockout}", bundle["isBlockout"] == is_blockout)

    grid = pg.evaluate("window.Arena.grid.map(r => r.join(''))")
    expected_grid = pg.evaluate(
        "window.ARENA_" + ("BLOCKOUT_CANDIDATE" if is_blockout else "ORDINARY") + ".grid"
    )
    tally.check(f"{label}: Arena.grid matches the {expected_name} bundle's own grid content", grid == expected_grid)

    blockout_active = pg.evaluate("window.Arena.blockoutActive")
    tally.check(f"{label}: Arena.blockoutActive == {is_blockout}", blockout_active == is_blockout)

    boundary_rows = pg.evaluate("window.Arena.boundaryPolicy.decorativeRows")
    tally.check(f"{label}: boundaryPolicy.decorativeRows == {0 if is_blockout else 3}", boundary_rows == (0 if is_blockout else 3))

    blockout_reqs = [u for u in reqs if "assets/world/blockout/" in u]
    if is_blockout:
        tally.check(f"{label}: blockout mask/manifest assets WERE fetched (validation actually ran, not resolved immediately)", len(blockout_reqs) >= 4)
    else:
        tally.check(f"{label}: zero blockout-asset requests on the ordinary path (byte-cost unaffected)", len(blockout_reqs) == 0)

    validation = pg.evaluate("window.__blockoutValidation")
    tally.check(f"{label}: __blockoutValidation resolved ok:true", bool(validation) and validation.get("ok") is True)

    # Collision proof at control cell (29,4): wall under the candidate grid,
    # floor under the ordinary grid (verified directly against both grid
    # files this session — see IMPL1-RECORD.md Control B).
    playable_29_4 = pg.evaluate("Arena.isPlayableBody(29*Arena.T+Arena.T/2, 4*Arena.T+Arena.T/2)")
    if is_blockout:
        tally.check(f"{label}: (29,4) BLOCKED — candidate grid + candidate collision mask active, no old-mask path", playable_29_4 is False)
    else:
        tally.check(f"{label}: (29,4) OPEN — ordinary grid + ordinary collision mask unaffected", playable_29_4 is True)

    # No stale procedural/old-plate leakage: whichever bundle is active, the
    # SAME blockoutActive boolean gates world.js's plate check (read directly
    # via window.Arena.blockoutActive above) — confirm the render loop itself
    # ran with zero console/page errors, i.e. neither path crashed while
    # exercising its own gate.
    tally.check(f"{label}: zero console/page errors", len(errs) == 0)
    return errs


def main():
    tally = Tally()
    with local_origin() as url, sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)

        # Case 1: promoted default (blockout becomes the no-flag default) —
        # this is the actual promotion simulation.
        ctx1 = b.new_context(viewport={"width": 1000, "height": 700})
        pg1 = ctx1.new_page()
        run_case(pg1, url, "blockout", tally, "PROMOTED (default=blockout, no flag)")
        ctx1.close()

        # Case 2: unpromoted default (still 'ordinary', no flag, no override)
        # — proves the promotion simulation didn't regress the untouched path.
        ctx2 = b.new_context(viewport={"width": 1000, "height": 700})
        pg2 = ctx2.new_page()
        run_case(pg2, url, None, tally, "UNPROMOTED (default=ordinary, no flag, no override)")
        ctx2.close()

        b.close()
    tally.finish("Gate 0 item 1: automated promotion simulation")


if __name__ == "__main__":
    main()
