"""CONTAMINATED-SUPERSEDED — historical protocol file retained for provenance only.

Session 2 — staged pacing comparison, telemetry v2.1 protocol, run against
the STAGED (?blockout=1) bundle.

Per the post-integration comparison protocol filed in
`Art/2026-08-05 - Arena Blockout Package/ARENA-BLOCKOUT-PACKAGE-RECORD.md`
(the "Post-integration comparison protocol" paragraph, added to that record
in its own PREFLIGHT-CORRECTION §7 pass): "once the new grid ships behind
?blockout=1, rerun preflight_telemetry_v2_1.py ... against the STAGED path"
and report (a) episode count, (b) total stalled actor-seconds, (c) max
episode duration, (d) next-state-after-recovery per episode, (e)
distance-to-waypoint at episode start/end (explicitly flagged in that same
record as a NEW field not captured by v2.1 — "needs a small addition to the
stuck-episode logger"), (f) unrecovered-episode count. This script is that
small addition, ADDITIVE (a new file, not an edit to the filed
`preflight_telemetry_v2_1.py`, which stays exactly as filed) — same
32-seed deterministic-LCG convention, same stuck-episode instrumentation,
same read-only Tags.fire/Seekers.wrongTag/Round.onFound wraps (originals
always called through, no game behaviour altered), PLUS the waypoint-
distance field.

Waypoint = the actor's current pathing goal tile, `a.goal = {c, r}` set by
src/ai.js's setPath() (shared by hiders in 'travel' and seekers in
'patrol'/'chase' — the only states this instrument tracks, matching v2.1's
own exclusion of 'settle'/'held'). Distance-to-waypoint is measured in world
px from the actor's live x/y to Arena.centre(goal.c, goal.r), recorded at
episode open (first stuck window) and close (recovery or round end) — this
is what distinguishes a genuinely worsened case (stuck FARTHER from its
goal at recovery than at onset) from cosmetic oscillation, per the record's
own reasoning for adding this field.

Round-level summary metrics (time-to-first-find since SEEKER RELEASE,
no-find seeds, finds/round, tag attempts/hit-rate, end-state rates,
survivors at 30/60/90s) reuse the identical method as
`preflight_telemetry_v2_1.py` so the two are genuinely comparable.

Does NOT re-run the representative-episode review/screenshot-render ritual
or the played-path (Leon/Belle) scenarios — those established the stuck-
episode METHOD and threshold in the prior session (filed,
A17-telemetry-v2.1-episode-writeup.md) and are not part of the comparison
protocol's own named metric list.

Usage: python tools/telemetry_v2_1_staged.py
Output: <package folder>/A25-telemetry-v2.1-staged-comparison.json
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
BASELINE_PATH = PACKAGE_DIR / "A17-telemetry-v2.1.json"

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

# Same as preflight_telemetry_v2_1.py's RUN_SEED_JS, PLUS the waypoint-
# distance field at episode open/close (new — see file header).
RUN_SEED_JS = """([seed, maxFrames, hidePhase, checkpoints, stuckWindowS, stuckDistTiles]) => {
  window.__tel.events = [];
  let randomState = seed + 1;
  Math.random = () => { randomState = (randomState * 1664525 + 1013904223) >>> 0; return randomState / 4294967296; };
  Game.newRound();
  const initialHiders = 1 + Hiders.list.length;
  const T = Arena.T;

  function goalDist(a) {
    if (!a.goal) return null;
    const c = Arena.centre(a.goal.c, a.goal.r);
    return +Math.hypot(a.x - c.x, a.y - c.y).toFixed(1);
  }

  const checkpointResults = {};
  let nextCheckpointIdx = 0;
  const episodes = [];
  const trackers = new Map();
  let nextTid = 1;
  function tidOf(obj) { if (!obj.__tid) obj.__tid = 'r' + seed + '-' + (nextTid++); return obj.__tid; }

  function actorList() {
    const list = [];
    for (const h of Hiders.list) if (!h.found && h.state === 'travel') list.push({ id: tidOf(h), kind: 'hider', name: h.name, x: h.x, y: h.y, state: h.state, goalDist: goalDist(h) });
    Seekers.active().forEach((s) => { if (s.state === 'patrol' || s.state === 'chase') list.push({ id: tidOf(s), kind: 'seeker', name: s.name || 'seeker', x: s.x, y: s.y, state: s.state, goalDist: goalDist(s) }); });
    return list;
  }

  function closeEpisode(tr, endT, recovered, endGoalDist, endState) {
    if (!tr.episode) return;
    tr.episode.end_t = +endT.toFixed(3);
    tr.episode.duration_s = +(tr.episode.end_t - tr.episode.start_t).toFixed(3);
    tr.episode.recovered = recovered;
    tr.episode.next_state_after_recovery = recovered ? (endState || null) : null;
    tr.episode.dist_to_waypoint_end = endGoalDist;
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
            tr.episode = { actor_id: a.id, actor_kind: a.kind, actor_name: a.name, start_t: +tr.windowStart.toFixed(3), start_pos: [+tr.x.toFixed(1), +tr.y.toFixed(1)], dist_to_waypoint_start: a.goalDist, states_seen: [], windows: 0 };
          }
          if (tr.episode.states_seen.indexOf(a.state) === -1) tr.episode.states_seen.push(a.state);
          tr.episode.windows++;
          tr.episode.end_pos = [+a.x.toFixed(1), +a.y.toFixed(1)];
        } else {
          closeEpisode(tr, t, true, a.goalDist, a.state);
        }
        tr.windowStart = t; tr.windowDist = 0;
      }
    }
    for (const [id, tr] of trackers) {
      if (!seenIds.has(id) && tr.episode) closeEpisode(tr, t, true, null, 'vanished');
    }
  }
  for (const [, tr] of trackers) closeEpisode(tr, Round.elapsed, false, null, null);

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


def summarise_episodes(all_episodes: list[dict]) -> dict:
    recovered = [e for e in all_episodes if e["recovered"]]
    unrecovered = [e for e in all_episodes if not e["recovered"]]
    by_kind = {}
    for e in all_episodes:
        by_kind[e["actor_kind"]] = by_kind.get(e["actor_kind"], 0) + 1
    total_stalled_s = round(sum(e["duration_s"] for e in all_episodes), 2)
    next_states = {}
    for e in recovered:
        ns = e.get("next_state_after_recovery") or "unknown"
        next_states[ns] = next_states.get(ns, 0) + 1
    worsened = [
        e for e in all_episodes
        if e.get("dist_to_waypoint_start") is not None and e.get("dist_to_waypoint_end") is not None
        and e["dist_to_waypoint_end"] > e["dist_to_waypoint_start"]
    ]
    return {
        "total_episodes": len(all_episodes),
        "recovered": len(recovered),
        "unrecovered": len(unrecovered),
        "by_actor_kind": by_kind,
        "duration_s_min": round(min((e["duration_s"] for e in all_episodes), default=0), 2),
        "duration_s_max": round(max((e["duration_s"] for e in all_episodes), default=0), 2),
        "duration_s_mean": round(sum(e["duration_s"] for e in all_episodes) / len(all_episodes), 2) if all_episodes else None,
        "total_stalled_actor_seconds": total_stalled_s,
        "next_state_after_recovery_distribution": next_states,
        "episodes_ending_farther_from_waypoint_than_start": len(worsened),
    }


def main() -> None:
    PACKAGE_DIR.mkdir(parents=True, exist_ok=True)
    runs = []
    all_episodes = []
    t0 = time.time()
    with game(width=1020, height=765, query="?blockout=1&v=telemetry-v2-1-staged") as (page, errors):
        page.evaluate("() => { const el = document.getElementById('banner'); if (el) el.style.display='none'; }")
        is_blockout = page.evaluate("window.ARENA_BUNDLE.isBlockout")
        free_tiles = page.evaluate("Arena.freeTiles.length")
        print(f"bundle check: isBlockout={is_blockout} freeTiles={free_tiles}")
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
        "work_date": "2026-08-05",
        "purpose": "Session 2 — staged (?blockout=1) pacing comparison, telemetry v2.1 protocol + new waypoint-distance field, vs the filed A17-telemetry-v2.1.json current-build baseline.",
        "bundle_check": {"isBlockout": is_blockout, "freeTiles": free_tiles},
        "seeds": SEEDS, "maxFramesPerSeed": MAX_FRAMES, "hidePhaseSeconds": HIDE_PHASE_S,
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
            },
            "finds_per_run": {
                "min": min(all_finds_per_run), "max": max(all_finds_per_run),
                "mean": round(sum(all_finds_per_run) / len(all_finds_per_run), 2),
            },
            "tag_attempts": tag_attempts, "tag_misses": tag_misses,
            "tag_hit_rate_pct": round(100 * (tag_attempts - tag_misses) / tag_attempts, 1) if tag_attempts else None,
            "end_state_distribution": reasons,
            "end_state_rates_pct": {k: round(100 * v / SEEDS, 1) for k, v in reasons.items()},
            "checkpoints_30_60_90s": checkpoint_summary,
            "stuck_episodes": episode_summary,
        },
        "limitations": [
            "The 32-run bulk batch drives no synthetic player input (idle player-hider), same as v1/v2/v2.1 — it characterises the bot ecosystem's pacing, not a human-played round.",
            "Same seed indices as the baseline aid repeatability but are NOT truly paired once geometry changes — random-call order diverges downstream of any RNG-consuming code that changes. Compare distributions, not run-by-run.",
            f"Timeout end-state this run: {timeout_n}/{SEEDS} — a diagnostic reference, not a pacing TARGET.",
            "Final pacing acceptance is phone play in both roles, per the plan — this telemetry is a pre-acceptance instrument.",
            "Played-path (Leon/Belle) scenarios and the representative-episode screenshot review are NOT re-run here — those established the stuck-episode method/threshold in the prior session and are not part of the named comparison-protocol metric list.",
        ],
    }
    out_path = PACKAGE_DIR / "A25-telemetry-v2.1-staged-comparison.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("\n=== STAGED SUMMARY ===")
    print(json.dumps(payload["summary"], indent=2)[:3000])
    print(f"filed: {out_path}")


if __name__ == "__main__":
    main()
