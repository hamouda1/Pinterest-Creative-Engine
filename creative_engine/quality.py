"""Independent hard gate; AI acceptance alone never authorizes publication."""
from .layout import keys
CRITERIA=("composition","readability","product_fidelity","editorial_value","truthfulness","product_prominence","click_intent","non_ad_aesthetic")
def review_verdict(value):
    if not isinstance(value,dict):raise ValueError("Review must be an object")
    keys(value,["scores","blockers","feedback","verdict"],["evidence","biggest_weakness"])
    scores=value["scores"]
    if not isinstance(scores,dict):raise ValueError("Scores must be an object")
    if set(scores)!=set(CRITERIA):raise ValueError("Review score keys mismatch: missing "+",".join(sorted(set(CRITERIA)-set(scores)))+"; extra count "+str(len(set(scores)-set(CRITERIA))))
    if any(type(v) is not int or not 0<=v<=10 for v in scores.values()): raise ValueError("Invalid review scores")
    if not isinstance(value["blockers"],list) or len(value["blockers"])>15 or any(not isinstance(x,str) or len(x)>400 for x in value["blockers"]): raise ValueError("Invalid blockers")
    if not isinstance(value["feedback"],str) or len(value["feedback"])>2000 or value["verdict"] not in ("accept","revise"): raise ValueError("Invalid review")
    accepted=value["verdict"]=="accept" and not value["blockers"] and min(scores.values())>=7 and sum(scores.values())>=8*len(CRITERIA) and scores["product_fidelity"]>=8 and scores["truthfulness"]>=8 and scores["product_prominence"]>=8 and scores["click_intent"]>=8 and scores["non_ad_aesthetic"]>=8
    return accepted

def validate_evidence(value):
    review_verdict(value)
    evidence=value.get("evidence")
    if not isinstance(evidence,dict) or set(evidence)!=set(CRITERIA):raise ValueError("Missing visual review evidence")
    if any(not isinstance(v,str) or not 16<=len(v.strip())<=600 for v in evidence.values()):raise ValueError("Review evidence too vague")
    if not isinstance(value.get("biggest_weakness"),str) or not 12<=len(value["biggest_weakness"].strip())<=600:raise ValueError("Missing concrete weakness")
    return value
