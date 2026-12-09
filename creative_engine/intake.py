"""Prepare real products from a private local export. No downloading or rights inference."""
import argparse,json,re,shutil
from pathlib import Path
from .pipeline import write_json,digest,load_product
from .render import raster
def prepare(record,source_root,destination):
    if not isinstance(record,dict) or record.get("rights_confirmed") is not True: raise ValueError("Explicit asset rights confirmation required")
    asin=record.get("asin"); board=record.get("board_id")
    if not isinstance(asin,str) or not re.fullmatch(r"[A-Z0-9]{10}",asin): raise ValueError("Invalid ASIN")
    if not isinstance(board,str) or not re.fullmatch(r"[0-9]{1,30}",board): raise ValueError("Invalid board ID")
    if not isinstance(record.get("title"),str) or not record["title"].strip(): raise ValueError("Missing title")
    facts=record.get("facts")
    if not isinstance(facts,list) or not facts or any(not isinstance(f,str) or not f.strip() for f in facts): raise ValueError("Verified facts required")
    images=record.get("local_images")
    if not isinstance(images,list) or not 1<=len(images)<=5 or any(not isinstance(p,str) for p in images): raise ValueError("1-5 authorized local photos required")
    source_root=Path(source_root).resolve()
    inputs=[]
    for i,relative in enumerate(images):
        path=(source_root/relative).resolve()
        if not path.is_relative_to(source_root): raise ValueError("Image outside intake root")
        raster(path);inputs.append(path)
    if len({digest(p) for p in inputs})!=len(inputs): raise ValueError("Duplicate photo")
    dest=Path(destination)/asin/board
    dest.mkdir(parents=True,exist_ok=True)
    assets={}
    for i,src in enumerate(inputs,1):
        aid=f"photo_{i}"; name=aid+".png"
        (dest/name).write_bytes(raster(src)); assets[aid]=name
    product={"title":record["title"],"facts":facts,"audience":"US Pinterest shoppers","asin":asin,"board_id":board}
    if isinstance(record.get("board_name"),str): product["board_name"]=record["board_name"]
    result=dest/"product.json"
    write_json(result,{"rights_confirmed":True,"product":product,"assets":assets})
    load_product(result)
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument("--manifest",required=True,type=Path);p.add_argument("--destination",required=True,type=Path);args=p.parse_args()
    records=json.loads(args.manifest.read_text(encoding="utf-8"))
    if not isinstance(records,list) or not 1<=len(records)<=100: p.error("Expected 1-100 product records")
    seen=set()
    for r in records:
        key=(r.get("asin"),r.get("board_id"))
        if key in seen: raise ValueError("Duplicate ASIN/board")
        seen.add(key);prepare(r,args.manifest.parent,args.destination)
    print(f"Prepared {len(records)} private product inputs")
if __name__=="__main__":main()
