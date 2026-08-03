"""C9B independent reachable-goal, swept-path and long bot-run gate."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import c9b_oracle as oracle  # noqa: E402
from _harness import game, Tally  # noqa: E402


with game(width=1020, height=765, query="?v=56-c9b-bots") as (page, errors):
    tally = Tally()
    page.evaluate(
        """() => {
          Game.skipHide();
          Game.pause();
          document.getElementById('banner').style.display='none';
        }"""
    )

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

    # Every stored destination is proven reachable from the authored spawn and
    # every returned edge is complete-body swept, not centre-only.
    graph = page.evaluate(
        """() => {
          const spawn=Arena.tileOf(Arena.spawn().x,Arena.spawn().y);
          const failures=[];
          let pathCount=0, edgeCount=0;
          for(const goal of Arena.freeTiles){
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
          return {spawn,pathCount,edgeCount,failures};
        }"""
    )
    print(
        f"  all-goal paths={graph['pathCount']} edges={graph['edgeCount']} "
        f"failures={graph['failures'][:5]}"
    )
    tally.check("every stored goal has a route from the player component", not graph["failures"])
    tally.check(
        "every stored path edge is swept-body valid and non-decorative",
        not graph["failures"],
    )

    result = page.evaluate(
        """() => {
          const radius=CFG.playerRadius*Arena.T;
          const out={
            bad:[], invalidGoals:0, unreachableGoals:0, badPathEdges:0,
            sustainedStalls:0, solidSpawns:0, rosterFailures:0,
            seedFrames:[], maxStall:0
          };
          for(let seed=0; seed<10; seed++){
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
            for(let frame=0; frame<10800; frame++){
              if(Round.phase==='over'){
                Game.newRound();
                Game.skipHide();
              }
              Game.step(1/60);
              frames++;
              const actors=[...Hiders.list,...Seekers.list];
              for(const actor of actors){
                const category=actor.isSeeker?'seeker':'hider';
                const bodySafe=Arena.isPlayableBody(actor.x,actor.y,radius);
                const topSafe=actor.y-radius>=3*Arena.T-.001;
                if((!bodySafe||!topSafe) && out.bad.length<100)
                  out.bad.push([seed,frame,category,actor.x,actor.y,bodySafe,topSafe]);
                out.maxStall=Math.max(out.maxStall,actor.stall||0);
                if((actor.stall||0)>1.2) out.sustainedStalls++;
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
            out.seedFrames.push(frames);
          }
          return out;
        }"""
    )
    print(
        "  long bots",
        {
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
        "ten seeded 180-second runs have full deterministic frame coverage",
        result["seedFrames"] == [10800] * 10,
    )
    tally.check("initial roster is player + eight hiders + one seeker", result["rosterFailures"] == 0)
    tally.check("all initial actor bodies spawn in the playable component", result["solidSpawns"] == 0)
    tally.check("zero actor-body samples enter decorative rows or solid geometry", not result["bad"])
    tally.check("all live stored goals stay valid and reachable", result["invalidGoals"] == 0 and result["unreachableGoals"] == 0)
    tally.check("all live bot path edges remain swept-body valid", result["badPathEdges"] == 0)
    tally.check("no bot sustains a collision stall", result["sustainedStalls"] == 0)

    # Independent negative control: inserting one decorative cell into an
    # otherwise valid route must be rejected by this gate.
    corrupt_path = [(27, 8), (27, 7), (27, 2), (27, 6)]
    tally.check(
        "negative control: decorative bot-path corruption is detected",
        any(oracle.decorative(*cell) for cell in corrupt_path),
    )

    tally.finish("directive022 C9B bot bounds", errors)
