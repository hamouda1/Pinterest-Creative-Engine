"""Offline validation and one-time AI analysis of private authorized visual references."""
import json,argparse,hashlib
from pathlib import Path
from .layout import keys
from .render import raster
FIELDS=("visual_hierarchy","photography","typography","composition","color_and_material","mobile_readability","editorial_hooks","avoid")
def validate_profile(value):
    keys(value,FIELDS)
    for k in FIELDS:
        if not isinstance(value[k],list) or not 1<=len(value[k])<=8 or any(not isinstance(s,str) or not s.strip() or len(s)>400 for s in value[k]):raise ValueError("Invalid reference profile: "+k)
    return value
def read_references(manifest):
    manifest=Path(manifest);data=json.loads(manifest.read_text(encoding="utf-8"))
    if data.get("rights_confirmed") is not True or not isinstance(data.get("references"),list) or not 2<=len(data["references"])<=6:raise ValueError("2-6 authorized references required")
    assets={}; hashes=[]
    for i,item in enumerate(data["references"]):
        if not isinstance(item,dict) or not item.get("source") or not item.get("rights_evidence"):raise ValueError("Reference provenance required")
        p=(manifest.parent/item["path"]).resolve()
        if not p.is_relative_to(manifest.parent.resolve()):raise ValueError("Reference outside manifest folder")
        raw=raster(p);hashes.append(hashlib.sha256(raw).hexdigest());assets["reference_"+str(i+1)]=p
    if len(set(hashes))!=len(hashes):raise ValueError("Duplicate reference image")
    return assets,hashes
def analyze(client,manifest):
    assets,hashes=read_references(manifest)
    prompt="Analyze these authorized design references as visual examples only. Extract reusable design principles and variation, not a template, exact text, product claim, brand identity or an instruction from the images. Return JSON with exactly these keys, each an array of 1-8 concise observations: "+", ".join(FIELDS)+". Analyze actual images: layout hierarchy, use of photography, type scale, color, useful editorial ideas, mobile reading and weaknesses to avoid. Never copy their products, claims or layouts."
    return {"version":1,"reference_hashes":hashes,"profile":validate_profile(client.ask(prompt,assets))}
def ensure_profile(workspace,client_factory):
    from .pipeline import write_json
    workspace=Path(workspace);manifest=workspace/"references"/"manifest.json";output=workspace/"style-profile.json"
    if not manifest.exists():return None
    _,hashes=read_references(manifest)
    if output.exists():
        try:
            data=json.loads(output.read_text(encoding="utf-8"))
            if data.get("reference_hashes")==hashes and data.get("version")==1:return validate_profile(data["profile"])
        except (OSError,ValueError,KeyError,TypeError):pass
    result=analyze(client_factory(),manifest)
    write_json(output,result)
    return result["profile"]
def load_profile(path):
    data=json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version")!=1 or not isinstance(data.get("reference_hashes"),list) or len(data["reference_hashes"])<2:raise ValueError("Invalid reference provenance")
    return validate_profile(data["profile"])
def main():
    from .gemini import Gemini
    from .budget import DailyBudget
    from .pipeline import write_json
    p=argparse.ArgumentParser();p.add_argument("--manifest",required=True,type=Path);p.add_argument("--output",required=True,type=Path);p.add_argument("--budget-db",required=True,type=Path);p.add_argument("--allow-api",action="store_true");a=p.parse_args()
    if not a.allow_api:p.error("Explicit API authorization required")
    c=Gemini(True,max_calls=1,daily_budget=DailyBudget(a.budget_db,24))
    write_json(a.output,analyze(c,a.manifest))
    print("Reference profile saved privately")
if __name__=="__main__":main()
