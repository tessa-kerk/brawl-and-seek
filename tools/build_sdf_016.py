from pathlib import Path
import cv2, numpy as np, json, hashlib
ROOT=Path(__file__).resolve().parents[2]; GAME=ROOT/'game'; OUT=ROOT/'Art/2026-07-28 - Directive 016 SDF collision'; OUT.mkdir(parents=True,exist_ok=True)
W,H=2150,1161
wall=cv2.imread(str(GAME/'assets/world/d003-mask-wall.png'),cv2.IMREAD_GRAYSCALE); lake=cv2.imread(str(GAME/'assets/world/d003-mask-lake.png'),cv2.IMREAD_GRAYSCALE)
solid=(lake>20).astype(np.uint8)*255
n,lab,stats,cent=cv2.connectedComponentsWithStats((wall>20).astype(np.uint8),8)
components=[]
for i in range(1,n):
 x,y,w,h,a=stats[i]
 if a<500: continue
 band=np.zeros((H,W),np.uint8); samples=[]
 for r in range(max(0,y//43),min(27,(y+h-1)//43+1)):
  for c in range(max(0,x//43),min(50,(x+w-1)//43+1)):
   vals=[]
   for xx in range(max(x,c*43),min(x+w,(c+1)*43)):
    ys=np.where(lab[:,xx]==i)[0]; ys=ys[(ys>=max(y,r*43))&(ys<min(y+h,(r+1)*43))]
    if len(ys): yy=int(ys.max()); vals.append([int(xx),yy]); band[max(0,yy-6):yy+1,xx]=255
   if vals:samples.append({'cell':[c,r],'lower_edge':vals})
 components.append({'id':f'wall-{len(components)+1:02d}','bbox':[int(x),int(y),int(w),int(h)],'area':int(a),'cell_samples':samples})
 solid=cv2.bitwise_or(solid,band)
solid=cv2.morphologyEx(solid,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8),iterations=1)
free=(solid==0).astype(np.uint8); dist=cv2.distanceTransform(free,cv2.DIST_L2,5)
q=np.clip(np.rint(dist*16),0,65535).astype(np.uint16); enc=np.zeros((H,W,3),np.uint8); enc[:,:,2]=(q>>8).astype(np.uint8); enc[:,:,1]=(q&255).astype(np.uint8); enc[:,:,0]=0
solid_path=OUT/'v54-d016-solid-mask.png'; sdf_path=GAME/'assets/world/v54-d016-collision-sdf.png'; preview=OUT/'v54-d016-distance-preview.png'
cv2.imwrite(str(solid_path),solid); cv2.imwrite(str(sdf_path),enc); cv2.normalize(dist,None,0,255,cv2.NORM_MINMAX); cv2.imwrite(str(preview),cv2.applyColorMap(dist.astype(np.uint8),cv2.COLORMAP_VIRIDIS))
receipt={'width':W,'height':H,'distance_unit':'1/16 source pixel','encoder':'q=round(distanceTransform((solid==0))*16); B=0; G=q&255; R=q>>8; q=0 means solid','wall_component_rule':'connected wall area >=500; per-cell bottom-most x column; 7px band; 5x5 close','source_sha256':{'wall':hashlib.sha256((GAME/'assets/world/d003-mask-wall.png').read_bytes()).hexdigest(),'lake':hashlib.sha256((GAME/'assets/world/d003-mask-lake.png').read_bytes()).hexdigest()},'solid_pixels':int((solid>0).sum()),'min_distance':float(dist[free>0].min()),'max_distance':float(dist.max()),'outputs':{'solid_mask_sha256':hashlib.sha256(solid_path.read_bytes()).hexdigest(),'sdf_sha256':hashlib.sha256(sdf_path.read_bytes()).hexdigest(),'preview_sha256':hashlib.sha256(preview.read_bytes()).hexdigest()},'components':components}
(OUT/'v54-d016-field-receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
print(json.dumps({k:receipt[k] for k in ['solid_pixels','min_distance','max_distance','outputs']}))
