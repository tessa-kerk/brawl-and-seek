"""Session 2 negative control — mutated manifest -> fail closed, exercised
for real against the live ?blockout=1 runtime (Playwright route
interception rewrites the ACTUAL manifest.json bytes served to the page;
not a mocked validator return value, not a test seam).

Companion to tools/test_gate0_failclosed.py's mask-corruption case (Session
1): that test proves level 2a of blockout-validate.js's validate() (a mask
PNG's own sha256 not matching manifest.images.*.sha256). THIS test proves
level 2b — the manifest's OWN integrity check (manifest_hash recomputed
over the manifest's own content, per blockout-validate.js lines ~155-165).
A tampered manifest (one field silently changed, hash left stale) is
exactly the attack that check exists to catch, and is a materially
different failure path through validate() than a bad mask file is.

Two cases, same structure as test_gate0_failclosed.py:
  1. HAPPY PATH (real, unmodified manifest) -- confirms this test's own
     harness reaches a normal playable state, so the corrupted case below
     is judged against a working control, not asserted in isolation.
  2. TAMPERED PATH -- the served manifest.json has one field
     (`boundary_policy_note`, an inert added key) changed after the fact,
     with `manifest_hash` left at its original (now-stale) value -- the
     realistic shape of tampering (edit the file, forget to re-hash).
     validate() must recompute manifest_hash over the (mutated) content,
     find it disagrees with the stale stored value, and fail closed:
     start() must NEVER run, exactly like the mask-corruption case.

Usage: python tools/test_gate0_manifest_tamper.py
"""
import json
from _harness import local_origin, Tally
from playwright.sync_api import sync_playwright


def main():
    tally = Tally()
    with local_origin() as url, sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)

        # ---- Case 1: happy path (real manifest, unmodified) ----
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
        started1 = pg1.evaluate("Round.elapsed > 0")
        tally.check("happy path: the round actually started (control case)", started1 is True)
        ctx1.close()

        # ---- Case 2: tampered manifest (real bytes rewritten in flight) ----
        ctx2 = b.new_context(viewport={"width": 1000, "height": 700})
        pg2 = ctx2.new_page()
        errs2 = []
        pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)

        def tamper_manifest(route):
            resp = route.fetch()
            manifest = json.loads(resp.text())
            # Add an inert field AFTER the stored manifest_hash was computed --
            # the realistic tamper shape: content changed, hash not refreshed.
            manifest["boundary_policy_note"] = "tampered-by-test_gate0_manifest_tamper"
            route.fulfill(status=200, content_type="application/json", body=json.dumps(manifest))

        pg2.route("**/assets/world/blockout/manifest.json", tamper_manifest)
        pg2.goto(url + "?blockout=1")
        pg2.wait_for_function("window.Game && window.ARENA_BUNDLE", timeout=9000)
        pg2.wait_for_function("window.__blockoutValidation !== undefined", timeout=5000)
        pg2.wait_for_timeout(800)

        settled2 = pg2.evaluate("(async () => { return await window.__blockoutValidation; })()")
        tally.check("tampered path: validation resolved ok:false", bool(settled2) and settled2.get("ok") is False)
        tally.check("tampered path: reason mentions manifest_hash mismatch", "manifest_hash mismatch" in (settled2.get("reason") or ""))

        fatal2 = pg2.evaluate("!!document.getElementById('blockout-fatal-error')")
        tally.check("tampered path: the fatal, full-screen staging error IS rendered", fatal2 is True)

        round_elapsed2 = pg2.evaluate("window.Round && window.Round.elapsed")
        tally.check("tampered path: start() was NEVER called — Round.elapsed stayed 0 (no RAF loop ever ran)", round_elapsed2 == 0)

        canvas_width2 = pg2.evaluate("document.getElementById('game').width")
        tally.check("tampered path: the canvas was never resized/rendered into (still HTML-default 300px)", canvas_width2 == 300)

        saw_stop_log = any("BLOCKOUT STAGING VALIDATION FAILED" in e for e in errs2)
        tally.check("tampered path: the failure was logged loudly (console.error), not swallowed", saw_stop_log)
        ctx2.close()

        b.close()
    tally.finish("Session 2: mutated-manifest fail-closed negative control")


if __name__ == "__main__":
    main()
