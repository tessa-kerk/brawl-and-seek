import json
import io
import numpy as np
from PIL import Image
from _harness import local_origin
from playwright.sync_api import sync_playwright

def run_once():
 with local_origin() as url, sync_playwright() as p:
  b=p.chromium.launch(channel='chrome',headless=True); pg=b.new_page(viewport={'width':1920,'height':1080}); errs=[]; pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None); pg.on('pageerror',lambda e: errs.append(str(e))); pg.goto(url+'?v=55-d028ag-oracle'); pg.wait_for_function("window.Game&&window.Arena&&Assets.get('world_plate')&&Assets.get('world_leaf_owner_atlas')"); pg.evaluate("Game.skipHide();STATE.view='maker';Game.refit();Game.pose({col:17,row:4,moving:false});Game.renderNow()")
  pg.evaluate("Game.pause();Game.pose({col:40,row:20,moving:false});Game.camera.x=0;Game.camera.y=0;Game.renderNow()")
  for _ in range(180):
   pg.evaluate('Game.renderNow()'); pg.wait_for_timeout(16)
   if pg.evaluate("!!(window.__D028AC_DEBUG && window.__D028AC_DEBUG.progress===0 && window.__D028AC_DEBUG.cachePresent===false && !(window.__BUSH_DRAW_TREATED||[]).length)"): break
  outside=np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))
  d=pg.evaluate("()=>({root:[Math.floor(Player.x/Arena.T),Math.floor(Player.y/Arena.T)],owners:window.__BUSH_DRAW_OWNERS||[],selected:window.__BUSH_DRAW_TREATED||[],alpha:window.__D028AC_DEBUG&&window.__D028AC_DEBUG.alpha,bush:(window.__BUSH_DRAW_TREATED||[]).map(([c,r])=>Arena.isBush(c,r)),errors:[]})")
  pg.evaluate("Game.pose({col:17,row:4,moving:false});Game.camera.x=0;Game.camera.y=0;Game.renderNow()")
  for _ in range(35):
   pg.evaluate('Game.renderNow()'); pg.wait_for_timeout(16)
  inside=np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))
  local_inside=inside[80:360,540:820].copy()
  d['selected']=pg.evaluate("window.__BUSH_DRAW_TREATED||[]")
  d.update(pg.evaluate("()=>({root:[Math.floor(Player.x/Arena.T),Math.floor(Player.y/Arena.T)],owners:window.__BUSH_DRAW_OWNERS||[],alpha:window.__D028AC_DEBUG&&window.__D028AC_DEBUG.alpha,bush:(window.__BUSH_DRAW_TREATED||[]).map(([c,r])=>Arena.isBush(c,r))})"))
  pg.evaluate("Game.pose({col:40,row:20,moving:false});Game.camera.x=0;Game.camera.y=0;Game.renderNow()")
  for _ in range(180):
   pg.evaluate('Game.renderNow()'); pg.wait_for_timeout(16)
   if pg.evaluate("!!(window.__D028AC_DEBUG && window.__D028AC_DEBUG.progress===0 && window.__D028AC_DEBUG.cachePresent===false && !(window.__BUSH_DRAW_TREATED||[]).length)"): break
  restored=np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB')); d['restore_delta']=float(np.mean(np.abs(restored.astype(float)-outside.astype(float)))); d['restore_local_equal']=bool(np.array_equal(restored[80:360,540:820],outside[80:360,540:820]))
  d['restored_debug']=pg.evaluate('window.__D028AC_DEBUG||null')
  d['inside_delta']=float(np.mean(np.abs(inside.astype(float)-outside.astype(float))))
  # Fixed-camera local crop: the comparison is limited to the audited bush,
  # not a different whole-frame/player position.
  d['local_delta']=float(np.mean(np.abs(inside[80:360,540:820].astype(float)-outside[80:360,540:820].astype(float))))
  assert d['local_delta']>.05 and d['restore_local_equal'], d
  # Negative control 1: a fresh active page with a blank owner atlas must
  # produce no selected foliage at the audited bush.
  pg.reload(); pg.wait_for_function("window.Game&&window.Arena&&Assets.get('world_leaf_owner_atlas')")
  pg.evaluate("Game.skipHide();STATE.view='maker';Game.refit();Game.pause();Game.pose({col:40,row:20,moving:false});Game.renderNow();const oldGet=Assets.get.bind(Assets);const blank=document.createElement('canvas');blank.width=2150;blank.height=1161;Assets.get=(k)=>k==='world_leaf_owner_atlas'?blank:oldGet(k);Game.pose({col:17,row:4,moving:false});Game.renderNow()")
  for _ in range(35): pg.evaluate('Game.renderNow()'); pg.wait_for_timeout(16)
  no_op=np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))
  # Negative control 2: a fresh fake single-cell owner atlas is still clipped
  # by the real bush-only alpha and must differ from the complete-leaf result.
  pg.reload(); pg.wait_for_function("window.Game&&window.Arena&&Assets.get('world_leaf_owner_atlas')")
  pg.evaluate("Game.skipHide();STATE.view='maker';Game.refit();Game.pause();Game.pose({col:40,row:20,moving:false});Game.renderNow();const oldGet=Assets.get.bind(Assets);const fake=document.createElement('canvas');fake.width=2150;fake.height=1161;const f=fake.getContext('2d');f.fillStyle='rgba(18,5,0,1)';f.fillRect(17*43,4*43,43,43);Assets.get=(k)=>k==='world_leaf_owner_atlas'?fake:oldGet(k);Game.pose({col:17,row:4,moving:false});Game.renderNow()")
  for _ in range(35): pg.evaluate('Game.renderNow()'); pg.wait_for_timeout(16)
  rect=np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))
  assert float(np.mean(np.abs(no_op[80:360,540:820].astype(float)-local_inside.astype(float))))>.02
  assert float(np.mean(np.abs(rect[80:360,540:820].astype(float)-local_inside.astype(float))))>.02
  assert float(np.mean(np.abs(rect[80:360,540:820].astype(float)-no_op[80:360,540:820].astype(float))))>.02
  # Results-state exit is tested after the controls on a clean active page.
  pg.reload(); pg.wait_for_function("window.Game&&window.Arena&&Assets.get('world_leaf_owner_atlas')")
  pg.evaluate("Game.skipHide();STATE.view='maker';Game.refit();Game.pause();Game.pose({col:17,row:4,moving:false});Game.renderNow()")
  for _ in range(35): pg.evaluate('Game.renderNow()'); pg.wait_for_timeout(16)
  live_debug=pg.evaluate('window.__D028AC_DEBUG||null')
  assert live_debug and live_debug.get('progress',0)==1 and live_debug.get('cachePresent') is True, live_debug
  pg.evaluate("Round.end('timeout');Game.renderNow()")
  for _ in range(60): pg.evaluate('Game.renderNow()'); pg.wait_for_timeout(16)
  result_debug=pg.evaluate('window.__D028AC_DEBUG||null')
  assert result_debug and result_debug.get('progress',0)==0 and result_debug.get('cachePresent') is False and not result_debug.get('selected'), result_debug
  # Real Play-again click: the first replay paint must not inherit the prior
  # round's selected-owner cache when the new player spawns elsewhere.
  pg.evaluate("document.getElementById('replay').click();Game.renderNow()")
  replay_debug=pg.evaluate('window.__D028AC_DEBUG||null')
  assert replay_debug and replay_debug.get('progress',0)==0 and replay_debug.get('cachePresent') is False and not replay_debug.get('selected'), replay_debug
  assert float(np.mean(np.abs(no_op[80:360,540:820].astype(float)-local_inside.astype(float))))>.02
  assert float(np.mean(np.abs(rect[80:360,540:820].astype(float)-local_inside.astype(float))))>.02
  b.close()
 if errs: raise AssertionError('console/page errors: '+str(errs))
 sel=d['selected']; assert 0<len(sel)<=5, sel
 assert len({(c,r) for c,r in sel})==len(sel)
 assert all(d['bush']), d
 assert d['owners'] and d['root']==d['owners'][0], d
 assert abs(float(d['alpha'])-.58)<.01, d
 assert d['inside_delta']>.05 and d['restore_local_equal'], d
 seen={tuple(sel[0])}; changed=True
 while changed:
  changed=False
  for c,r in sel:
   if (c,r) in seen: continue
   if any((c+dc,r+dr) in seen for dc,dr in ((1,0),(-1,0),(0,1),(0,-1))): seen.add((c,r)); changed=True
 assert len(seen)==len(sel), sel
 # Deliberate negative controls: old 3x3, radial and player-only models are
 # structurally different from the accepted connected selection.
 assert len(sel)!=9
 assert len(sel)>1
 assert {tuple(v) for v in sel} != {(c,r) for c in range(16,19) for r in range(3,6)}
 return d

if __name__=='__main__':
 out=[]
 for i in range(5): out.append(run_once()); print(f'run {i+1}/5: PASS selected<=5 independent root/polyomino checks')
 print(json.dumps(out[-1],indent=2))
