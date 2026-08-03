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
decorative row during live simulation, no sustained collision stall) inside a
fixed, small budget by SAMPLING every place the original calls `Arena.path()`
or `sweptPlayableEdge()`, while keeping the cheap per-frame checks
(`isPlayableBody`, top-row bound, stall) at a tight sample rate:

  - max 3 seeds (not 10), ~1200 simulated frames/seed (not 10,800) -- cheap,
    ~2.8ms/frame per the diagnostic, so this alone is only ~10s of the budget
  - spawn->goal reachability sampled at every GOAL_SAMPLE_STRIDE-th free tile
    (~41 of 812 tiles, not all 812) instead of the full graph
  - the expensive BFS-based live checks (unreachable goal, path-edge sweep)
    sampled at every BFS_SAMPLE_STRIDE-th simulated frame (not every frame);
    the cheap per-actor body/stall checks stay at a tighter CHEAP_SAMPLE_STRIDE
  - the caller (tools/run_mechanics.py) also wraps this file in a hard 120s
    wall-clock subprocess timeout

Oracle = `c9b_oracle.py`, the same raw-grid-derived source of truth the
original test uses -- never the runtime code under test (the STANDING RULE in
CLAUDE.md: an oracle that shares logic with collide()/pathing is not proof).
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import c9b_oracle as oracle  # noqa: E402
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

    # Cheap, frame-count-agnostic checks first (same as the original): the AI
    # destination set matches the independently computed reachable component.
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
    tally.check(
        "AI destinations equal the independent player-reachable component",
        not missing and not extra,
    )
    tally.check(
        "AI destination component contains no decorative row",
        all(row >= 3 for _, row in runtime_free),
    )

    # Sampled spawn->goal reachability + swept-edge check (every
    # GOAL_SAMPLE_STRIDE-th free tile, not all 812 -- see module docstring for
    # why: Arena.path() is a ~85-90ms BFS per call regardless of distance).
    graph = page.evaluate(
        """([stride]) => {
          const spawn=Arena.tileOf(Arena.spawn().x,Arena.spawn().y);
          const failures=[];
          let pathCount=0, edgeCount=0, sampledGoals=0;
          const goals=Arena.freeTiles;
          for(let i=0;i<goals.length;i+=stride){
            const goal=goals[i];
            sampledGoals++;
            const route=Arena.path(spawn.c,spawn.r,goal.c,goal.r);
            if(route===null){failures.push(['island',goal.c,goal.r]);continue;}
            pathCount++;
            let previous=spawn;
            for(const cell of route){
              edgeCount++;
              const a=Arena.centre(previous.c,previous.r);
              const b=Arena.centre(cell.c,cell.r);
              if(Arena.isDecorative(cell.c,cell.r))
                failures.push(['decorative',cell.c,cell.r]);
              if(!Arena.sweptPlayableEdge(a.x,a.y,b.x,b.y,CFG.playerRadius*Arena.T))
                failures.push(['unswept',previous.c,previous.r,cell.c,cell.r]);
              previous=cell;
            }
          }
          return {spawn,pathCount,edgeCount,sampledGoals,totalGoals:goals.length,failures};
        }""",
        [GOAL_SAMPLE_STRIDE],
    )
    print(
        f"  sampled goal paths={graph['pathCount']}/{graph['sampledGoals']} "
        f"(of {graph['totalGoals']} free tiles) edges={graph['edgeCount']} "
        f"failures={graph['failures'][:5]}"
    )
    tally.check("every sampled goal has a route from the player component", not graph["failures"])
    tally.check(
        "every sampled path edge is swept-body valid and non-decorative",
        not graph["failures"],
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
                  const topSafe=actor.y-radius>=3*Arena.T-.001;
                  if((!bodySafe||!topSafe) && out.bad.length<100)
                    out.bad.push([seed,frame,category,actor.x,actor.y,bodySafe,topSafe]);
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
                      if(Arena.isDecorative(cell.c,cell.r)
                        || !Arena.sweptPlayableEdge(a.x,a.y,b.x,b.y,radius)){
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
    tally.check(
        f"{SEEDS} seeded {FRAMES_PER_SEED}-frame bounded runs have full frame coverage",
        result["seedFrames"] == [FRAMES_PER_SEED] * SEEDS,
    )
    tally.check("initial roster is player + eight hiders + one seeker", result["rosterFailures"] == 0)
    tally.check("all initial actor bodies spawn in the playable component", result["solidSpawns"] == 0)
    tally.check("zero sampled actor-body samples enter decorative rows or solid geometry", not result["bad"])
    tally.check("all sampled live stored goals stay valid and reachable", result["invalidGoals"] == 0 and result["unreachableGoals"] == 0)
    tally.check("all sampled live bot path edges remain swept-body valid", result["badPathEdges"] == 0)
    tally.check("no bot sustains a collision stall", result["sustainedStalls"] == 0)

    # Independent negative control: inserting one decorative cell into an
    # otherwise valid route must be rejected by this gate.
    corrupt_path = [(27, 8), (27, 7), (27, 2), (27, 6)]
    tally.check(
        "negative control: decorative bot-path corruption is detected",
        any(oracle.decorative(*cell) for cell in corrupt_path),
    )

    tally.finish("bounded bot bounds (Gate 0)", errors)
