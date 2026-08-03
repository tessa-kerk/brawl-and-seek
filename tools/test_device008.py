"""Directive 008 independent device-truth spot checks."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _harness import game,Tally
EXPECTED_BARREL=(1282,315); ROI=(1175.72,410.90)
with game(width=844,height=390,mobile=True) as (pg,errs):
 t=Tally(); pg.evaluate("Game.skipHide();Game.pause();document.getElementById('banner').style.display='none'")
 t.check('V57 device stamp is live',pg.evaluate("document.querySelector('.stamp').innerText.includes('V57')"))
 t.check('source-authority floor remains walkable',pg.evaluate("!Arena.isSolid(15,6) && !Arena.isSolid(18,8)"))
 t.check('source-authority wall contact remains solid',pg.evaluate("Arena.isSolid(2,0) && Arena.isSolid(32,11)"))
 pg.evaluate("Game.pose({col:18,row:4.5,moving:false});Game.resume()")
 box=pg.locator('#stage').bounding_box(); bx=box['x']+max(78,box['width']*.15); by=box['y']+box['height']-max(120,box['height']*.17); cdp=pg.context.new_cdp_session(pg)
 cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':bx,'y':by,'id':1}]}); cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':bx-60,'y':by,'id':1}]})
 # The heavier native leaf compositor changes wall-clock frame throughput but
 # not gameplay distance. Wait for the audited contact itself instead of a
 # fixed 2.1 seconds; the timeout is only a failure bound.
 pg.wait_for_function("Player.dbg && Player.dbg.blockedX",timeout=8000)
 west=pg.evaluate("({x:Player.x/Arena.T,blocked:!!Player.dbg?.blockedX})"); cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
 print('west_route=',west)
 t.check('west route crosses open segment and stops at source contact',west['x']<18.5 and west['blocked'])
 # Independent static source centre: the runtime must block at the audited
 # visible base, while the one-tile-shift negative control must not be treated
 # as the expected location.
 t.check('corrected visible barrel base is represented by a blocker',pg.evaluate("Arena.isSolidAt(1282*64/43,315*64/43,CFG.playerRadius*64)"))
 t.check('shifted-collider negative control fails at the audited base',pg.evaluate("(()=>{const x=1282*64/43,y=315*64/43,h=CFG.playerRadius*64;const before=Arena.collide(x-140,y,140,0,h).x;Arena.debugShiftProp('barrel-03',512,0);const after=Arena.collide(x-140,y,140,0,h).x;Arena.debugShiftProp('barrel-03',-512,0);return after>before+20})()"))
 t.check('restored collider blocks again',pg.evaluate("Arena.isSolidAt(1282*64/43,315*64/43,CFG.playerRadius*64)"))
 t.finish('device008',errs)
