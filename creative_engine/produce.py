import argparse
from pathlib import Path
from .gemini import Gemini,BudgetError,ProviderError
from .pipeline import batch
from .handoff import approve
from .budget import DailyBudget,DailyLimit,output_lock
def main():
    p=argparse.ArgumentParser(description="Independent creative engine. No publishing.")
    sub=p.add_subparsers(dest="action",required=True)
    b=sub.add_parser("batch")
    b.add_argument("--product",type=Path,action="append",required=True)
    b.add_argument("--out",type=Path,default=Path("out/batch"))
    b.add_argument("--variants",type=int,default=3)
    b.add_argument("--corrections",type=int,default=1)
    b.add_argument("--max-calls",type=int,required=True)
    b.add_argument("--fallback-model",choices=("gemini-3.5-flash-lite","gemini-3.6-flash"))
    b.add_argument("--reference-profile",type=Path)
    b.add_argument("--allow-api",action="store_true")
    b.add_argument("--transient-retry",type=int,choices=(0,1),default=0)
    b.add_argument("--daily-limit",type=int,default=24)
    b.add_argument("--budget-db",type=Path,default=Path("private/request-budget.sqlite3"))
    a=sub.add_parser("approve")
    a.add_argument("--folder",type=Path,required=True)
    a.add_argument("--destination",type=Path,required=True)
    a.add_argument("--product-id",required=True)
    a.add_argument("--board-id",required=True)
    a.add_argument("--reviewer",required=True)
    a.add_argument("--confirm-rights",action="store_true")
    args=p.parse_args()
    if args.action=="approve":
        approve(args.folder,args.destination,args.product_id,args.board_id,args.reviewer,args.confirm_rights)
        print("Human-approved local asset exported. No publication.")
        return
    if not args.allow_api: p.error("Explicit API authorization required")
    client=Gemini(allow_api=True,max_calls=args.max_calls,daily_budget=DailyBudget(args.budget_db,args.daily_limit),transient_retry=args.transient_retry,reference_profile=args.reference_profile,fallback_model=args.fallback_model)
    try:
        with output_lock(args.out):
            records=batch(args.product,args.out,client,args.variants,args.corrections)
    except (BudgetError,ProviderError,DailyLimit) as exc:
        print(str(exc)); raise SystemExit(2) from None
    print(f"Completed {len(records)} variants; {sum(r['status']=='review_passed' for r in records)} passed AI review; {client.calls} requests. Human approval still required.")
if __name__=="__main__": main()
