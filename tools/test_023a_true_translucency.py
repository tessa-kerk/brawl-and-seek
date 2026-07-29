from pathlib import Path
import io, sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
from _harness import local_origin

def dist_floor(a):
    floor=np.array([72,49,78],dtype=np.float32)
    return np.linalg.norm(a.astype(np.float32)-floor,axis=2)

with local_origin() as url, sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True); pg=b.new_page(viewport={'width':1920,'height':1080})
    errors=[]; pg.on('console',lambda m: errors.append(m.text) if m.type=='error' else None); pg.on('pageerror',lambda e: errors.append(str(e)))
    pg.goto(url+'?v=55-d025-translucency'); pg.wait_for_function("Assets.get('world_plate')&&Assets.get('world_d025_bush_base')&&Assets.get('world_d025_bush_foreground')&&Assets.get('world_d025_leaf_mask')&&window.Game&&window.Arena")
    pg.wait_for_timeout(700); pg.evaluate("Game.skipHide(); STATE.view='maker'; Game.refit(); Game.pause(); Arena.drawCamoOverlay=()=>{}; document.getElementById('banner').style.display='none'; document.getElementById('hint').style.display='none'")
    pg.evaluate("Game.pose({col:26,row:22,moving:false}); window.__D025_DISABLE_ATOMIC=true; Game.renderNow(); Game.renderNow()")
    pose=pg.evaluate("Game.player()")
    x=max(0,int(pose['screenX']-90)); y=max(0,int(pose['screenY']-90)); box=(x,y,180,180)
    outside=np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))[box[1]:box[1]+box[3],box[0]:box[0]+box[2]]
    pg.evaluate("window.__D025_DISABLE_ATOMIC=false; Game.renderNow(); Game.renderNow()")
    inside=np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))[box[1]:box[1]+box[3],box[0]:box[0]+box[2]]
    # A true ground reveal moves bush pixels toward the independent floor colour.
    od=float(np.mean(dist_floor(outside))); id=float(np.mean(dist_floor(inside)))
    print(f'ground_distance_outside={od:.4f} ground_distance_inside={id:.4f} errors={errors}')
    if errors or not (id < od*0.995): sys.exit(1)
    print('true local leaf translucency: PASS')
