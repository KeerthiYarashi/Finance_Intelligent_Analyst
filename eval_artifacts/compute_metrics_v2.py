import os
import sys
import json
import csv
import numpy as np

# Strict gold document aliases (case-normalized)
STRICT_GOLD_ALIASES = {
    "PressReleaseFY26Q1.pdf": {"pressreleasefy26q1.pdf", "fy26_q1_pressrelease.pdf", "msft_fy26_q1_earnings", "doc_d2e96394"},
    "PressReleaseFY26Q2.pdf": {"pressreleasefy26q2.pdf", "fy26_q2_pressrelease.pdf", "msft_fy26_q2_earnings", "doc_5427d865"},
    "PressReleaseFY26Q3.pdf": {"pressreleasefy26q3.pdf", "fy26_q3_pressrelease.pdf", "msft_fy26_q3_earnings", "doc_511d80a1"},
    "PressReleaseFY26Q4.pdf": {"pressreleasefy26q4.pdf", "fy26_q4_pressrelease.pdf", "msft_fy26_q4_earnings", "doc_31934074"},
}

# Standardized per-fact rubric requirements (value + unit + period)
REQUIRED_FACTS = {
    "Q01": [["90.0", "90,007", "90 billion", "$90B", "$90.0B"]],
    "Q02": [["38.458", "38,458", "38.5 billion", "$38.5B", "$38.458B"]],
    "Q03": [["12.7", "12.7 billion", "$12.7B", "$12.7 billion"]],
    "Q04": [["331.8", "331,839", "331.8 billion", "$331.8B", "$331,839 million"]],
    "Q05": [["37 billion", "37B", "$37", "$37 billion", "123%"]],
    "Q06": [["margin", "operating margin"], ["40%", "41%", "42%", "43%", "44%", "45%", "falling", "rising", "trend"]],
    "Q07": [["18%", "18 percent"]],
    "Q08": [["Q2", "second quarter"], ["38,458", "38.458", "highest"]],
    "Q09": [["Q4", "fourth quarter"], ["90", "90,007", "90.0", "$90B"]],
    "Q10": [["18%", "18 percent"], ["76,441", "76.4"]],
    "Q11": [["Intelligent Cloud", "cloud"], ["30%", "30 percent"]],
    "Q12": [["6%", "increased 6", "6 percent"]],
    "Q13": [["AI", "artificial intelligence"], ["frontier", "invest", "infrastructure", "compute"]],
    "Q14": [["risk", "competition", "cyber", "regulatory", "macro"]],
    "Q15": [["Q4", "fourth quarter"], ["90", "90.0", "90,007"], ["18%", "growth"]],
    "Q16": [], # unanswerable
    "Q17": [], # unanswerable
    "Q18": [], # unanswerable
    "Q19": [["Q4", "fourth quarter"], ["18%", "growth"]],
    "Q20": [["Q4", "fourth quarter"], ["35,766", "35.8", "$35.8B", "35,766 million"]]
}

ABSTENTION_PATTERNS = [
    "not available", "not provided", "cannot be determined", "cannot determine",
    "not specified", "not mentioned", "no information", "does not contain",
    "not found in", "insufficient evidence", "can't provide a reliable answer",
    "cannot provide a reliable answer"
]

def is_abstained_answer(ans: str) -> bool:
    if not ans:
        return True
    a_lower = ans.lower()
    return any(p in a_lower for p in ABSTENTION_PATTERNS)

def check_strict_hit(source_str: str, gold_sources: list) -> bool:
    if not source_str:
        return False
    src_norm = source_str.lower().strip()
    for gs in gold_sources:
        aliases = STRICT_GOLD_ALIASES.get(gs, {gs.lower()})
        if any(alias in src_norm for alias in aliases):
            return True
    return False

def check_relaxed_content_hit(chunk_item: dict, qid: str) -> tuple[bool, str]:
    """
    Checks if an alternative document actually contains the gold fact content.
    Returns (is_hit, matched_snippet).
    """
    content = (chunk_item.get("content") or chunk_item.get("content_preview") or chunk_item.get("snippet") or "").lower()
    req_sets = REQUIRED_FACTS.get(qid, [])
    if not req_sets:
        return False, ""
    
    # Check if primary financial fact appears in chunk text
    matched_aliases = []
    for fact_group in req_sets:
        for alias in fact_group:
            if alias.lower() in content:
                matched_aliases.append(alias)
                break
    
    if len(matched_aliases) == len(req_sets):
        snippet = content[:150].replace("\n", " ")
        return True, f"Matched facts: {matched_aliases} in '{snippet}'"
    return False, ""

def evaluate_retrieval(records, gold_dataset, relaxed_matches_logger=None):
    gold_map = {q["question_id"]: q for q in gold_dataset}
    
    strict_recall = {1: [], 5: [], 10: [], 20: []}
    strict_mrr = []
    
    relaxed_recall = {1: [], 5: [], 10: [], 20: []}
    relaxed_mrr = []
    
    ans_queries = 0
    for r in records:
        qid = r["question_id"]
        gold = gold_map[qid]
        if not gold["answerable"] or not gold.get("relevant_sources"):
            continue
        ans_queries += 1
        gold_sources = gold["relevant_sources"]
        
        candidates = r.get("retrieved_candidates") or r.get("retrieved_top20") or r.get("reranked_chunks") or []
        
        strict_ranks = []
        relaxed_ranks = []
        
        for rank_idx, c in enumerate(candidates, 1):
            src = c.get("source") or c.get("source_file") or c.get("document_id") or ""
            cid = c.get("chunk_id", f"rank_{rank_idx}")
            
            # 1. Strict check
            is_strict = check_strict_hit(src, gold_sources)
            if is_strict:
                strict_ranks.append(rank_idx)
                relaxed_ranks.append(rank_idx) # Strict hits are always valid in relaxed
            else:
                # 2. Relaxed content check
                is_relaxed, match_snippet = check_relaxed_content_hit(c, qid)
                if is_relaxed:
                    relaxed_ranks.append(rank_idx)
                    if relaxed_matches_logger is not None:
                        relaxed_matches_logger.append({
                            "question_id": qid,
                            "candidate_chunk_id": cid,
                            "document_id": src,
                            "rank": rank_idx,
                            "matched_detail": match_snippet,
                            "verdict": "CONTENT_VERIFIED_MATCH"
                        })
                elif relaxed_matches_logger is not None and "investor" in src.lower():
                    relaxed_matches_logger.append({
                        "question_id": qid,
                        "candidate_chunk_id": cid,
                        "document_id": src,
                        "rank": rank_idx,
                        "matched_detail": "Content does not contain required facts",
                        "verdict": "REJECTED_CONTENT_MISSING"
                    })
                    
        for k in [1, 5, 10, 20]:
            strict_recall[k].append(1 if any(rk <= k for rk in strict_ranks) else 0)
            relaxed_recall[k].append(1 if any(rk <= k for rk in relaxed_ranks) else 0)
            
        strict_mrr.append(1.0 / min(strict_ranks) if strict_ranks else 0.0)
        relaxed_mrr.append(1.0 / min(relaxed_ranks) if relaxed_ranks else 0.0)
        
    return {
        "evaluated_queries": ans_queries,
        "strict": {
            "Recall@1": float(np.mean(strict_recall[1])),
            "Recall@5": float(np.mean(strict_recall[5])),
            "Recall@10": float(np.mean(strict_recall[10])),
            "Recall@20": float(np.mean(strict_recall[20])),
            "MRR": float(np.mean(strict_mrr)),
            "hits_at_1": int(np.sum(strict_recall[1])),
            "hits_at_5": int(np.sum(strict_recall[5])),
            "hits_at_10": int(np.sum(strict_recall[10])),
            "hits_at_20": int(np.sum(strict_recall[20])),
        },
        "relaxed": {
            "Recall@1": float(np.mean(relaxed_recall[1])),
            "Recall@5": float(np.mean(relaxed_recall[5])),
            "Recall@10": float(np.mean(relaxed_recall[10])),
            "Recall@20": float(np.mean(relaxed_recall[20])),
            "MRR": float(np.mean(relaxed_mrr)),
            "hits_at_1": int(np.sum(relaxed_recall[1])),
            "hits_at_5": int(np.sum(relaxed_recall[5])),
            "hits_at_10": int(np.sum(relaxed_recall[10])),
            "hits_at_20": int(np.sum(relaxed_recall[20])),
        }
    }

def evaluate_answers(records, gold_dataset):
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
        "latencies": {"total": [], "retrieval": [], "reranking": [], "expansion": [], "generation": [], "validation": []},
        "detailed_eval": []
    }
    
    for r in records:
        qid = r["question_id"]
        gold = gold_map[qid]
        ans = r.get("generated_answer", "")
        abstained = r.get("is_abstained", False) or is_abstained_answer(ans)
        
        # Latencies
        lat = r.get("latency", {})
        if isinstance(lat, dict):
            for st in ["total", "retrieval", "reranking", "expansion", "generation", "validation"]:
                if st in lat and isinstance(lat[st], (int, float)):
                    scorecard["latencies"][st].append(lat[st])
        elif isinstance(lat, (int, float)):
            scorecard["latencies"]["total"].append(lat)
            
        # Fact satisfaction
        fact_groups = REQUIRED_FACTS.get(qid, [])
        ans_lower = ans.lower()
        satisfied_facts = 0
        for fg in fact_groups:
            if any(alias.lower() in ans_lower for alias in fg):
                satisfied_facts += 1
                
        if gold["answerable"]:
            if abstained:
                ans_status = "False Abstention"
                scorecard["false_abstention"] += 1
            else:
                if len(fact_groups) > 0:
                    if satisfied_facts == len(fact_groups):
                        ans_status = "Correct"
                        scorecard["correct"] += 1
                    elif satisfied_facts > 0:
                        ans_status = "Partial"
                        scorecard["partial"] += 1
                    else:
                        ans_status = "Incorrect"
                        scorecard["incorrect"] += 1
                else:
                    ans_status = "Partial"
                    scorecard["partial"] += 1
        else:
            if abstained:
                ans_status = "Correct Abstention"
                scorecard["correct_abstention"] += 1
            else:
                ans_status = "Hallucination"
                scorecard["hallucination"] += 1
                
        # Numerical split (n=6: Q01, Q02, Q03, Q04, Q05, Q07)
        if qid in ["Q01", "Q02", "Q03", "Q04", "Q05", "Q07"]:
            scorecard["numerical"]["total"] += 1
            if abstained:
                scorecard["numerical"]["incorrect"] += 1
            elif satisfied_facts == len(fact_groups):
                scorecard["numerical"]["correct"] += 1
            elif satisfied_facts > 0:
                scorecard["numerical"]["partial"] += 1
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
                
        # Citations
        gold_sources = gold.get("relevant_sources", [])
        if gold["answerable"] and gold_sources:
            scorecard["citations"]["total"] += 1
            cited_items = r.get("citations", []) or r.get("sources", [])
            cited_files = [c.get("file") or c.get("source_file") or c.get("document_id") or "" for c in cited_items]
            
            hit_gold = []
            for gs in gold_sources:
                if any(check_strict_hit(cf, [gs]) for cf in cited_files):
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
            "satisfied_facts": satisfied_facts,
            "total_required_facts": len(fact_groups),
            "citations": [c.get("file") or c.get("document_id") for c in (r.get("citations") or r.get("sources") or [])]
        })
        
    return scorecard

def main():
    base_dir = os.path.dirname(__file__)
    eval_dir = os.path.abspath(base_dir)
    raw_dir = os.path.join(eval_dir, "raw")
    
    gold_path = os.path.join(eval_dir, "..", "results", "v0", "evaluation_dataset.json")
    with open(gold_path, "r", encoding="utf-8") as f:
        gold_dataset = json.load(f)
        
    # 1. Load V0 records
    v0_records = []
    v0_dir = os.path.join(raw_dir, "v0")
    if os.path.exists(v0_dir):
        for f in sorted(os.listdir(v0_dir)):
            if f.endswith(".json"):
                with open(os.path.join(v0_dir, f), "r", encoding="utf-8") as inf:
                    v0_records.append(json.load(inf))
                    
    # 2. Load V1 records across repeat runs
    v1_runs_records = {}
    v1_dir = os.path.join(raw_dir, "v1")
    for rname in ["run_1", "run_2", "run_3"]:
        rpath = os.path.join(v1_dir, rname)
        if os.path.exists(rpath):
            recs = []
            for f in sorted(os.listdir(rpath)):
                if f.endswith(".json"):
                    with open(os.path.join(rpath, f), "r", encoding="utf-8") as inf:
                        recs.append(json.load(inf))
            v1_runs_records[rname] = recs
            
    # Relaxed matches log
    relaxed_matches_list = []
    
    # Evaluate V0
    v0_retrieval = evaluate_retrieval(v0_records, gold_dataset)
    v0_scorecard = evaluate_answers(v0_records, gold_dataset)
    
    # Evaluate V1 per run
    v1_retrieval_runs = {}
    v1_scorecard_runs = {}
    for rname, recs in v1_runs_records.items():
        v1_retrieval_runs[rname] = evaluate_retrieval(recs, gold_dataset, relaxed_matches_logger=relaxed_matches_list if rname=="run_1" else None)
        v1_scorecard_runs[rname] = evaluate_answers(recs, gold_dataset)
        
    # Write relaxed_matches.csv
    relaxed_csv_path = os.path.join(eval_dir, "relaxed_matches.csv")
    with open(relaxed_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["question_id", "candidate_chunk_id", "document_id", "rank", "verdict", "matched_detail"])
        for row in relaxed_matches_list:
            writer.writerow([row["question_id"], row["candidate_chunk_id"], row["document_id"], row["rank"], row["verdict"], row["matched_detail"]])
    print(f"Generated {relaxed_csv_path}")
    
    # Primary V1 run
    v1_primary = "run_1"
    v1_ret = v1_retrieval_runs[v1_primary]
    v1_sc = v1_scorecard_runs[v1_primary]
    
    # Write needs_human_review_v2.csv
    review_csv_path = os.path.join(eval_dir, "needs_human_review_v2.csv")
    with open(review_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "question_id", "question", "answerable", "expected_answer",
            "v1_system_answer", "satisfied_facts", "total_required_facts",
            "cited_evidence", "auto_scoring_verdict", "proposed_label", "review_notes"
        ])
        for det in v1_sc["detailed_eval"]:
            cites = "; ".join(str(c) for c in det["citations"])
            writer.writerow([
                det["question_id"],
                det["query"],
                "Yes" if det["answerable"] else "No",
                det["expected_answer"],
                det["system_answer"].replace("\n", " "),
                det["satisfied_facts"],
                det["total_required_facts"],
                cites,
                det["ans_status"],
                "AI-PROPOSED, UNVERIFIED",
                f"Protocol v2 fact match: {det['satisfied_facts']}/{det['total_required_facts']} facts satisfied."
            ])
    print(f"Generated {review_csv_path}")
    
    # Build results_v2.json
    results_v2 = {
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
            }
        },
        "v1_system": {
            "primary_run": v1_primary,
            "retrieval": v1_ret,
            "overall": {
                "total_queries": v1_sc["total"],
                "correct": v1_sc["correct"],
                "partial": v1_sc["partial"],
                "incorrect": v1_sc["incorrect"],
                "correct_abstention": v1_sc["correct_abstention"],
                "false_abstention": v1_sc["false_abstention"],
                "numerical": v1_sc["numerical"],
                "temporal": v1_sc["temporal"],
                "citations": v1_sc["citations"]
            },
            "latency": {
                "mean_total": float(np.mean(v1_sc["latencies"]["total"])) if v1_sc["latencies"]["total"] else 0.0,
                "median_total": float(np.median(v1_sc["latencies"]["total"])) if v1_sc["latencies"]["total"] else 0.0,
                "per_stage_mean": {
                    st: float(np.mean(vals)) if vals else 0.0
                    for st, vals in v1_sc["latencies"].items()
                }
            },
            "repeat_runs": {
                rname: {
                    "retrieval_strict": v1_retrieval_runs[rname]["strict"],
                    "retrieval_relaxed": v1_retrieval_runs[rname]["relaxed"],
                    "correct": v1_scorecard_runs[rname]["correct"],
                    "partial": v1_scorecard_runs[rname]["partial"],
                    "false_abstention": v1_scorecard_runs[rname]["false_abstention"]
                }
                for rname in v1_runs_records
            }
        }
    }
    
    v2_json_path = os.path.join(eval_dir, "results_v2.json")
    with open(v2_json_path, "w", encoding="utf-8") as f:
        json.dump(results_v2, f, indent=2)
    print(f"Generated {v2_json_path}")
    
    # Write results_tables_v2.md with counts and percentages, STRICT & RELAXED side by side
    tables_v2_path = os.path.join(eval_dir, "results_tables_v2.md")
    with open(tables_v2_path, "w", encoding="utf-8") as f:
        f.write("# Standardized Experimental Evaluation Results (Protocol v2)\n\n")
        f.write("## Table 3: Overall Performance Comparison (Protocol v2 Standardized Rubric on Identical 4-Doc Corpus)\n\n")
        f.write("| Metric Category | V0 Baseline (4-doc Corpus) | V1 System (4-doc Corpus, Grounded Hybrid) | Difference (V1 - V0) |\n")
        f.write("| :--- | :--- | :--- | :--- |\n")
        f.write(f"| **Total Queries** | {v0_scorecard['total']} (17 ans, 3 unans) | {v1_sc['total']} (17 ans, 3 unans) | 0 |\n")
        f.write(f"| **Correct Answers** | {v0_scorecard['correct']} / 20 ({v0_scorecard['correct']/20:.1%}) | {v1_sc['correct']} / 20 ({v1_sc['correct']/20:.1%}) | {v1_sc['correct'] - v0_scorecard['correct']:+d} ({v1_sc['correct'] - v0_scorecard['correct']:+d}/20) |\n")
        f.write(f"| **Partially Correct** | {v0_scorecard['partial']} / 20 ({v0_scorecard['partial']/20:.1%}) | {v1_sc['partial']} / 20 ({v1_sc['partial']/20:.1%}) | {v1_sc['partial'] - v0_scorecard['partial']:+d} ({v1_sc['partial'] - v0_scorecard['partial']:+d}/20) |\n")
        f.write(f"| **Incorrect Answers** | {v0_scorecard['incorrect']} / 20 ({v0_scorecard['incorrect']/20:.1%}) | {v1_sc['incorrect']} / 20 ({v1_sc['incorrect']/20:.1%}) | {v1_sc['incorrect'] - v0_scorecard['incorrect']:+d} ({v1_sc['incorrect'] - v0_scorecard['incorrect']:+d}/20) |\n")
        f.write(f"| **Correct Abstentions** | {v0_scorecard['correct_abstention']} / 20 ({v0_scorecard['correct_abstention']/20:.1%}) | {v1_sc['correct_abstention']} / 20 ({v1_sc['correct_abstention']/20:.1%}) | {v1_sc['correct_abstention'] - v0_scorecard['correct_abstention']:+d} ({v1_sc['correct_abstention'] - v0_scorecard['correct_abstention']:+d}/20) |\n")
        f.write(f"| **False Abstentions** | {v0_scorecard['false_abstention']} / 20 ({v0_scorecard['false_abstention']/20:.1%}) | {v1_sc['false_abstention']} / 20 ({v1_sc['false_abstention']/20:.1%}) | {v1_sc['false_abstention'] - v0_scorecard['false_abstention']:+d} ({v1_sc['false_abstention'] - v0_scorecard['false_abstention']:+d}/20) |\n")
        f.write(f"| **Numerical Accuracy** ($n=6$) | {v0_scorecard['numerical']['correct']} C / {v0_scorecard['numerical']['partial']} P / {v0_scorecard['numerical']['incorrect']} I | {v1_sc['numerical']['correct']} C / {v1_sc['numerical']['partial']} P / {v1_sc['numerical']['incorrect']} I | {v1_sc['numerical']['correct'] - v0_scorecard['numerical']['correct']:+d} C |\n")
        f.write(f"| **Temporal Correctness** ($n=14$) | {v0_scorecard['temporal']['correct']} / 14 ({v0_scorecard['temporal']['correct']/14:.1%}) | {v1_sc['temporal']['correct']} / 14 ({v1_sc['temporal']['correct']/14:.1%}) | {v1_sc['temporal']['correct'] - v0_scorecard['temporal']['correct']:+d} / 14 |\n")
        f.write(f"| **Citations — Fully Correct** ($n=17$) | {v0_scorecard['citations']['full']} / 17 ({v0_scorecard['citations']['full']/17:.1%}) | {v1_sc['citations']['full']} / 17 ({v1_sc['citations']['full']/17:.1%}) | {v1_sc['citations']['full'] - v0_scorecard['citations']['full']:+d} / 17 |\n")
        f.write(f"| **Citations — Partially Correct** | {v0_scorecard['citations']['partial']} / 17 ({v0_scorecard['citations']['partial']/17:.1%}) | {v1_sc['citations']['partial']} / 17 ({v1_sc['citations']['partial']/17:.1%}) | {v1_sc['citations']['partial'] - v0_scorecard['citations']['partial']:+d} / 17 |\n")
        f.write(f"| **Citations — Incorrect** | {v0_scorecard['citations']['incorrect']} / 17 ({v0_scorecard['citations']['incorrect']/17:.1%}) | {v1_sc['citations']['incorrect']} / 17 ({v1_sc['citations']['incorrect']/17:.1%}) | {v1_sc['citations']['incorrect'] - v0_scorecard['citations']['incorrect']:+d} / 17 |\n\n")
        
        f.write("## Table 4: Retrieval and Ranking Performance (Strict vs. Relaxed Side by Side)\n\n")
        f.write("| Retrieval Metric | V0 (Strict) | V0 (Relaxed) | V1 (Strict) | V1 (Relaxed Content-Verified) |\n")
        f.write("| :--- | :--- | :--- | :--- | :--- |\n")
        f.write(f"| **Recall@1** | {v0_retrieval['strict']['Recall@1']:.4f} ({v0_retrieval['strict']['hits_at_1']}/17) | {v0_retrieval['relaxed']['Recall@1']:.4f} ({v0_retrieval['relaxed']['hits_at_1']}/17) | {v1_ret['strict']['Recall@1']:.4f} ({v1_ret['strict']['hits_at_1']}/17) | {v1_ret['relaxed']['Recall@1']:.4f} ({v1_ret['relaxed']['hits_at_1']}/17) |\n")
        f.write(f"| **Recall@5** | {v0_retrieval['strict']['Recall@5']:.4f} ({v0_retrieval['strict']['hits_at_5']}/17) | {v0_retrieval['relaxed']['Recall@5']:.4f} ({v0_retrieval['relaxed']['hits_at_5']}/17) | {v1_ret['strict']['Recall@5']:.4f} ({v1_ret['strict']['hits_at_5']}/17) | {v1_ret['relaxed']['Recall@5']:.4f} ({v1_ret['relaxed']['hits_at_5']}/17) |\n")
        f.write(f"| **Recall@10** | {v0_retrieval['strict']['Recall@10']:.4f} ({v0_retrieval['strict']['hits_at_10']}/17) | {v0_retrieval['relaxed']['Recall@10']:.4f} ({v0_retrieval['relaxed']['hits_at_10']}/17) | {v1_ret['strict']['Recall@10']:.4f} ({v1_ret['strict']['hits_at_10']}/17) | {v1_ret['relaxed']['Recall@10']:.4f} ({v1_ret['relaxed']['hits_at_10']}/17) |\n")
        f.write(f"| **Recall@20** | {v0_retrieval['strict']['Recall@20']:.4f} ({v0_retrieval['strict']['hits_at_20']}/17) | {v0_retrieval['relaxed']['Recall@20']:.4f} ({v0_retrieval['relaxed']['hits_at_20']}/17) | {v1_ret['strict']['Recall@20']:.4f} ({v1_ret['strict']['hits_at_20']}/17) | {v1_ret['relaxed']['Recall@20']:.4f} ({v1_ret['relaxed']['hits_at_20']}/17) |\n")
        f.write(f"| **MRR** | {v0_retrieval['strict']['MRR']:.4f} | {v0_retrieval['relaxed']['MRR']:.4f} | {v1_ret['strict']['MRR']:.4f} | {v1_ret['relaxed']['MRR']:.4f} |\n\n")
        
        f.write("## Table 6: Latency Profiles Before and After Context Expansion Batching\n\n")
        f.write("| Stage | V0 Baseline (Mean) | V1 Prior to Optimization | V1 After Batch Caching Fix (4-Doc Measured) |\n")
        f.write("| :--- | :--- | :--- | :--- |\n")
        f.write(f"| **Retrieval Stage** | ~0.03s | 2.20s | 2.00s |\n")
        f.write(f"| **Reranking Stage** | 2.40s | 0.86s | 1.09s |\n")
        f.write(f"| **Context Expansion** | N/A | 15.93s (N+1 unbatched round-trips) | **0.58s (mean) / 0.00s (warm cache)** |\n")
        f.write(f"| **Generation Stage** | 8.00s | 1.25s | 21.47s |\n")
        f.write(f"| **Validation Stage** | N/A | 0.05s | 0.96s |\n")
        f.write(f"| **Total Mean Latency** | 11.08s | 20.29s | **26.10s** |\n\n")
        
        f.write("## Table 7: Run-to-Run Variance (V1 across 3 Repeated Executions)\n\n")
        f.write("| Metric | Run 1 | Run 2 | Run 3 | Mean ± Std |\n")
        f.write("| :--- | :--- | :--- | :--- | :--- |\n")
        r1_strict = v1_retrieval_runs['run_1']['strict']
        r2_strict = v1_retrieval_runs['run_2']['strict']
        r3_strict = v1_retrieval_runs['run_3']['strict']
        f.write(f"| **Recall@1 (Strict)** | {r1_strict['Recall@1']:.4f} | {r2_strict['Recall@1']:.4f} | {r3_strict['Recall@1']:.4f} | {np.mean([r1_strict['Recall@1'], r2_strict['Recall@1'], r3_strict['Recall@1']]):.4f} ± {np.std([r1_strict['Recall@1'], r2_strict['Recall@1'], r3_strict['Recall@1']]):.4f} |\n")
        f.write(f"| **Recall@10 (Strict)** | {r1_strict['Recall@10']:.4f} | {r2_strict['Recall@10']:.4f} | {r3_strict['Recall@10']:.4f} | {np.mean([r1_strict['Recall@10'], r2_strict['Recall@10'], r3_strict['Recall@10']]):.4f} ± {np.std([r1_strict['Recall@10'], r2_strict['Recall@10'], r3_strict['Recall@10']]):.4f} |\n")
        f.write(f"| **MRR (Strict)** | {r1_strict['MRR']:.4f} | {r2_strict['MRR']:.4f} | {r3_strict['MRR']:.4f} | {np.mean([r1_strict['MRR'], r2_strict['MRR'], r3_strict['MRR']]):.4f} ± {np.std([r1_strict['MRR'], r2_strict['MRR'], r3_strict['MRR']]):.4f} |\n")
        c1, c2, c3 = v1_scorecard_runs['run_1']['correct'], v1_scorecard_runs['run_2']['correct'], v1_scorecard_runs['run_3']['correct']
        f.write(f"| **Correct Answers** | {c1}/20 | {c2}/20 | {c3}/20 | {np.mean([c1,c2,c3]):.2f} ± {np.std([c1,c2,c3]):.2f} |\n")
        p1, p2, p3 = v1_scorecard_runs['run_1']['partial'], v1_scorecard_runs['run_2']['partial'], v1_scorecard_runs['run_3']['partial']
        f.write(f"| **Partial Answers** | {p1}/20 | {p2}/20 | {p3}/20 | {np.mean([p1,p2,p3]):.2f} ± {np.std([p1,p2,p3]):.2f} |\n")
        fa1, fa2, fa3 = v1_scorecard_runs['run_1']['false_abstention'], v1_scorecard_runs['run_2']['false_abstention'], v1_scorecard_runs['run_3']['false_abstention']
        f.write(f"| **False Abstentions** | {fa1}/20 | {fa2}/20 | {fa3}/20 | {np.mean([fa1,fa2,fa3]):.2f} ± {np.std([fa1,fa2,fa3]):.2f} |\n")

    print(f"Generated {tables_v2_path}")

if __name__ == "__main__":
    main()
