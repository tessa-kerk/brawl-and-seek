"""Independent fresh-load -> result UI -> Play-again camera gate."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game, Tally

t=Tally()
for width,height,mobile in [(1020,765,False),(844,390,True)]:
    with game(width=width,height=height,mobile=mobile) as (pg, errs):
        pg.evaluate("Game.skipHide(); document.getElementById('banner').style.display='none'; Game.resume()")
        pg.wait_for_timeout(120)
        fresh=pg.evaluate("({scale:Game.scale,off:[Game.off.x,Game.off.y],view:STATE.view})")
        pg.evaluate("Round.end('timeout'); Game.renderNow(); window.__replayFirst=null; window.__captureArmed=false; document.getElementById('replay').addEventListener('click',()=>window.__captureArmed=true,{once:true}); const old=window.requestAnimationFrame; window.requestAnimationFrame=(cb)=>old(ts=>{cb(ts); if(window.__captureArmed&&!window.__replayFirst) window.__replayFirst={scale:Game.scale,off:[Game.off.x,Game.off.y],view:STATE.view};}); Game.resume()")
        pg.locator('#replay').click(); pg.wait_for_timeout(250)
        replay=pg.evaluate("window.__replayFirst")
        print('phase_after_click=',pg.evaluate("Round.phase"))
        print(width,height,'fresh=',fresh,'replay=',replay)
        print(f'{width}x{height} fresh={fresh} replay_first={replay}')
        t.check(f'{width}x{height} Play-again restores gameplay view', replay['view']==fresh['view'])
        t.check(f'{width}x{height} Play-again restores scale', abs(replay['scale']-fresh['scale'])<1e-9)
        t.check(f'{width}x{height} Play-again restores camera offsets', max(abs(a-b) for a,b in zip(replay['off'],fresh['off']))<1e-6)
        if errs: print('console errors:',errs)
t.finish('directive022 replay camera')
