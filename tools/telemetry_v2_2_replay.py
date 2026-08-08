"""Replay staged seeds 22/ZED and 25/PIP and file actual state timelines."""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game  # noqa: E402

MAX_FRAMES = 4800
PROJECT_DIR = pathlib.Path(__file__).resolve().parents[2]
SESSION_DIR = PROJECT_DIR / "Art" / "2026-08-05 - Implementation Session 2"
OUTPUT_PATH = SESSION_DIR / "measurement-repair-seeds-22-25-replay.json"
TARGETS = [(22, "ZED"), (25, "PIP")]

REPLAY_JS = """([seed, targetName, maxFrames]) => {
  let randomState = seed + 1;
  Math.random = () => { randomState = (randomState * 1664525 + 1013904223) >>> 0; return randomState / 4294967296; };
  Game.newRound();

  function snap(target, stateOverride) {
    if (!target) return { t: +Round.elapsed.toFixed(3), state: stateOverride || 'absent' };
    let waypoint = null;
    let waypointDistance = null;
    if (target.goal) {
      waypoint = { c: target.goal.c, r: target.goal.r };
      const centre = Arena.centre(target.goal.c, target.goal.r);
      waypointDistance = +Math.hypot(target.x - centre.x, target.y - centre.y).toFixed(1);
    }
    return {
      t: +Round.elapsed.toFixed(3),
      state: target.found ? 'found' : target.state,
      eligible_for_stuck_measurement: !target.found && target.state === 'travel',
      pos: [+target.x.toFixed(1), +target.y.toFixed(1)],
      waypoint,
      waypoint_distance_px: waypointDistance,
      stall_s: +target.stall.toFixed(3),
      dwell_s: +target.dwell.toFixed(3),
      hidden: !!target.hidden,
      found: !!target.found,
    };
  }

  function findTarget() {
    return Hiders.list.find((h) => h.name === targetName) || null;
  }

  const transitions = [];
  let target = findTarget();
  if (!target) throw new Error('target not found: ' + targetName);
  transitions.push(snap(target));
  let lastState = transitions[0].state;
  let lastEligible = transitions[0].eligible_for_stuck_measurement;
  let frame = 0;

  for (; frame < maxFrames; frame++) {
    if (Round.phase === 'over') break;
    Game.step(1 / 60);
    target = findTarget();
    const current = snap(target);
    if (current.state !== lastState || current.eligible_for_stuck_measurement !== lastEligible) {
      transitions.push(current);
      lastState = current.state;
      lastEligible = current.eligible_for_stuck_measurement;
    }
  }

  target = findTarget();
  const finalSnapshot = snap(target);
  const segments = [];
  for (let i = 0; i < transitions.length; i++) {
    const start = transitions[i];
    const endT = i + 1 < transitions.length ? transitions[i + 1].t : +Round.elapsed.toFixed(3);
    segments.push({
      state: start.state,
      eligible_for_stuck_measurement: start.eligible_for_stuck_measurement,
      start_t: start.t,
      end_t: endT,
      duration_s: +(endT - start.t).toFixed(3),
      start_pos: start.pos || null,
      start_waypoint: start.waypoint || null,
      start_waypoint_distance_px: start.waypoint_distance_px ?? null,
    });
  }

  return {
    seed,
    actor: targetName,
    frames: frame,
    elapsed: +Round.elapsed.toFixed(3),
    round_result: Round.result,
    transitions,
    segments,
    final_snapshot: finalSnapshot,
  };
}"""


def main() -> None:
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    replays = []
    with game(width=1020, height=765, query="?blockout=1&v=telemetry-v2-2-replay") as (page, errors):
        is_blockout = page.evaluate("window.ARENA_BUNDLE.isBlockout")
        if not is_blockout:
            raise RuntimeError("replay did not load the staged bundle")
        for seed, actor in TARGETS:
            replay = page.evaluate(REPLAY_JS, [seed, actor, MAX_FRAMES])
            replays.append(replay)
            print(f"seed {seed} {actor}: {len(replay['segments'])} state segments, end={replay['round_result']}", flush=True)
        console_errors = errors[:20]

    payload = {
        "work_date": "05/08/2026",
        "purpose": "Measurement-repair replay of the two staged actors previously labelled unrecovered.",
        "bundle_check": {"isBlockout": is_blockout},
        "protocol": {
            "seed_indices": [seed for seed, _ in TARGETS],
            "lcg": "state=(state*1664525+1013904223)>>>0; initial state=seed+1",
            "maxFramesPerSeed": MAX_FRAMES,
            "stepSeconds": 1 / 60,
            "browser": "Playwright system Chrome, channel=chrome, headless",
        },
        "console_errors": console_errors,
        "replays": replays,
    }
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if console_errors:
        raise RuntimeError(f"console errors during replay: {console_errors}")
    print(f"filed: {OUTPUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
