from pathlib import Path
import cv2, numpy as np

root = Path(__file__).resolve().parents[1]
src_path = root / 'assets/world/d002-bush-grid-retry-1.png'
out_path = root / 'assets/world/v55-d022-bush-component-source.png'
interior_path = root / 'assets/world/v55-d022-bush-interior-1024x384.png'
receipt_path = root.parent / 'Art/2026-07-29 - Directive 022/v55-d022-bush-interior-edge-receipt.png'
bgr = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
strict = ((hsv[...,0] >= 70) & (hsv[...,0] <= 115) &
          (hsv[...,1] >= 35) & (hsv[...,2] <= 245)).astype(np.uint8) * 255
strict = cv2.morphologyEx(strict, cv2.MORPH_CLOSE, np.ones((3,3), np.uint8))
strict = cv2.bitwise_and(strict, ((hsv[...,0] >= 70) & (hsv[...,0] <= 115) &
                                  (hsv[...,1] >= 35)).astype(np.uint8) * 255)
dist = cv2.distanceTransform(strict, cv2.DIST_L2, 3)
alpha = np.where(strict > 0, 255, 0).astype(np.uint8)
alpha[(strict > 0) & (dist < 1.5)] = 230
edge = ((alpha > 0) & (alpha < 255)).astype(np.uint8) * 255
clean = cv2.inpaint(rgb, edge, 2.0, cv2.INPAINT_TELEA)
rgba = np.dstack([clean, alpha])
cv2.imwrite(str(out_path), cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
# A fully opaque interior at the approved leaf scale.  The crop excludes the
# keyed perimeter; only this interior is mirror-continued for large components.
interior = rgb[280:664, 96:928]
ihsv = cv2.cvtColor(interior, cv2.COLOR_RGB2HSV)
valid = ((ihsv[...,0] >= 70) & (ihsv[...,0] <= 115) &
         (ihsv[...,1] >= 35)).astype(np.uint8) * 255
invalid = (valid == 0).astype(np.uint8) * 255
interior = cv2.inpaint(interior, invalid, 3.0, cv2.INPAINT_TELEA)
interior = cv2.resize(interior, (1024, 384), interpolation=cv2.INTER_LANCZOS4)
# Remove any residual purple-like edge pixels by a second local inpaint pass.
ihsv = cv2.cvtColor(interior, cv2.COLOR_RGB2HSV)
purple = (((ihsv[...,1] > 90) & (ihsv[...,2] > 80) &
           ((ihsv[...,0] >= 130) | (ihsv[...,0] <= 8))).astype(np.uint8) * 255)
if purple.any(): interior = cv2.inpaint(interior, purple, 2.0, cv2.INPAINT_TELEA)
edge_probe = np.concatenate([interior[:, :16].reshape(-1, 3), interior[:, -16:].reshape(-1, 3)])
lab = cv2.cvtColor(interior, cv2.COLOR_RGB2LAB).astype(np.float32)
edge_lab = np.concatenate([lab[:, :16].reshape(-1, 3), lab[:, -16:].reshape(-1, 3)])
mid_lab = lab[:, 128:-128].reshape(-1, 3)
dist_lab = np.linalg.norm(edge_lab - mid_lab.mean(axis=0), axis=1)
print('interior_edge_rgb_min=', edge_probe.min(axis=0).tolist(), 'max=', edge_probe.max(axis=0).tolist())
print('edge_lab_delta_mean=', float(dist_lab.mean()), 'p95=', float(np.percentile(dist_lab,95)))
cv2.imwrite(str(interior_path), cv2.cvtColor(interior, cv2.COLOR_RGB2BGR))
receipt_path.parent.mkdir(parents=True, exist_ok=True)
cv2.imwrite(str(receipt_path), cv2.cvtColor(interior[:, :32], cv2.COLOR_RGB2BGR))
print('mirror_boundary_equal=', bool(np.array_equal(interior[:, :1], interior[:, -1:])))
print(receipt_path)
print(out_path)
print(interior_path)
