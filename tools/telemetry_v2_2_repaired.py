"""Measurement-repaired 32-seed telemetry for ordinary and staged arenas.

This v2.2 companion supersedes the stuck-episode measurements in the filed
v2.1 datasets without overwriting them. Both bundle modes use the exact same
shared tracker (`telemetry_tracker_v2_2.js`) and the same deterministic LCG,
round length, thresholds, event hooks and round-level calculations.

Run:
    python tools/telemetry_v2_2_repaired.py --bundle baseline
    python tools/telemetry_v2_2_repaired.py --bundle staged
"""
from __future__ import annotations

import argparse
import hashlib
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

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
PROJECT_DIR = pathlib.Path(__file__).resolve().parents[2]
PACKAGE_DIR = PROJECT_DIR / "Art" / "2026-08-05 - Arena Blockout Package"
SESSION_DIR = PROJECT_DIR / "Art" / "2026-08-05 - Implementation Session 2"
TRACKER_PATH = TOOLS_DIR / "telemetry_tracker_v2_2.js"

BUNDLES = {
    "baseline": {
        "query": "?v=telemetry-v2-2-repaired-baseline",
        "expected_blockout": False,
        "output": "A26-telemetry-v2.2-repaired-baseline.json",
        "supersedes": "A17-telemetry-v2.1.json",
        "liveness": "measurement-repair-baseline-liveness.png",
    },
    "staged": {
        "query": "?blockout=1&v=telemetry-v2-2-repaired-staged",
        "expected_blockout": True,
        "output": "A27-telemetry-v2.2-repaired-staged.json",
        "supersedes": "A25-telemetry-v2.1-staged-comparison.json",
        "liveness": "measurement-repair-staged-liveness.png",
    },
}

INSTALL_JS = """() => {
  window.__tel = { events: [] };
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

RUN_SEED_JS = """([seed, maxFrames, checkpoints, stuckWindowS, stuckDistTiles]) => {
  window.__tel.events = [];
  let randomState = seed + 1;
  Math.random = () => { randomState = (randomState * 1664525 + 1013904223) >>> 0; return randomState / 4294967296; };
  Game.newRound();
  const initialHiders = 1 + Hiders.list.length;
  const T = Arena.T;
  const checkpointResults = {};
  let nextCheckpointIdx = 0;
  let nextTid = 1;

  function tidOf(obj) {
    if (!obj.__tidV22) obj.__tidV22 = 'r' + seed + '-' + (nextTid++);
    return obj.__tidV22;
  }

  function goalDist(obj) {
    if (!obj.goal) return null;
    const c = Arena.centre(obj.goal.c, obj.goal.r);
    return +Math.hypot(obj.x - c.x, obj.y - c.y).toFixed(1);
  }

  function allActorList() {
    const list = [];
    for (const h of Hiders.list) {
      const state = h.found ? 'found' : h.state;
      list.push({
        id: tidOf(h), kind: 'hider', name: h.name, x: h.x, y: h.y,
        state, goalDist: goalDist(h), eligible: !h.found && h.state === 'travel'
      });
    }
    for (const s of Seekers.list) {
      list.push({
        id: tidOf(s), kind: 'seeker', name: s.name || 'seeker', x: s.x, y: s.y,
        state: s.state, goalDist: goalDist(s), eligible: s.state === 'patrol' || s.state === 'chase'
      });
    }
    return list;
  }

  const tracker = TelemetryTrackerV22.create({
    stuckWindowS,
    stuckDistPx: stuckDistTiles * T,
  });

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

    const actors = allActorList();
    const allById = new Map(actors.map((a) => [a.id, a]));
    tracker.update(actors.filter((a) => a.eligible), allById, t);
  }

  const finalActors = allActorList();
  tracker.finish(Round.elapsed, new Map(finalActors.map((a) => [a.id, a])));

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
    episodes: tracker.episodes,
    trackerLifecycle: tracker.lifecycle,
  };
}"""


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarise_episodes(all_episodes: list[dict]) -> dict:
    recovered = [e for e in all_episodes if e["recovered"]]
    unrecovered = [e for e in all_episodes if not e["recovered"]]
    by_kind: dict[str, int] = {}
    next_states: dict[str, int] = {}
    for episode in all_episodes:
        by_kind[episode["actor_kind"]] = by_kind.get(episode["actor_kind"], 0) + 1
    for episode in recovered:
        state = episode.get("next_state_after_recovery") or "unknown"
        next_states[state] = next_states.get(state, 0) + 1
    durations = [e["duration_s"] for e in all_episodes]
    displacements = [e["net_displacement_px"] for e in all_episodes]
    worsened = [
        e for e in all_episodes
        if e.get("dist_to_waypoint_start") is not None
        and e.get("dist_to_waypoint_end") is not None
        and e["dist_to_waypoint_end"] > e["dist_to_waypoint_start"]
    ]
    complete_endpoints = all(
        isinstance(e.get("start_pos"), list)
        and len(e["start_pos"]) == 2
        and isinstance(e.get("end_pos"), list)
        and len(e["end_pos"]) == 2
        and e.get("end_state") is not None
        for e in all_episodes
    )
    return {
        "total_episodes": len(all_episodes),
        "recovered": len(recovered),
        "unrecovered": len(unrecovered),
        "by_actor_kind": by_kind,
        "duration_s_min": round(min(durations), 2) if durations else 0,
        "duration_s_max": round(max(durations), 2) if durations else 0,
        "duration_s_mean": round(sum(durations) / len(durations), 2) if durations else None,
        "total_stalled_actor_seconds": round(sum(durations), 2),
        "next_state_after_recovery_distribution": next_states,
        "net_displacement_px_min": round(min(displacements), 2) if displacements else None,
        "net_displacement_px_max": round(max(displacements), 2) if displacements else None,
        "net_displacement_px_mean": round(sum(displacements) / len(displacements), 2) if displacements else None,
        "episodes_ending_farther_from_waypoint_than_start": len(worsened),
        "all_episodes_have_start_end_position_state": complete_endpoints,
    }


def comparable_round_summary(summary: dict) -> dict:
    keys = [
        "time_to_first_find_since_seeker_release",
        "finds_per_run",
        "tag_attempts",
        "tag_misses",
        "tag_hit_rate_pct",
        "end_state_distribution",
        "end_state_rates_pct",
        "checkpoints_30_60_90s",
    ]
    return {key: summary.get(key) for key in keys}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", choices=sorted(BUNDLES), required=True)
    args = parser.parse_args()
    config = BUNDLES[args.bundle]
    PACKAGE_DIR.mkdir(parents=True, exist_ok=True)
    SESSION_DIR.mkdir(parents=True, exist_ok=True)

    tracker_source = TRACKER_PATH.read_text(encoding="utf-8")
    output_path = PACKAGE_DIR / config["output"]
    old_path = PACKAGE_DIR / config["supersedes"]
    liveness_path = SESSION_DIR / config["liveness"]
    runs: list[dict] = []
    all_episodes: list[dict] = []
    t0 = time.time()

    with game(width=1020, height=765, query=config["query"]) as (page, errors):
        page.add_script_tag(content=tracker_source)
        page.evaluate("() => { const el = document.getElementById('banner'); if (el) el.style.display = 'none'; }")
        is_blockout = page.evaluate("window.ARENA_BUNDLE.isBlockout")
        free_tiles = page.evaluate("Arena.freeTiles.length")
        if is_blockout is not config["expected_blockout"]:
            raise RuntimeError(f"bundle mismatch: requested {args.bundle}, isBlockout={is_blockout}")
        print(f"bundle check: mode={args.bundle} isBlockout={is_blockout} freeTiles={free_tiles}", flush=True)
        page.evaluate(INSTALL_JS)

        for seed in range(SEEDS):
            out = page.evaluate(
                RUN_SEED_JS,
                [seed, MAX_FRAMES, CHECKPOINTS, STUCK_WINDOW_S, STUCK_DIST_TILES],
            )
            out["seed"] = seed
            for episode in out["episodes"]:
                episode["seed"] = seed
                all_episodes.append(episode)
            runs.append(out)
            reason = out["result"]["reason"] if out["result"] else "DID-NOT-END"
            finds = [e["t"] for e in out["events"] if e["type"] in ("hider_found", "player_found")]
            print(
                f"  seed {seed}: frames={out['frames']} elapsed={out['elapsed']:.2f}s "
                f"end={reason} finds={len(finds)} episodes={len(out['episodes'])}",
                flush=True,
            )
            if seed == 0:
                page.screenshot(path=str(liveness_path), full_page=True)

        bulk_console_errors = errors[:20]

    dt_bulk = time.time() - t0
    first_finds_since_release: list[float] = []
    no_find_seeds: list[int] = []
    tag_attempts = 0
    tag_misses = 0
    reasons: dict[str, int] = {}
    all_finds_per_run: list[int] = []

    for run in runs:
        finds = [e["t"] for e in run["events"] if e["type"] in ("hider_found", "player_found")]
        all_finds_per_run.append(len(finds))
        if finds:
            first_finds_since_release.append(min(finds) - HIDE_PHASE_S)
        else:
            no_find_seeds.append(run["seed"])
        tag_attempts += sum(1 for e in run["events"] if e["type"] == "tag_attempt")
        tag_misses += sum(1 for e in run["events"] if e["type"] == "tag_miss")
        reason = run["result"]["reason"] if run["result"] else "DID-NOT-END"
        reasons[reason] = reasons.get(reason, 0) + 1

    checkpoint_summary: dict[str, dict] = {}
    for checkpoint in CHECKPOINTS:
        key = str(int(checkpoint)) if float(checkpoint).is_integer() else str(checkpoint)
        values = [run["checkpoints"].get(key) for run in runs]
        values = [value for value in values if value is not None]
        checkpoint_summary[key] = {
            "runs_reaching_checkpoint": len(values),
            "runs_round_already_over": SEEDS - len(values),
            "mean_hiders_alive": round(sum(v["hidersAlive"] for v in values) / len(values), 2) if values else None,
            "player_alive_pct": round(100 * sum(1 for v in values if v["playerAlive"]) / len(values), 1) if values else None,
        }

    episode_summary = summarise_episodes(all_episodes)
    summary = {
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
            "min": min(all_finds_per_run),
            "max": max(all_finds_per_run),
            "mean": round(sum(all_finds_per_run) / len(all_finds_per_run), 2),
        },
        "tag_attempts": tag_attempts,
        "tag_misses": tag_misses,
        "tag_hit_rate_pct": round(100 * (tag_attempts - tag_misses) / tag_attempts, 1) if tag_attempts else None,
        "end_state_distribution": reasons,
        "end_state_rates_pct": {key: round(100 * value / SEEDS, 1) for key, value in reasons.items()},
        "checkpoints_30_60_90s": checkpoint_summary,
        "stuck_episodes": episode_summary,
    }

    old_payload = json.loads(old_path.read_text(encoding="utf-8"))
    old_round_summary = comparable_round_summary(old_payload["summary"])
    new_round_summary = comparable_round_summary(summary)
    round_level_matches = old_round_summary == new_round_summary

    payload = {
        "work_date": "05/08/2026",
        "instrument_version": "telemetry v2.2 measurement repair",
        "bundle": args.bundle,
        "bundle_check": {"isBlockout": is_blockout, "freeTiles": free_tiles},
        "supersedes_stuck_episode_measurement_in": config["supersedes"],
        "source_hashes_sha256": {
            "shared_tracker": sha256(TRACKER_PATH),
            "runner": sha256(pathlib.Path(__file__).resolve()),
            "superseded_dataset": sha256(old_path),
        },
        "protocol": {
            "seeds": SEEDS,
            "seed_indices": list(range(SEEDS)),
            "lcg": "state=(state*1664525+1013904223)>>>0; initial state=seed+1",
            "maxFramesPerSeed": MAX_FRAMES,
            "stepSeconds": 1 / 60,
            "hidePhaseSeconds": HIDE_PHASE_S,
            "stuckWindowSeconds": STUCK_WINDOW_S,
            "stuckDistanceTiles": STUCK_DIST_TILES,
            "browser": "Playwright system Chrome, channel=chrome, headless",
        },
        "repair": [
            "Tracker is deleted whenever an actor leaves the eligible state, whether or not an episode is open.",
            "Re-entry creates a fresh measurement window.",
            "Window-start position/state/waypoint distance are stored separately from the live current position.",
            "Every episode close refreshes end position, end state and waypoint distance from the actor's current snapshot when available.",
        ],
        "bulkConsoleErrors": bulk_console_errors,
        "bulkWallTimeSeconds": round(dt_bulk, 1),
        "liveness_screenshot": str(liveness_path.relative_to(PROJECT_DIR)).replace("\\", "/"),
        "round_level_crosscheck": {
            "against": config["supersedes"],
            "matches_superseded_run_exactly": round_level_matches,
            "meaning": "Tracker-only repair did not change game behaviour or the independently collected round-level outcomes." if round_level_matches else "Round-level outcomes differ; investigate before comparison.",
        },
        "runs": runs,
        "summary": summary,
        "limitations": [
            "The batch drives no synthetic player input; it characterises the deterministic bot ecosystem, not human play.",
            "Same seed indices aid repeatability but are not paired causal observations once geometry changes and RNG-consuming behaviour diverges.",
            "Final pacing acceptance remains Tessa's physical-phone play in both roles.",
        ],
    }

    candidate_path = output_path.with_name(output_path.name + ".candidate")
    candidate_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    check_failures: list[str] = []
    if bulk_console_errors:
        check_failures.append(f"console errors during {args.bundle} run: {bulk_console_errors}")
    if not episode_summary["all_episodes_have_start_end_position_state"]:
        check_failures.append("one or more repaired episodes lacks complete endpoint evidence")
    if not round_level_matches:
        check_failures.append("round-level crosscheck does not match the superseded run")

    if check_failures:
        raise RuntimeError("; ".join(check_failures))

    candidate_path.replace(output_path)

    print(f"\n=== {args.bundle.upper()} REPAIRED SUMMARY ===", flush=True)
    print(json.dumps(summary, indent=2), flush=True)
    print(f"filed: {output_path}", flush=True)
    print(f"liveness: {liveness_path}", flush=True)


if __name__ == "__main__":
    main()
