"""Gate 0 items 2/3 — fail-closed staging gate, exercised for real.

Two cases, same page, same flag (?blockout=1 — deliberate here; this test's
subject is the VALIDATION gate itself, not bundle selection, which
test_gate0_promotion_simulation.py already covers independently):

  1. HAPPY PATH — genuine, unmodified assets. Validation must pass, start()
     must run, the game must reach a normal playable state.
  2. CORRUPTED PATH — one mask file's bytes are swapped for garbage via
     Playwright route interception (a real corrupted file, not a mocked
     validator return value). Validation must FAIL, boot must STOP, the
     unmistakable full-screen staging error must appear, and — the
     specific, previously-rejected failure mode this design exists to
     close — the game must NEVER reach a playable state (no silent
     fallback to the ordinary arena while ?blockout=1 sits open).

Usage: python tools/test_gate0_failclosed.py
"""
from _harness import local_origin, Tally
from playwright.sync_api import sync_playwright


def main():
    tally = Tally()
    with local_origin() as url, sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)

        # ---- Case 1: happy path ----
        ctx1 = b.new_context(viewport={"width": 1000, "height": 700})
        pg1 = ctx1.new_page()
        errs1 = []
        pg1.on("console", lambda m: errs1.append(m.text) if m.type == "error" else None)
        pg1.on("pageerror", lambda e: errs1.append("PAGEERR: " + str(e)))
        pg1.goto(url + "?blockout=1")
        pg1.wait_for_function("window.Game && window.Round", timeout=9000)
        pg1.wait_for_timeout(500)
        validation1 = pg1.evaluate("window.__blockoutValidation")
        tally.check("happy path: validation resolved ok:true", bool(validation1) and validation1.get("ok") is True)
        fatal1 = pg1.evaluate("!!document.getElementById('blockout-fatal-error')")
        tally.check("happy path: no fatal staging error element rendered", fatal1 is False)
        started1 = pg1.evaluate("Round.elapsed > 0")
        tally.check("happy path: the round actually started (RAF loop running, Round.elapsed advancing)", started1 is True)
        tally.check("happy path: zero console/page errors", len(errs1) == 0)
        ctx1.close()

        # ---- Case 2: corrupted mask file (real bytes swapped, not a mocked result) ----
        ctx2 = b.new_context(viewport={"width": 1000, "height": 700})
        pg2 = ctx2.new_page()
        errs2 = []
        pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)

        def corrupt_wall_mask(route):
            route.fulfill(status=200, content_type="image/png", body=b"\x00" * 512)

        pg2.route("**/assets/world/blockout/blockout-mask-wall.png", corrupt_wall_mask)
        pg2.goto(url + "?blockout=1")
        # window.Game exists unconditionally at parse time (assigned outside
        # boot()), so this wait works even though start() never runs on the
        # corrupted path — Round only appears once start() -> newRound() runs.
        pg2.wait_for_function("window.Game && window.ARENA_BUNDLE", timeout=9000)
        # Give the async fetch+hash+fatal-render pipeline real time to resolve.
        pg2.wait_for_function("window.__blockoutValidation !== undefined", timeout=5000)
        pg2.wait_for_timeout(800)

        validation2 = pg2.evaluate(
            "window.__blockoutValidation && window.__blockoutValidation.then ? null : window.__blockoutValidation"
        )
        # __blockoutValidation is itself the pending/settled Promise object;
        # evaluate a fresh await against it to read the settled value.
        settled2 = pg2.evaluate("(async () => { return await window.__blockoutValidation; })()")
        tally.check("corrupted path: validation resolved ok:false", bool(settled2) and settled2.get("ok") is False)
        tally.check("corrupted path: reason mentions a mask sha256 mismatch", "sha256 mismatch" in (settled2.get("reason") or ""))

        fatal2 = pg2.evaluate("!!document.getElementById('blockout-fatal-error')")
        tally.check("corrupted path: the fatal, full-screen staging error IS rendered", fatal2 is True)

        # window.Round exists unconditionally (assigned at round.js parse
        # time, like window.Game) — its EXISTENCE doesn't prove start() ran.
        # The real signal: Round.elapsed only ever advances inside update(dt),
        # which is only ever called from the RAF loop game.js's start() kicks
        # off (`requestAnimationFrame(frame)`). If start() never ran, no frame
        # ever fires and elapsed stays exactly its object-literal default (0),
        # no matter how long we wait.
        round_elapsed2 = pg2.evaluate("window.Round && window.Round.elapsed")
        tally.check("corrupted path: start() was NEVER called — Round.elapsed stayed 0 (no RAF loop ever ran)", round_elapsed2 == 0)

        # canvas.width defaults to the HTML-spec value 300 until resize()
        # (called from start()) sizes it to the real viewport. Still-300 at a
        # 1000x700 viewport proves resize()/start() never ran either.
        canvas_width2 = pg2.evaluate("document.getElementById('game').width")
        tally.check("corrupted path: the canvas was never resized/rendered into (still HTML-default 300px, no silent old-arena fallback)", canvas_width2 == 300)

        saw_stop_log = any("BLOCKOUT STAGING VALIDATION FAILED" in e for e in errs2)
        tally.check("corrupted path: the failure was logged loudly (console.error), not swallowed", saw_stop_log)
        ctx2.close()

        b.close()
    tally.finish("Gate 0 items 2/3: fail-closed staging gate")


if __name__ == "__main__":
    main()
