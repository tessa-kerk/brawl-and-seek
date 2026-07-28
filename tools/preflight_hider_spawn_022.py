import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _harness import game

with game(width=1020, height=765) as (pg, errs):
    result = pg.evaluate("""(()=>{const r=CFG.playerRadius*Arena.T; const a=Arena.freeTiles.map(t=>{const c=Arena.centre(t.c,t.r);return {c:t.c,r:t.r,s:!!Arena.safeActorPosition(c.x,c.y,r)}});try{Round.reset();Game.pose({col:26,row:22,moving:false});const base=Arena.bushCellsForBody(Player.x,Player.y,Player.h);return {n:Hiders.list.length,a:Hiders.list.map(x=>({name:x.name,x:x.x,y:x.y,safe:!!Arena.safeActorPosition(x.x,x.y,r)})),safeTiles:a.filter(x=>x.s).length,total:a.length,player:{x:Player.x,y:Player.y,bush:base},grid:Arena.grid.slice(21,25).map(row=>row.slice(25,30))};}catch(e){return {error:String(e),safeTiles:a.filter(x=>x.s).length,total:a.length}}})()""")
    print(result)
    print('errors', errs)
