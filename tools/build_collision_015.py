from pathlib import Path
import cv2, json, numpy as np
ROOT=Path(__file__).resolve().parents[2]; GAME=ROOT/'game'; OUT=ROOT/'Art/2026-07-28 - Directive 015 Phase 1 collision'
OUT.mkdir(parents=True,exist_ok=True)
W,H=2150,1161
def comps(path,kind):
    im=cv2.imread(str(path),cv2.IMREAD_GRAYSCALE); bw=(im>20).astype(np.uint8)
    n,lab,stats,cent=cv2.connectedComponentsWithStats(bw,8); raw=[]; polys=[]
    for i in range(1,n):
        x,y,w,h,a=stats[i]
        if a < (500 if kind == 'wall' else 300): continue
        mask=(lab==i).astype(np.uint8)*255
        cs,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        c=max(cs,key=cv2.contourArea); eps=max(1.5,min(6.0,max(w,h)*.012)); pts=c.reshape(-1,2).astype(float)
        approx=cv2.approxPolyDP(c,eps,True).reshape(-1,2).astype(float)
        raw.append({'id':f'{kind}-{len(raw)+1:02d}','kind':kind,'bbox':[int(x),int(y),int(w),int(h)],'area':int(a),'contour':pts.tolist()})
        if kind in ('wall','fence'):
            # Trace a 6px lower-edge band independently in each native 43px cell.
            bandmask=np.zeros_like(bw); cell_samples=[]
            c0=max(0,int(x//43)); c1=min(50,int((x+w-1)//43)+1); r0=max(0,int(y//43)); r1=min(27,int((y+h-1)//43)+1)
            for rr in range(r0,r1):
                for cc in range(c0,c1):
                    xa,xb=max(x,cc*43),min(x+w,(cc+1)*43); ya,yb=max(y,rr*43),min(y+h,(rr+1)*43)
                    vals=[]
                    for xx in range(int(xa),int(xb)):
                        ys=np.where(lab[:,xx]==i)[0]; ys=ys[(ys>=ya)&(ys<yb)]
                        if len(ys):
                            yy=int(ys.max()); vals.append([int(xx),yy]); bandmask[max(0,yy-6):min(bw.shape[0],yy+1),xx]=255
                    if vals: cell_samples.append({'cell':[cc,rr],'lower_edge':vals})
            bandmask=cv2.morphologyEx(bandmask,cv2.MORPH_CLOSE,np.ones((2,2),np.uint8),iterations=1)
            cs,_=cv2.findContours(bandmask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            raw[-1]['cell_samples']=cell_samples; raw[-1]['emitted_polygons']=[]; raw[-1]['omitted_contours']=[]
            for ci,cnt in enumerate(cs,1):
                area=float(cv2.contourArea(cnt)); final=cv2.approxPolyDP(cnt,1.0,True).reshape(-1,2).astype(float)
                if len(final)<3 or area<=0:
                    raw[-1]['omitted_contours'].append({'contour_index':ci,'area':area,'reason':'zero-area or fewer than three points'}); continue
                if all((px<=0 or px>=W-1 or py<=0 or py>=H-1) for px,py in final):
                    raw[-1]['omitted_contours'].append({'contour_index':ci,'area':area,'reason':'contour wholly on true outer edge','points':final.tolist()}); continue
                pid=f'{raw[-1]["id"]}-contact-{len(raw[-1]["emitted_polygons"])+1:02d}'; raw[-1]['emitted_polygons'].append(pid)
                polys.append({'id':pid,'kind':kind,'source_component':raw[-1]['id'],'source_bbox':[int(x),int(y),int(w),int(h)],'contour_index':ci,'area':area,'points':final.tolist(),'manual_edit':'per-cell lower-edge union with 2px close'})
        else:
            final=approx; pid=f'{raw[-1]["id"]}-contact-01'; raw[-1]['emitted_polygons']=[pid]
            polys.append({'id':pid,'kind':kind,'source_component':raw[-1]['id'],'source_bbox':[int(x),int(y),int(w),int(h)],'contour_index':1,'area':float(cv2.contourArea(approx.reshape(-1,1,2).astype(np.float32))),'points':final.tolist(),'manual_edit':'simplified traced shoreline contour'})
    return raw,polys
wall_raw,wall_poly=comps(GAME/'assets/world/d003-mask-wall.png','wall')
lake_raw,lake_poly=comps(GAME/'assets/world/d003-mask-lake.png','lake')
raw=wall_raw+lake_raw; polys=wall_poly+lake_poly
(OUT/'v54-p1b-source-components.json').write_text(json.dumps({'width':W,'height':H,'components':raw},indent=2),encoding='utf-8')
(OUT/'v54-p1b-final-polygons.json').write_text(json.dumps({'width':W,'height':H,'polygons':polys},indent=2),encoding='utf-8')
# Full native plate overlay with raw contours (cyan) and final contacts (magenta).
plate=cv2.imread(str(GAME/'assets/world/d003-world-plate-approved.png'))
for p in raw:
    pts=np.array(p['contour'],np.int32).reshape(-1,1,2); cv2.polylines(plate,[pts],True,(255,220,0),2)
for p in polys:
    pts=np.array(p['points'],np.int32).reshape(-1,1,2); cv2.polylines(plate,[pts],True,(255,0,255),2)
    x,y=pts[0,0]; cv2.putText(plate,p['id'],(int(x),int(y)),cv2.FONT_HERSHEY_SIMPLEX,.42,(255,255,255),1,cv2.LINE_AA)
cv2.imwrite(str(OUT/'v54-p1b-plate-raw-final-overlay.png'),plate)
# Emit JS with true point arrays, no source mask reads at runtime.
lines=['// V54 Phase 1 frozen native collision polygons; generated offline from traced mask contours.','(function(){','  const sourceComponents='+json.dumps(raw,separators=(',',':'))+';','  const finalPolygons='+json.dumps(polys,separators=(',',':'))+';','  const shapes=finalPolygons.map(p=>({id:p.id,kind:p.kind,shape:"polygon",source:p.points,points:p.points.map(([x,y])=>[x*64/43,y*64/43])}));','  window.COLLISION={boundary:{x0:0,y0:0,x1:3200,y1:1728},sourceComponents,finalPolygons,shapes,fossilIds:["skull-01","ribs-01","bones-01","bones-02","bones-03"]};','})();','']
(GAME/'data/collision.js').write_text('\n'.join(lines),encoding='utf-8')
print(f'components={len(raw)} polygons={len(polys)}')
