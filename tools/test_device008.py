"""Directive 008 independent device-truth spot checks."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _harness import game,Tally
EXPECTED_BARREL=(1282,315); ROI=(1175.72,410.90)
with game(width=844,height=390,mobile=True) as (pg,errs):
 t=Tally(); pg.evaluate("Game.skipHide();Game.pause();document.getElementById('banner').style.display='none'")
 t.check('V49 device stamp is live',pg.evaluate("document.querySelector('.stamp').innerText.includes('V49')"))
 t.check('supplied barrel ROI is a visible walkable approach',pg.evaluate("Arena.grid[9][27]==='.' && !Arena.isSolid(27,9)"))
 # Independent static source centre: the runtime must block at the audited
 # visible base, while the one-tile-shift negative control must not be treated
 # as the expected location.
 t.check('corrected visible barrel base is represented by a blocker',pg.evaluate("Arena.isSolidAt(1282*64/43,315*64/43,CFG.playerRadius*64)"))
 t.check('shifted-collider negative control fails at the audited base',pg.evaluate("(()=>{const x=1282*64/43,y=315*64/43,h=CFG.playerRadius*64;const before=Arena.collide(x-140,y,140,0,h).x;Arena.debugShiftProp('barrel-03',512,0);const after=Arena.collide(x-140,y,140,0,h).x;Arena.debugShiftProp('barrel-03',-512,0);return after>before+20})()"))
 t.check('restored collider blocks again',pg.evaluate("Arena.isSolidAt(1282*64/43,315*64/43,CFG.playerRadius*64)"))
 t.finish('device008',errs)
