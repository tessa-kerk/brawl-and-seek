"""PM pixel-locality diagnostic for Directive 021E/021F.

Uses the same system-Chrome harness and frozen maker-view geometry as the bush
oracle, then writes full-frame and crop diffs for direct OpenCV inspection.
"""
import base64
import json
from pathlib import Path

import cv2
import numpy as np

from _harness import game


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Art" / "2026-07-28 - Directive 021 Step 1 closure"
OUT.mkdir(parents=True, exist_ok=True)


def decode(data_url):
    raw = base64.b64decode(data_url.split(",", 1)[1])
    return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)


def diff_stats(a, b):
    d = cv2.absdiff(a, b)
    changed = np.any(d[:, :, :3] != 0, axis=2)
    ys, xs = np.where(changed)
    return {
        "changed_pixels": int(changed.sum()),
        "mean_abs": float(d[:, :, :3].mean()),
        "max_abs": int(d[:, :, :3].max()),
        "bbox": None if not len(xs) else [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
    }, d


with game(width=1300, height=800) as (page, errors):
    page.wait_for_function(
        "Assets.status().ready && Assets.get('world_plate') && Assets.get('world_mask_bush')"
    )
    page.evaluate(
        """()=>{
          STATE.view='maker'; STATE.reduceMotion=true; Game.refit(); Game.pause();
          document.getElementById('banner').style.display='none';
          Hiders.list.length=0; Seekers.list.length=0; Tags.list.length=0;
          FX.draw=()=>{}; Tags.draw=()=>{};
          window.__pmRealPlayer=Render.drawPlayer; Render.drawPlayer=()=>{};
          window.__pmRealTreatment=Arena.drawOccupiedBushTreatment;
          Arena.drawOccupiedBushTreatment=()=>{};
          Game.pose({col:40,row:20,moving:false});
          Game.renderNow(); Game.renderNow(); Game.renderNow();
          Game.pose({col:26,row:22,moving:false});
          Game.renderNow();
        }"""
    )
    state = page.evaluate(
        """()=>{
          const c=document.getElementById('game'),x=c.getContext('2d'),o=Game.off,s=Game.scale;
          const boxes=[[26,22],[27,22],[26,23],[27,23]].map(([cc,rr])=>[
            (cc*64)*s+o.x,(rr*64)*s+o.y,64*s,64*s
          ]);
          return {
            assets:Assets.status(), canvas:[c.width,c.height], scale:s, off:o, boxes,
            context:{alpha:x.globalAlpha, composite:x.globalCompositeOperation,
              smoothing:x.imageSmoothingEnabled, filter:x.filter}
          };
        }"""
    )
    grab = lambda: decode(
        page.evaluate("document.getElementById('game').toDataURL('image/png')")
    )

    off_frames = []
    for _ in range(6):
        page.evaluate("Game.renderNow()")
        off_frames.append(grab())

    page.evaluate(
        """()=>{
          Arena.drawOccupiedBushTreatment=window.__pmRealTreatment;
          Game.pose({col:26,row:22,moving:false});
          Game.renderNow();
        }"""
    )
    on_frames = []
    for _ in range(6):
        page.evaluate("Game.renderNow()")
        on_frames.append(grab())

    page.evaluate(
        """()=>{
          Arena.drawOccupiedBushTreatment=()=>{};
          Game.renderNow();
        }"""
    )
    restored = grab()

report = {"state": state, "console_errors": errors, "off_sequence": [], "on_sequence": [], "off_to_on": [], "restored": None}
for label, frames, target in [
    ("off", off_frames, report["off_sequence"]),
    ("on", on_frames, report["on_sequence"]),
]:
    cv2.imwrite(str(OUT / f"pm-d021f-{label}-0.png"), frames[0])
    for i in range(1, len(frames)):
        stats, diff = diff_stats(frames[0], frames[i])
        target.append({"frame": i, **stats})
        cv2.imwrite(str(OUT / f"pm-d021f-{label}-diff-{i}.png"), diff)

for i, frame in enumerate(on_frames):
    stats, diff = diff_stats(off_frames[-1], frame)
    report["off_to_on"].append({"frame": i, **stats})
    cv2.imwrite(str(OUT / f"pm-d021f-off-to-on-{i}.png"), diff)

report["restored"], restored_diff = diff_stats(off_frames[-1], restored)
cv2.imwrite(str(OUT / "pm-d021f-restored-diff.png"), restored_diff)

for bi, box in enumerate(state["boxes"]):
    x, y, w, h = [int(v) for v in box]
    a = off_frames[-1][y:y+h, x:x+w]
    b = on_frames[-1][y:y+h, x:x+w]
    stats, diff = diff_stats(a, b)
    report.setdefault("component_crops", []).append({"cell": [[26,22],[27,22],[26,23],[27,23]][bi], **stats})
    cv2.imwrite(str(OUT / f"pm-d021f-cell-{bi}-diff.png"), diff)

(OUT / "pm-d021f-pixel-diagnostic.json").write_text(
    json.dumps(report, indent=2), encoding="utf-8"
)
print(json.dumps(report, indent=2))

# Repeat the frozen oracle's state-mutating preamble before the component
# comparison. This distinguishes renderer locality from leaked test/runtime
# state created by the earlier body/shadow/zero-mask checks.
with game(width=1300, height=800) as (page, errors):
    page.wait_for_function(
        "Assets.status().ready && Assets.get('world_plate') && Assets.get('world_mask_bush')"
    )
    page.evaluate(
        """()=>{
          STATE.view='maker'; STATE.reduceMotion=true; Game.refit(); Game.pause();
          document.getElementById('banner').style.display='none';
          Game.pose({col:26,row:22,moving:false});
          for(let i=0;i<18;i++)Game.renderNow();
          Game.pose({col:26,row:22,moving:true,vx:90,vy:0});
          for(let i=0;i<18;i++)Game.renderNow();
          window.__realBushCells=Arena.bushCellsForBody;
          Game.pose({col:26,row:22,moving:false}); Game.renderNow();
          Arena.bushCellsForBody=()=>[]; Game.renderNow();
          Arena.bushCellsForBody=window.__realBushCells; Game.renderNow();
          for(let q=0;q<4;q++){
            Game.renderNow();
            Arena.bushCellsForBody=window.__realBushCells; Game.renderNow();
            Arena.bushCellsForBody=()=>[]; Game.renderNow();
          }
          window.__BUSH_TEST_NO_SHADOW=true;
          Arena.bushCellsForBody=window.__realBushCells; Game.renderNow();
          window.__BUSH_TEST_NO_SHADOW=false; Game.renderNow();
          window.__BUSH_TEST_ZERO_MASK={'26,22':true};
          Game.pose({col:26,row:22,moving:false}); Game.renderNow();
          window.__BUSH_TEST_ZERO_MASK=null; Game.renderNow();
          window.__BUSH_TEST_NO_SHADOW=false;
          Arena.bushCellsForBody=window.__realBushCells;
          Hiders.list.length=0; Seekers.list.length=0;
          FX.draw=()=>{}; Tags.draw=()=>{};
          window.__pm2RealPlayer=Render.drawPlayer; Render.drawPlayer=()=>{};
          window.__pm2BaselineBush=Arena.drawOccupiedBushTreatment;
          Arena.drawOccupiedBushTreatment=()=>{};
          Game.pose({col:26,row:22,moving:false}); Game.renderNow();
        }"""
    )
    grab2 = lambda: decode(
        page.evaluate("document.getElementById('game').toDataURL('image/png')")
    )
    page.evaluate(
        """()=>{
          const o=Game.off,s=Game.scale;
          window.__pm2Boxes=[[26,22],[27,22],[26,23],[27,23]].map(([c,r])=>[
            (c*64)*s+o.x,(r*64)*s+o.y,64*s,64*s
          ]);
          Arena.drawOccupiedBushTreatment=window.__pm2BaselineBush;
          Game.pose({col:26,row:22,moving:false}); Game.renderNow();
          for(let i=0;i<18;i++)Game.renderNow();
          Game.pose({col:26,row:22,moving:true,vx:90}); Game.renderNow();
          Game.pose({col:26,row:22,moving:false});
          for(let i=0;i<18;i++)Game.renderNow();
          Game.pose({col:40,row:20,moving:false});
          Game.renderNow(); Game.renderNow(); Game.renderNow();
          window.__pm2RealTreatment=Arena.drawOccupiedBushTreatment;
          Arena.drawOccupiedBushTreatment=()=>{};
          Game.pose({col:26,row:22,moving:false}); Game.renderNow();
        }"""
    )
    exact_off = grab2()
    exact_off_pixels = page.evaluate(
        """boxes=>boxes.map(b=>Array.from(
          document.getElementById('game').getContext('2d').getImageData(...b).data
        ))""",
        page.evaluate("window.__pm2Boxes"),
    )
    page.evaluate(
        """()=>{
          Arena.drawOccupiedBushTreatment=window.__pm2RealTreatment;
          Game.pose({col:26,row:22,moving:false});
        }"""
    )
    exact_on = []
    exact_on_pixels = []
    for _ in range(6):
        page.evaluate("Game.renderNow()")
        exact_on.append(grab2())
        exact_on_pixels.append(
            page.evaluate(
                """boxes=>boxes.map(b=>Array.from(
                  document.getElementById('game').getContext('2d').getImageData(...b).data
                ))""",
                page.evaluate("window.__pm2Boxes"),
            )
        )
    exact_boxes = page.evaluate("window.__pm2Boxes")

exact_report = {"console_errors": errors, "sequence": [], "component_crops": []}
exact_report["js_component_mean_abs"] = [
    [
        sum(abs(a-b) for a, b in zip(exact_off_pixels[i], frame[i]))
        / max(1, len(exact_off_pixels[i]))
        for i in range(4)
    ]
    for frame in exact_on_pixels
]
for i, frame in enumerate(exact_on):
    stats, diff = diff_stats(exact_off, frame)
    exact_report["sequence"].append({"frame": i, **stats})
    cv2.imwrite(str(OUT / f"pm-d021f-exact-off-to-on-{i}.png"), diff)
for bi, box in enumerate(exact_boxes):
    x, y, w, h = [int(v) for v in box]
    a = exact_off[y:y+h, x:x+w]
    b = exact_on[-1][y:y+h, x:x+w]
    stats, diff = diff_stats(a, b)
    exact_report["component_crops"].append(
        {"cell": [[26,22],[27,22],[26,23],[27,23]][bi], **stats}
    )
    cv2.imwrite(str(OUT / f"pm-d021f-exact-cell-{bi}-diff.png"), diff)
(OUT / "pm-d021f-exact-preamble-diagnostic.json").write_text(
    json.dumps(exact_report, indent=2), encoding="utf-8"
)
print(json.dumps(exact_report, indent=2))
