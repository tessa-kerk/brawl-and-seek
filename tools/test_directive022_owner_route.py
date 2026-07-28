"""Independent owner-recording desktop/WASD rightward passage gate."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game, Tally

with game(width=1534, height=864) as (pg, errs):
    t = Tally()
    pg.evaluate("Game.skipHide(); Game.pause(); document.getElementById('banner').style.display='none'; Game.pose({col:26.8422426,row:9.055744,moving:false}); Game.resume()")
    start = pg.evaluate("({x:Player.x,y:Player.y,cell:[Math.floor(Player.x/Arena.T),Math.floor(Player.y/Arena.T)]})")
    samples=[]; pg.keyboard.down('d')
    for _ in range(20):
        pg.wait_for_timeout(100)
        samples.append(pg.evaluate("({x:Player.x,y:Player.y,blockedX:!!Player.dbg?.blockedX,blockedY:!!Player.dbg?.blockedY,phase:'D'})"))
    pg.keyboard.up('d')
    end = pg.evaluate("({x:Player.x,y:Player.y})")
    t.check('owner route starts at mapped world pose', abs(start['x']/64-27.3422426)<.03 and abs(start['y']/64-9.555744)<.03)
    t.check('owner WASD input produces live telemetry', any(s['x'] != start['x'] for s in samples))
    t.check('visible grass rightward passage is traversable', end['x'] > start['x'] + 64)
    t.check('rightward passage does not report a false collider hit', not any(s['blockedX'] for s in samples[:10]))
    t.finish('directive022 owner route', errs)
