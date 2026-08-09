"""Rotate-prompt contract for BS-014-A (attempt 2).

Portrait (coarse-pointer, no-hover) now shows a full-screen prompt overlay while
the game keeps running underneath. Landscape should show gameplay immediately.
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game, Tally  # noqa: E402


def _center_blocked_in_portrait(pg):
    return pg.evaluate(
      """
      () => {
        const x = Math.floor(innerWidth / 2);
        const y = Math.floor(innerHeight / 2);
        const el = document.elementFromPoint(x, y);
        if (!el) return false;
        return el.id === 'rotate-device-prompt' || !!el.closest('#rotate-device-prompt');
      }
      """
    )


with game(width=390, height=844, mobile=True) as (pg, errs):
    t = Tally()

    t.check("portrait shows rotate-device prompt", pg.locator('#rotate-device-prompt').is_visible())
    t.check("portrait keeps game canvas visually hidden/covered", (
        not pg.locator('#game').is_visible() and _center_blocked_in_portrait(pg)
    ))

    t.finish("rotate_prompt_portrait", errs)

# Drift-test section is now landscape-only (the prompt is portrait-only by
# policy, so landscape-specific checks are the only meaningful fit contract
# checks for gameplay visibility.)
with game(width=844, height=390, mobile=True) as (pg, errs):
    t = Tally()
    t.check("landscape does not show rotate prompt", not pg.locator('#rotate-device-prompt').is_visible())
    t.check("landscape shows gameplay canvas", pg.locator('#game').is_visible())
    t.finish("rotate_prompt_landscape", errs)

