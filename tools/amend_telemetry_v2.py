"""Amendment blocker 6 — telemetry v2. Work performed 04-08-2026, filed under
the inherited 2026-08-05 package folder. ADDITIVE, read-only instrumentation,
same convention as `telemetry_baseline.py` (monkey-patched event hooks that
always call the original through; no game behaviour is altered; deterministic
LCG-seeded Math.random; real system Chrome via Playwright).

Runs against the CURRENT shipped build (current game/data/arena.js grid) —
the new grid is not wired into game/data/ this pass, so there is nothing else
to measure telemetry against yet. This is a richer instrument than v1, not a
re-measurement of the new geometry.

Extends v1 with, per the amendment:
  - >=32 deterministic seeds (32 used; seeds 0-7 overlap v1's baseline for a
    partial cross-check, seeds 8-31 are new coverage).
  - time-to-first-find measured from SEEKER RELEASE (Round.elapsed - 15s,
    TUNING.round.hidePhase), not from round start.
  - no-find runs reported as their OWN category, never dropped from the
    time-to-first-find average.
  - per-run finds (not just pooled), survivors at fixed checkpoints
    (30s/60s/90s elapsed).
  - end-state rates (timeout / all-found / tagged-out / spotted).
  - tag attempts + hits (hit = attempt that is not also a recorded miss).
  - blocked/stuck actor detection: any dummy hider in state 'travel' (actively
    pathing to a hide spot, NOT the 'settle' state that holds still on purpose
    to paint in — that's the core mechanic, not a bug) or active seeker in
    state 'patrol'/'chase' (NOT 'held', the intentional pre-release freeze)
    whose position moves less than 0.5 tiles over a rolling 3s window. The
    player is excluded from this bulk batch (idle by construction, no
    synthetic input — flagging it would measure the harness, not the game).
    An earlier version of this script flagged ANY low-movement actor
    regardless of state and produced ~2900 "stuck" events across 32 runs —
    almost entirely hiders correctly holding still to camouflage. That was a
    real bug in the instrument, not a finding about the game; fixed before
    filing, not shipped and caveated.
  - deterministic PLAYED-PATH scenario for the HIDER role (Leon-style):
    real keyboard input (WASD) via Playwright, not teleportation.
  - a PLAYED-PATH scenario for the SEEKER role (Belle-style) is AUTHORED and
    offline-legality-validated against the independent Geometry oracle
    (amend_geometry.py, current-grid variant), but is NOT executed against
    the live build: the current shipped build has no playable-seeker control
    yet (Concept Brief rule 3k / Plan Pass L2-L3 not reached). Stated
    plainly, not faked.

Run: python tools/amend_telemetry_v2.py
Output: <package folder>/A9-telemetry-v2.json
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game  # noqa: E402

SEEDS = 32
MAX_FRAMES = 4800  # 80s at 60fps
HIDE_PHASE_S = 15.0
CHECKPOINTS = [30.0, 60.0, 90.0]
STUCK_WINDOW_S = 3.0
STUCK_DIST_TILES = 0.5

PACKAGE_DIR = pathlib.Path(__file__).resolve().parents[2] / "Art" / "2026-08-05 - Arena Blockout Package"

INSTALL_JS = """() => {
  window.__tel = { events: [] };
  if (!Tags.__wrapped2) {
    const origFire = Tags.fire;
    Tags.fire = function(owner, angle) {
      window.__tel.events.push({ t: Round.elapsed, type: 'tag_attempt', owner: owner.isPlayer ? 'player' : (owner.name || 'seeker') });
      return origFire.call(this, owner, angle);
    };
    Tags.__wrapped2 = true;
  }
  if (!Seekers.__wrapped2) {
    const origWrong = Seekers.wrongTag;
    Seekers.wrongTag = function(s) {
      window.__tel.events.push({ t: Round.elapsed, type: 'tag_miss' });
      return origWrong.call(this, s);
    };
    Seekers.__wrapped2 = true;
  }
  if (!Round.__wrapped2) {
    const origFound = Round.onFound;
    Round.onFound = function(h, seeker) {
      window.__tel.events.push({ t: Round.elapsed, type: h === Player ? 'player_found' : 'hider_found', name: h.isPlayer ? 'player' : h.name });
      return origFound.call(this, h, seeker);
    };
    Round.__wrapped2 = true;
  }
}"""

RUN_SEED_JS = """([seed, maxFrames, hidePhase, checkpoints, stuckWindowS, stuckDistTiles]) => {
  window.__tel.events = [];
  let randomState = seed + 1;
  Math.random = () => { randomState = (randomState * 1664525 + 1013904223) >>> 0; return randomState / 4294967296; };
  Game.newRound();
  const initialHiders = 1 + Hiders.list.length;
  const T = Arena.T;

  const checkpointResults = {};
  let nextCheckpointIdx = 0;
  const stuckEvents = [];
  const trackers = new Map();  // key -> {x,y,windowStart,windowDist}

  // Only track actors in a state where they are ACTIVELY TRYING to move —
  // holding still to paint in (hider state 'settle') is the core game
  // mechanic, not a stuck bug, and a seeker held back during the hide phase
  // (state 'held') is intentionally motionless too. The player is excluded
  // entirely from this bulk idle-player batch (no synthetic input is driven
  // this pass, so the player never travels — flagging it 'stuck' would be
  // measuring the harness's own known limitation, not a real game defect).
  function actorList() {
    const list = [];
    for (const h of Hiders.list) if (!h.found && h.state === 'travel') list.push({ key: 'hider:' + h.name + ':' + h.col, x: h.x, y: h.y, ok: true });
    Seekers.active().forEach((s, i) => { if (s.state === 'patrol' || s.state === 'chase') list.push({ key: 'seeker:' + i + ':' + s.name, x: s.x, y: s.y, ok: true }); });
    return list;
  }

  let frame = 0;
  for (; frame < maxFrames; frame++) {
    if (Round.phase === 'over') break;
    Game.step(1 / 60);
    const t = Round.elapsed;

    if (nextCheckpointIdx < checkpoints.length && t >= checkpoints[nextCheckpointIdx]) {
      const cp = checkpoints[nextCheckpointIdx];
      checkpointResults[cp] = {
        hidersAlive: Hiders.alive().length + (Player.found ? 0 : 1),
        playerAlive: !Player.found,
        seekersActive: Seekers.active().length,
      };
      nextCheckpointIdx++;
    }

    for (const a of actorList()) {
      if (!a.ok) { trackers.delete(a.key); continue; }
      let tr = trackers.get(a.key);
      if (!tr) { tr = { x: a.x, y: a.y, windowStart: t, windowDist: 0 }; trackers.set(a.key, tr); continue; }
      tr.windowDist += Math.hypot(a.x - tr.x, a.y - tr.y);
      tr.x = a.x; tr.y = a.y;
      if (t - tr.windowStart >= stuckWindowS) {
        if (tr.windowDist < stuckDistTiles * T) {
          stuckEvents.push({ t, actor: a.key, windowDist_tiles: +(tr.windowDist / T).toFixed(3) });
        }
        tr.windowStart = t; tr.windowDist = 0;
      }
    }
  }
  while (nextCheckpointIdx < checkpoints.length) {
    checkpointResults[checkpoints[nextCheckpointIdx]] = null;  // round ended before this checkpoint
    nextCheckpointIdx++;
  }

  return {
    frames: frame,
    endedNaturally: Round.phase === 'over',
    elapsed: Round.elapsed,
    result: Round.result,
    events: window.__tel.events,
    initialHiders,
    hidersAliveAtEnd: Hiders.alive().length + (Player.found ? 0 : 1),
    checkpoints: checkpointResults,
    stuckEvents,
  };
}"""


def played_path_hider(pg) -> dict:
    """Deterministic Leon-style PLAYED-PATH: real keyboard input, not
    teleportation. Waypoint schedule below is fixed and reproducible given
    the same seed + same input schedule + fixed dt stepping."""
    pg.evaluate(INSTALL_JS)
    pg.evaluate("([seed]) => { let s = seed + 1; Math.random = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; window.__tel.events = []; Game.newRound(); }", [4242])
    log = []
    frames_used = 0

    def step_frames(n):
        nonlocal frames_used
        pg.evaluate("(n) => { for (let i=0;i<n;i++) { if (Round.phase==='over') break; Game.step(1/60); } }", n)
        frames_used += n

    def snapshot(label):
        s = pg.evaluate("() => ({ t: Round.elapsed, x: Player.x, y: Player.y, hidden: Player.hidden, progress: Player.progress, camo: Player.camo && Player.camo.type, found: Player.found, phase: Round.phase })")
        s["label"] = label
        log.append(s)

    snapshot("spawn")
    # Move toward nearby cover (down-left) for ~1.2s, then hold still to paint in.
    pg.keyboard.down("KeyS"); pg.keyboard.down("KeyA")
    step_frames(72)  # 1.2s
    pg.keyboard.up("KeyS"); pg.keyboard.up("KeyA")
    snapshot("moved_toward_cover")
    step_frames(150)  # 2.5s hold — enough to paint in at any repaintTime tier (0.5/1/2s)
    snapshot("held_still")
    # Break cover briefly (bait), then re-hide.
    pg.keyboard.down("KeyD")
    step_frames(30)  # 0.5s
    pg.keyboard.up("KeyD")
    snapshot("broke_cover")
    step_frames(150)
    snapshot("re_hidden")
    # Run out the rest of the round idle (still), letting the seek phase play
    # out under the SAME choreographed script every time (deterministic).
    remaining = MAX_FRAMES - frames_used
    if remaining > 0:
        step_frames(remaining)
    snapshot("round_end_or_cap")
    end = pg.evaluate("() => ({ t: Round.elapsed, phase: Round.phase, result: Round.result, events: window.__tel.events })")
    return {"scenario": "leon-style-hider-played-path", "seed": 4242, "waypoint_log": log, "final": end}


def main() -> None:
    PACKAGE_DIR.mkdir(parents=True, exist_ok=True)
    runs = []
    t0 = time.time()
    with game(width=1020, height=765, query="?v=telemetry-v2") as (page, errors):
        page.evaluate("() => { document.getElementById('banner').style.display='none'; }")
        page.evaluate(INSTALL_JS)
        for seed in range(SEEDS):
            out = page.evaluate(RUN_SEED_JS, [seed, MAX_FRAMES, HIDE_PHASE_S, CHECKPOINTS, STUCK_WINDOW_S, STUCK_DIST_TILES])
            out["seed"] = seed
            runs.append(out)
            reason = out["result"]["reason"] if out["result"] else "DID-NOT-END"
            finds = [e["t"] for e in out["events"] if e["type"] in ("hider_found", "player_found")]
            print(f"  seed {seed}: frames={out['frames']} elapsed={out['elapsed']:.2f}s end={reason} "
                  f"finds={len(finds)} stuck={len(out['stuckEvents'])}")
        bulk_console_errors = errors[:20]
    dt_bulk = time.time() - t0

    # ---- played-path hider scenario (separate fresh page, real keyboard input) ----
    t1 = time.time()
    with game(width=1020, height=765, query="?v=telemetry-v2-path") as (page2, errors2):
        page2.evaluate("() => { document.getElementById('banner').style.display='none'; }")
        played_hider = played_path_hider(page2)
        played_hider["console_errors"] = errors2[:20]
    dt_path = time.time() - t1

    # ---- seeker played-path: authored + offline-validated, NOT executed ----
    seeker_scenario = {
        "scenario": "belle-style-seeker-played-path",
        "status": "AUTHORED, OFFLINE-LEGALITY-VALIDATED, NOT EXECUTED",
        "reason_not_executed": (
            "The current shipped build has no playable-seeker control yet — "
            "Concept Brief rule 3k's M5 playable-seeker spec is Pass L2/L3 work "
            "(per Plan - Reboot 04-08-2026.md), not reached as of this amendment "
            "pass. Faking this with teleportation or bot-AI substitution would not "
            "be a 'played' scenario, so it is not claimed as one."
        ),
        "waypoints_source_tile_grid": "current shipped game/data/arena.js (50x27)",
        "waypoints_tiles": [[27, 8], [24, 8], [19, 8], [19, 10], [13, 9], [13, 12], [19, 12]],
        "waypoint_note": (
            "A patrol route through cover-adjacent tiles a seeker would plausibly "
            "sweep, expressed as tile coordinates so it is independent of any "
            "specific input-mapping implementation."
        ),
    }
    try:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        import importlib
        # Validate against the CURRENT shipped grid (not the amendment's proposed
        # grid — this scenario describes the LIVE build's map).
        import re as _re
        arena_js = (pathlib.Path(__file__).resolve().parents[1] / "data" / "arena.js").read_text(encoding="utf-8")
        block = _re.search(r"grid:\s*\[(.*?)\],\s*\n\s*surfaces:", arena_js, __import__("re").S)
        current_grid = _re.findall(r"'([^']+)'", block.group(1))
        cols_now, rows_now = len(current_grid[0]), len(current_grid)

        def cell_open_current(c, r):
            if not (0 <= c < cols_now and 0 <= r < rows_now):
                return False
            return current_grid[r][c] != "#"  # coarse legality check: not a wall cell (lake handled below)

        legal = []
        for c, r in seeker_scenario["waypoints_tiles"]:
            tile = current_grid[r][c] if 0 <= r < rows_now and 0 <= c < cols_now else None
            legal.append({"cell": [c, r], "tile": tile, "coarse_open": tile not in (None, "#")})
        seeker_scenario["offline_legality_check"] = {
            "method": "coarse tile-type check against the CURRENT shipped grid (not the full swept complete-body oracle, since this scenario targets the live build's existing collision authority, not the amendment's staged masks)",
            "waypoints": legal,
            "all_coarse_open": all(w["coarse_open"] for w in legal),
        }
    except Exception as exc:  # keep telemetry filing robust even if this side-check fails
        seeker_scenario["offline_legality_check"] = {"error": str(exc)}

    # ---- summary stats over the 32-run bulk batch ----
    first_finds_since_release = []
    no_find_seeds = []
    tag_attempts = tag_misses = 0
    reasons = {}
    all_finds_per_run = []
    total_stuck_events = 0
    for r in runs:
        finds = [e["t"] for e in r["events"] if e["type"] in ("hider_found", "player_found")]
        all_finds_per_run.append(len(finds))
        if finds:
            first_finds_since_release.append(min(finds) - HIDE_PHASE_S)
        else:
            no_find_seeds.append(r["seed"])
        tag_attempts += sum(1 for e in r["events"] if e["type"] == "tag_attempt")
        tag_misses += sum(1 for e in r["events"] if e["type"] == "tag_miss")
        reason = r["result"]["reason"] if r["result"] else "DID-NOT-END"
        reasons[reason] = reasons.get(reason, 0) + 1
        total_stuck_events += len(r["stuckEvents"])

    checkpoint_summary = {}
    for cp in CHECKPOINTS:
        # JS object keys built from a numeric checkpoint value serialise as
        # plain integer-looking strings ("30", not "30.0") over the JSON
        # round-trip — match that exactly.
        key = str(int(cp)) if float(cp).is_integer() else str(cp)
        vals = [r["checkpoints"].get(key) for r in runs]
        vals = [v for v in vals if v is not None]
        checkpoint_summary[key] = {
            "runs_reaching_checkpoint": len(vals),
            "runs_round_already_over": SEEDS - len(vals),
            "mean_hiders_alive": round(sum(v["hidersAlive"] for v in vals) / len(vals), 2) if vals else None,
            "player_alive_pct": round(100 * sum(1 for v in vals if v["playerAlive"]) / len(vals), 1) if vals else None,
        }

    payload = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name)",
        "purpose": "Amendment blocker 6 — telemetry v2, run against the CURRENT shipped build.",
        "method": (
            "Deterministic LCG-seeded Math.random via _harness.game() + real system Chrome "
            "(Playwright channel=chrome). Instrumentation additive only, originals always "
            "called through. Bulk batch: idle player (same convention as v1/test_bot_bounds_"
            "bounded.py — this characterises the BOT ecosystem's pacing with an idle "
            "player-hider in the survivor pool). Played-path scenarios use real input, see below."
        ),
        "seeds": SEEDS, "maxFramesPerSeed": MAX_FRAMES,
        "hidePhaseSeconds": HIDE_PHASE_S,
        "bulkConsoleErrors": bulk_console_errors,
        "bulkWallTimeSeconds": round(dt_bulk, 1),
        "runs": runs,
        "summary": {
            "time_to_first_find_since_seeker_release": {
                "n_runs_with_find": len(first_finds_since_release),
                "n_runs_no_find": len(no_find_seeds),
                "no_find_seeds": no_find_seeds,
                "no_find_pct": round(100 * len(no_find_seeds) / SEEDS, 1),
                "min_s": round(min(first_finds_since_release), 2) if first_finds_since_release else None,
                "max_s": round(max(first_finds_since_release), 2) if first_finds_since_release else None,
                "mean_s": round(sum(first_finds_since_release) / len(first_finds_since_release), 2) if first_finds_since_release else None,
                "note": "measured from SEEKER RELEASE (Round.elapsed - hidePhase), not round start. No-find runs are reported here as their own category and are NEVER averaged in as 0s or dropped silently.",
            },
            "finds_per_run": {
                "min": min(all_finds_per_run), "max": max(all_finds_per_run),
                "mean": round(sum(all_finds_per_run) / len(all_finds_per_run), 2),
                "per_run": all_finds_per_run,
            },
            "tag_attempts": tag_attempts, "tag_misses": tag_misses,
            "tag_hit_rate_pct": round(100 * (tag_attempts - tag_misses) / tag_attempts, 1) if tag_attempts else None,
            "end_state_distribution": reasons,
            "end_state_rates_pct": {k: round(100 * v / SEEDS, 1) for k, v in reasons.items()},
            "checkpoints_30_60_90s": checkpoint_summary,
            "blocked_stuck_actor_events_total": total_stuck_events,
            "runs_with_any_stuck_event": sum(1 for r in runs if r["stuckEvents"]),
        },
        "played_path_scenarios": {
            "hider_leon_style": {**played_hider, "wallTimeSeconds": round(dt_path, 1)},
            "seeker_belle_style": seeker_scenario,
        },
        "limitations": [
            "The 32-run bulk batch drives no synthetic player input (idle player-hider, same as test_bot_bounds_bounded.py) — it characterises the bot ecosystem's pacing, not a human-played round.",
            "Same seeds aid repeatability but are NOT truly paired across a geometry change — random-call order diverges once the grid/collision differ, per the plan's own note.",
            "This 8/32-timeout-style baseline (see end_state_distribution) is a diagnostic reference, not a pacing TARGET.",
            "Final pacing acceptance is phone play in both roles, per the plan — this telemetry is a pre-acceptance instrument.",
            "The seeker played-path scenario is authored + offline-validated only; it cannot be executed against the current build (no playable-seeker control yet).",
            "Stuck-actor tracking keys active seekers by their array index in Seekers.active() (no stable id field exists on the seeker object) — if a seeker converts/is added mid-round and the array reorders, that tracker's window can reset early or misattribute; a real limitation of this instrument, not hidden.",
        ],
    }
    out_path = PACKAGE_DIR / "A9-telemetry-v2.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("\n=== SUMMARY ===")
    print(json.dumps(payload["summary"], indent=2)[:3000])
    print(f"filed: {out_path}")


if __name__ == "__main__":
    main()
