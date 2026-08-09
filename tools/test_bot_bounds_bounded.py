"""Bounded bot-bounds gate (Gate 0 item 4, 04-08-2026).

Same independent-oracle approach as `test_directive022_bot_bounds.py` (that
file is left untouched and stays out of the mechanics allowlist). Diagnostic
timing during Gate 0 build-out found why the original is unbounded and unfit
for a fast per-commit gate: `Arena.path()` (a full BFS per call) costs
~85-90ms EACH TIME it's called, independent of distance. The original calls
it once per free tile from spawn (812 calls -> ~71s alone) and then again for
every actor on every one of its 10 seeds x 10,800 frames -- render cost
(~2.8ms/frame) is comparatively trivial; the BFS calls are what make it slow.

This bounded sibling proves the same invariants (reachable-goal component,
swept-path validity from spawn, no actor leaving the playable component or a
outer-map bounds during live simulation, no sustained collision stall) inside a
fixed, small budget by SAMPLING every place the original calls `Arena.path()`
or `sweptPlayableEdge()`, while keeping the cheap per-frame checks
(`isPlayableBody`, outer-bounds/stall) at a tight sample rate:

  - max 3 seeds (not 10), ~1200 simulated frames/seed (not 10,800) -- cheap,
    ~2.8ms/frame per the diagnostic, so this alone is only ~10s of the budget
  - spawn->goal reachability sampled at every GOAL_SAMPLE_STRIDE-th free tile
    (~41 of 812 tiles, not all 812) instead of the full graph
  - the expensive BFS-based live checks (unreachable goal, path-edge sweep)
    sampled at every BFS_SAMPLE_STRIDE-th frame (not every frame); the cheap per-actor
    body/stall checks stay at a tighter CHEAP_SAMPLE_STRIDE
  - the caller (tools/run_mechanics.py) also wraps this file in a hard 120s
    wall-clock subprocess timeout

Oracle source is the accepted promoted-blockout, zero-prop grid+mask authority
(A20) with staged-mask hashes from `game/assets/world/blockout`.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import blockout_oracle as oracle  # noqa: E402
from _harness import game, Tally  # noqa: E402


SEEDS = 3
FRAMES_PER_SEED = 1200  # ~20 simulated seconds at 60fps
GOAL_SAMPLE_STRIDE = 20  # ~41 of 812 free tiles get a spawn->goal BFS check
CHEAP_SAMPLE_STRIDE = 5  # isPlayableBody/top-row/stall checked every 5th frame
BFS_SAMPLE_STRIDE = 150  # unreachableGoal/path-edge BFS checked every 150th frame


with game(width=1020, height=765, query="?v=56-c9b-bots-bounded") as (page, errors):
    tally = Tally()
    page.evaluate(
        """() => {
          Game.skipHide();
          Game.pause();
          document.getElementById('banner').style.display='none';
        }"""
    )

    # Source: A20 zero-prop reachable component over the promoted blockout authority.
    independent_component = oracle.reachable_component((27, 8))
    runtime_free = {
        tuple(cell)
        for cell in page.evaluate("Arena.freeTiles.map(({c,r})=>[c,r])")
    }
    missing = sorted(independent_component - runtime_free)
    extra = sorted(runtime_free - independent_component)
    print(
        f"  reachable component independent={len(independent_component)} "
        f"runtime={len(runtime_free)} missing={missing[:5]} extra={extra[:5]}"
    )
    # Source: A20 component size + blockout authoritative free tiles.
    tally.check(
        "AI destinations equal the independent player-reachable component",
        not missing and not extra,
    )
    # Source: A20 JSON authority declaration for promoted arena size.
    tally.check(
        "A20 blockout reachable component size is 1,162",
        len(independent_component) == oracle.A20_REACHABLE_CELLS,
    )
    # Source: promoted boundary policy + complete-body authority:
    # no row-0 decorative exclusion, solid geometry is authoritative.
    tally.check(
        "AI destination tiles are within outer bounds and walkable per blockout authority",
        all(oracle.body_playable(*oracle.centre(*cell)) for cell in runtime_free),
    )

    # Sampled spawn->goal reachability + swept-edge check (every
    # GOAL_SAMPLE_STRIDE-th free tile, not all cells -- see module docstring for
    # why: Arena.path() is a ~85-90ms BFS per call regardless of distance).
    graph = page.evaluate(
        """([stride]) => {
          const spawn=Arena.tileOf(Arena.spawn().x,Arena.spawn().y);
          const failures=[];
          const goals=Arena.freeTiles;
          for(let i=0;i<goals.length;i+=stride){
            const goal=goals[i];
            const route=Arena.path(spawn.c,spawn.r,goal.c,goal.r);
            if(route===null){failures.push(['island',goal.c,goal.r]);continue;}
            failures.push(['route',goal.c,goal.r,route]);
          }
          return {spawn,totalGoals:goals.length,failures:failures};
        }""",
        [GOAL_SAMPLE_STRIDE],
    )
    islands = []
    path_failures = []
    sampled_routes = 0
    for sample in graph["failures"]:
        if not isinstance(sample, list) or not sample:
            path_failures.append(["malformed_path_record", sample])
            continue
        kind = sample[0]
        if kind == "island":
            islands.append((sample[1], sample[2]))
            continue
        if kind != "route" or len(sample) < 4:
            path_failures.append(["malformed_route_record", sample])
            continue

        goal_c, goal_r, route = sample[1], sample[2], sample[3]
        if not isinstance(route, list):
            path_failures.append(["route_not_list", goal_c, goal_r, type(route).__name__])
            continue

        sampled_routes += 1
        prev = graph["spawn"]
        for step in route:
            if isinstance(step, dict):
                col = step.get("c")
                row = step.get("r")
            elif isinstance(step, (list, tuple)) and len(step) >= 2:
                col, row = step[0], step[1]
            else:
                path_failures.append(["malformed_route_step", goal_c, goal_r, step])
                break
            if (col, row) not in independent_component:
                path_failures.append(["off_component", goal_c, goal_r, col, row])
                break
            if not oracle.edge_open(prev["c"], prev["r"], col, row):
                path_failures.append(["unswept", prev["c"], prev["r"], col, row])
                break
            prev = {"c": col, "r": row}

    print(
        f"  sampled goal paths={sampled_routes + len(islands)}/"
        f"{graph['totalGoals'] / GOAL_SAMPLE_STRIDE:.0f} free-tile samples "
        f"failures={graph['failures'][:5]}"
    )
    # Source: A20 pathing graph and edge authority over the sampled spawn->goal routes.
    tally.check("every sampled goal has a route from the player component", not islands)
    # Source: A20 complete-body swept edge oracle on each sampled path step.
    tally.check(
        "every sampled path edge is independent-swept open under promoted authority",
        not path_failures,
    )
    # Source: independent routing records from the sampled Arena.path() output.
    tally.check(
        "every sampled goal in set has a returned route",
        sampled_routes == len([sample for sample in graph["failures"] if isinstance(sample, list) and sample and sample[0] == "route"]),
    )

    # Bounded live-simulation gate: SEEDS seeds x FRAMES_PER_SEED frames.
    # Cheap per-actor checks (isPlayableBody/top-row/stall) sample every
    # CHEAP_SAMPLE_STRIDE-th frame; the expensive BFS-based checks
    # (unreachable goal, path-edge sweep) sample every BFS_SAMPLE_STRIDE-th
    # frame only. All inside one page.evaluate() call (plain JS loop, no
    # per-frame Python round-trip).
    result = page.evaluate(
        """([seeds, framesPerSeed, cheapStride, bfsStride]) => {
          const radius=CFG.playerRadius*Arena.T;
          const out={
            bad:[], invalidGoals:0, unreachableGoals:0, badPathEdges:0,
            sustainedStalls:0, solidSpawns:0, rosterFailures:0,
            seedFrames:[], maxStall:0, cheapSamples:0, bfsSamples:0
          };
          for(let seed=0; seed<seeds; seed++){
            let randomState=seed+1;
            Math.random=()=>{
              randomState=(randomState*1664525+1013904223)>>>0;
              return randomState/4294967296;
            };
            Game.newRound();
            Game.skipHide();
            const initialRoster=1+Hiders.list.length+Seekers.list.length;
            if(initialRoster!==10) out.rosterFailures++;
            const initial=[Player,...Hiders.list,...Seekers.list];
            for(const actor of initial)
              if(!Arena.isPlayableBody(actor.x,actor.y,radius)) out.solidSpawns++;

            let frames=0;
            for(let frame=0; frame<framesPerSeed; frame++){
              if(Round.phase==='over'){
                Game.newRound();
                Game.skipHide();
              }
              Game.step(1/60);
              frames++;
              if(frame % cheapStride === 0){
                out.cheapSamples++;
                const actors=[...Hiders.list,...Seekers.list];
                for(const actor of actors){
                  const category=actor.isSeeker?'seeker':'hider';
                  const bodySafe=Arena.isPlayableBody(actor.x,actor.y,radius);
                  const inWorld = actor.x-radius >= 0.5 && actor.y-radius >= 0.5 &&
                    actor.x+radius <= Arena.W - 0.5 && actor.y+radius <= Arena.H - 0.5;
                  if((!bodySafe || !inWorld) && out.bad.length<100)
                    out.bad.push([seed,frame,category,actor.x,actor.y,bodySafe,inWorld]);
                  out.maxStall=Math.max(out.maxStall,actor.stall||0);
                  if((actor.stall||0)>1.2) out.sustainedStalls++;
                }
              }
              if(frame % bfsStride === 0){
                out.bfsSamples++;
                const actors=[...Hiders.list,...Seekers.list];
                for(const actor of actors){
                  if(actor.goal){
                    if(Arena.tileBlocked(actor.goal.c,actor.goal.r)) out.invalidGoals++;
                    const from=Arena.tileOf(actor.x,actor.y);
                    if(!Arena.path(from.c,from.r,actor.goal.c,actor.goal.r))
                      out.unreachableGoals++;
                  }
                  if(actor.path){
                    let previous=Arena.tileOf(actor.x,actor.y);
                    for(let index=actor.wp||0; index<actor.path.length; index++){
                      const cell=actor.path[index];
                      const a=Arena.centre(previous.c,previous.r);
                      const b=Arena.centre(cell.c,cell.r);
                      if(!Arena.sweptPlayableEdge(a.x,a.y,b.x,b.y,radius)){
                        out.badPathEdges++;
                        break;
                      }
                      previous=cell;
                    }
                  }
                }
              }
            }
            out.seedFrames.push(frames);
          }
          return out;
        }""",
        [SEEDS, FRAMES_PER_SEED, CHEAP_SAMPLE_STRIDE, BFS_SAMPLE_STRIDE],
    )
    print(
        "  bounded bots",
        {
            "seeds": SEEDS,
            "framesPerSeed": FRAMES_PER_SEED,
            "cheapSamples": result["cheapSamples"],
            "bfsSamples": result["bfsSamples"],
            "bad": result["bad"][:3],
            "invalidGoals": result["invalidGoals"],
            "unreachableGoals": result["unreachableGoals"],
            "badPathEdges": result["badPathEdges"],
            "sustainedStalls": result["sustainedStalls"],
            "maxStall": result["maxStall"],
            "solidSpawns": result["solidSpawns"],
            "rosterFailures": result["rosterFailures"],
        },
    )
    # Source: seeded runtime control loop, independent of runtime mask authority.
    tally.check(
        f"{SEEDS} seeded {FRAMES_PER_SEED}-frame bounded runs have full frame coverage",
        result["seedFrames"] == [FRAMES_PER_SEED] * SEEDS,
    )
    tally.check("initial roster is player + eight hiders + one seeker", result["rosterFailures"] == 0)
    tally.check("all initial actor bodies spawn in the playable component", result["solidSpawns"] == 0)
    # Source: blockout oracle (A20 + promoted boundary policy, no decorative rows).
    tally.check("zero sampled actor-body samples leave outer bounds or enter solid geometry", not result["bad"])
    # Source: independent goal/path checks in the sampled live simulation stream.
    tally.check("all sampled live stored goals stay valid and reachable", result["invalidGoals"] == 0 and result["unreachableGoals"] == 0)
    # Source: independent blockout edge authority for sampled bot movement edges.
    tally.check("all sampled live bot path edges remain swept-body valid", result["badPathEdges"] == 0)
    tally.check("no bot sustains a collision stall", result["sustainedStalls"] == 0)

    # Independent negative control: known blocked wall tile must not be in reachable component.
    blocked = oracle.NEGATIVE_CONTROL_WALL_TILE
    tally.check(
        "negative control: blocked wall tile is outside reachable component",
        blocked not in independent_component,
    )

    tally.finish("bounded bot bounds (Gate 0)", errors)
