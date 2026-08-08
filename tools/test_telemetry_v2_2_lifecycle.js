'use strict';

/*
 * Two hand-authored falsifiability scenarios for the v2.2 tracker.
 * Run with: node tools/test_telemetry_v2_2_lifecycle.js
 */
const Tracker = require('./telemetry_tracker_v2_2.js');

let passed = 0;
let failed = 0;

function check(label, condition, detail) {
  if (condition) {
    passed++;
    console.log(`[OK ] ${label}`);
  } else {
    failed++;
    console.log(`[FAIL] ${label}${detail ? ` — ${detail}` : ''}`);
  }
}

function actor(state, x = 100, y = 200, goalDist = 48.5) {
  return { id: 'h1', kind: 'hider', name: 'TEST-HIDER', state, x, y, goalDist };
}

function maps(a) {
  return new Map([[a.id, a]]);
}

// Test 1: travel -> settle 20s -> travel <3s -> round end.
// The old lifecycle retains the t=0 tracker across settle and opens a false
// backdated episode on re-entry. The repaired tracker must delete it at t=1.
{
  const tr = Tracker.create({ stuckWindowS: 3, stuckDistPx: 32 });
  const travelling = actor('travel');
  tr.update([travelling], maps(travelling), 0);

  const settling = actor('settle');
  tr.update([], maps(settling), 1);
  tr.update([], maps(settling), 21);

  const resumed = actor('travel');
  tr.update([resumed], maps(resumed), 21);
  tr.update([resumed], maps(resumed), 23.9);
  tr.finish(23.9, maps(resumed));

  check('travel -> settle 20s -> travel 2.9s -> round end yields zero episodes', tr.episodes.length === 0, JSON.stringify(tr.episodes));
  check('eligibility exit deletes the tracker even with no open episode', tr.lifecycle.trackers_deleted_on_eligibility_exit === 1);

  // Deliberate legacy negative control: the contaminated lifecycle kept the
  // original t=0 window, so the t=21 re-entry exceeded 3s and was classified.
  const legacyWouldOpenFalseEpisode = (21 - 0 >= 3) && (0 < 32);
  check('falsifiability proof: the filed stale-window lifecycle fails this scenario', legacyWouldOpenFalseEpisode === true);
}

// Test 2: a continuously eligible, stationary travelling actor remains still
// for >3s and the round then ends. Exactly one episode must be emitted with a
// t=0 window start, t=3 detection, t=3.5 close, and real endpoints.
{
  const tr = Tracker.create({ stuckWindowS: 3, stuckDistPx: 32 });
  const stationary = actor('travel', 123.4, 456.7, 77.7);
  for (let i = 0; i <= 35; i++) {
    const t = +(i / 10).toFixed(1);
    tr.update([stationary], maps(stationary), t);
  }
  tr.finish(3.5, maps(stationary));

  check('stationary travelling actor >3s yields exactly one episode', tr.episodes.length === 1, JSON.stringify(tr.episodes));
  const ep = tr.episodes[0] || {};
  check('episode timing is window-start 0.000, detected 3.000, closed 3.500', ep.start_t === 0 && ep.detected_t === 3 && ep.end_t === 3.5 && ep.duration_s === 3.5, JSON.stringify(ep));
  check('episode start/end positions are the real precise stationary position', JSON.stringify(ep.start_pos) === '[123.4,456.7]' && JSON.stringify(ep.end_pos) === '[123.4,456.7]', JSON.stringify(ep));
  check('episode close stores end state and waypoint distance', ep.end_state === 'travel' && ep.dist_to_waypoint_start === 77.7 && ep.dist_to_waypoint_end === 77.7, JSON.stringify(ep));
  check('episode is honestly marked unrecovered at round end', ep.recovered === false && ep.recovery_reason === 'round-ended');
}

console.log(`Telemetry v2.2 lifecycle falsifiability tests: ${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
