'use strict';

/*
 * Local system-Chrome runner used when the managed shell cannot spawn Chrome.
 * The parent page loads the real game in a same-origin iframe, applies the
 * shared v2.2 tracker, and posts only to fixed local evidence paths handled by
 * telemetry_v2_2_local_server.py.
 */
(async function () {
  const params = new URLSearchParams(location.search);
  const task = params.get('task') || 'batch';
  const bundle = params.get('bundle') || 'baseline';
  const statusEl = document.getElementById('status');
  const frame = document.getElementById('game-frame');
  const SEEDS = 32;
  const MAX_FRAMES = 4800;
  const HIDE_PHASE_S = 15;
  const CHECKPOINTS = [30, 60, 90];
  const STUCK_WINDOW_S = 3;
  const STUCK_DIST_TILES = 0.5;
  const consoleErrors = [];

  const configs = {
    baseline: {
      query: '?v=telemetry-v2-2-auto-baseline',
      expectedBlockout: false,
      output: 'A26-telemetry-v2.2-repaired-baseline.json',
      supersedes: 'A17-telemetry-v2.1.json',
      oldUrl: '../../Art/2026-08-05%20-%20Arena%20Blockout%20Package/A17-telemetry-v2.1.json',
      screenshot: 'Art/2026-08-05 - Implementation Session 2/measurement-repair-baseline-liveness.png',
    },
    staged: {
      query: '?blockout=1&v=telemetry-v2-2-auto-staged',
      expectedBlockout: true,
      output: 'A27-telemetry-v2.2-repaired-staged.json',
      supersedes: 'A25-telemetry-v2.1-staged-comparison.json',
      oldUrl: '../../Art/2026-08-05%20-%20Arena%20Blockout%20Package/A25-telemetry-v2.1-staged-comparison.json',
      screenshot: 'Art/2026-08-05 - Implementation Session 2/measurement-repair-staged-liveness.png',
    },
  };

  function setStatus(text) {
    statusEl.textContent = text;
  }

  async function post(path, payload) {
    const response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!response.ok) throw new Error(`${path} failed: ${response.status} ${await response.text()}`);
    return response.json();
  }

  async function progress(payload) {
    setStatus(payload.message || payload.state);
    await post('/__telemetry_progress__', payload);
  }

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  async function waitForGame() {
    const deadline = Date.now() + 20000;
    while (Date.now() < deadline) {
      const w = frame.contentWindow;
      if (w && w.Game && w.Round && w.Arena && w.Hiders && w.Seekers && w.ARENA_BUNDLE) {
        await sleep(500);
        return w;
      }
      await sleep(50);
    }
    throw new Error('real game runtime did not become ready within 20 seconds');
  }

  function attachErrorCapture(w) {
    const originalError = w.console.error.bind(w.console);
    w.console.error = function (...args) {
      consoleErrors.push(args.map(String).join(' '));
      originalError(...args);
    };
    w.addEventListener('error', (event) => consoleErrors.push(`PAGEERR: ${event.message}`));
    w.addEventListener('unhandledrejection', (event) => consoleErrors.push(`UNHANDLED: ${String(event.reason)}`));
  }

  function installEventHooks(w) {
    w.__tel = { events: [] };
    if (!w.Tags.__wrappedPF) {
      const origFire = w.Tags.fire;
      w.Tags.fire = function (owner, angle) {
        w.__tel.events.push({ t: w.Round.elapsed, type: 'tag_attempt', owner: owner.isPlayer ? 'player' : (owner.name || 'seeker') });
        return origFire.call(this, owner, angle);
      };
      w.Tags.__wrappedPF = true;
    }
    if (!w.Seekers.__wrappedPF) {
      const origWrong = w.Seekers.wrongTag;
      w.Seekers.wrongTag = function (seeker) {
        w.__tel.events.push({ t: w.Round.elapsed, type: 'tag_miss' });
        return origWrong.call(this, seeker);
      };
      w.Seekers.__wrappedPF = true;
    }
    if (!w.Round.__wrappedPF) {
      const origFound = w.Round.onFound;
      w.Round.onFound = function (hider, seeker) {
        w.__tel.events.push({ t: w.Round.elapsed, type: hider === w.Player ? 'player_found' : 'hider_found', name: hider.isPlayer ? 'player' : hider.name });
        return origFound.call(this, hider, seeker);
      };
      w.Round.__wrappedPF = true;
    }
  }

  function seedRandom(w, seed) {
    let randomState = seed + 1;
    w.Math.random = () => {
      randomState = (randomState * 1664525 + 1013904223) >>> 0;
      return randomState / 4294967296;
    };
  }

  function runSeed(w, seed) {
    w.__tel.events = [];
    seedRandom(w, seed);
    w.Game.newRound();
    const initialHiders = 1 + w.Hiders.list.length;
    const T = w.Arena.T;
    const checkpointResults = {};
    let nextCheckpointIdx = 0;
    let nextTid = 1;

    function tidOf(object) {
      if (!object.__tidV22) object.__tidV22 = `r${seed}-${nextTid++}`;
      return object.__tidV22;
    }

    function goalDist(object) {
      if (!object.goal) return null;
      const centre = w.Arena.centre(object.goal.c, object.goal.r);
      return +Math.hypot(object.x - centre.x, object.y - centre.y).toFixed(1);
    }

    function allActorList() {
      const list = [];
      for (const hider of w.Hiders.list) {
        list.push({
          id: tidOf(hider), kind: 'hider', name: hider.name, x: hider.x, y: hider.y,
          state: hider.found ? 'found' : hider.state,
          goalDist: goalDist(hider),
          eligible: !hider.found && hider.state === 'travel',
        });
      }
      for (const seeker of w.Seekers.list) {
        list.push({
          id: tidOf(seeker), kind: 'seeker', name: seeker.name || 'seeker', x: seeker.x, y: seeker.y,
          state: seeker.state,
          goalDist: goalDist(seeker),
          eligible: seeker.state === 'patrol' || seeker.state === 'chase',
        });
      }
      return list;
    }

    const tracker = TelemetryTrackerV22.create({
      stuckWindowS: STUCK_WINDOW_S,
      stuckDistPx: STUCK_DIST_TILES * T,
    });

    let frameNo = 0;
    for (; frameNo < MAX_FRAMES; frameNo++) {
      if (w.Round.phase === 'over') break;
      w.Game.step(1 / 60);
      const t = w.Round.elapsed;
      if (nextCheckpointIdx < CHECKPOINTS.length && t >= CHECKPOINTS[nextCheckpointIdx]) {
        const checkpoint = CHECKPOINTS[nextCheckpointIdx];
        checkpointResults[checkpoint] = {
          hidersAlive: w.Hiders.alive().length + (w.Player.found ? 0 : 1),
          playerAlive: !w.Player.found,
          seekersActive: w.Seekers.active().length,
        };
        nextCheckpointIdx++;
      }
      const actors = allActorList();
      const allById = new Map(actors.map((actor) => [actor.id, actor]));
      tracker.update(actors.filter((actor) => actor.eligible), allById, t);
    }

    const finalActors = allActorList();
    tracker.finish(w.Round.elapsed, new Map(finalActors.map((actor) => [actor.id, actor])));
    while (nextCheckpointIdx < CHECKPOINTS.length) {
      checkpointResults[CHECKPOINTS[nextCheckpointIdx]] = null;
      nextCheckpointIdx++;
    }
    return {
      seed,
      frames: frameNo,
      endedNaturally: w.Round.phase === 'over',
      elapsed: w.Round.elapsed,
      result: w.Round.result,
      events: w.__tel.events,
      initialHiders,
      hidersAliveAtEnd: w.Hiders.alive().length + (w.Player.found ? 0 : 1),
      checkpoints: checkpointResults,
      episodes: tracker.episodes.map((episode) => ({ ...episode, seed })),
      trackerLifecycle: tracker.lifecycle,
    };
  }

  function summariseEpisodes(episodes) {
    const recovered = episodes.filter((episode) => episode.recovered);
    const unrecovered = episodes.filter((episode) => !episode.recovered);
    const byKind = {};
    const nextStates = {};
    for (const episode of episodes) byKind[episode.actor_kind] = (byKind[episode.actor_kind] || 0) + 1;
    for (const episode of recovered) {
      const state = episode.next_state_after_recovery || 'unknown';
      nextStates[state] = (nextStates[state] || 0) + 1;
    }
    const durations = episodes.map((episode) => episode.duration_s);
    const displacements = episodes.map((episode) => episode.net_displacement_px);
    const farther = episodes.filter((episode) => episode.dist_to_waypoint_start !== null && episode.dist_to_waypoint_end !== null && episode.dist_to_waypoint_end > episode.dist_to_waypoint_start);
    const complete = episodes.every((episode) => Array.isArray(episode.start_pos) && episode.start_pos.length === 2 && Array.isArray(episode.end_pos) && episode.end_pos.length === 2 && episode.end_state !== null);
    const sum = (values) => values.reduce((total, value) => total + value, 0);
    return {
      total_episodes: episodes.length,
      recovered: recovered.length,
      unrecovered: unrecovered.length,
      by_actor_kind: byKind,
      duration_s_min: durations.length ? +Math.min(...durations).toFixed(2) : 0,
      duration_s_max: durations.length ? +Math.max(...durations).toFixed(2) : 0,
      duration_s_mean: durations.length ? +(sum(durations) / durations.length).toFixed(2) : null,
      total_stalled_actor_seconds: +sum(durations).toFixed(2),
      next_state_after_recovery_distribution: nextStates,
      net_displacement_px_min: displacements.length ? +Math.min(...displacements).toFixed(2) : null,
      net_displacement_px_max: displacements.length ? +Math.max(...displacements).toFixed(2) : null,
      net_displacement_px_mean: displacements.length ? +(sum(displacements) / displacements.length).toFixed(2) : null,
      episodes_ending_farther_from_waypoint_than_start: farther.length,
      all_episodes_have_start_end_position_state: complete,
    };
  }

  function buildSummary(w, runs, episodes) {
    const firstFinds = [];
    const noFindSeeds = [];
    let tagAttempts = 0;
    let tagMisses = 0;
    const reasons = {};
    const findsPerRun = [];
    for (const run of runs) {
      const finds = run.events.filter((event) => event.type === 'hider_found' || event.type === 'player_found').map((event) => event.t);
      findsPerRun.push(finds.length);
      if (finds.length) firstFinds.push(Math.min(...finds) - HIDE_PHASE_S);
      else noFindSeeds.push(run.seed);
      tagAttempts += run.events.filter((event) => event.type === 'tag_attempt').length;
      tagMisses += run.events.filter((event) => event.type === 'tag_miss').length;
      const reason = run.result ? run.result.reason : 'DID-NOT-END';
      reasons[reason] = (reasons[reason] || 0) + 1;
    }
    const checkpointSummary = {};
    for (const checkpoint of CHECKPOINTS) {
      const values = runs.map((run) => run.checkpoints[String(checkpoint)]).filter((value) => value !== null && value !== undefined);
      checkpointSummary[String(checkpoint)] = {
        runs_reaching_checkpoint: values.length,
        runs_round_already_over: SEEDS - values.length,
        mean_hiders_alive: values.length ? +(values.reduce((sum, value) => sum + value.hidersAlive, 0) / values.length).toFixed(2) : null,
        player_alive_pct: values.length ? +(100 * values.filter((value) => value.playerAlive).length / values.length).toFixed(1) : null,
      };
    }
    const sum = (values) => values.reduce((total, value) => total + value, 0);
    return {
      time_to_first_find_since_seeker_release: {
        n_runs_with_find: firstFinds.length,
        n_runs_no_find: noFindSeeds.length,
        no_find_seeds: noFindSeeds,
        no_find_pct: +(100 * noFindSeeds.length / SEEDS).toFixed(1),
        min_s: firstFinds.length ? +Math.min(...firstFinds).toFixed(2) : null,
        max_s: firstFinds.length ? +Math.max(...firstFinds).toFixed(2) : null,
        mean_s: firstFinds.length ? +(sum(firstFinds) / firstFinds.length).toFixed(2) : null,
      },
      finds_per_run: {
        min: Math.min(...findsPerRun),
        max: Math.max(...findsPerRun),
        mean: +(sum(findsPerRun) / findsPerRun.length).toFixed(2),
      },
      tag_attempts: tagAttempts,
      tag_misses: tagMisses,
      tag_hit_rate_pct: tagAttempts ? +(100 * (tagAttempts - tagMisses) / tagAttempts).toFixed(1) : null,
      end_state_distribution: reasons,
      end_state_rates_pct: Object.fromEntries(Object.entries(reasons).map(([key, value]) => [key, +(100 * value / SEEDS).toFixed(1)])),
      checkpoints_30_60_90s: checkpointSummary,
      stuck_episodes: summariseEpisodes(episodes),
    };
  }

  function comparableRoundSummary(summary) {
    const keys = ['time_to_first_find_since_seeker_release', 'finds_per_run', 'tag_attempts', 'tag_misses', 'tag_hit_rate_pct', 'end_state_distribution', 'end_state_rates_pct', 'checkpoints_30_60_90s'];
    return Object.fromEntries(keys.map((key) => [key, summary[key]]));
  }

  function canonical(value) {
    if (Array.isArray(value)) return value.map(canonical);
    if (value && typeof value === 'object') return Object.fromEntries(Object.keys(value).sort().map((key) => [key, canonical(value[key])]));
    return value;
  }

  async function sha256Url(url) {
    const bytes = await (await fetch(url)).arrayBuffer();
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest)).map((byte) => byte.toString(16).padStart(2, '0')).join('');
  }

  async function saveCanvasLiveness(w, key) {
    const canvas = w.document.getElementById('game');
    if (!canvas || !canvas.width || !canvas.height) throw new Error('live game canvas unavailable');
    await post('/__telemetry_save__', { kind: 'screenshot', key, data_url: canvas.toDataURL('image/png') });
  }

  function replaySeed(w, seed, targetName) {
    seedRandom(w, seed);
    w.Game.newRound();
    const findTarget = () => w.Hiders.list.find((hider) => hider.name === targetName) || null;
    function snapshot(target) {
      if (!target) return { t: +w.Round.elapsed.toFixed(3), state: 'absent', eligible_for_stuck_measurement: false };
      let waypoint = null;
      let waypointDistance = null;
      if (target.goal) {
        waypoint = { c: target.goal.c, r: target.goal.r };
        const centre = w.Arena.centre(target.goal.c, target.goal.r);
        waypointDistance = +Math.hypot(target.x - centre.x, target.y - centre.y).toFixed(1);
      }
      return {
        t: +w.Round.elapsed.toFixed(3),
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
    let target = findTarget();
    if (!target) throw new Error(`target not found: ${targetName}`);
    const transitions = [snapshot(target)];
    let lastState = transitions[0].state;
    let lastEligible = transitions[0].eligible_for_stuck_measurement;
    let frameNo = 0;
    for (; frameNo < MAX_FRAMES; frameNo++) {
      if (w.Round.phase === 'over') break;
      w.Game.step(1 / 60);
      target = findTarget();
      const current = snapshot(target);
      if (current.state !== lastState || current.eligible_for_stuck_measurement !== lastEligible) {
        transitions.push(current);
        lastState = current.state;
        lastEligible = current.eligible_for_stuck_measurement;
      }
    }
    target = findTarget();
    const segments = transitions.map((start, index) => {
      const endT = index + 1 < transitions.length ? transitions[index + 1].t : +w.Round.elapsed.toFixed(3);
      return {
        state: start.state,
        eligible_for_stuck_measurement: start.eligible_for_stuck_measurement,
        start_t: start.t,
        end_t: endT,
        duration_s: +(endT - start.t).toFixed(3),
        start_pos: start.pos || null,
        start_waypoint: start.waypoint || null,
        start_waypoint_distance_px: start.waypoint_distance_px ?? null,
      };
    });
    return {
      seed,
      actor: targetName,
      frames: frameNo,
      elapsed: +w.Round.elapsed.toFixed(3),
      round_result: w.Round.result,
      transitions,
      segments,
      final_snapshot: snapshot(target),
    };
  }

  try {
    if (!configs[bundle]) throw new Error(`unknown bundle: ${bundle}`);
    const config = configs[bundle];
    await progress({ state: 'loading', task, bundle, message: `Loading ${bundle} game runtime…` });
    frame.src = `../index.html${config.query}`;
    const w = await waitForGame();
    attachErrorCapture(w);
    const banner = w.document.getElementById('banner');
    if (banner) banner.style.display = 'none';
    if (w.ARENA_BUNDLE.isBlockout !== config.expectedBlockout) throw new Error(`bundle identity mismatch: ${w.ARENA_BUNDLE.isBlockout}`);

    if (task === 'replay') {
      const targets = [[22, 'ZED'], [25, 'PIP']];
      const replays = [];
      for (const [seed, actor] of targets) {
        await progress({ state: 'replaying', task, bundle: 'staged', seed, actor, message: `Replaying seed ${seed} / ${actor}…` });
        replays.push(replaySeed(w, seed, actor));
        await sleep(0);
      }
      const payload = {
        work_date: '05/08/2026',
        purpose: 'Measurement-repair replay of the two staged actors previously labelled unrecovered.',
        bundle_check: { isBlockout: w.ARENA_BUNDLE.isBlockout, freeTiles: w.Arena.freeTiles.length },
        protocol: {
          seed_indices: targets.map(([seed]) => seed),
          lcg: 'state=(state*1664525+1013904223)>>>0; initial state=seed+1',
          maxFramesPerSeed: MAX_FRAMES,
          stepSeconds: 1 / 60,
          browser: 'User system Chrome attached through the Chrome Playwright control surface; direct channel launch was denied by the managed shell.',
        },
        console_errors: consoleErrors,
        replays,
      };
      await post('/__telemetry_save__', { kind: 'result', key: 'replay', data: payload });
      await progress({ state: 'complete', task, bundle: 'staged', message: 'Seed 22/25 replay complete and saved.' });
      return;
    }

    installEventHooks(w);
    const runs = [];
    const allEpisodes = [];
    const started = Date.now();
    for (let seed = 0; seed < SEEDS; seed++) {
      await progress({ state: 'running', task, bundle, seed, completed: seed, total: SEEDS, message: `${bundle}: running seed ${seed}/31…` });
      const run = runSeed(w, seed);
      runs.push(run);
      allEpisodes.push(...run.episodes);
      if (seed === 0) await saveCanvasLiveness(w, bundle);
      await sleep(0);
    }
    const summary = buildSummary(w, runs, allEpisodes);
    const oldPayload = await (await fetch(config.oldUrl)).json();
    const roundLevelMatches = JSON.stringify(canonical(comparableRoundSummary(summary))) === JSON.stringify(canonical(comparableRoundSummary(oldPayload.summary)));
    const payload = {
      work_date: '05/08/2026',
      instrument_version: 'telemetry v2.2 measurement repair',
      bundle,
      bundle_check: { isBlockout: w.ARENA_BUNDLE.isBlockout, freeTiles: w.Arena.freeTiles.length },
      supersedes_stuck_episode_measurement_in: config.supersedes,
      source_hashes_sha256: {
        shared_tracker: await sha256Url('telemetry_tracker_v2_2.js'),
        runner: await sha256Url('telemetry_v2_2_auto_runner.js'),
        superseded_dataset: await sha256Url(config.oldUrl),
      },
      protocol: {
        seeds: SEEDS,
        seed_indices: Array.from({ length: SEEDS }, (_, index) => index),
        lcg: 'state=(state*1664525+1013904223)>>>0; initial state=seed+1',
        maxFramesPerSeed: MAX_FRAMES,
        stepSeconds: 1 / 60,
        hidePhaseSeconds: HIDE_PHASE_S,
        stuckWindowSeconds: STUCK_WINDOW_S,
        stuckDistanceTiles: STUCK_DIST_TILES,
        browser: 'User system Chrome attached through the Chrome Playwright control surface; direct channel launch was denied by the managed shell.',
      },
      repair: [
        'Tracker is deleted whenever an actor leaves the eligible state, whether or not an episode is open.',
        'Re-entry creates a fresh measurement window.',
        'Window-start position/state/waypoint distance are stored separately from the live current position.',
        "Every episode close refreshes end position, end state and waypoint distance from the actor's current snapshot when available.",
      ],
      bulkConsoleErrors: consoleErrors,
      bulkWallTimeSeconds: +((Date.now() - started) / 1000).toFixed(1),
      liveness_screenshot: config.screenshot,
      round_level_crosscheck: {
        against: config.supersedes,
        matches_superseded_run_exactly: roundLevelMatches,
        meaning: roundLevelMatches ? 'Tracker-only repair did not change game behaviour or the independently collected round-level outcomes.' : 'Round-level outcomes differ; investigate before comparison.',
      },
      runs,
      summary,
      limitations: [
        'The batch drives no synthetic player input; it characterises the deterministic bot ecosystem, not human play.',
        'Same seed indices aid repeatability but are not paired causal observations once geometry changes and RNG-consuming behaviour diverges.',
        "The managed shell denied a fresh Playwright channel='chrome' process launch; this run used the connected user system Chrome through its Playwright control surface instead.",
        "Final pacing acceptance remains Tessa's physical-phone play in both roles.",
      ],
    };
    if (consoleErrors.length) throw new Error(`console errors: ${consoleErrors.slice(0, 3).join(' | ')}`);
    if (!summary.stuck_episodes.all_episodes_have_start_end_position_state) throw new Error('incomplete episode endpoint evidence');
    if (!roundLevelMatches) throw new Error('round-level crosscheck differs from superseded run');
    await post('/__telemetry_save__', { kind: 'result', key: bundle, data: payload });
    await progress({ state: 'complete', task, bundle, completed: SEEDS, total: SEEDS, message: `${bundle}: 32/32 complete and saved.` });
  } catch (error) {
    consoleErrors.push(`RUNNER: ${error.stack || error.message || String(error)}`);
    await progress({ state: 'failed', task, bundle, message: `FAILED: ${error.message || error}`, errors: consoleErrors.slice(0, 20) });
    setStatus(`FAILED: ${error.message || error}`);
  }
})();
