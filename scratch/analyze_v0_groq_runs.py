import os, sys, json, glob
from pathlib import Path
from eval_artifacts.compute_metrics import load_gold_dataset, is_abstention_text

gold_list = load_gold_dataset()
gold_map = {q["question_id"]: q for q in gold_list}

for r_name in ["groq_run_1", "groq_run_2"]:
    r_dir = Path("results/v0_13docs") / r_name
    if not r_dir.exists():
        continue
    files = sorted(list(r_dir.glob("Q*.json")))
    if len(files) < 20:
        continue
    
    answered_count = 0
    correct_strict = 0
    correct_lenient = 0
    false_abstentions = 0
    correct_abstentions = 0
    incorrect_answers = 0
    
    for f in files:
        rec = json.load(open(f, "r", encoding="utf-8"))
        qid = rec["question_id"]
        gold = gold_map[qid]
        ans = rec.get("generated_answer", "")
        abstained = is_abstention_text(ans)
        
        kws = gold.get("acceptable_keywords", [])
        found_kw = [kw for kw in kws if str(kw).lower() in ans.lower()]
        
        if gold["answerable"]:
            if abstained:
                false_abstentions += 1
            else:
                answered_count += 1
                if kws and len(found_kw) == len(kws):
                    correct_strict += 1
                    correct_lenient += 1
                elif found_kw:
                    correct_lenient += 1
                elif not kws:
                    correct_lenient += 1
                else:
                    incorrect_answers += 1
        else:
            if abstained:
                correct_abstentions += 1
            else:
                incorrect_answers += 1
                
    cov = answered_count / 17.0
    prec_strict = correct_strict / answered_count if answered_count > 0 else 0.0
    prec_lenient = correct_lenient / answered_count if answered_count > 0 else 0.0
    
    print(f"=== {r_name} (V0 on Groq qwen/qwen3.8-27b) ===")
    print(f"  Total queries       : 20 (17 ans, 3 unans)")
    print(f"  Answered queries    : {answered_count} / 17")
    print(f"  Coverage            : {cov:.4f} ({answered_count}/17)")
    print(f"  False Abstentions   : {false_abstentions} / 17")
    print(f"  Correct Abstentions : {correct_abstentions} / 3")
    print(f"  Correct (Strict)    : {correct_strict}")
    print(f"  Correct (Lenient)   : {correct_lenient}")
    print(f"  Incorrect Answers   : {incorrect_answers}")
    print(f"  Precision (Strict)  : {prec_strict:.4f} ({correct_strict}/{answered_count})")
    print(f"  Precision (Lenient) : {prec_lenient:.4f} ({correct_lenient}/{answered_count})")
