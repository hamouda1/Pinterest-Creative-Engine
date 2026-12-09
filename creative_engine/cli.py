import argparse,json
from pathlib import Path
from .gemini import plan_design
from .render import render

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--product",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--allow-api",action="store_true")
    args=p.parse_args()
    if not args.allow_api: p.error("API use must be explicitly authorized")
    data=json.loads(args.product.read_text(encoding="utf-8"))
    assets={k:(args.product.parent/v).resolve() for k,v in data["assets"].items()}
    plan=plan_design(data["product"],assets,allow_api=True)
    render(plan,assets,args.output)
    args.output.with_suffix(".layout.json").write_text(json.dumps(plan,indent=2),encoding="utf-8")
    print("Design rendered; human review required.")
if __name__=="__main__": main()
