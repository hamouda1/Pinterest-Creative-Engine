"""Explicit human approval and local export only, never a Pinterest API call."""
import json,re,shutil
from pathlib import Path
from .pipeline import digest,write_json
from .quality import review_verdict
def approve(folder,destination,product_id,board_id,reviewer,rights_confirmed=False):
    if rights_confirmed is not True: raise ValueError("Rights confirmation required")
    if any(not isinstance(v,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",v) for v in (product_id,board_id,reviewer)): raise ValueError("Invalid handoff identifiers")
    folder=Path(folder); receipt=json.loads((folder/"receipt.json").read_text())
    if receipt.get("status")!="review_passed" or not review_verdict(receipt["attempts"][-1]["review"]): raise ValueError("Design did not pass AI review")
    if receipt.get("product_id") is not None and receipt["product_id"]!=product_id: raise ValueError("Product ID differs from reviewed input")
    if receipt.get("board_id") is not None and receipt["board_id"]!=board_id: raise ValueError("Board ID differs from reviewed input")
    img=folder/"design.png"; layout=folder/"layout.json"
    if digest(img)!=receipt["sha256"] or digest(layout)!=receipt["layout_sha256"]: raise ValueError("Design changed after review")
    destination=Path(destination)
    target=destination/(receipt["fingerprint"][:24]+"-v"+str(receipt["variant"]))
    target.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(img,target/"design.png")
    shutil.copyfile(layout,target/"layout.json")
    shutil.copyfile(folder/"receipt.json",target/"receipt.json")
    manifest={"status":"human_approved","product_id":product_id,"board_id":board_id,"reviewer":reviewer,"rights_confirmed":True,"image":"design.png","sha256":receipt["sha256"],"layout_sha256":receipt["layout_sha256"],"engine_version":receipt["version"],"model":receipt["model"]}
    write_json(target/"manifest.json",manifest)
    return target
