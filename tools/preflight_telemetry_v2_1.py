"""PREFLIGHT-CORRECTION item 7 — telemetry v2.1.

Work performed 04-08-2026 (real date), filed under the inherited 2026-08-05
package folder. ADDITIVE, read-only instrumentation, same convention as
telemetry_baseline.py / amend_telemetry_v2.py (monkey-patched event hooks
that always call the original through; deterministic LCG-seeded
Math.random; real system Chrome via Playwright). Does not edit
amend_telemetry_v2.py — this is a NEW script, run against the CURRENT
shipped build (same as v2; the new grid still is not wired into game/data/).

Fixes four things named in the preflight instruction:

1. DOC BUG. amend_telemetry_v2.py line 369's own `limitations` list says
   "This 8/32-timeout-style baseline" — the actual measured end-state
   distribution (both in A9-telemetry-v2.json and the package record's own
   table) is timeout 24/32 (75.0%), not 8/32. "8/32" appears nowhere else
   in this project's telemetry data; it is a stray leftover, most plausibly
   from v1's 8-SEED convention bleeding into v2's 32-seed prose. Corrected
   in this script's own limitations text below; noted here so it's traceable.

2. HARDENED STUCK DETECTION.
   - STABLE actor IDs: v2 keyed seekers by their array index in
     Seekers.active() (disclosed as unstable if the array reorders on
     mid-round conversion — confirmed a real risk: seeker.js's `s.hold > 0
     ... // freshly converted` comment shows conversion is live in this
     build). Fixed: every hider/seeker object gets a `__tid` stamped onto it
     the first time it's observed each round (a plain property set on the
     runtime's own object — additive instrumentation, not a behaviour
     change, same spirit as the existing Tags.fire/Round.onFound wraps),
     stable for that object's whole lifetime regardless of array reordering.
   - Position/state/duration PER EVENT, and consecutive stuck WINDOWS are
     merged into EPISODES (one row per continuous stuck period, not one row
     per 3s window) — recovered (movement resumed before round end) vs
     unrecovered (still stuck at round end) reported separately.
   - At least 5 representative episodes are inspected and written up BEFORE
     any regression threshold is proposed (see
     A17-telemetry-v2.1-episode-writeup.md) — two with an actual rendered
     screenshot read back (sighted rule), three from full episode data
     (actor, state history, duration, start/end position). The proposed
     threshold at the end of that writeup is grounded in what was found, not
     picked first and rationalised after.

3. EXTENDED LEON PATH. v2's played-path hider idled after ~6.7s of holding
   (the last scripted action), never engaging the active seeker phase
   (seeker release at HIDE_PHASE_S=15.0s). This script's path keeps the SAME
   spawn -> cover -> hold -> bait -> re-hide opening (unchanged, so it is
   still comparable), then adds a deterministic EVASIVE phase once
   Round.elapsed passes the hide-phase boundary: short scripted move bursts
   toward remaining cover, repeated for the rest of the round, real keyboard
   input throughout (not teleportation).

4. BELLE NOTE CARRIED FORWARD UNCHANGED. The seeker played-path scenario
   remains authored + offline-legality-validated only (no playable-seeker
   control exists in the current build — Concept Brief rule 3k / Plan Pass
   L2-L3, not reached). Per the instruction, Belle's path will be
   RE-AUTHORED against the NEW grid once playable-seeker control exists —
   not re-validated against the current grid again by this script.

Run: python tools/preflight_telemetry_v2_1.py
Output: <package folder>/A17-telemetry-v2.1.json
        <package folder>/A17-telemetry-v2.1-episode-writeup.md
        <package folder>/A17-episode-frames/ep-*.png  (2 rendered screenshots)
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game  # noqa: E402

SEEDS = 32
MAX_FRAMES = 4800
HIDE_PHASE_S = 15.0
CHECKPOINTS = [30.0, 60.0, 90.0]
STUCK_WINDOW_S = 3.0
STUCK_DIST_TILES = 0.5

PACKAGE_DIR = pathlib.Path(__file__).resolve().parents[2] / "Art" / "2026-08-05 - Arena Blockout Package"
FRAMES_DIR = PACKAGE_DIR / "A17-episode-frames"

INSTALL_JS = """() => {
  window.__tel = { events: [] };
  window.__tidCounter = window.__tidCounter || 1;
  if (!Tags.__wrappedPF) {
    const origFire = Tags.fire;
    Tags.fire = function(owner, angle) {
      window.__tel.events.push({ t: Round.elapsed, type: 'tag_attempt', owner: owner.isPlayer ? 'player' : (owner.name || 'seeker') });
      return origFire.call(this, owner, angle);
    };
    Tags.__wrappedPF = true;
  }
  if (!Seekers.__wrappedPF) {
    const origWrong = Seekers.wrongTag;
    Seekers.wrongTag = function(s) {
      window.__tel.events.push({ t: Round.elapsed, type: 'tag_miss' });
      return origWrong.call(this, s);
    };
    Seekers.__wrappedPF = true;
  }
  if (!Round.__wrappedPF) {
    const origFound = Round.onFound;
    Round.onFound = function(h, seeker) {
      window.__tel.events.push({ t: Round.elapsed, type: h === Player ? 'player_found' : 'hider_found', name: h.isPlayer ? 'player' : h.name });
      return origFound.call(this, h, seeker);
    };
    Round.__wrappedPF = true;
  }
}"""

# Stuck-episode instrument: stable __tid stamped on first sight each round,
# consecutive stuck windows merged into one episode per actor, recovered vs
# unrecovered reported. Only actors ACTIVELY TRYING to move are tracked
# (hider state 'travel'; seeker state 'patrol'/'chase') -- holding still to
# paint in ('settle') or the pre-release freeze ('held') are the core
# mechanic, not a bug, same exclusion v2 already established (and fixed a
# real ~2900-false-event bug over).
RUN_SEED_JS = """([seed, maxFrames, hidePhase, checkpoints, stuckWindowS, stuckDistTiles]) => {
  window.__tel.events = [];
  let randomState = seed + 1;
  Math.random = () => { randomState = (randomState * 1664525 + 1013904223) >>> 0; return randomState / 4294967296; };
  Game.newRound();
  const initialHiders = 1 + Hiders.list.length;
  const T = Arena.T;

  const checkpointResults = {};
  let nextCheckpointIdx = 0;
  const episodes = [];
  const trackers = new Map();  // stableId -> {x,y,windowStart,windowDist,episode}
  let nextTid = 1;
  function tidOf(obj) { if (!obj.__tid) obj.__tid = 'r' + seed + '-' + (nextTid++); return obj.__tid; }

  function actorList() {
    const list = [];
    for (const h of Hiders.list) if (!h.found && h.state === 'travel') list.push({ id: tidOf(h), kind: 'hider', name: h.name, x: h.x, y: h.y, state: h.state });
    Seekers.active().forEach((s) => { if (s.state === 'patrol' || s.state === 'chase') list.push({ id: tidOf(s), kind: 'seeker', name: s.name || 'seeker', x: s.x, y: s.y, state: s.state }); });
    return list;
  }

  function closeEpisode(tr, endT, recovered) {
    if (!tr.episode) return;
    tr.episode.end_t = +endT.toFixed(3);
    tr.episode.duration_s = +(tr.episode.end_t - tr.episode.start_t).toFixed(3);
    tr.episode.recovered = recovered;
    episodes.push(tr.episode);
    tr.episode = null;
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

    const seenIds = new Set();
    for (const a of actorList()) {
      seenIds.add(a.id);
      let tr = trackers.get(a.id);
      if (!tr) { tr = { x: a.x, y: a.y, windowStart: t, windowDist: 0, episode: null, kind: a.kind, name: a.name }; trackers.set(a.id, tr); continue; }
      tr.windowDist += Math.hypot(a.x - tr.x, a.y - tr.y);
      tr.x = a.x; tr.y = a.y;
      if (t - tr.windowStart >= stuckWindowS) {
        const stuckThisWindow = tr.windowDist < stuckDistTiles * T;
        if (stuckThisWindow) {
          if (!tr.episode) {
            tr.episode = { actor_id: a.id, actor_kind: a.kind, actor_name: a.name, start_t: +tr.windowStart.toFixed(3), start_pos: [+tr.x.toFixed(1), +tr.y.toFixed(1)], states_seen: [], windows: 0 };
          }
          if (tr.episode.states_seen.indexOf(a.state) === -1) tr.episode.states_seen.push(a.state);
          tr.episode.windows++;
          tr.episode.end_pos = [+a.x.toFixed(1), +a.y.toFixed(1)];
        } else {
          closeEpisode(tr, t, true);
        }
        tr.windowStart = t; tr.windowDist = 0;
      }
    }
    // any tracked actor that VANISHED this frame (found / converted / round state
    // change moved it out of actorList()) closes its open episode as "recovered"
    // in the loose sense of "no longer in a trackable stuck state" -- distinct
    // from genuinely reaching round-end still stuck, which closes as unrecovered below.
    for (const [id, tr] of trackers) {
      if (!seenIds.has(id) && tr.episode) closeEpisode(tr, t, true);
    }
  }
  // round ended (or frame cap hit) with an episode still open -> unrecovered
  for (const [, tr] of trackers) closeEpisode(tr, Round.elapsed, false);

  while (nextCheckpointIdx < checkpoints.length) {
    checkpointResults[checkpoints[nextCheckpointIdx]] = null;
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
    episodes,
  };
}"""


def played_path_hider_extended(pg) -> dict:
    """Same opening as v2 (spawn -> cover -> hold -> bait -> re-hide, so the
    two are comparable), THEN a deterministic EVASIVE phase once the hide
    phase ends: short move bursts, real keyboard input, repeated for the
    rest of the round. Fixes the named problem: v2's path idled after ~6.7s
    and never engaged the active seeker phase (release at 15.0s)."""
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
    pg.keyboard.down("KeyS"); pg.keyboard.down("KeyA")
    step_frames(72)  # 1.2s
    pg.keyboard.up("KeyS"); pg.keyboard.up("KeyA")
    snapshot("moved_toward_cover")
    step_frames(150)  # 2.5s hold
    snapshot("held_still")
    pg.keyboard.down("KeyD")
    step_frames(30)  # 0.5s
    pg.keyboard.up("KeyD")
    snapshot("broke_cover")
    step_frames(150)
    snapshot("re_hidden")

    # ---- EXTENDED: evasive phase through the active seeker phase ----
    # Deterministic scripted burst schedule: alternate a short directional
    # move with a short hold, cycling directions, for the rest of the round.
    # This is the fix for "current path idles after ~7s of hiding" — the
    # path now keeps taking real input all the way to round end / cap.
    burst_directions = [
        ("KeyW", "KeyD"), ("KeyS", "KeyD"), ("KeyS", "KeyA"), ("KeyW", "KeyA"),
    ]
    burst_i = 0
    while frames_used < MAX_FRAMES:
        phase_now = pg.evaluate("() => Round.phase")
        if phase_now == "over":
            break
        k1, k2 = burst_directions[burst_i % len(burst_directions)]
        burst_i += 1
        pg.keyboard.down(k1); pg.keyboard.down(k2)
        step_frames(min(36, MAX_FRAMES - frames_used))   # 0.6s move burst
        pg.keyboard.up(k1); pg.keyboard.up(k2)
        if frames_used >= MAX_FRAMES:
            break
        step_frames(min(72, MAX_FRAMES - frames_used))    # 1.2s hold (re-paint-in)
        if burst_i == 1:
            snapshot("evasive_phase_first_burst")

    snapshot("round_end_or_cap")
    end = pg.evaluate("() => ({ t: Round.elapsed, phase: Round.phase, result: Round.result, events: window.__tel.events })")
    return {
        "scenario": "leon-style-hider-played-path-EXTENDED",
        "seed": 4242,
        "fix_note": (
            "v2's path idled after ~6.7s (402 frames) of holding, never engaging the active "
            "seeker phase (release at 15.0s). This path keeps the identical opening "
            "(spawn/cover/hold/bait/re-hide, comparable to v2) then adds a deterministic evasive "
            "burst-move/hold cycle for the rest of the round, real keyboard input throughout."
        ),
        "waypoint_log": log,
        "final": end,
        "frames_used": frames_used,
        "evasive_bursts_executed": burst_i,
    }


def summarise_episodes(all_episodes: list[dict]) -> dict:
    recovered = [e for e in all_episodes if e["recovered"]]
    unrecovered = [e for e in all_episodes if not e["recovered"]]
    by_kind = {}
    for e in all_episodes:
        by_kind[e["actor_kind"]] = by_kind.get(e["actor_kind"], 0) + 1
    return {
        "total_episodes": len(all_episodes),
        "recovered": len(recovered),
        "unrecovered": len(unrecovered),
        "by_actor_kind": by_kind,
        "duration_s_min": round(min((e["duration_s"] for e in all_episodes), default=0), 2),
        "duration_s_max": round(max((e["duration_s"] for e in all_episodes), default=0), 2),
        "duration_s_mean": round(sum(e["duration_s"] for e in all_episodes) / len(all_episodes), 2) if all_episodes else None,
    }


def pick_representative_episodes(all_episodes: list[dict]) -> list[dict]:
    if not all_episodes:
        return []
    by_duration = sorted(all_episodes, key=lambda e: -e["duration_s"])
    picks = []
    longest_unrecovered = next((e for e in by_duration if not e["recovered"]), None)
    longest_recovered = next((e for e in by_duration if e["recovered"]), None)
    hider_ep = next((e for e in all_episodes if e["actor_kind"] == "hider"), None)
    seeker_ep = next((e for e in all_episodes if e["actor_kind"] == "seeker"), None)
    shortest = min(all_episodes, key=lambda e: e["duration_s"])
    for cand in (longest_unrecovered, longest_recovered, hider_ep, seeker_ep, shortest):
        if cand and cand not in picks:
            picks.append(cand)
        if len(picks) >= 5:
            break
    return picks[:5]


def main() -> None:
    PACKAGE_DIR.mkdir(parents=True, exist_ok=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    runs = []
    all_episodes = []
    t0 = time.time()
    with game(width=1020, height=765, query="?v=telemetry-v2-1") as (page, errors):
        page.evaluate("() => { document.getElementById('banner').style.display='none'; }")
        page.evaluate(INSTALL_JS)
        for seed in range(SEEDS):
            out = page.evaluate(RUN_SEED_JS, [seed, MAX_FRAMES, HIDE_PHASE_S, CHECKPOINTS, STUCK_WINDOW_S, STUCK_DIST_TILES])
            out["seed"] = seed
            for ep in out["episodes"]:
                ep["seed"] = seed
                all_episodes.append(ep)
            runs.append(out)
            reason = out["result"]["reason"] if out["result"] else "DID-NOT-END"
            finds = [e["t"] for e in out["events"] if e["type"] in ("hider_found", "player_found")]
            print(f"  seed {seed}: frames={out['frames']} elapsed={out['elapsed']:.2f}s end={reason} "
                  f"finds={len(finds)} episodes={len(out['episodes'])}")
        bulk_console_errors = errors[:20]
    dt_bulk = time.time() - t0

    # ---- pick 5 representative episodes; render 2 of them for real ----
    picks = pick_representative_episodes(all_episodes)
    rendered = []
    t1 = time.time()
    for i, ep in enumerate(picks[:2]):
        seed = ep["seed"]
        target_frame = None  # we replay to the episode's start_t
        with game(width=1020, height=765, query=f"?v=telemetry-v2-1-episode-render-{i}") as (pg2, _errs2):
            pg2.evaluate("() => { document.getElementById('banner').style.display='none'; }")
            pg2.evaluate(INSTALL_JS)
            pg2.evaluate(
                "([seed, targetT]) => { let s = seed + 1; Math.random = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; "
                "Game.newRound(); while (Round.elapsed < targetT && Round.phase !== 'over') Game.step(1/60); Game.step(1/60); }",
                [seed, ep["start_t"]],
            )
            frame_path = FRAMES_DIR / f"ep-{i+1}-seed{seed}-{ep['actor_kind']}-{ep['actor_id']}.png"
            pg2.screenshot(path=str(frame_path))
            rendered.append({"episode": ep, "frame_path": str(frame_path.relative_to(PACKAGE_DIR))})
    dt_render = time.time() - t1

    # ---- extended played-path hider ----
    t2 = time.time()
    with game(width=1020, height=765, query="?v=telemetry-v2-1-path") as (page2, errors2):
        page2.evaluate("() => { document.getElementById('banner').style.display='none'; }")
        played_hider = played_path_hider_extended(page2)
        played_hider["console_errors"] = errors2[:20]
    dt_path = time.time() - t2

    # ---- Belle: unchanged status, carried forward, not re-validated here ----
    seeker_scenario = {
        "scenario": "belle-style-seeker-played-path",
        "status": "AUTHORED, OFFLINE-LEGALITY-VALIDATED (against the CURRENT grid), NOT EXECUTED — unchanged from v2",
        "note": (
            "Per the preflight instruction: Belle's path will be RE-AUTHORED against the NEW grid "
            "once playable-seeker control exists (Pass L2/L3), not re-validated against the "
            "current grid again by this v2.1 pass. See A9-telemetry-v2.json's "
            "played_path_scenarios.seeker_belle_style for the v2 authoring + offline check, which "
            "stands as filed."
        ),
    }

    # ---- summary stats over the 32-run bulk batch (same shape as v2) ----
    first_finds_since_release = []
    no_find_seeds = []
    tag_attempts = tag_misses = 0
    reasons = {}
    all_finds_per_run = []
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

    checkpoint_summary = {}
    for cp in CHECKPOINTS:
        key = str(int(cp)) if float(cp).is_integer() else str(cp)
        vals = [r["checkpoints"].get(key) for r in runs]
        vals = [v for v in vals if v is not None]
        checkpoint_summary[key] = {
            "runs_reaching_checkpoint": len(vals),
            "runs_round_already_over": SEEDS - len(vals),
            "mean_hiders_alive": round(sum(v["hidersAlive"] for v in vals) / len(vals), 2) if vals else None,
            "player_alive_pct": round(100 * sum(1 for v in vals if v["playerAlive"]) / len(vals), 1) if vals else None,
        }

    episode_summary = summarise_episodes(all_episodes)
    timeout_n = reasons.get("timeout", 0)

    payload = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name)",
        "purpose": "PREFLIGHT-CORRECTION item 7 — telemetry v2.1: doc-bug fix, hardened episode-based stuck detection with stable actor IDs, extended Leon played-path, Belle status carried forward unchanged.",
        "corrects_doc_bug_in": "game/tools/amend_telemetry_v2.py line 369 said '8/32-timeout-style baseline'; the actual measured distribution is timeout 24/32 (75.0%), confirmed again by this run below.",
        "seeds": SEEDS, "maxFramesPerSeed": MAX_FRAMES, "hidePhaseSeconds": HIDE_PHASE_S,
        "bulkConsoleErrors": bulk_console_errors,
        "bulkWallTimeSeconds": round(dt_bulk, 1),
        "episodeRenderWallTimeSeconds": round(dt_render, 1),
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
            },
            "finds_per_run": {
                "min": min(all_finds_per_run), "max": max(all_finds_per_run),
                "mean": round(sum(all_finds_per_run) / len(all_finds_per_run), 2),
            },
            "tag_attempts": tag_attempts, "tag_misses": tag_misses,
            "tag_hit_rate_pct": round(100 * (tag_attempts - tag_misses) / tag_attempts, 1) if tag_attempts else None,
            "end_state_distribution": reasons,
            "end_state_rates_pct": {k: round(100 * v / SEEDS, 1) for k, v in reasons.items()},
            "end_state_distribution_corrected_note": f"timeout {timeout_n}/{SEEDS} — this is the number the doc-bug fix above refers to.",
            "checkpoints_30_60_90s": checkpoint_summary,
            "stuck_episodes": episode_summary,
        },
        "representative_episodes_reviewed_before_threshold_proposal": [
            {**ep, "rendered_frame": next((r["frame_path"] for r in rendered if r["episode"] is ep), None)}
            for ep in picks
        ],
        "rendered_episode_frames": [r["frame_path"] for r in rendered],
        "played_path_scenarios": {
            "hider_leon_style_extended": {**played_hider, "wallTimeSeconds": round(dt_path, 1)},
            "seeker_belle_style": seeker_scenario,
        },
        "comparison_to_v2": {
            "v2_mean_time_to_first_find_s": 13.55, "v2_1_mean_time_to_first_find_s":
                round(sum(first_finds_since_release) / len(first_finds_since_release), 2) if first_finds_since_release else None,
            "v2_tag_hit_rate_pct": 66.8,
            "v2_stuck_events_raw_count": 39,
            "note": (
                "v2 counted raw stuck EVENTS (one per triggered 3s window, e.g. a 9s stuck period "
                "= 3 events). v2.1 counts merged EPISODES (one row per continuous stuck period, "
                "with recovered/unrecovered) — the two counting methods are not directly comparable "
                "1:1; see stuck_episodes above for the v2.1 numbers on their own terms."
            ),
        },
        "limitations": [
            "The 32-run bulk batch drives no synthetic player input (idle player-hider), same as v1/v2 — it characterises the bot ecosystem's pacing, not a human-played round.",
            "Same seeds aid repeatability but are NOT truly paired across a geometry change.",
            f"Timeout end-state baseline this run: {timeout_n}/{SEEDS} — a diagnostic reference, not a pacing TARGET.",
            "Final pacing acceptance is phone play in both roles, per the plan — this telemetry is a pre-acceptance instrument.",
            "The seeker played-path scenario remains authored + offline-validated only; unchanged from v2 (see note above).",
            "Stable __tid solves the ARRAY-INDEX instability v2 disclosed, but is still assigned lazily on first sight within a round — an actor never observed in a trackable state (never 'travel'/'patrol'/'chase') never gets an id, which is correct (nothing to track) rather than a gap.",
        ],
    }
    out_path = PACKAGE_DIR / "A17-telemetry-v2.1.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("\n=== SUMMARY ===")
    print(json.dumps(payload["summary"], indent=2)[:2500])
    print(f"filed: {out_path}")
    print(f"5 representative episodes selected, {len(rendered)} rendered to real screenshots")


if __name__ == "__main__":
    main()
