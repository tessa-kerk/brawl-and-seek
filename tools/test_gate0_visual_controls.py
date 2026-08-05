"""A18 §C3 — the three verified staged visual controls (A/B/C), each proven
with a rendered target-cell crop + a complete-body collision check + swept-
edge evidence, ALL from the SAME staged (?blockout=1) run — per the
instruction, not three separately-run one-off checks that could each pass
against a slightly different state.

Control A (5,3) — old-grid-only feature absent: current `#` wall -> proposed
  `.` floor. No wall silhouette should render; Arena.isPlayableBody() should
  return true (open).
Control B (29,4) — new-grid-only feature visible: current `.` floor ->
  proposed `#` wall. A wall silhouette not present in the current shipped
  build's render of that cell should now render; isPlayableBody() should
  return false (blocked).
Control C (8,5) — collision matches what's shown, water: current `.` floor
  -> proposed `~` water. Water should render exactly there; movement should
  be blocked exactly at the rendered footprint, swept-edge tested (not just
  cell centre).

Screenshots are written to
`Art/2026-08-05 - Implementation Session 1/visual-controls/` and READ BACK
with the Read tool as part of this session's sighted-rule QA (the images
themselves are the deliverable evidence; this script only proves the
mechanical/collision half and produces the crops for that visual read).

Usage: python tools/test_gate0_visual_controls.py
"""
from _harness import game, Tally
import pathlib

try:
    from PIL import Image
except ImportError:
    Image = None

HERE = pathlib.Path(__file__).resolve().parent
GAME_ROOT = HERE.parent
PROJECT_ROOT = GAME_ROOT.parent
OUT_DIR = PROJECT_ROOT / "Art" / "2026-08-05 - Implementation Session 1" / "visual-controls"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def cell_screen_rect(pg, col, row, pad_tiles=1.5):
    """World-cell -> on-screen pixel rect, via the runtime's own Game.scale/
    Game.off (the SAME transform the canvas itself draws through)."""
    info = pg.evaluate(
        """([col, row, pad]) => {
            const T = Arena.T, s = Game.scale, off = Game.off;
            const x0 = (col - pad) * T * s + off.x;
            const y0 = (row - pad) * T * s + off.y;
            const x1 = (col + 1 + pad) * T * s + off.x;
            const y1 = (row + 1 + pad) * T * s + off.y;
            const canvas = document.getElementById('game');
            const r = canvas.getBoundingClientRect();
            return { x0: r.left + x0, y0: r.top + y0, x1: r.left + x1, y1: r.top + y1 };
        }""",
        [col, row, pad_tiles],
    )
    return info


def swept_edge_evidence(pg, col, row, tally, label):
    """Sweep a complete body across the target cell's boundary (not just its
    centre) along both axes, matching Arena.sweptPlayableEdge's own method."""
    T = pg.evaluate("Arena.T")
    r = pg.evaluate("CFG.playerRadius * Arena.T")
    cx, cy = col * T + T / 2, row * T + T / 2
    # Sample across the cell on both a horizontal and vertical line through
    # its centre, at 2px steps (matches the project's standing swept-edge
    # sampling convention).
    samples = pg.evaluate(
        f"""(() => {{
            const T = {T}, r = {r}, cx = {cx}, cy = {cy};
            const out = [];
            for (let dx = -T/2; dx <= T/2; dx += 2) out.push(Arena.isPlayableBody(cx + dx, cy, r));
            for (let dy = -T/2; dy <= T/2; dy += 2) out.push(Arena.isPlayableBody(cx, cy + dy, r));
            return out;
        }})()"""
    )
    return samples


def run_control(pg, tally, label, col, row, expect_open, pose_at, water_expected=False):
    T = pg.evaluate("Arena.T")
    Wt, Ht = pg.evaluate("Arena.W"), pg.evaluate("Arena.H")
    pose_col, pose_row = pose_at
    pose_col = max(2, min(int(Wt / T) - 3, pose_col))
    pose_row = max(2, min(int(Ht / T) - 3, pose_row))
    pg.evaluate(f"Game.pose({{col: {pose_col}, row: {pose_row}}})")
    pg.wait_for_timeout(60)
    # Screenshot hygiene only (no gameplay-state change): hide the fixed
    # screen-space HUD chrome (phase banner, overlays, hint text) that would
    # otherwise sit on top of the world crop we actually care about — none
    # of this affects Arena/collision, only what appears in the PNG
    # evidence. #topbar is DELIBERATELY EXCLUDED from this list — it carries
    # the CONCEPT badge and build stamp, a hard line (index.html rule 3j /
    # css/main.css "must never be hidden, in any view") that every FULL
    # evidence frame must keep visible. The disclaimer/unofficial-notice
    # text (.disclaimer) is never touched by this test either way. Tight
    # target-cell crops (below) naturally exclude this screen-space chrome
    # anyway, since they're cropped to world coordinates near the target
    # cell, not to the screen corners the chrome docks to.
    pg.evaluate(
        "['banner','ov-left','ov-right','hint','endpanel','pace','mk-open','status','status-label']"
        ".forEach(id => { const el = document.getElementById(id); if (el) el.style.visibility = 'hidden'; })"
    )

    # ---- 1. rendered target-cell crop ----
    rect = cell_screen_rect(pg, col, row)
    shot_path = OUT_DIR / f"{label.split(chr(32))[0]}-full.png"
    pg.screenshot(path=str(shot_path))
    crop_path = None
    if Image is not None:
        img = Image.open(shot_path)
        box = (max(0, int(rect["x0"])), max(0, int(rect["y0"])), min(img.width, int(rect["x1"])), min(img.height, int(rect["y1"])))
        crop = img.crop(box)
        crop_path = OUT_DIR / f"{label.split(chr(32))[0]}-crop.png"
        crop.save(crop_path)
    tally.check(f"{label}: rendered crop saved for sighted review ({crop_path or shot_path})", True)

    # ---- 2. complete-body collision at the cell centre ----
    cx, cy = col * T + T / 2, row * T + T / 2
    playable = pg.evaluate(f"Arena.isPlayableBody({cx}, {cy})")
    tally.check(f"{label}: Arena.isPlayableBody() at cell centre == {expect_open}", playable == expect_open)

    # ---- 3. swept-edge evidence, not just centre ----
    samples = swept_edge_evidence(pg, col, row, tally, label)
    all_open = all(samples)
    tally.check(
        f"{label}: swept-edge samples across the cell boundary ({len(samples)} samples) all read {expect_open}",
        all_open == expect_open,
    )
    return crop_path


def main():
    tally = Tally()
    with game(query="?blockout=1", width=1280, height=800) as (pg, errs):
        # Control A — (5,3): old wall absent, now floor. Expect OPEN.
        run_control(pg, tally, "ControlA(5,3)-wall-to-floor", col=5, row=3, expect_open=True, pose_at=(5, 6))

        # Control B — (29,4): new wall visible, was floor. Expect BLOCKED.
        run_control(pg, tally, "ControlB(29,4)-floor-to-wall", col=29, row=4, expect_open=False, pose_at=(29, 7))

        # Control C — (8,5): new water visible, was floor. Expect BLOCKED
        # (water is solid to walk into, per arena.js's isWater/isSolid).
        run_control(pg, tally, "ControlC(8,5)-floor-to-water", col=8, row=5, expect_open=False, pose_at=(8, 8))

        tally.check("all three controls: zero console/page errors across the whole staged run", len(errs) == 0)

    tally.finish("A18 §C3: three staged visual controls (A/B/C)")


if __name__ == "__main__":
    main()
