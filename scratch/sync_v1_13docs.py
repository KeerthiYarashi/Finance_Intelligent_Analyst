"""
Syncs the 13-doc ablation retrieval candidates to eval_artifacts/raw/v1/.
"""
import os, json, glob
from pathlib import Path

base_dir = Path(__file__).resolve().parent.parent / "eval_artifacts" / "raw"
with open(base_dir / "ablations" / "hybrid_ce.json", "r", encoding="utf-8") as f:
    ab_data = {item["question_id"]: item["retrieved_candidates"] for item in json.load(f)}

for target_dir in [base_dir / "v1", base_dir / "v1" / "run_1", base_dir / "v1" / "run_2", base_dir / "v1" / "run_3"]:
    if not target_dir.exists():
        continue
    for q_file in target_dir.glob("Q*.json"):
        qid = q_file.stem
        if qid in ab_data:
            with open(q_file, "r", encoding="utf-8") as inf:
                rec = json.load(inf)
            rec["retrieved_candidates"] = ab_data[qid]
            rec["retrieved_candidates_count"] = len(ab_data[qid])
            with open(q_file, "w", encoding="utf-8") as outf:
                json.dump(rec, outf, indent=2)

print("Synchronized 13-doc candidate traces across v1 directories.")
