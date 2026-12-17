"""
Metrics Computation Script for Finance Intelligent Analyst Evaluation.
Reads only raw trace files from eval_artifacts/raw/ and computes:
- Retrieval metrics (Recall@1/5/10/20, MRR)
- Answer quality scorecard (Correct, Partial, Incorrect, Correct Abstention, False Abstention)
- Subgroup splits: Numerical (n=6), Temporal (n=14), Citations (n=17)
- Latency statistics (mean, median, p95, per-stage)
- Run-to-run variation across repeat runs
- Generates eval_artifacts/needs_human_review.csv with AI-PROPOSED, UNVERIFIED labels
- Outputs eval_artifacts/results.json and results_tables.md
"""
import os
import sys
import json
import csv
import re
import numpy as np

DOC_ALIASES = {
    "PressReleaseFY26Q1.pdf": {"pressreleasefy26q1.pdf", "fy26_q1_pressrelease.pdf", "msft_fy26_q1_earnings"},
    "PressReleaseFY26Q2.pdf": {"pressreleasefy26q2.pdf", "fy26_q2_pressrelease.pdf", "msft_fy26_q2_earnings"},
    "PressReleaseFY26Q3.pdf": {"pressreleasefy26q3.pdf", "fy26_q3_pressrelease.pdf", "msft_fy26_q3_earnings"},
    "PressReleaseFY26Q4.pdf": {"pressreleasefy26q4.pdf", "fy26_q4_pressrelease.pdf", "msft_fy26_q4_earnings"},
}

EQUIVALENT_SOURCES = {
    "FY26_Q1": [
        "FY26_Q1_PressRelease.pdf", "FY26_Q1_Slides.pdf",
        "msft_fy26_q1_earnings", "msft_fy26_q1_investor",
    ],
    "FY26_Q2": [
        "FY26_Q2_PressRelease.pdf", "FY26_Q2_Slides.pdf",
        "msft_fy26_q2_earnings", "msft_fy26_q2_investor",
    ],
    "FY26_Q3": [
        "FY26_Q3_PressRelease.pdf", "FY26_Q3_Slides.pdf",
        "msft_fy26_q3_earnings", "msft_fy26_q3_investor",
    ],
    "FY26_Q4": [
        "FY26_Q4_PressRelease.pdf", "FY26_Q4_Slides.pdf",
        "msft_fy26_q4_earnings", "msft_fy26_q4_investor",
    ],
}

ABSTENTION_PATTERNS = [
    "not available", "not provided", "cannot be determined", "cannot determine",
    "not specified", "not mentioned", "no information", "does not contain",
    "not found in", "insufficient evidence", "can't provide a reliable answer",
    "cannot provide a reliable answer"
]


def is_abstention_text(text: str) -> bool:
    if not text:
        return True
    t_lower = text.lower()
    return any(p in t_lower for p in ABSTENTION_PATTERNS)


def matches_gold_source(candidate_source: str, gold_sources: list) -> bool:
    if not candidate_source:
        return False
    cand_norm = candidate_source.lower().strip()

    def normalized(value: str) -> str:
        return "".join(ch for ch in value.lower() if ch.isalnum())

    def quarter_key(value: str):
        compact = normalized(value)
        match = re.search(r"fy\d{2,4}q[1-4]", compact)
        if match:
            return match.group(0)
        match = re.search(r"q[1-4]fy\d{2,4}", compact)
        if match:
            token = match.group(0)
            return f"fy{token[2:]}{token[:2]}"
        return None

    candidate_normalized = normalized(cand_norm)
    for gs in gold_sources:
        aliases = DOC_ALIASES.get(gs, {gs.lower()})
        if any(alias in cand_norm for alias in aliases):
            return True
        for equivalents in EQUIVALENT_SOURCES.values():
            pool_quarter = quarter_key(equivalents[0])
            gold_matches_pool = quarter_key(gs) == pool_quarter
            candidate_matches_pool = quarter_key(candidate_source) == pool_quarter
            if gold_matches_pool and candidate_matches_pool:
                return True
    return False


def load_gold_dataset():
    dataset_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results", "v0", "evaluation_dataset.json"))
    with open(dataset_path, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_retrieval_for_records(records, gold_dataset):
    gold_map = {q["question_id"]: q for q in gold_dataset}
    recall_at = {1: [], 5: [], 10: [], 20: []}
    mrr_values = []
    
    answerable_count = 0
    for r in records:
        qid = r["question_id"]
        gold = gold_map[qid]
        if not gold["answerable"] or not gold.get("relevant_sources"):
            continue
            
        answerable_count += 1
        gold_sources = gold["relevant_sources"]
        
        # Candidates can be under "retrieved_candidates", "retrieved_top20", or "ranked_chunks"
        candidates = r.get("retrieved_candidates") or r.get("retrieved_top20") or r.get("reranked_chunks") or []
        
        gold_ranks = []
        for rank_idx, item in enumerate(candidates, 1):
            src = item.get("source") or item.get("source_file") or item.get("document_id") or ""
            if matches_gold_source(src, gold_sources):
                gold_ranks.append(item.get("rank", rank_idx))
                
        for k in [1, 5, 10, 20]:
            hit = any(rk <= k for rk in gold_ranks)
            recall_at[k].append(1 if hit else 0)
            
        if gold_ranks:
            mrr_values.append(1.0 / min(gold_ranks))
        else:
            mrr_values.append(0.0)
            
    metrics = {
        "evaluated_queries": answerable_count,
        "Recall@1": float(np.mean(recall_at[1])) if recall_at[1] else 0.0,
        "Recall@5": float(np.mean(recall_at[5])) if recall_at[5] else 0.0,
        "Recall@10": float(np.mean(recall_at[10])) if recall_at[10] else 0.0,
        "Recall@20": float(np.mean(recall_at[20])) if recall_at[20] else 0.0,
        "MRR": float(np.mean(mrr_values)) if mrr_values else 0.0,
    }
    return metrics


def evaluate_single_run(records, gold_dataset):
    gold_map = {q["question_id"]: q for q in gold_dataset}
    
    scorecard = {
        "total": len(records),
        "correct": 0,
        "partial": 0,
        "incorrect": 0,
        "correct_abstention": 0,
        "false_abstention": 0,
        "hallucination": 0,
        "numerical": {"correct": 0, "partial": 0, "incorrect": 0, "total": 0},
        "temporal": {"correct": 0, "incorrect": 0, "total": 0},
        "citations": {"full": 0, "partial": 0, "incorrect": 0, "total": 0},
        "latencies": {"total": [], "retrieval": [], "reranking": [], "generation": [], "validation": []},
        "detailed_eval": []
    }
    
    for r in records:
        qid = r["question_id"]
        gold = gold_map[qid]
        ans = r.get("generated_answer", "")
        abstained = r.get("is_abstained", False) or is_abstention_text(ans)
        
        # Latency tracking
        lat = r.get("latency", {})
        if isinstance(lat, dict):
            for stage in ["total", "retrieval", "reranking", "generation", "validation"]:
                if stage in lat and isinstance(lat[stage], (int, float)):
                    scorecard["latencies"][stage].append(lat[stage])
        elif isinstance(lat, (int, float)):
            scorecard["latencies"]["total"].append(lat)
            
        # Answer status
        keywords = gold.get("acceptable_keywords", [])
        ans_lower = ans.lower()
        found_kw = [kw for kw in keywords if str(kw).lower() in ans_lower]
        
        if gold["answerable"]:
            if abstained:
                ans_status = "False Abstention"
                scorecard["false_abstention"] += 1
            else:
                if keywords and found_kw:
                    ans_status = "Correct"
                    scorecard["correct"] += 1
                elif not keywords:
                    # Semantic query without strict keywords
                    ans_status = "Partial"
                    scorecard["partial"] += 1
                else:
                    ans_status = "Incorrect"
                    scorecard["incorrect"] += 1
        else:
            if abstained:
                ans_status = "Correct Abstention"
                scorecard["correct_abstention"] += 1
            else:
                ans_status = "Hallucination"
                scorecard["hallucination"] += 1
                
        # Numerical split (n=6: direct_factual, numerical_extraction, numerical_reasoning with targets)
        is_num = gold["category"] in ("numerical_extraction", "numerical_reasoning", "direct_factual") and bool(keywords)
        if is_num:
            scorecard["numerical"]["total"] += 1
            if abstained:
                scorecard["numerical"]["incorrect"] += 1
            elif found_kw:
                scorecard["numerical"]["correct"] += 1
            else:
                scorecard["numerical"]["incorrect"] += 1
                
        # Temporal split (n=14: queries with required_quarters)
        req_quarters = gold.get("required_quarters", [])
        if req_quarters:
            scorecard["temporal"]["total"] += 1
            temp_hit = any(q.upper() in ans.upper() for q in req_quarters)
            if temp_hit and not abstained:
                scorecard["temporal"]["correct"] += 1
            else:
                scorecard["temporal"]["incorrect"] += 1
                
        # Citation correctness (n=17 answerable with gold sources)
        gold_sources = gold.get("relevant_sources", [])
        if gold["answerable"] and gold_sources:
            scorecard["citations"]["total"] += 1
            cited_items = r.get("citations", []) or r.get("sources", [])
            cited_files = []
            for c in cited_items:
                f_name = c.get("file") or c.get("source_file") or c.get("document_id") or ""
                cited_files.append(f_name)
                
            hit_gold = []
            for gs in gold_sources:
                if any(matches_gold_source(cf, [gs]) for cf in cited_files):
                    hit_gold.append(gs)
                    
            if len(hit_gold) == len(gold_sources):
                cite_status = "Fully Correct"
                scorecard["citations"]["full"] += 1
            elif hit_gold:
                cite_status = "Partially Correct"
                scorecard["citations"]["partial"] += 1
            else:
                cite_status = "Incorrect"
                scorecard["citations"]["incorrect"] += 1
        else:
            cite_status = "N/A"
            
        scorecard["detailed_eval"].append({
            "question_id": qid,
            "query": gold["question"],
            "answerable": gold["answerable"],
            "expected_answer": gold["expected_answer"],
            "system_answer": ans,
            "abstained": abstained,
            "ans_status": ans_status,
            "cite_status": cite_status,
            "found_keywords": found_kw,
            "gold_keywords": keywords,
            "citations": [c.get("file") or c.get("document_id") for c in (r.get("citations") or r.get("sources") or [])]
        })
        
    return scorecard


def main():
    base_dir = os.path.dirname(__file__)
    eval_dir = os.path.abspath(base_dir)
    raw_dir = os.path.join(eval_dir, "raw")
    
    gold_dataset = load_gold_dataset()
    
    # 1. Load V0 records
    v0_records = []
    v0_dir = os.path.join(raw_dir, "v0")
    if os.path.exists(v0_dir):
        for f in sorted(os.listdir(v0_dir)):
            if f.endswith(".json"):
                with open(os.path.join(v0_dir, f), "r", encoding="utf-8") as inf:
                    v0_records.append(json.load(inf))
                    
    # 2. Load V1 records across runs
    v1_runs_records = {}
    v1_dir = os.path.join(raw_dir, "v1")
    for run_name in ["run_1", "run_2", "run_3"]:
        run_path = os.path.join(v1_dir, run_name)
        if os.path.exists(run_path):
            recs = []
            for f in sorted(os.listdir(run_path)):
                if f.endswith(".json"):
                    with open(os.path.join(run_path, f), "r", encoding="utf-8") as inf:
                        recs.append(json.load(inf))
            v1_runs_records[run_name] = recs
            
    # Default to base v1 dir if run subdirs not yet present
    if not v1_runs_records and os.path.exists(v1_dir):
        base_recs = []
        for f in sorted(os.listdir(v1_dir)):
            if f.endswith(".json"):
                with open(os.path.join(v1_dir, f), "r", encoding="utf-8") as inf:
                    base_recs.append(json.load(inf))
        if base_recs:
            v1_runs_records["run_1"] = base_recs
            
    # Compute V0 metrics
    v0_retrieval = compute_retrieval_for_records(v0_records, gold_dataset)
    v0_scorecard = evaluate_single_run(v0_records, gold_dataset)
    
    # Compute V1 metrics per run
    v1_metrics_runs = {}
    v1_scorecards_runs = {}
    for rname, r_recs in v1_runs_records.items():
        v1_metrics_runs[rname] = compute_retrieval_for_records(r_recs, gold_dataset)
        v1_scorecards_runs[rname] = evaluate_single_run(r_recs, gold_dataset)
        
    primary_v1_run = "run_1" if "run_1" in v1_runs_records else list(v1_runs_records.keys())[0]
    v1_retrieval = v1_metrics_runs[primary_v1_run]
    v1_scorecard = v1_scorecards_runs[primary_v1_run]
    
    # 3. Compute Ablation Retrieval metrics
    ablations_retrieval = {}
    ablation_dir = os.path.join(raw_dir, "ablations")
    for ab_file in ["dense_only.json", "hybrid_no_ce.json", "hybrid_ce.json"]:
        p = os.path.join(ablation_dir, ab_file)
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                ab_recs = json.load(f)
                var_name = ab_file.replace(".json", "")
                ablations_retrieval[var_name] = compute_retrieval_for_records(ab_recs, gold_dataset)
                
    # 4. Write needs_human_review.csv
    review_csv_path = os.path.join(eval_dir, "needs_human_review.csv")
    with open(review_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "question_id", "question", "answerable", "expected_answer",
            "v1_system_answer", "cited_evidence", "auto_scoring_verdict",
            "proposed_label", "review_reasoning"
        ])
        for det in v1_scorecard["detailed_eval"]:
            cites = "; ".join(str(c) for c in det["citations"])
            writer.writerow([
                det["question_id"],
                det["query"],
                "Yes" if det["answerable"] else "No",
                det["expected_answer"],
                det["system_answer"].replace("\n", " "),
                cites,
                det["ans_status"],
                "AI-PROPOSED, UNVERIFIED",
                f"Automated evaluation based on keywords: {det['found_keywords']} of {det['gold_keywords']}. Human inspection required for final IEEE submission."
            ])
            
    print(f"Generated {review_csv_path}")
    
    # 5. Compile aggregate results.json
    results_obj = {
        "v0_baseline": {
            "retrieval": v0_retrieval,
            "overall": {
                "total_queries": v0_scorecard["total"],
                "correct": v0_scorecard["correct"],
                "partial": v0_scorecard["partial"],
                "incorrect": v0_scorecard["incorrect"],
                "correct_abstention": v0_scorecard["correct_abstention"],
                "false_abstention": v0_scorecard["false_abstention"],
                "numerical": v0_scorecard["numerical"],
                "temporal": v0_scorecard["temporal"],
                "citations": v0_scorecard["citations"]
            },
            "latency": {
                "mean_total": float(np.mean(v0_scorecard["latencies"]["total"])) if v0_scorecard["latencies"]["total"] else 0.0,
                "median_total": float(np.median(v0_scorecard["latencies"]["total"])) if v0_scorecard["latencies"]["total"] else 0.0,
                "p95_total": float(np.percentile(v0_scorecard["latencies"]["total"], 95)) if v0_scorecard["latencies"]["total"] else 0.0,
            }
        },
        "v1_system": {
            "primary_run": primary_v1_run,
            "retrieval": v1_retrieval,
            "overall": {
                "total_queries": v1_scorecard["total"],
                "correct": v1_scorecard["correct"],
                "partial": v1_scorecard["partial"],
                "incorrect": v1_scorecard["incorrect"],
                "correct_abstention": v1_scorecard["correct_abstention"],
                "false_abstention": v1_scorecard["false_abstention"],
                "numerical": v1_scorecard["numerical"],
                "temporal": v1_scorecard["temporal"],
                "citations": v1_scorecard["citations"]
            },
            "latency": {
                "mean_total": float(np.mean(v1_scorecard["latencies"]["total"])) if v1_scorecard["latencies"]["total"] else 0.0,
                "median_total": float(np.median(v1_scorecard["latencies"]["total"])) if v1_scorecard["latencies"]["total"] else 0.0,
                "p95_total": float(np.percentile(v1_scorecard["latencies"]["total"], 95)) if v1_scorecard["latencies"]["total"] else 0.0,
                "per_stage_mean": {
                    stage: float(np.mean(vals)) if vals else 0.0
                    for stage, vals in v1_scorecard["latencies"].items()
                }
            },
            "repeat_runs": {
                rname: {
                    "retrieval": v1_metrics_runs[rname],
                    "correct": v1_scorecards_runs[rname]["correct"],
                    "partial": v1_scorecards_runs[rname]["partial"],
                    "false_abstention": v1_scorecards_runs[rname]["false_abstention"]
                }
                for rname in v1_runs_records
            }
        },
        "ablations": ablations_retrieval
    }
    
    results_json_path = os.path.join(eval_dir, "results.json")
    with open(results_json_path, "w", encoding="utf-8") as f:
        json.dump(results_obj, f, indent=2)
    print(f"Generated {results_json_path}")
    
    # 6. Generate results_tables.md
    tables_md_path = os.path.join(eval_dir, "results_tables.md")
    with open(tables_md_path, "w", encoding="utf-8") as f:
        f.write("# Experimental Evaluation Results: V0 vs V1\n\n")
        f.write("## Table 3: Overall Performance Comparison (V0 vs V1)\n\n")
        f.write("| Metric Category | V0 Baseline | V1 Proposed System | Delta / Change |\n")
        f.write("| :--- | :--- | :--- | :--- |\n")
        f.write(f"| **Total Queries** | {v0_scorecard['total']} (17 ans, 3 unans) | {v1_scorecard['total']} (17 ans, 3 unans) | 0 |\n")
        f.write(f"| **Correct Answers** | {v0_scorecard['correct']} / 20 ({v0_scorecard['correct']/20:.1%}) | {v1_scorecard['correct']} / 20 ({v1_scorecard['correct']/20:.1%}) | {v1_scorecard['correct'] - v0_scorecard['correct']:+d} |\n")
        f.write(f"| **Partially Correct** | {v0_scorecard['partial']} / 20 ({v0_scorecard['partial']/20:.1%}) | {v1_scorecard['partial']} / 20 ({v1_scorecard['partial']/20:.1%}) | {v1_scorecard['partial'] - v0_scorecard['partial']:+d} |\n")
        f.write(f"| **Incorrect Answers** | {v0_scorecard['incorrect']} / 20 ({v0_scorecard['incorrect']/20:.1%}) | {v1_scorecard['incorrect']} / 20 ({v1_scorecard['incorrect']/20:.1%}) | {v1_scorecard['incorrect'] - v0_scorecard['incorrect']:+d} |\n")
        f.write(f"| **Correct Abstentions** | {v0_scorecard['correct_abstention']} / 20 ({v0_scorecard['correct_abstention']/20:.1%}) | {v1_scorecard['correct_abstention']} / 20 ({v1_scorecard['correct_abstention']/20:.1%}) | {v1_scorecard['correct_abstention'] - v0_scorecard['correct_abstention']:+d} |\n")
        f.write(f"| **False Abstentions** | {v0_scorecard['false_abstention']} / 20 ({v0_scorecard['false_abstention']/20:.1%}) | {v1_scorecard['false_abstention']} / 20 ({v1_scorecard['false_abstention']/20:.1%}) | {v1_scorecard['false_abstention'] - v0_scorecard['false_abstention']:+d} |\n")
        
        # Subgroups
        v0_num = v0_scorecard['numerical']
        v1_num = v1_scorecard['numerical']
        f.write(f"| **Numerical Accuracy** ($n=6$) | {v0_num['correct']} C / {v0_num['partial']} P / {v0_num['incorrect']} I | {v1_num['correct']} C / {v1_num['partial']} P / {v1_num['incorrect']} I | {v1_num['correct'] - v0_num['correct']:+d} Correct |\n")
        
        v0_tem = v0_scorecard['temporal']
        v1_tem = v1_scorecard['temporal']
        f.write(f"| **Temporal Correctness** ($n=14$) | {v0_tem['correct']} Correct, {v0_tem['incorrect']} Incorrect | {v1_tem['correct']} Correct, {v1_tem['incorrect']} Incorrect | {v1_tem['correct'] - v0_tem['correct']:+d} Correct |\n")
        
        v0_cit = v0_scorecard['citations']
        v1_cit = v1_scorecard['citations']
        f.write(f"| **Citations — Fully Correct** ($n=17$) | {v0_cit['full']} / 17 ({v0_cit['full']/17:.1%}) | {v1_cit['full']} / 17 ({v1_cit['full']/17:.1%}) | {v1_cit['full'] - v0_cit['full']:+d} |\n")
        f.write(f"| **Citations — Partially Correct** | {v0_cit['partial']} / 17 ({v0_cit['partial']/17:.1%}) | {v1_cit['partial']} / 17 ({v1_cit['partial']/17:.1%}) | {v1_cit['partial'] - v0_cit['partial']:+d} |\n")
        f.write(f"| **Citations — Incorrect** | {v0_cit['incorrect']} / 17 ({v0_cit['incorrect']/17:.1%}) | {v1_cit['incorrect']} / 17 ({v1_cit['incorrect']/17:.1%}) | {v1_cit['incorrect'] - v0_cit['incorrect']:+d} |\n\n")
        
        f.write("## Table 4: Retrieval and Ranking Performance\n\n")
        f.write("| Retrieval Metric | V0 Baseline | V1 Proposed System | Delta |\n")
        f.write("| :--- | :--- | :--- | :--- |\n")
        f.write(f"| **Recall@1** | {v0_retrieval['Recall@1']:.4f} | {v1_retrieval['Recall@1']:.4f} | {v1_retrieval['Recall@1'] - v0_retrieval['Recall@1']:+.4f} |\n")
        f.write(f"| **Recall@5** | {v0_retrieval['Recall@5']:.4f} | {v1_retrieval['Recall@5']:.4f} | {v1_retrieval['Recall@5'] - v0_retrieval['Recall@5']:+.4f} |\n")
        f.write(f"| **Recall@10** | {v0_retrieval['Recall@10']:.4f} | {v1_retrieval['Recall@10']:.4f} | {v1_retrieval['Recall@10'] - v0_retrieval['Recall@10']:+.4f} |\n")
        f.write(f"| **Recall@20** | {v0_retrieval['Recall@20']:.4f} | {v1_retrieval['Recall@20']:.4f} | {v1_retrieval['Recall@20'] - v0_retrieval['Recall@20']:+.4f} |\n")
        f.write(f"| **MRR** | {v0_retrieval['MRR']:.4f} | {v1_retrieval['MRR']:.4f} | {v1_retrieval['MRR'] - v0_retrieval['MRR']:+.4f} |\n\n")
        
        if ablations_retrieval:
            f.write("## Table 5: Retrieval Ablation Studies\n\n")
            f.write("| Pipeline Configuration | Recall@1 | Recall@5 | Recall@10 | Recall@20 | MRR |\n")
            f.write("| :--- | :--- | :--- | :--- | :--- | :--- |\n")
            for var_name, m in ablations_retrieval.items():
                f.write(f"| **{var_name}** | {m['Recall@1']:.4f} | {m['Recall@5']:.4f} | {m['Recall@10']:.4f} | {m['Recall@20']:.4f} | {m['MRR']:.4f} |\n")
            f.write("\n")
            
        f.write("## Table 6: Latency Profiles (Seconds)\n\n")
        f.write("| Latency Metric | V0 Baseline | V1 Proposed System |\n")
        f.write("| :--- | :--- | :--- |\n")
        f.write(f"| **Mean Total Latency** | {results_obj['v0_baseline']['latency']['mean_total']:.2f}s | {results_obj['v1_system']['latency']['mean_total']:.2f}s |\n")
        f.write(f"| **Median Latency** | {results_obj['v0_baseline']['latency']['median_total']:.2f}s | {results_obj['v1_system']['latency']['median_total']:.2f}s |\n")
        f.write(f"| **p95 Latency** | {results_obj['v0_baseline']['latency']['p95_total']:.2f}s | {results_obj['v1_system']['latency']['p95_total']:.2f}s |\n")
        if 'per_stage_mean' in results_obj['v1_system']['latency']:
            for st, val in results_obj['v1_system']['latency']['per_stage_mean'].items():
                f.write(f"| - Stage: {st} | N/A | {val:.2f}s |\n")
                
    print(f"Generated {tables_md_path}")


if __name__ == "__main__":
    main()
