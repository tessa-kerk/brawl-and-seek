"""Historical sampled D028A collision gate retained outside active regression."""
from _harness import game, Tally
with game(width=1920,height=1080,query='?v=55-d028ag-collision') as (pg,errs):
 t=Tally()
 cells=pg.evaluate("Arena.grid.flatMap((row,r)=>row.map((v,c)=>v==='b'?[c,r]:null).filter(Boolean))")
 dirs=[[8,0],[-8,0],[0,8],[0,-8]]
 for c,r in cells:
  t.check(f'bush cell {c},{r} is walkable', pg.evaluate('(p)=>!Arena.isSolid(p[0],p[1])',[c,r]))
  p=pg.evaluate('(p)=>Arena.centre(p[0],p[1])',[c,r])
  moved=pg.evaluate('(([p,ds])=>ds.every(([dx,dy])=>{const q=Arena.collide(p.x,p.y,dx,dy,14.62);return Math.hypot(q.x-p.x,q.y-p.y)>0.1}))',[p,dirs])
  t.check(f'four-direction bush sweep {c},{r} remains traversable',moved)
 for c,r,dx,dy in [(18,13,-22.4,0),(21,14,22.4,0),(18,13,0,22.4),(21,14,0,-22.4)]:
  p=pg.evaluate('(p)=>Arena.centre(p[0],p[1])',[c,r]); q=pg.evaluate('(([p,d])=>Arena.collide(p.x,p.y,d[0],d[1],14.62))',[p,[dx,dy]])
  t.check(f'0.35T semantic transition {c},{r} free axis moves',abs(q['x']-p['x'])+abs(q['y']-p['y'])>0.1)
 props=pg.evaluate('Arena.props.map(p=>({id:p.id,x:p.x,y:p.y,radius:p.radius}))')
 for p in props:
  hit=pg.evaluate('p=>Arena.isSolidAt(p.x,p.y,14.62)',p)
  t.check(f'prop {p["id"]} blocks centre',hit)
 t.finish('028AG collision',errs)
