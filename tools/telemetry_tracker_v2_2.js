/*
 * Telemetry v2.2 measurement-repair tracker.
 *
 * This is instrumentation only. It is shared by the baseline and staged
 * runners and by the lifecycle falsifiability tests so the two measurement
 * paths cannot silently drift.
 *
 * Lifecycle rule: an actor has a tracker only while it is eligible for stuck
 * measurement. Leaving the eligible set closes any open episode with the
 * actor's current snapshot, then deletes the tracker even if no episode was
 * open. Re-entry therefore always starts a fresh measurement window.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.TelemetryTrackerV22 = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  function rounded(value, digits) {
    if (value === null || value === undefined || !Number.isFinite(value)) return null;
    return +value.toFixed(digits);
  }

  function positionOf(actor) {
    return [rounded(actor.x, 1), rounded(actor.y, 1)];
  }

  function create(options) {
    const stuckWindowS = options.stuckWindowS;
    const stuckDistPx = options.stuckDistPx;
    const episodes = [];
    const trackers = new Map();
    const lifecycle = {
      trackers_created: 0,
      trackers_deleted_on_eligibility_exit: 0,
      open_episodes_closed_on_eligibility_exit: 0,
    };

    function newTracker(actor, t) {
      lifecycle.trackers_created++;
      return {
        id: actor.id,
        kind: actor.kind,
        name: actor.name,
        x: actor.x,
        y: actor.y,
        goalDist: actor.goalDist,
        state: actor.state,
        windowStart: t,
        windowStartPos: [actor.x, actor.y],
        windowStartGoalDist: actor.goalDist,
        windowStartState: actor.state,
        windowDist: 0,
        episode: null,
      };
    }

    function resetWindow(tr, actor, t) {
      tr.windowStart = t;
      tr.windowStartPos = [actor.x, actor.y];
      tr.windowStartGoalDist = actor.goalDist;
      tr.windowStartState = actor.state;
      tr.windowDist = 0;
    }

    function endSnapshot(tr, actor, fallbackState) {
      if (actor) {
        return {
          x: actor.x,
          y: actor.y,
          state: actor.state,
          goalDist: actor.goalDist,
        };
      }
      return {
        x: tr.x,
        y: tr.y,
        state: fallbackState,
        goalDist: tr.goalDist,
      };
    }

    function closeEpisode(tr, endT, recovered, actor, endStateFallback, reason) {
      if (!tr.episode) return false;
      const end = endSnapshot(tr, actor, endStateFallback);
      const endPos = [rounded(end.x, 1), rounded(end.y, 1)];
      tr.episode.end_t = rounded(endT, 3);
      tr.episode.duration_s = rounded(tr.episode.end_t - tr.episode.start_t, 3);
      tr.episode.recovered = recovered;
      tr.episode.recovery_reason = reason;
      tr.episode.end_pos = endPos;
      tr.episode.end_state = end.state || endStateFallback || null;
      tr.episode.next_state_after_recovery = recovered ? tr.episode.end_state : null;
      tr.episode.dist_to_waypoint_end = rounded(end.goalDist, 1);
      tr.episode.net_displacement_px = rounded(
        Math.hypot(endPos[0] - tr.episode.start_pos[0], endPos[1] - tr.episode.start_pos[1]),
        2
      );
      episodes.push(tr.episode);
      tr.episode = null;
      return true;
    }

    function update(eligibleActors, allActorsById, t) {
      const seenIds = new Set();

      for (const actor of eligibleActors) {
        seenIds.add(actor.id);
        let tr = trackers.get(actor.id);
        if (!tr) {
          tr = newTracker(actor, t);
          trackers.set(actor.id, tr);
          continue;
        }

        tr.windowDist += Math.hypot(actor.x - tr.x, actor.y - tr.y);
        tr.x = actor.x;
        tr.y = actor.y;
        tr.goalDist = actor.goalDist;
        tr.state = actor.state;

        if (t - tr.windowStart >= stuckWindowS) {
          const stuckThisWindow = tr.windowDist < stuckDistPx;
          if (stuckThisWindow) {
            if (!tr.episode) {
              tr.episode = {
                actor_id: actor.id,
                actor_kind: actor.kind,
                actor_name: actor.name,
                start_t: rounded(tr.windowStart, 3),
                detected_t: rounded(t, 3),
                start_pos: [rounded(tr.windowStartPos[0], 1), rounded(tr.windowStartPos[1], 1)],
                start_state: tr.windowStartState,
                dist_to_waypoint_start: rounded(tr.windowStartGoalDist, 1),
                states_seen: [],
                windows: 0,
              };
            }
            if (tr.episode.states_seen.indexOf(actor.state) === -1) {
              tr.episode.states_seen.push(actor.state);
            }
            tr.episode.windows++;
          } else {
            closeEpisode(tr, t, true, actor, actor.state, 'movement-resumed');
          }
          resetWindow(tr, actor, t);
        }
      }

      for (const [id, tr] of Array.from(trackers.entries())) {
        if (seenIds.has(id)) continue;
        const actor = allActorsById.get(id) || null;
        if (closeEpisode(tr, t, true, actor, actor ? actor.state : 'vanished', 'eligibility-exit')) {
          lifecycle.open_episodes_closed_on_eligibility_exit++;
        }
        trackers.delete(id);
        lifecycle.trackers_deleted_on_eligibility_exit++;
      }
    }

    function finish(endT, allActorsById) {
      for (const [id, tr] of Array.from(trackers.entries())) {
        const actor = allActorsById.get(id) || null;
        closeEpisode(tr, endT, false, actor, actor ? actor.state : 'vanished', 'round-ended');
        trackers.delete(id);
      }
    }

    return {
      episodes,
      lifecycle,
      update,
      finish,
      trackerCount: function () { return trackers.size; },
    };
  }

  return { create };
});
