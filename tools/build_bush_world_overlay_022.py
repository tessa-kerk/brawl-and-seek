from pathlib import Path
import json, re
import cv2, numpy as np

root = Path(__file__).resolve().parents[1]
mask_path = root / 'assets/world/d003-mask-bush.png'
tex_path = root / 'assets/world/v55-d022-bush-interior-1024x384.png'
out_path = root / 'assets/world/v55-d022-bush-world-overlay.png'
receipt_path = root.parent / 'Art/2026-07-29 - Directive 022/v55-d022-bush-world-overlay-receipt.json'

mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
mask = cv2.resize(mask, (3200, 1728), interpolation=cv2.INTER_LINEAR)
data = (root / 'data/arena.js').read_text(encoding='utf-8', errors='ignore')
block = data.split('grid: [', 1)[1].split('],', 1)[0]
rows = re.findall(r"['\"]([^'\"]+)['\"]", block)
semantic = np.zeros((1728, 3200), np.uint8)
for r, row in enumerate(rows):
    for c, v in enumerate(row):
        if v == 'b': semantic[r*64:min(1728,(r+1)*64), c*64:min(3200,(c+1)*64)] = 255
semantic_fringe = cv2.dilate(semantic, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (37,37)))
# Source mask owns all visible foliage, including decorative/perimeter bush
# pixels; semantic cells remain collision/treatment ownership only.
raw = np.where(mask > 20, mask, 0).astype(np.uint8)
# Remove isolated speckles but retain the native blade fringe.
clean = cv2.morphologyEx(raw, cv2.MORPH_CLOSE, np.ones((3,3), np.uint8))
clean = cv2.morphologyEx(clean, cv2.MORPH_OPEN, np.ones((2,2), np.uint8))
# Never uncover a real source foliage pixel; the morphology only removes
# isolated off-mask speckle and the original source support is retained.
clean = np.maximum(clean, raw)
clean = np.where(mask > 0, clean, 0).astype(np.uint8)
# Drop isolated false-positive mask islands (fossil/rubble highlights).  A
# component is retained when it touches the semantic bush fringe, or when it
# is large enough to be a genuine decorative bush component.
num, labels, stats, _ = cv2.connectedComponentsWithStats((clean > 20).astype(np.uint8), 8)
keep = np.zeros_like(clean)
areas = stats[1:, cv2.CC_STAT_AREA] if num > 1 else np.array([], dtype=np.int32)
retained = removed = 0
removed_pixels = 0
retained_areas = []; removed_areas = []
for lab in range(1, num):
    area = int(stats[lab, cv2.CC_STAT_AREA])
    comp = labels == lab
    touches_semantic = bool(np.any(comp & (semantic_fringe > 0)))
    if touches_semantic or area >= 1000:
        keep[comp] = clean[comp]; retained += 1; retained_areas.append(area)
    else:
        removed += 1; removed_pixels += area; removed_areas.append(area)
clean = keep
texture = cv2.imread(str(tex_path), cv2.IMREAD_COLOR)
texture = cv2.resize(texture, (512, 192), interpolation=cv2.INTER_AREA)
th, tw = texture.shape[:2]
field = np.zeros((1728, 3200, 3), np.uint8)
for y in range(0, 1728, th):
    row = y // th
    for x in range(0, 3200, tw):
        tile = texture if ((x//tw + row) % 2 == 0) else cv2.flip(texture, 1)
        if row % 2: tile = cv2.flip(tile, 0)
        field[y:min(y+th,1728), x:min(x+tw,3200)] = tile[:min(th,1728-y), :min(tw,3200-x)]
rgba = np.dstack([field, clean])
cv2.imwrite(str(out_path), rgba)
ys, xs = np.where(clean > 0)
outside = (clean > 0) & (semantic == 0)
dist = cv2.distanceTransform((semantic == 0).astype(np.uint8), cv2.DIST_L2, 3)
opaque = field[clean > 220]
receipt = {
    'size': [3200, 1728], 'source_mask': str(mask_path.name),
    'texture': str(tex_path.name), 'semantic_rows': len(rows),
    'overlay_alpha_pixels': int(np.count_nonzero(clean)),
    'source_mask_uncovered_pixels': int(np.count_nonzero((mask > 20) & (clean == 0))),
    'components_total': int(max(0, num - 1)), 'components_retained': retained,
    'components_removed': removed, 'retained_area_min': int(min(retained_areas) if retained_areas else 0),
    'retained_area_max': int(max(retained_areas) if retained_areas else 0),
    'removed_area_min': int(min(removed_areas) if removed_areas else 0),
    'removed_area_max': int(max(removed_areas) if removed_areas else 0),
    'removed_pixels': removed_pixels,
    'bbox': [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None,
    'outside_semantic_alpha': int(np.count_nonzero(outside)),
    'fringe_distance_max': float(dist[outside].max()) if outside.any() else 0.0,
    'fringe_distance_p95': float(np.percentile(dist[outside],95)) if outside.any() else 0.0,
    'opaque_median_bgr': np.median(opaque,axis=0).astype(int).tolist() if len(opaque) else [0,0,0],
    'mirror_field': True, 'source_world_pitch': 64,
}
receipt_path.parent.mkdir(parents=True, exist_ok=True)
receipt_path.write_text(json.dumps(receipt, indent=2), encoding='utf-8')
print(out_path); print(receipt_path); print(json.dumps(receipt))
