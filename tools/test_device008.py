"""Directive 008 independent device-truth spot checks."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _harness import game,Tally
EXPECTED_BARREL=(1282,315); ROI=(1175.72,410.90)
with game(width=844,height=390,mobile=True) as (pg,errs):
 t=Tally(); pg.evaluate("Game.skipHide();Game.pause();document.getElementById('banner').style.display='none'")
 t.check('V50 device stamp is live',pg.evaluate("document.querySelector('.stamp').innerText.includes('V50')"))
 t.check('decorative northern forest is not playable',pg.evaluate("Arena.freeTiles.every(t=>t.r>2) && Arena.isSolid(1,0) && Arena.isSolid(1,2)"))
 t.check('audited west opening cells are not coarse blockers',pg.evaluate("[22,23,24,25,26,27].every(c=>!Arena.isSolid(c,9)&&!Arena.isSolid(c,10))"))
 pg.evaluate("Game.pose({col:26.8422426,row:9.055744,moving:false});Game.resume()")
 box=pg.locator('#stage').bounding_box(); bx=box['x']+max(78,box['width']*.15); by=box['y']+box['height']-max(120,box['height']*.17); cdp=pg.context.new_cdp_session(pg)
 cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':bx,'y':by,'id':1}]}); cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':bx-60,'y':by,'id':1}]}); pg.wait_for_timeout(2100)
 west=pg.evaluate("({x:Player.x/Arena.T,blocked:!!Player.dbg?.blockedX})"); cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
 t.check('west route crosses visible opening without blocked X',west['x']<=22.5 and not west['blocked'])
 # Independent static source centre: the runtime must block at the audited
 # visible base, while the one-tile-shift negative control must not be treated
 # as the expected location.
 t.check('corrected visible barrel base is represented by a blocker',pg.evaluate("Arena.isSolidAt(1282*64/43,315*64/43,CFG.playerRadius*64)"))
 t.check('shifted-collider negative control fails at the audited base',pg.evaluate("(()=>{const x=1282*64/43,y=315*64/43,h=CFG.playerRadius*64;const before=Arena.collide(x-140,y,140,0,h).x;Arena.debugShiftProp('barrel-03',512,0);const after=Arena.collide(x-140,y,140,0,h).x;Arena.debugShiftProp('barrel-03',-512,0);return after>before+20})()"))
 t.check('restored collider blocks again',pg.evaluate("Arena.isSolidAt(1282*64/43,315*64/43,CFG.playerRadius*64)"))
 t.finish('device008',errs)
