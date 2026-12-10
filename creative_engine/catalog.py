"""Match the existing Amazon catalog to independently authorized product-photo records."""
import argparse,json,re
from pathlib import Path
from .intake import prepare
from .pipeline import write_json
def index_catalog(rows):
    if not isinstance(rows,list): raise ValueError("Expected catalog JSON array")
    result={}
    for row in rows:
        if not isinstance(row,dict): continue
        asin,board=row.get("asin"),row.get("board_id")
        if not isinstance(asin,str) or not re.fullmatch(r"[A-Z0-9]{10}",asin) or not isinstance(board,str) or not re.fullmatch(r"[0-9]{1,30}",board): continue
        key=(asin,board)
        if key in result and result[key]!=row: raise ValueError("Ambiguous catalog product/board")
        result[key]=row
    return result
def match(rows,permissions,source_root,destination):
    indexed=index_catalog(rows)
    if not isinstance(permissions,list) or not 1<=len(permissions)<=100: raise ValueError("Expected 1-100 independent asset permission records")
    seen=set(); results=[]
    for record in permissions:
        if not isinstance(record,dict): raise ValueError("Invalid authorization record")
        key=(record.get("asin"),record.get("board_id"))
        if key in seen or key not in indexed: raise ValueError("Duplicate or unknown catalog identity")
        seen.add(key)
        if record.get("rights_confirmed") is not True or record.get("source_type") not in ("own_photo","manufacturer_permission","independent_licensed_photo"):
            raise ValueError("Independent asset authorization required; catalog image URLs are not authorization")
        for field in ("rights_evidence","source"):
            if not isinstance(record.get(field),str) or not record[field].strip(): raise ValueError("Missing asset provenance")
        row=indexed[key]
        if not isinstance(row.get("title"),str) or not row["title"].strip(): raise ValueError("Catalog title missing")
        # Facts must be verified independently. Catalog title is identity metadata, not proof of claims.
        data={**record,"title":record.get("verified_title") or row["title"],"board_name":row.get("board_name","")}
        path=prepare(data,source_root,destination)
        write_json(path.parent/"provenance.json",{"source_type":record["source_type"],"source":record["source"],"rights_evidence":record["rights_evidence"],"asin":key[0],"board_id":key[1],"destination":"https://www.amazon.com/dp/"+key[0],"notes":"Source and rights evidence supplied by operator; does not certify Amazon Program Content rights."})
        results.append(path)
    return results
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--catalog",type=Path,required=True)
    p.add_argument("--permissions",type=Path,required=True)
    p.add_argument("--destination",type=Path,required=True)
    a=p.parse_args()
    result=match(json.loads(a.catalog.read_text(encoding="utf-8")),json.loads(a.permissions.read_text(encoding="utf-8")),a.permissions.parent,a.destination)
    print(f"Prepared {len(result)} catalog-linked authorized product inputs")
if __name__=="__main__":main()
