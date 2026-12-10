"""Generate bounded local variations of the selected design; no model calls."""
import copy,json
from .vision import analyze,metrics
from .layout import validate
from .art_direction import geometry_gate
from .render import render
def candidates(plan,assets,limit=5):
    infos={k:analyze(v) for k,v in assets.items()}
    out=[];seen=set()
    def add(p):
        try:
            validate(p,assets);geometry_gate(p)
        except ValueError:return
        key=json.dumps(p,sort_keys=True)
        if key in seen:return
        seen.add(key)
        m=metrics(p,infos)
        out.append((m["attention_overlap"]+.5*m["high_attention_overlap"],p,m))
    add(copy.deepcopy(plan))
    # Preserve concept, copy, colors, scale, order; only explore modest crop and text offsets.
    for dx,dy in ((0,-60),(0,60),(-55,0),(55,0),(0,-120),(0,120)):
        p=copy.deepcopy(plan)
        for e in p["elements"]:
            if e["type"]=="text":
                e["x"]=max(0,min(1000-e["width"],e["x"]+dx))
                e["y"]=max(0,min(1500-e["height"],e["y"]+dy))
        add(p)
    for shift in (-20,20):
        p=copy.deepcopy(plan)
        for e in p["elements"]:
            if e["type"]=="image" and e["fit"]=="cover":
                e["focus_x"]=max(0,min(100,e.get("focus_x",50)+shift))
        add(p)
    return sorted(out,key=lambda a:a[0])[:limit]
def render_best(plan,assets,output):
    options=candidates(plan,assets)
    attempts=[]
    for _,p,m in options:
        # Reject large opaque banners across a photograph, a regression from V0.6.1.
        from .art_direction import intersection
        if any(e["type"]=="rect" and e.get("opacity",1)>.55 and e["width"]*e["height"]>180000 and any(i["type"]=="image" and intersection(e,i)>.7*e["width"]*e["height"] for i in p["elements"][:j]) for j,e in enumerate(p["elements"])):
            attempts.append({"status":"rejected_banner","metrics":m});continue
        try:
            render(p,assets,output,auto_fit=True)
        except ValueError as exc:
            attempts.append({"status":"render_failed","detail":str(exc),"metrics":m});continue
        attempts.append({"status":"selected","metrics":m})
        return p,{"generated":len(options),"attempts":attempts,"selected":m}
    raise ValueError("No locally feasible layout: "+str(attempts)[:160])
