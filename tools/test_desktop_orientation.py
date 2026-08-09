"""Independent orientation oracle: capability context outranks window shape."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game, Tally

with game(width=1300, height=1365) as (pg, errs):
    t=Tally(); info=pg.evaluate("(()=>{const s=document.getElementById('stage'),r=s.getBoundingClientRect();return {r:{x:r.x,y:r.y,w:r.width,h:r.height},css:getComputedStyle(s).transform,coarse:matchMedia('(pointer:coarse)').matches,hover:matchMedia('(hover:hover)').matches,rot:Input.debug().rotation,overflow:[document.documentElement.scrollWidth,document.documentElement.scrollHeight]}})()")
    ratio=25.23/13.40
    # V67 re-baseline: the CSS-rotation portrait mode was removed (rotate-device
    # prompt, BS-014 closure), so Input.debug() must carry NO rotation state at
    # all — a stronger contract than rotation===false.
    t.check('fine-pointer desktop does not rotate', info['coarse'] is False and info['hover'] is True and info['rot'] is None and info['css'].startswith('matrix(1, 0, 0, 1'))
    t.check('tall desktop stage is centred at audited landscape ratio', abs(info['r']['w']/info['r']['h']-ratio)<.01 and abs(info['r']['x'])<1 and abs(info['r']['y']-(1365-info['r']['h'])/2)<1)
    t.check('tall desktop has no document overflow', info['overflow']==[1300,1365])
    t.check(
        'desktop stage owns upright WASD controls',
        pg.evaluate(
            "(()=>{const h=document.getElementById('hint');"
            "return getComputedStyle(h).display!='none' && /WASD/i.test(h.textContent)"
            " && document.querySelector('.stamp').innerText.trim().length>0})()"
        ),
    )
    pg.evaluate("Game.pose({col:3,row:5,progress:0}); Game.resume()")
    x0 = pg.evaluate("Player.x")
    pg.keyboard.down("d"); pg.wait_for_timeout(350); pg.keyboard.up("d")
    t.check('desktop WASD input moves the live player', pg.evaluate("Player.x") - x0 > 30)
    t.finish('desktop orientation', errs)
