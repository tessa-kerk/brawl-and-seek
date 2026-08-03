"""Historical outer-rectangle bot-bounds gate retained outside active regression."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game, Tally

with game(width=1020, height=765) as (pg, errs):
    t=Tally()
    pg.evaluate("Game.skipHide(); Game.pause(); document.getElementById('banner').style.display='none';")
    result=pg.evaluate("""(()=>{const W=Arena.W,H=Arena.H,r=CFG.playerRadius*Arena.T; const out={bad:[],invalidGoals:0,unreachable:0,solidSpawns:0,seedFrames:[],activeFrames:[]}; for(let seed=0;seed<10;seed++){let z=seed+1; Math.random=()=>{z=(z*1664525+1013904223)>>>0;return z/4294967296}; let frames=0,active=0; for(let n=0;n<10800;n++){if(!Round || Round.phase==='over'){Round.reset(); Seekers.reset(); Game.newRound(); Game.skipHide(); if(!Arena.safeActorPosition(Player.x,Player.y,r)) out.solidSpawns++; for(const s of Seekers.list) if(!Arena.safeActorPosition(s.x,s.y,r)) out.solidSpawns++;} Game.step(1/60); frames++; if(Round.phase!=='over') active++; const actors=[...Hiders.list,...Seekers.list]; if(!actors.length) out.bad.push(['empty',seed,n]); for(const a of actors){const label={x:a.x-a.r-20,y:a.y-a.r-70,w:2*a.r+40,h:2*a.r+80}; const boxBad=label.x<0||label.y<0||label.x+label.w>W||label.y+label.h>H; const solidBad=!Arena.safeActorPosition(a.x,a.y,r); if(boxBad||solidBad) out.bad.push([seed,n,a.x,a.y,boxBad,solidBad,a.isSeeker?'seeker':'hider']); if(a.targetPos){const p=Arena.path(Math.floor(a.x/Arena.T),Math.floor(a.y/Arena.T),Math.floor(a.targetPos.x/Arena.T),Math.floor(a.targetPos.y/Arena.T)); if(!p) out.unreachable++; if(Arena.isSolidAt(a.targetPos.x,a.targetPos.y,r)) out.invalidGoals++;}} } out.seedFrames.push(frames); out.activeFrames.push(active);} return {...out,free:Arena.freeTiles.length,hide:Arena.hideTiles.length,W,H};})()""")
    t.check('free and hide sets are non-empty', result['free']>0 and result['hide']>0)
    t.check('ten 180-second fixed-dt matches have full frame coverage', result['seedFrames']==[10800]*10)
    t.check('all ten runs remain active for the full simulated window', min(result['activeFrames'])>=10700)
    print('bot_bad_count=',len(result['bad']),'first=',result['bad'][:3])
    t.check('complete actor and label bounds stay safe', result['bad']==[])
    t.check('goals stay valid and reachable', result['invalidGoals']==0 and result['unreachable']==0 and result['solidSpawns']==0)
    t.check('perimeter is excluded from AI destination sets', all(0<x['c']<49 and 0<x['r']<26 for x in pg.evaluate('Arena.freeTiles.concat(Arena.hideTiles)')))
    t.finish('directive022 bot bounds', errs)
