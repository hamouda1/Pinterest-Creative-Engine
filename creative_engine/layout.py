"""Validate a constrained scene graph, not arbitrary AI-authored HTML."""
import re
from math import isfinite

WIDTH, HEIGHT = 1000, 1500
FONT_STACKS={"serif":"Georgia, serif","sans-serif":"Arial, sans-serif","editorial-serif":"'Linux Libertine O', 'Liberation Serif', Georgia, serif","modern-serif":"'DejaVu Serif', Georgia, serif","modern-sans":"'Lato', Arial, sans-serif","clean-sans":"'DejaVu Sans', Arial, sans-serif","condensed":"'DejaVu Sans Condensed', 'DejaVu Sans', sans-serif"}
FONTS=set(FONT_STACKS)
def color(v):
    if not isinstance(v,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",v):
        raise ValueError("Expected hex RGB")
    return v
def number(v, lo, hi):
    if type(v) not in (int,float) or not isfinite(v) or not lo <= v <= hi:
        raise ValueError("Invalid numeric value")
    return v
def keys(obj, required, optional=()):
    if not isinstance(obj,dict) or not set(required)<=obj.keys() or not obj.keys()<=set(required)|set(optional):
        raise ValueError("Unexpected or missing fields")
def validate(plan, assets):
    keys(plan, ["background","elements"],["concept"])
    color(plan["background"])
    elements=plan["elements"]
    if not isinstance(elements,list) or not 2<=len(elements)<=16:
        raise ValueError("Invalid element count")
    images=texts=0
    for e in elements:
        if not isinstance(e,dict): raise ValueError("Invalid element")
        common=["type","x","y","width","height"]
        t=e.get("type")
        if t=="image":
            keys(e,common+["source","fit"],["radius","focus_x","focus_y","clip"])
            if e.get("clip","none") not in ("none","ellipse","arch"):raise ValueError("Invalid clip")
            number(e.get("focus_x",50),0,100); number(e.get("focus_y",50),0,100)
            if not isinstance(e["source"],str) or e["source"] not in assets or e["fit"] not in ("cover","contain"):
                raise ValueError("Unknown asset or fit")
            number(e.get("radius",0),0,100)
            images+=1
        elif t=="text":
            keys(e,common+["text","font","size","color","align"],["weight","italic","tracking","leading","valign","stroke","stroke_width"])
            if not isinstance(e["text"],str) or not 1<=len(e["text"].strip())<=180 or e["font"] not in FONTS or e["align"] not in ("left","center","right"):
                raise ValueError("Invalid text styling")
            number(e["size"],24,140)
            if e.get("weight",400) not in (400,500,600,700,800): raise ValueError("Invalid font weight")
            if type(e.get("italic",False)) is not bool or e.get("valign","top") not in ("top","middle","bottom"): raise ValueError("Invalid text position/style")
            number(e.get("tracking",0),-3,12); number(e.get("leading",1.12),0.9,1.8)
            if "stroke" in e:color(e["stroke"])
            number(e.get("stroke_width",0),0,3)
            color(e["color"]); texts+=1
        elif t=="rect":
            keys(e,common+["color"],["radius","opacity"])
            number(e.get("opacity",1),0,1)
            color(e["color"]); number(e.get("radius",0),0,100)
        elif t=="gradient":
            keys(e,common+["color","end_color","angle"],["opacity","end_opacity","radius"])
            color(e["color"]);color(e["end_color"])
            number(e["angle"],0,360);number(e.get("opacity",1),0,1);number(e.get("end_opacity",0),0,1);number(e.get("radius",0),0,100)
        elif t=="shape":
            keys(e,common+["shape","color"],["opacity","stroke","stroke_width"])
            if e["shape"] not in ("ellipse","diamond","triangle","arch","rule"):raise ValueError("Invalid shape")
            color(e["color"]);number(e.get("opacity",1),0,1);number(e.get("stroke_width",0),0,12)
            if "stroke" in e:color(e["stroke"])
        elif t=="path":
            keys(e,common+["points","color"],["opacity","stroke","stroke_width","closed"])
            pts=e["points"]
            if not isinstance(pts,list) or not 2<=len(pts)<=24:raise ValueError("Invalid path points")
            for pt in pts:
                if not isinstance(pt,list) or len(pt)!=2:raise ValueError("Invalid path point")
                number(pt[0],0,100);number(pt[1],0,100)
            if type(e.get("closed",True)) is not bool:raise ValueError("Invalid path closure")
            color(e["color"]);number(e.get("opacity",1),0,1);number(e.get("stroke_width",0),0,12)
            if "stroke" in e:color(e["stroke"])
        else: raise ValueError("Unsupported element")
        x=number(e["x"],0,WIDTH); y=number(e["y"],0,HEIGHT)
        w=number(e["width"],1,WIDTH); h=number(e["height"],1,HEIGHT)
        if x+w>WIDTH or y+h>HEIGHT: raise ValueError("Element outside canvas")
    if not images or not texts: raise ValueError("Image and text required")
    return plan
