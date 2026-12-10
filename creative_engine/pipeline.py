"""Local, resumable batch generation with explicit request budget and no publishing."""
import hashlib,json,os,re
from pathlib import Path
from .layout import validate
from .quality import review_verdict
from .gemini import Gemini,BudgetError,ProviderError
from .budget import DailyLimit
from .render import render,raster
from .art_direction import validate_direction,geometry_gate
from .optimize import render_best

VERSION="0.7.0"
ANGLES=("specific reader problem and practical product use","aspirational lifestyle or styling grounded in available images","concrete buying question or useful product detail")
def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def stable(obj): return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def write_json(path,value):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding="utf-8"); os.replace(temp,path)
def load_product(path):
    path=Path(path); data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,dict) or not isinstance(data.get("product"),dict) or not isinstance(data.get("assets"),dict): raise ValueError("Invalid product file")
    product=data["product"]
    if not isinstance(product.get("title"),str) or not product["title"].strip(): raise ValueError("Title missing")
    if not isinstance(product.get("facts"),list) or any(not isinstance(f,str) for f in product["facts"]): raise ValueError("Verified facts list required")
    if data.get("rights_confirmed") is not True: raise ValueError("Asset rights confirmation required")
    if not 1<=len(data["assets"])<=5: raise ValueError("1-5 assets required")
    assets={}
    for k,v in data["assets"].items():
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",k) or k.startswith("__") or not isinstance(v,str): raise ValueError("Invalid asset ID/path")
        p=(path.parent/v).resolve()
        raster(p); assets[k]=p
    fingerprint=stable({"product":product,"assets":{k:digest(v) for k,v in assets.items()},"version":VERSION})
    return product,assets,fingerprint
def effective_fingerprint(fingerprint,profile=None):
    return stable({"input":fingerprint,"references":profile}) if profile else fingerprint
def composition(plan):
    return stable([ {k:e[k] for k in ("type","x","y","width","height")} for e in plan["elements"] ])
def run_product(path,out,client,variants=3,max_corrections=1,renderer=render,on_record=None):
    if type(variants) is not int or not 1<=variants<=3 or max_corrections not in (0,1,2): raise ValueError("Invalid variant/correction limits")
    product,assets,fingerprint=load_product(path)
    fingerprint=effective_fingerprint(fingerprint,getattr(client,"reference_profile",None))
    root=Path(out)/fingerprint[:24]; root.mkdir(parents=True,exist_ok=True)
    results=[]; signatures=set()
    for i,angle in enumerate(ANGLES[:variants],1):
        folder=root/f"variant-{i}"; folder.mkdir(exist_ok=True)
        receipt=folder/"receipt.json"
        if receipt.exists():
            old=json.loads(receipt.read_text())
            if old.get("fingerprint")==fingerprint and old.get("angle")==angle and old.get("status") in ("review_passed","rejected") and old.get("model")==client.model and old.get("max_corrections")==max_corrections:
                if old["status"]=="review_passed":
                    if digest(folder/"design.png")!=old["sha256"] or digest(folder/"layout.json")!=old["layout_sha256"]: raise ValueError("Cached design tampered")
                    signatures.add(old["composition"])
                results.append(old)
                if on_record: on_record(old)
                continue
        record={"version":VERSION,"fingerprint":fingerprint,"angle":angle,"variant":i,"model":client.model,"max_corrections":max_corrections,"status":"rejected","attempts":[],"product_id":product.get("asin"),"board_id":product.get("board_id")}
        previous=None; feedback=None
        progress=folder/"progress.json"
        identity_base={"fingerprint":fingerprint,"model":client.model,"angle":angle,"max_corrections":max_corrections}
        start=0
        if progress.exists():
            saved=json.loads(progress.read_text())
            if saved.get("identity")==identity_base:
                start=saved["next_attempt"]
                if type(start) is not int or not 0<=start<=max_corrections+1: raise ValueError("Invalid progress")
                previous=saved.get("previous"); feedback=saved.get("feedback")
                record["attempts"]=saved["attempts"]
        direction=None
        direction_path=folder/"art-direction.json"
        if hasattr(client,"direct") and start<=max_corrections:
            if direction_path.exists():
                saved=json.loads(direction_path.read_text())
                if saved.get("identity")==identity_base:direction=validate_direction(saved["direction"],assets)
            if direction is None:
                if client.calls+3>client.max_calls:raise BudgetError("Insufficient budget for art direction, design and review")
                try:direction=client.direct(product,assets,angle)
                except ValueError as exc:raise ProviderError("Art direction validation: "+str(exc)[:160]) from None
                write_json(direction_path,{"identity":identity_base,"direction":direction,"provider_model":getattr(client,"active_model",client.model)})
        for attempt in range(start,max_corrections+1):
            plan=None;stage="checkpoint"
            try:
                image=folder/f"attempt-{attempt+1}.png"
                checkpoint=folder/f"attempt-{attempt+1}.layout.json"
                identity={"fingerprint":fingerprint,"model":client.model,"angle":angle,"attempt":attempt}
                if checkpoint.exists() and image.exists():
                    saved=json.loads(checkpoint.read_text())
                    if saved.get("identity")!=identity or saved.get("image_sha256")!=digest(image): raise ValueError("Invalid checkpoint")
                    plan=saved["plan"]
                else:
                    if client.calls+2>client.max_calls: raise BudgetError("Insufficient budget for design and review")
                    stage="design"
                    if direction is not None:
                        # Keep the strongest idea for technical fixes; switch concept after creative rejection.
                        alternate=attempt>0 and any(a.get("review") or "Creative regression" in a.get("detail","") for a in record["attempts"])
                        idea=direction["ranked_ideas"][min(attempt,2) if alternate else 0]
                        plan=client.design(product,assets,angle,previous,feedback,idea=idea)
                    else:plan=client.design(product,assets,angle,previous,feedback)
                    validate(plan,assets)
                    stage="render"
                    if direction is not None and renderer is render:
                        plan,local_report=render_best(plan,assets,image)
                        write_json(folder/f"attempt-{attempt+1}.local.json",local_report)
                    else:renderer(plan,assets,image)
                    write_json(checkpoint,{"identity":identity,"plan":plan,"image_sha256":digest(image)})
                validate(plan,assets)
                if direction is not None:record["creative_geometry"]=geometry_gate(plan)
                sig=composition(plan)
                if sig in signatures: raise ValueError("Duplicate composition")
                if client.calls>=client.max_calls: raise BudgetError("Insufficient budget for review")
                stage="review_provider"
                review=client.review(product,assets,plan,image,angle)
                stage="review_schema"
                accepted=review_verdict(review)
                record["attempts"].append({"review":review,"accepted":accepted,"provider_model":getattr(client,"active_model",client.model)})
                if accepted:
                    final=folder/"design.png"
                    os.replace(image,final)
                    write_json(folder/"layout.json",plan)
                    record.update(status="review_passed",sha256=digest(final),layout_sha256=digest(folder/"layout.json"),composition=sig)
                    signatures.add(sig); break
                feedback=review["feedback"]+"; "+"; ".join(review["blockers"])
                checkpoint.unlink(missing_ok=True)
            except ValueError as exc:
                record["attempts"].append({"accepted":False,"stage":stage,"error":type(exc).__name__,"detail":str(exc)[:240]})
                feedback="Correct "+stage+": "+str(exc)[:200]+". Recheck every element."
                checkpoint.unlink(missing_ok=True)
            previous=plan
            write_json(progress,{"identity":identity_base,"next_attempt":attempt+1,"previous":previous,"feedback":feedback,"attempts":record["attempts"]})
        write_json(receipt,record);progress.unlink(missing_ok=True);results.append(record)
        if on_record: on_record(record)
    return results

def batch(paths,out,client,variants=3,max_corrections=1,renderer=render):
    if not 1<=len(paths)<=100: raise ValueError("Batch limit: 1-100 products")
    records=[]
    stopped=None
    try:
        for path in paths:
            run_product(path,out,client,variants,max_corrections,renderer,on_record=records.append)
    except (BudgetError,ProviderError,DailyLimit) as exc:
        stopped=str(exc)[:200];raise
    finally:
        write_json(Path(out)/"batch-summary.json",{"version":VERSION,"model":client.model,"calls":client.calls,"max_calls":client.max_calls,"usage":client.usage,"completed":len(records),"review_passed":sum(r["status"]=="review_passed" for r in records),"records":records,"stopped_reason":stopped,"provider_events":getattr(client,"events",[])})
    return records
