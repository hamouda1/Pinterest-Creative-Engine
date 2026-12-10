"""Generate bounded local variations of the selected design; no model calls."""
import copy,json,tempfile,shutil
from pathlib import Path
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
    attempts=[]; viable=[]
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        return _render_options(options,assets,output,Path(scratch),attempts,viable)
def _render_options(options,assets,output,scratch,attempts,viable):
    for rank,(_,p,m) in enumerate(options):
        # Reject large opaque banners across a photograph, a regression from V0.6.1.
        from .art_direction import intersection
        if any(e["type"]=="rect" and e.get("opacity",1)>.55 and e["width"]*e["height"]>180000 and any(i["type"]=="image" and intersection(e,i)>.7*e["width"]*e["height"] for i in p["elements"][:j]) for j,e in enumerate(p["elements"])):
            attempts.append({"status":"rejected_banner","metrics":m});continue
        try:
            diag={};path=scratch/f'candidate-{rank}.png'
            render(p,assets,path,auto_fit=True,diagnostics=diag)
        except ValueError as exc:
            attempts.append({"status":"render_failed","detail":str(exc),"metrics":m});continue
        if diag["text_box_overlap"]>.10 or diag["min_contrast_p20"]<2.0:
            attempts.append({"status":"rejected_readability","metrics":m,"render_metrics":diag});continue
        cost=m["attention_overlap"]+.5*m["high_attention_overlap"]+.3/max(1,diag["min_contrast_p20"])
        attempts.append({"status":"feasible","rank":rank,"metrics":m,"render_metrics":diag,"cost":round(cost,4)})
        viable.append((cost,rank,p,m,diag,path))
        if len(viable)>=3:break
    if not viable:raise ValueError("No locally feasible layout: "+str(attempts)[:160])
    _,rank,p,m,diag,path=min(viable,key=lambda x:x[0])
    shutil.copyfile(path,output)
    return p,{"generated":len(options),"attempts":attempts,"selected_rank":rank,"selected":m,"render_metrics":diag}

