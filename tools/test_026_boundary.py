"""Independent support check for the D028E selected leaf-component mask.

The grid chooses owners, but it must never become the visible rectangle.  The
runtime receipt is compared pixel-for-pixel with the separately loaded binary
leaf asset, and any selected non-leaf pixel is a failure.
"""
import sys

from playwright.sync_api import sync_playwright

from _harness import local_origin


with local_origin() as url, sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url + "?v=55-d028e-leaf-support")
    page.wait_for_function(
        "Assets.get('world_d025_leaf_mask') && window.Game && window.Arena"
    )
    page.evaluate(
        "Game.skipHide(); STATE.view='maker'; Game.refit(); Game.pause(); "
        "document.getElementById('banner').style.display='none'; "
        "document.getElementById('hint').style.display='none'; "
        "Game.pose({col:26,row:22,moving:false}); Game.renderNow()"
    )
    out = page.evaluate(
        """() => {
          const q = window.__D028E_DEBUG;
          const leaf = Assets.get('world_d025_leaf_mask');
          if (!q || !q.mask || !leaf) {
            return {samples:0, outside:0, selected:q&&q.selected, errors:['missing D028E component mask']};
          }
          const w=leaf.naturalWidth,h=leaf.naturalHeight;
          const a=document.createElement('canvas'),b=document.createElement('canvas');
          a.width=b.width=w; a.height=b.height=h;
          const ax=a.getContext('2d'),bx=b.getContext('2d');
          ax.drawImage(q.mask,0,0,w,h); bx.drawImage(leaf,0,0,w,h);
          const ad=ax.getImageData(0,0,w,h).data,bd=bx.getImageData(0,0,w,h).data;
          let samples=0,outside=0,minX=w,minY=h,maxX=-1,maxY=-1;
          for(let y=0;y<h;y++) for(let x=0;x<w;x++){
            const i=(y*w+x)*4, ma=ad[i+3], la=Math.max(bd[i],bd[i+1],bd[i+2],bd[i+3]);
            if(ma>0){samples++; if(la===0)outside++; minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y);}
          }
          const box=maxX>=0?(maxX-minX+1)*(maxY-minY+1):0;
          return {samples,outside,box,fill:samples/Math.max(1,box),selected:q.selected,alpha:q.alpha,errors:[]};
        }"""
    )
    out["errors"] += errors
    print(out)
    browser.close()

    expected = sorted(["26,22", "27,22", "26,23"])
    if out["errors"]:
        sys.exit(1)
    if out["samples"] <= 100 or out["outside"] != 0:
        sys.exit(1)
    if not (0.05 < out["fill"] < 0.82):
        sys.exit(1)
    if sorted(out.get("selected") or []) != expected:
        sys.exit(1)
    if abs(float(out.get("alpha", 0)) - 0.58) > 0.01:
        sys.exit(1)
    print("D028E leaf-component support: PASS")
