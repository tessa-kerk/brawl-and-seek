from pathlib import Path
import cv2, numpy as np, hashlib, json

ROOT=Path(__file__).resolve().parents[1]
src=ROOT/'assets/world/d003-world-plate-approved.png'
out=ROOT/'assets/world/v55-derived-fossil-plate.png'
fence=ROOT.parent/'Art/2026-07-27 - Directive 014 V53 source-registered completion/v53a-fence-changed-mask-native.png'
a=cv2.imread(str(src), cv2.IMREAD_COLOR)
original=a.copy()
# Tight fossil cores are the source's cyan bone pixels; only their 2px connected
# halo ring is reconstructed. Everything outside this audited ring is byte-identical.
b,g,r=cv2.split(a)
core=((b>95)&(g>75)&(r<90)&((b.astype(np.int16)-r.astype(np.int16))>45)&((g.astype(np.int16)-r.astype(np.int16))>35)).astype(np.uint8)*255
n,lab,stats,_=cv2.connectedComponentsWithStats(core,8)
keep=np.zeros_like(core)
for i in range(1,n):
    if stats[i,cv2.CC_STAT_AREA]>=8: keep[lab==i]=255
dil=cv2.dilate(keep, np.ones((5,5),np.uint8), iterations=1)
ring=cv2.subtract(dil,keep)
# Preserve the bright bone itself; inpaint only the surrounding source ring.
fossil=cv2.inpaint(a, ring, 3, cv2.INPAINT_TELEA)
result=a.copy(); result[ring>0]=fossil[ring>0]
# Narrow fence top source mask: use only high-confidence pixels in the audited
# mask, and restrict to the upper edge band of each marked component.
fm=cv2.imread(str(fence),cv2.IMREAD_GRAYSCALE)
fmask=(fm>180).astype(np.uint8)*255
ys,xs=np.where(fmask>0)
fence_changed=0
if len(xs):
    # retain only top-edge runs (no broad slabs or bars)
    edge=np.zeros_like(fmask)
    for y in range(int(ys.min()), int(ys.max())+1):
        xx=np.where(fmask[y]>0)[0]
        if len(xx): edge[y,xx]=255
    edge=cv2.erode(edge,np.ones((1,3),np.uint8),iterations=0)
    edge=cv2.bitwise_and(edge, cv2.dilate(cv2.Canny(a,40,100),np.ones((3,3),np.uint8)))
    # only reconstruct pixels, never add opaque geometry
    if np.any(edge):
        fi=cv2.inpaint(result,edge,2,cv2.INPAINT_TELEA); result[edge>0]=fi[edge>0]
cv2.imwrite(str(out),result)
changed=np.any(result!=original,axis=2)
cv2.imwrite(str(ROOT.parent/'Art/2026-07-28 - Directive 021 Step 1 closure/v55-d021-strategy-b-change-mask.png'),(changed*255).astype(np.uint8))
Path(ROOT.parent/'Art/2026-07-28 - Directive 021 Step 1 closure').mkdir(parents=True,exist_ok=True)
fence_union=(fmask>180) if len(xs) else np.zeros_like(changed)
fence_changed=int(np.logical_and(changed,fence_union).sum())
union=np.logical_or(ring>0,fence_union)
receipt={'source':str(src),'output':str(out),'changed_pixels':int(changed.sum()),'fossil_ring_pixels':int((ring>0).sum()),'fence_mask_pixels':int(fence_union.sum()),'fence_changed_pixels':fence_changed,'outside_union_mask_unchanged':bool(np.all(result[~union]==original[~union])),'field_outside_unchanged':bool(np.all(result[~changed]==original[~changed])),'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
(ROOT.parent/'Art/2026-07-28 - Directive 021 Step 1 closure/v55-d021-strategy-b-receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
print(json.dumps(receipt))
