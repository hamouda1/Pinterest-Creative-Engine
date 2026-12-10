"""CPU-only visual attention heuristics; not semantic segmentation or product detection."""
import cv2,numpy as np
from PIL import Image
from pathlib import Path
from .layout import WIDTH,HEIGHT
GRID=(80,120)
def image_rgb(path):
    with Image.open(path) as im:
        if im.width*im.height>20_000_000:raise ValueError("Oversized visual asset")
        im.thumbnail((640,640))
        return np.array(im.convert("RGB"))
def analyze(path):
    rgb=image_rgb(path);h,w=rgb.shape[:2]
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY).astype(np.float32)/255
    edge=np.abs(cv2.Laplacian(gray,cv2.CV_32F))
    edge=cv2.GaussianBlur(edge,(0,0),3)
    lab=cv2.cvtColor(rgb,cv2.COLOR_RGB2LAB).astype(np.float32)
    contrast=np.linalg.norm(lab-np.median(lab,axis=(0,1)),axis=2)
    def norm(x):
        hi=float(np.percentile(x,97))
        return np.clip(x/max(hi,1e-5),0,1)
    attention=(.55*norm(edge)+.45*norm(contrast)).astype(np.float32)
    # No semantic claim: flat product surfaces may be missed, textured backgrounds may be flagged.
    small=cv2.resize(attention,(40,40),interpolation=cv2.INTER_AREA)
    px=rgb.reshape(-1,3)
    quant=(px//32)*32+16
    colors,counts=np.unique(quant,axis=0,return_counts=True)
    palette=["#%02x%02x%02x"%tuple(c) for c in colors[np.argsort(counts)[-5:][::-1]]]
    zones=[]
    for y in range(0,30,5):
        for x in range(0,30,5):
            zone=small[y:y+10,x:x+10]
            zones.append({"x":round(x/40,3),"y":round(y/40,3),"w":.25,"h":.25,"attention":round(float(zone.mean()),3)})
    zones.sort(key=lambda z:z["attention"])
    return {"aspect":round(w/h,4),"palette":palette,"low_attention_zones":zones[:5],"high_attention_zones":zones[-5:],"attention_map":small,"original_size":(w,h)}
def summarize(assets):
    return {k:{a:v for a,v in analyze(p).items() if a not in ("attention_map","original_size")} for k,p in assets.items()}
def projected(info,e):
    """Project attention through the exact CSS contain/cover and object-position geometry."""
    gw,gh=GRID;canvas=np.zeros((gh,gw),np.float32)
    w,h=info["original_size"];bw,bh=e["width"],e["height"]
    scale=(max if e["fit"]=="cover" else min)(bw/w,bh/h)
    iw,ih=w*scale,h*scale
    ox=(bw-iw)*e.get("focus_x",50)/100;oy=(bh-ih)*e.get("focus_y",50)/100
    xs=(np.arange(gw)+.5)*WIDTH/gw;ys=(np.arange(gh)+.5)*HEIGHT/gh
    xx,yy=np.meshgrid(xs,ys)
    sx=(xx-e["x"]-ox)/iw;sy=(yy-e["y"]-oy)/ih
    valid=(xx>=e["x"])&(xx<e["x"]+bw)&(yy>=e["y"])&(yy<e["y"]+bh)&(sx>=0)&(sx<1)&(sy>=0)&(sy<1)
    if e.get("clip")=="ellipse":
        valid&=((xx-e["x"]-bw/2)/(bw/2))**2+((yy-e["y"]-bh/2)/(bh/2))**2<=1
    source=info["attention_map"]
    xi=np.clip((sx*source.shape[1]).astype(int),0,source.shape[1]-1)
    yi=np.clip((sy*source.shape[0]).astype(int),0,source.shape[0]-1)
    canvas[valid]=source[yi[valid],xi[valid]]
    return canvas
def mask_box(e):
    gw,gh=GRID
    xx,yy=np.meshgrid((np.arange(gw)+.5)*WIDTH/gw,(np.arange(gh)+.5)*HEIGHT/gh)
    return (xx>=e["x"])&(xx<e["x"]+e["width"])&(yy>=e["y"])&(yy<e["y"]+e["height"])
def metrics(plan,infos):
    layers=np.zeros((GRID[1],GRID[0]),np.float32)
    penalty=0.;overlay=0.;total=0.
    for e in plan["elements"]:
        if e["type"]=="image":
            layers=np.maximum(layers,projected(infos[e["source"]],e));continue
        if e["type"] not in ("text","rect","gradient","shape","path"):continue
        m=mask_box(e)
        weight=1 if e["type"]=="text" else e.get("opacity",1)
        if e["type"]=="gradient":weight=(weight+e.get("end_opacity",0))/2
        if m.any():
            penalty+=float(layers[m].sum())*weight
            overlay+=float((layers[m]>.45).sum())*weight
            total+=float(m.sum())
    return {"attention_overlap":round(penalty/max(1,total),4),"high_attention_overlap":round(overlay/max(1,total),4)}

def text_diagnostics(background,boxes):
    """Conservative background contrast estimate for text boxes, not a WCAG certificate."""
    import io,re
    with Image.open(io.BytesIO(background)) as im:rgb=np.array(im.convert("RGB"),dtype=np.float32)/255
    def luminance(a):
        linear=np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
        return linear@np.array([.2126,.7152,.0722],dtype=np.float32)
    lum=luminance(rgb)
    values=[]
    for b in boxes:
        x=max(0,int(b["x"]));y=max(0,int(b["y"]))
        x2=min(WIDTH,int(np.ceil(b["x"]+b["width"])));y2=min(HEIGHT,int(np.ceil(b["y"]+b["height"])))
        if x2<=x or y2<=y:values.append(1.0);continue
        components=[float(s) for s in re.findall(r"[0-9.]+",b["color"])][:3]
        if len(components)!=3:values.append(1.0);continue
        ink=float(luminance(np.array(components,dtype=np.float32)/255))
        bg=lum[y:y2,x:x2]
        ratios=(np.maximum(ink,bg)+.05)/(np.minimum(ink,bg)+.05)
        values.append(round(float(np.percentile(ratios,20)),3))
    overlap=0.
    for i,a in enumerate(boxes):
        for b in boxes[i+1:]:
            area=max(0,min(a["x"]+a["width"],b["x"]+b["width"])-max(a["x"],b["x"]))*max(0,min(a["y"]+a["height"],b["y"]+b["height"])-max(a["y"],b["y"]))
            overlap=max(overlap,area/max(1,min(a["width"]*a["height"],b["width"]*b["height"])))
    return {"contrast_p20":values,"min_contrast_p20":min(values,default=1.0),"text_box_overlap":round(overlap,4)}
