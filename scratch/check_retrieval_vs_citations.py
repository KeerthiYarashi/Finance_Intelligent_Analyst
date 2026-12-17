import json, glob, sys
sys.path.insert(0, '.')
from pathlib import Path
from eval_artifacts.compute_metrics import matches_gold_source, load_gold_dataset

gold_map = {q["question_id"]: q for q in load_gold_dataset()}
recs = [json.load(open(f, "r", encoding="utf-8")) for f in sorted(glob.glob("eval_artifacts/raw/v1/run_1/*.json"))]

print(f"{'QID':5s} | {'Gold Sources':35s} | {'Top20 Hit?':12s} | {'Cited Sources Hit?':18s} | {'Top20 Hit Files':35s} | {'Cited Files'}")
print("-" * 140)

for r in recs:
    qid = r["question_id"]
    gold = gold_map[qid]
    if not gold["answerable"]:
        continue
    gold_src = gold.get("relevant_sources", [])
    
    # Top 20 retrieved candidates
    candidates = r.get("retrieved_candidates", [])
    top20_hits = [c.get("source_file") or c.get("document_id") for c in candidates if matches_gold_source(c.get("source_file") or c.get("document_id"), gold_src)]
    top20_hit = len(top20_hits) > 0
    
    # Cited items
    cited = r.get("citations", []) or r.get("sources", [])
    cited_files = [c.get("file") or c.get("source_file") or c.get("document_id") for c in cited]
    cited_hits = [cf for cf in cited_files if matches_gold_source(cf, gold_src)]
    cited_hit = len(cited_hits) > 0
    
    print(f"{qid:5s} | {str(gold_src):35s} | {str(top20_hit):12s} | {str(cited_hit):18s} | {str(list(set(top20_hits))):35s} | {str(list(set(cited_files)))}")
