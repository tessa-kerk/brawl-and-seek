"""Baseline pacing telemetry capture — Arena Blockout Package, item 6
(05-08-2026). ADDITIVE, read-only instrumentation script. Does not modify
game/src/, game/data/, index.html or css. Reuses the seeded-bot approach from
`test_bot_bounds_bounded.py` (LCG-seeded `Math.random`, `_harness.game()`,
real system Chrome via Playwright) so this telemetry reflects the ACTUAL
current shipped build (current `game/data/arena.js` grid), not the proposed
new grid — this run is the pre-integration comparison baseline the plan's
LAYOUT DECISION block calls for, filed BEFORE any grid change lands.

Method: three functions are monkey-patched at the JS `window` level from
inside the page (Tags.fire, Seekers.wrongTag, Round.onFound) to push
timestamped events into a page-global array. This is instrumentation only —
the wrapped functions still call straight through to the originals, so game
behaviour is byte-for-byte unaffected; only an event log is added. No source
file is edited. The player character receives no synthetic input in this
harness (same as test_bot_bounds_bounded.py) — it stands at spawn, paints in
via the ordinary hold-still rule, and is tracked exactly like any other hider
for survival/found purposes. This is stated plainly as a limitation, not
hidden: the telemetry below characterises the BOT ecosystem's pacing (8 bot
hiders + a bot seeker, converting hiders becoming seekers on find, per canon),
with an idle player-hider included in the survivor pool.

Run: python tools/telemetry_baseline.py
Output: Art/<date> - Arena Blockout Package/telemetry-baseline.json (raw,
per-seed) + a printed summary (time-to-first-find, finds-over-time bins,
tag attempts/misses, survival curve, round end-state distribution).
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game  # noqa: E402

SEEDS = 8
MAX_FRAMES = 4800  # 80s at 60fps — totalSeconds()=75s (15 hide + 60 seek) + 5s buffer
OUT_DIR = pathlib.Path(__file__).resolve().parents[2] / "Art" / "2026-08-05 - Arena Blockout Package"

INSTALL_JS = """() => {
  window.__tel = { events: [] };
  if (!Tags.__wrapped) {
    const origFire = Tags.fire;
    Tags.fire = function(owner, angle) {
      window.__tel.events.push({ t: Round.elapsed, type: 'tag_attempt',
        owner: owner.isPlayer ? 'player' : (owner.name || 'seeker') });
      return origFire.call(this, owner, angle);
    };
    Tags.__wrapped = true;
  }
  if (!Seekers.__wrapped) {
    const origWrong = Seekers.wrongTag;
    Seekers.wrongTag = function(s) {
      window.__tel.events.push({ t: Round.elapsed, type: 'tag_miss', seekerHealthAfter: s.health - TUNING.seeker.wrongTagCost });
      return origWrong.call(this, s);
    };
    Seekers.__wrapped = true;
  }
  if (!Round.__wrapped) {
    const origFound = Round.onFound;
    Round.onFound = function(h, seeker) {
      window.__tel.events.push({ t: Round.elapsed, type: h === Player ? 'player_found' : 'hider_found',
        name: h.isPlayer ? 'player' : h.name });
      return origFound.call(this, h, seeker);
    };
    Round.__wrapped = true;
  }
}"""

RUN_SEED_JS = """([seed, maxFrames]) => {
  window.__tel.events = [];
  let randomState = seed + 1;
  Math.random = () => { randomState = (randomState * 1664525 + 1013904223) >>> 0; return randomState / 4294967296; };
  Game.newRound();
  const initialHiders = 1 + Hiders.list.length; // player + dummy hiders
  let frame = 0;
  for (; frame < maxFrames; frame++) {
    if (Round.phase === 'over') break;
    Game.step(1 / 60);
  }
  return {
    frames: frame,
    endedNaturally: Round.phase === 'over',
    elapsed: Round.elapsed,
    result: Round.result,
    events: window.__tel.events,
    initialHiders,
    hidersAliveAtEnd: Hiders.alive().length + (Player.found ? 0 : 1),
  };
}"""


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    runs = []
    t0 = time.time()
    with game(width=1020, height=765, query="?v=telemetry-baseline") as (page, errors):
        page.evaluate(
            """() => { Game.pause ? null : null; document.getElementById('banner').style.display='none'; }"""
        )
        page.evaluate(INSTALL_JS)
        for seed in range(SEEDS):
            out = page.evaluate(RUN_SEED_JS, [seed, MAX_FRAMES])
            out["seed"] = seed
            runs.append(out)
            reason = out["result"]["reason"] if out["result"] else "DID-NOT-END"
            print(f"  seed {seed}: frames={out['frames']} elapsed={out['elapsed']:.2f}s "
                  f"end={reason} hidersAlive={out['hidersAliveAtEnd']}/{out['initialHiders']} "
                  f"events={len(out['events'])}")
        console_errors = errors[:10]
    dt = time.time() - t0
    print(f"  wall time: {dt:.1f}s, console errors: {console_errors}")

    payload = {
        "captured": "2026-08-05",
        "purpose": "Baseline pacing telemetry from the CURRENT shipped build (current game/data/arena.js grid) — pre-integration comparison baseline for the Arena Blockout Package, item 6.",
        "method": "Deterministic LCG-seeded Math.random via _harness.game() + real system Chrome (Playwright channel=chrome), same seeding technique as test_bot_bounds_bounded.py. Instrumentation additive only (Tags.fire/Seekers.wrongTag/Round.onFound wrapped, originals always called through).",
        "seeds": SEEDS,
        "maxFramesPerSeed": MAX_FRAMES,
        "consoleErrors": console_errors,
        "wallTimeSeconds": round(dt, 1),
        "runs": runs,
    }
    out_path = OUT_DIR / "telemetry-baseline.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"  filed: {out_path}")

    # ---- summary ----
    print("\n=== SUMMARY ===")
    first_finds = []
    reasons = {}
    tag_attempts = 0
    tag_misses = 0
    all_find_times = []
    for r in runs:
        finds = [e["t"] for e in r["events"] if e["type"] in ("hider_found", "player_found")]
        if finds:
            first_finds.append(min(finds))
        all_find_times.extend(finds)
        tag_attempts += sum(1 for e in r["events"] if e["type"] == "tag_attempt")
        tag_misses += sum(1 for e in r["events"] if e["type"] == "tag_miss")
        reason = r["result"]["reason"] if r["result"] else "DID-NOT-END"
        reasons[reason] = reasons.get(reason, 0) + 1

    if first_finds:
        print(f"time-to-first-find: min={min(first_finds):.2f}s max={max(first_finds):.2f}s "
              f"mean={sum(first_finds)/len(first_finds):.2f}s (n={len(first_finds)}/{SEEDS} seeds had >=1 find)")
    else:
        print("time-to-first-find: NO finds occurred in any seed")

    print(f"tag attempts total={tag_attempts} misses={tag_misses} "
          f"hit-rate={100*(tag_attempts-tag_misses)/tag_attempts:.1f}%" if tag_attempts else "no tag attempts recorded")
    print(f"round end reasons: {reasons}")

    # finds-over-time, 10s bins across 0-80s
    bins = [0] * 8
    for t in all_find_times:
        b = min(7, int(t // 10))
        bins[b] += 1
    print(f"finds-over-time (10s bins, 0-80s, summed across {SEEDS} seeds): {bins}")

    print("hider survival at round end (of initial 9 = player + 8 dummies):")
    for r in runs:
        print(f"  seed {r['seed']}: {r['hidersAliveAtEnd']}/{r['initialHiders']} alive, reason={r['result']['reason'] if r['result'] else 'N/A'}")


if __name__ == "__main__":
    main()
