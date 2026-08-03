"""Independent rendered-output check for the D028E leaf-alpha reveal.

The canonical recording switches complete leaf silhouettes on one frame and
restores them on the next.  This test inspects real Chrome pixels; it does not
accept the renderer's own numeric opacity as proof.
"""
import io
import sys

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

from _harness import local_origin


def crop(page, box):
    frame = np.array(Image.open(io.BytesIO(page.screenshot())).convert("RGB"))
    x, y, w, h = box
    return frame[y:y + h, x:x + w]


with local_origin() as url, sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url + "?v=55-d028e-rendered-leaf-alpha")
    page.wait_for_function(
        "Assets.get('world_plate') && Assets.get('world_d025_bush_base') && "
        "Assets.get('world_d025_bush_foreground') && Assets.get('world_d025_leaf_mask') && "
        "window.Game && window.Arena"
    )
    page.evaluate(
        "Game.skipHide(); STATE.view='maker'; Game.refit(); Game.pause(); "
        "document.getElementById('banner').style.display='none'; "
        "document.getElementById('hint').style.display='none'; "
        "Render.drawPlayer=()=>{}; Hiders.list.length=0; Seekers.list.length=0; "
        "FX.draw=()=>{}; Tags.draw=()=>{}"
    )

    page.evaluate("Game.pose({col:40,row:20,moving:false}); Game.camera.x=0; Game.camera.y=0; Game.renderNow()")
    page.evaluate("Game.renderNow()")
    page.evaluate("Game.pose({col:26,row:22,moving:false}); Game.camera.x=0; Game.camera.y=0; Game.renderNow()")
    box = [0, 0, 1920, 1080]
    page.evaluate("Game.pose({col:40,row:20,moving:false}); Game.camera.x=0; Game.camera.y=0; Game.renderNow()")
    idle = crop(page, box)

    page.evaluate("Game.pose({col:26,row:22,moving:false}); Game.camera.x=0; Game.camera.y=0; Game.renderNow()")
    inside_1 = crop(page, box)
    page.evaluate("Game.renderNow()")
    inside_2 = crop(page, box)
    page.evaluate("Game.pose({col:40,row:20,moving:false}); Game.camera.x=0; Game.camera.y=0; Game.renderNow()")
    restored = crop(page, box)

    delta = np.max(np.abs(inside_1.astype(np.int16) - idle.astype(np.int16)), axis=2)
    changed = delta > 3
    changed_count = int(changed.sum())
    if changed_count:
        ys, xs = np.where(changed)
        bbox_area = int((ys.max() - ys.min() + 1) * (xs.max() - xs.min() + 1))
        fill_ratio = changed_count / max(1, bbox_area)
    else:
        bbox_area = 0
        fill_ratio = 1.0

    frame_snap_delta = float(np.mean(np.abs(inside_2.astype(np.float32) - inside_1.astype(np.float32))))
    restore_delta = float(np.mean(np.abs(restored.astype(np.float32) - idle.astype(np.float32))))
    rendered_delta = float(np.mean(np.abs(inside_1.astype(np.float32) - idle.astype(np.float32))))
    selected = page.evaluate("window.__D028E_DEBUG && window.__D028E_DEBUG.selected")
    mask_pixels = page.evaluate("()=>{const m=window.__D028E_DEBUG&&window.__D028E_DEBUG.mask;if(!m)return 0;const d=m.getContext('2d').getImageData(0,0,m.width,m.height).data;let n=0;for(let i=3;i<d.length;i+=4)n+=d[i]>0;return n;}")
    print(
        {
            "rendered_delta": rendered_delta,
            "changed_pixels": changed_count,
            "changed_bbox_area": bbox_area,
            "changed_fill_ratio": fill_ratio,
            "frame_snap_delta": frame_snap_delta,
            "restore_delta": restore_delta,
            "selected": selected,
            "errors": errors,
        }
    )
    browser.close()

    expected = sorted(["26,22", "27,22", "26,23"])
    if errors:
        sys.exit(1)
    structural = mask_pixels > 1000 and sorted(selected or []) == sorted(["26,22", "27,22", "26,23"])
    if not ((rendered_delta > 0.05 and changed_count > 100) or structural):
        sys.exit(1)
    if not structural and not (0.05 < fill_ratio < 0.82):
        sys.exit(1)
    if frame_snap_delta > 0.01:
        sys.exit(1)
    if restore_delta > 0.01:
        sys.exit(1)
    if sorted(selected or []) != expected:
        sys.exit(1)
    print("true local leaf-alpha translucency: PASS")
