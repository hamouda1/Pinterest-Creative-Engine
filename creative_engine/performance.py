"""Offline A/B summaries; no network or publication, no causal claims."""
import csv,math,json,argparse
from collections import defaultdict
def wilson(clicks,impressions):
    if impressions==0:return None
    p=clicks/impressions;z=1.96;d=1+z*z/impressions
    mid=(p+z*z/(2*impressions))/d
    delta=z*math.sqrt(p*(1-p)/impressions+z*z/(4*impressions*impressions))/d
    return [max(0,mid-delta),min(1,mid+delta)]
def compare(path):
    groups=defaultdict(lambda:[0,0,0])
    ids=set()
    with open(path,newline="",encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["traffic"]!="organic": continue
            arm=row["arm"]
            if arm not in ("control","creative"):raise ValueError("Unknown experiment arm")
            pin=row["pin_id"]
            if not pin or pin in ids:raise ValueError("Missing or duplicate pin ID")
            ids.add(pin)
            if not row["pair_id"]:raise ValueError("Missing pair ID")
            imp=int(row["impressions"]);clicks=int(row["outbound_clicks"])
            if imp<0 or not 0<=clicks<=imp:raise ValueError("Invalid impressions/clicks")
            v=groups[(row["pair_id"],arm)];v[0]+=imp;v[1]+=clicks;v[2]+=1
    pairs=sorted({k[0] for k in groups if (k[0],"control") in groups and (k[0],"creative") in groups})
    out={"matched_pairs":len(pairs),"excluded_unpaired":len({k[0] for k in groups})-len(pairs),"arms":{}}
    for arm in ("control","creative"):
        imp,clicks,pins=(sum(groups[(p,arm)][i] for p in pairs) for i in range(3))
        out["arms"][arm]={"impressions":imp,"outbound_clicks":clicks,"pins":pins,"ctr":clicks/imp if imp else None,"wilson_95":wilson(clicks,imp)}
    a,b=out["arms"]["control"]["ctr"],out["arms"]["creative"]["ctr"]
    out["relative_lift"]=(b/a-1) if a and b is not None else None
    out["warning"]="Descriptive only: matched pairs do not establish randomization, independence, comparable exposure, or sales lift."
    return out
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("csv");args=p.parse_args();print(json.dumps(compare(args.csv),indent=2))
