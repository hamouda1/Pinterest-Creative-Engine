"""Validate a constrained scene graph, not arbitrary AI-authored HTML."""
import re
from math import isfinite

WIDTH, HEIGHT = 1000, 1500
FONTS = {"serif", "sans-serif"}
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
            keys(e,common+["source","fit"],["radius"])
            if not isinstance(e["source"],str) or e["source"] not in assets or e["fit"] not in ("cover","contain"):
                raise ValueError("Unknown asset or fit")
            number(e.get("radius",0),0,100)
            images+=1
        elif t=="text":
            keys(e,common+["text","font","size","color","align"],["weight"])
            if not isinstance(e["text"],str) or not 1<=len(e["text"].strip())<=180 or e["font"] not in FONTS or e["align"] not in ("left","center","right"):
                raise ValueError("Invalid text styling")
            number(e["size"],24,140)
            if e.get("weight",400) not in (400,700): raise ValueError("Invalid font weight")
            color(e["color"]); texts+=1
        elif t=="rect":
            keys(e,common+["color"],["radius"])
            color(e["color"]); number(e.get("radius",0),0,100)
        else: raise ValueError("Unsupported element")
        x=number(e["x"],0,WIDTH); y=number(e["y"],0,HEIGHT)
        w=number(e["width"],1,WIDTH); h=number(e["height"],1,HEIGHT)
        if x+w>WIDTH or y+h>HEIGHT: raise ValueError("Element outside canvas")
    if not images or not texts: raise ValueError("Image and text required")
    return plan
