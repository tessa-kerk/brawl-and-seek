import sys
from playwright.sync_api import sync_playwright
from _harness import local_origin

with local_origin() as url, sync_playwright() as p:
    b=p.chromium.launch(channel='chrome', headless=True); pg=b.new_page(viewport={'width':1920,'height':1080}); errs=[]
    pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None); pg.on('pageerror',lambda e: errs.append(str(e)))
    pg.goto(url+'?v=55-d026-boundary'); pg.wait_for_function("Assets.get('world_plate')&&Assets.get('world_d025_bush_base')&&Assets.get('world_d025_bush_foreground')&&Assets.get('world_d025_leaf_mask')&&window.Game&&window.Arena")
    pg.evaluate("Game.skipHide();STATE.view='event';Game.refit();Game.pause();document.getElementById('banner').style.display='none';document.getElementById('hint').style.display='none';Game.pose({col:26,row:22,moving:false});Game.renderNow()")
    pg.wait_for_timeout(700); pg.evaluate("Game.renderNow()")
    out=pg.evaluate("()=>{const q=window.__D025_DEBUG; const m=q.mask.getContext('2d').getImageData(26*43,22*43,43,43).data; const g=q.ground.getContext('2d').getImageData(26*43,22*43,43,43).data; const l=q.layer.getContext('2d').getImageData(26*43,22*43,43,43).data; const vals=[]; for(let i=3;i<m.length;i+=4) if(m[i]) vals.push([g[i],l[i]]); return {levels:[...new Set(vals.map(v=>v.join(':')))].length, min:Math.min(...vals.map(v=>v[1])), max:Math.max(...vals.map(v=>v[1])), samples:vals.length, errors:[]};}")
    out['errors']=errs; print(out); b.close()
    if errs or out['samples']==0 or out['levels']<3 or out['min']>=out['max']: sys.exit(1)
