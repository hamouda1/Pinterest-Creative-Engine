"""Single bounded production tick for a persistent PRIVATE local workspace."""
import argparse,json
from pathlib import Path
from .budget import DailyBudget,DailyLimit,output_lock
from .gemini import Gemini,ProviderError,BudgetError
from .pipeline import load_product,batch,digest,write_json,effective_fingerprint
from .references import load_profile,ensure_profile
def inventory(root,active_fingerprints=None):
    valid=0
    for p in Path(root).glob("*/variant-*/receipt.json"):
        try:
            r=json.loads(p.read_text())
            if active_fingerprints is not None and r.get("fingerprint") not in active_fingerprints:continue
            if r["status"]=="review_passed" and digest(p.parent/"design.png")==r["sha256"] and digest(p.parent/"layout.json")==r["layout_sha256"]: valid+=1
        except (ValueError,KeyError,OSError): continue
    return valid
def tick(workspace,limit=24,stock_target=30,max_calls=8,variants=3,client=None):
    workspace=Path(workspace).resolve()
    if not 1<=stock_target<=1000 or variants not in (1,2,3): raise ValueError("Invalid production settings")
    with output_lock(workspace):
        out=workspace/"renders"
        products=sorted((workspace/"inputs").glob("*/*/product.json"))
        profile_path=workspace/"style-profile.json"
        ref_client=None
        if client is None and products and (workspace/"references"/"manifest.json").is_file():
            def reference_client():
                nonlocal ref_client
                ref_client=Gemini(True,max_calls=min(2,max_calls),daily_budget=DailyBudget(workspace/"budget.sqlite3",limit),fallback_model="gemini-3.5-flash-lite")
                return ref_client
            try:ensure_profile(workspace,reference_client)
            except (ProviderError,BudgetError,DailyLimit) as exc:
                state={"status":"paused","reason":str(exc),"calls":ref_client.calls if ref_client else 0,"stage":"reference_analysis","provider_events":getattr(ref_client,"events",[])}
                write_json(workspace/"last-tick.json",state);return state
        profile=getattr(client,"reference_profile",None) if client else (load_profile(profile_path) if profile_path.is_file() else None)
        pending=[];active=set()
        ref_calls=ref_client.calls if ref_client else 0
        for p in products:
            _,_,fp=load_product(p)
            fp=effective_fingerprint(fp,profile)
            active.add(fp)
            if any(not (out/fp[:24]/f"variant-{i}"/"receipt.json").exists() for i in range(1,variants+1)):
                pending.append(p)
        stock=inventory(out,active)
        if stock>=stock_target or not pending or max_calls-ref_calls<3:
            state={"status":"stock_target_reached" if stock>=stock_target else ("no_pending_inputs" if not pending else "paused"),"stock":stock,"calls":ref_calls}
            write_json(workspace/"last-tick.json",state);return state
        client=client or Gemini(True,max_calls=max_calls-ref_calls,daily_budget=DailyBudget(workspace/"budget.sqlite3",limit),transient_retry=1,reference_profile=profile_path if profile_path.is_file() else None,fallback_model="gemini-3.5-flash-lite")
        state={"status":"completed"}
        try:
            batch(pending[:1],out,client,variants,1)
        except (ProviderError,BudgetError,DailyLimit) as exc:
            state={"status":"paused","reason":str(exc)}
        state.update(stock=inventory(out,active),calls=client.calls+ref_calls,usage={k:v+(ref_client.usage.get(k,0) if ref_client else 0) for k,v in client.usage.items()},provider_events=getattr(ref_client,"events",[])+getattr(client,"events",[]))
        write_json(workspace/"last-tick.json",state)
        return state
def main():
    p=argparse.ArgumentParser();p.add_argument("--workspace",type=Path,required=True);p.add_argument("--daily-limit",type=int,default=24);p.add_argument("--stock-target",type=int,default=30);p.add_argument("--max-calls",type=int,default=8);p.add_argument("--variants",type=int,default=3);p.add_argument("--allow-api",action="store_true");a=p.parse_args()
    if not a.allow_api:p.error("Explicit API authorization required")
    r=tick(a.workspace,a.daily_limit,a.stock_target,a.max_calls,a.variants)
    print(json.dumps({k:v for k,v in r.items() if k!="usage"}))
if __name__=="__main__":main()
