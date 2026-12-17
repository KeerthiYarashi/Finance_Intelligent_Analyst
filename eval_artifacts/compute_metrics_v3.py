"""
Per-Fact Evaluation Metrics Computation Script (V3).
Implements the exact per-fact verification rubric defined in gold_facts.json:
- Value + unit + period normalization ($37B == $37 billion == 37,000 million)
- Mutually exclusive categories: Correct, Partial, Incorrect, Correct Abstention, False Abstention
- Decoupled Coverage (answered / answerable) and Precision (correct / answered)
- Dual retrieval evaluation: Strict (primary filing) and Relaxed (any document with gold fact)
- Identical scoring logic for both V0 and V1 pipelines.
"""
import os
import sys
import json
import csv
import re
import numpy as np
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "finance-rag")))
from orchestration.fiscal_periods import contains_period, extract_fiscal_periods

DOC_ALIASES = {
    "PressReleaseFY26Q1.pdf": {"pressreleasefy26q1.pdf", "fy26_q1_pressrelease.pdf", "msft_fy26_q1_earnings"},
    "PressReleaseFY26Q2.pdf": {"pressreleasefy26q2.pdf", "fy26_q2_pressrelease.pdf", "msft_fy26_q2_earnings"},
    "PressReleaseFY26Q3.pdf": {"pressreleasefy26q3.pdf", "fy26_q3_pressrelease.pdf", "msft_fy26_q3_earnings"},
    "PressReleaseFY26Q4.pdf": {"pressreleasefy26q4.pdf", "fy26_q4_pressrelease.pdf", "msft_fy26_q4_earnings"},
    "FY25_Annual_Report.pdf": {"fy25_annual_report.pdf", "microsoft 2025 annual report.pdf", "annual_report"},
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
    "cannot provide a reliable answer", "declined to answer", "out of scope"
]

def is_abstention_text(text: str) -> bool:
    if not text:
        return True
    t_lower = text.lower()
    return any(p in t_lower for p in ABSTENTION_PATTERNS)

def normalize_number(text: str):
    """Extract and normalize numerical mentions."""
    # Find patterns like $90.0B, $90,007M, 18%, etc.
    res = []
    # Match millions / billions patterns
    matches = re.findall(r"\$?\s*(-?[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)\s*(billion\b|million\b|b\b|m\b|%|percent\b)?", text, re.IGNORECASE)
    for num_str, unit in matches:
        clean_num = num_str.replace(",", "")
        try:
            val = float(clean_num)
            u = unit.lower()
            if u in ("billion", "b"):
                res.append((val * 1000.0, "million", num_str))
            elif u in ("million", "m"):
                res.append((val, "million", num_str))
            elif u in ("%", "percent"):
                res.append((val, "%", num_str))
            else:
                res.append((val, "raw", num_str))
        except ValueError:
            continue
    return res

def check_fact_present(answer_text: str, fact_spec: dict):
    """
    Check if a fact is present in the answer text using:
    - acceptable values (exact strings or normalized numbers)
    - acceptable units
    - acceptable periods
    """
    a_lower = answer_text.lower()
    
    # 1. Qualitative check if acceptable_values are text strings
    acceptable_vals = fact_spec.get("acceptable_values", [])
    val_match = False
    for v in acceptable_vals:
        if fact_spec.get("value_normalized_millions") is None and re.search(r"(?<!\w)" + re.escape(v.lower()) + r"(?!\w)", a_lower):
            val_match = True
            break
            
    # Check numerical normalization if applicable
    target_val = fact_spec.get("value_normalized_millions")
    if not val_match and target_val is not None:
        # Bind a numeric fact to its local sentence/table row, rather than finding
        # its value in one quarter and its period in an unrelated sentence.
        segments = re.split(r"(?<=[.!?])\s+|\n", answer_text)
        acceptable_periods = fact_spec.get("acceptable_periods", [])
        for segment in segments:
            period_ok = any(p.lower() == "any" or contains_period(segment, p) or p.lower() in segment.lower() for p in acceptable_periods)
            # A single quarter in the answer can scope subsequent bullet points.
            if not period_ok and len(extract_fiscal_periods(answer_text)) == 1:
                period_ok = any(contains_period(answer_text, p) for p in acceptable_periods)
            if not period_ok:
                continue
            for num_norm, unit_type, raw in normalize_number(segment):
                expected_unit = fact_spec.get("unit", "").lower()
                required_unit = "million" if "usd" in expected_unit else "%" if "percent" in expected_unit else None
                if required_unit and unit_type != required_unit:
                    continue
                if abs(num_norm - target_val) / max(abs(target_val), 1.0) < 0.015:
                    val_match = True
                    break
            if val_match:
                break
                
    if not val_match:
        return False, "value_missing"
        
    # 2. Period check
    acceptable_periods = fact_spec.get("acceptable_periods", [])
    period_match = False
    if "any" in [p.lower() for p in acceptable_periods]:
        period_match = True
    else:
        for p in acceptable_periods:
            if contains_period(answer_text, p) or p.lower() in a_lower:
                period_match = True
                break
                
    if not period_match:
        return False, "period_mismatch"
        
    return True, "pass"

def score_answer_per_fact(qid: str, answer_text: str, query_spec: dict):
    is_answerable = query_spec["answerable"]
    is_abstained = is_abstention_text(answer_text)
    
    if not is_answerable:
        if is_abstained:
            return "Correct Abstention", "Properly abstained on unanswerable query"
        else:
            return "Incorrect", "Hallucinated or fabricated response to unanswerable trap"
            
    if is_abstained:
        return "False Abstention", "Abstained on answerable query"
        
    # Check all required facts
    required_facts = query_spec.get("required_facts", [])
    if not required_facts:
        return "Correct", "No specific required facts defined"
        
    passed_facts = 0
    failure_reasons = []
    for f in required_facts:
        passed, reason = check_fact_present(answer_text, f)
        if passed:
            passed_facts += 1
        else:
            failure_reasons.append(f"{f['metric']}:{reason}")
            
    if passed_facts == len(required_facts):
        return "Correct", "All required facts verified"
    elif passed_facts > 0:
        return "Partial", f"Partial facts matched ({passed_facts}/{len(required_facts)}): {', '.join(failure_reasons)}"
    else:
        return "Incorrect", f"Failed facts: {', '.join(failure_reasons)}"

def matches_file(candidate: str, gold_files: list):
    if not candidate:
        return False
    cand_norm = candidate.lower().strip()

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
    for gf in gold_files:
        aliases = DOC_ALIASES.get(gf, {gf.lower()})
        if any(alias in cand_norm for alias in aliases):
            return True
        for equivalents in EQUIVALENT_SOURCES.values():
            pool_quarter = quarter_key(equivalents[0])
            gold_matches_pool = quarter_key(gf) == pool_quarter
            candidate_matches_pool = quarter_key(candidate) == pool_quarter
            if gold_matches_pool and candidate_matches_pool:
                return True
    return False

def compute_retrieval_dual(records, gold_facts):
    """Computes both strict and relaxed retrieval metrics."""
    strict_recall = {1: [], 5: [], 10: [], 20: []}
    strict_mrr = []
    relaxed_recall = {1: [], 5: [], 10: [], 20: []}
    relaxed_mrr = []
    
    for r in records:
        qid = r["question_id"]
        q_spec = gold_facts["queries"].get(qid)
        if not q_spec or not q_spec["answerable"]:
            continue
            
        strict_gold = q_spec["gold_evidence"].get("strict_primary_files", [])
        relaxed_gold = q_spec["gold_evidence"].get("relaxed_files", [])
        
        candidates = r.get("retrieved_candidates", r.get("retrieved_top20", []))
        cand_files = [c.get("source_file", c.get("source", c.get("document", c.get("document_id", "")))) for c in candidates]
        
        # Strict
        strict_hits = [matches_file(cf, strict_gold) for cf in cand_files]
        for k in [1, 5, 10, 20]:
            strict_recall[k].append(1.0 if any(strict_hits[:k]) else 0.0)
        first_strict = next((i + 1 for i, hit in enumerate(strict_hits) if hit), None)
        strict_mrr.append(1.0 / first_strict if first_strict else 0.0)
        
        # Relaxed
        relaxed_hits = [matches_file(cf, relaxed_gold) for cf in cand_files]
        for k in [1, 5, 10, 20]:
            relaxed_recall[k].append(1.0 if any(relaxed_hits[:k]) else 0.0)
        first_relaxed = next((i + 1 for i, hit in enumerate(relaxed_hits) if hit), None)
        relaxed_mrr.append(1.0 / first_relaxed if first_relaxed else 0.0)
        
    return {
        "strict": {
            "Recall@1": float(np.mean(strict_recall[1])) if strict_recall[1] else 0.0,
            "Recall@5": float(np.mean(strict_recall[5])) if strict_recall[5] else 0.0,
            "Recall@10": float(np.mean(strict_recall[10])) if strict_recall[10] else 0.0,
            "Recall@20": float(np.mean(strict_recall[20])) if strict_recall[20] else 0.0,
            "MRR": float(np.mean(strict_mrr)) if strict_mrr else 0.0
        },
        "relaxed": {
            "Recall@1": float(np.mean(relaxed_recall[1])) if relaxed_recall[1] else 0.0,
            "Recall@5": float(np.mean(relaxed_recall[5])) if relaxed_recall[5] else 0.0,
            "Recall@10": float(np.mean(relaxed_recall[10])) if relaxed_recall[10] else 0.0,
            "Recall@20": float(np.mean(relaxed_recall[20])) if relaxed_recall[20] else 0.0,
            "MRR": float(np.mean(relaxed_mrr)) if relaxed_mrr else 0.0
        }
    }

def run_evaluation(raw_dir, gold_facts_path):
    with open(gold_facts_path, "r", encoding="utf-8") as f:
        gold_facts = json.load(f)
        
    records = []
    for qid in sorted(gold_facts["queries"].keys()):
        trace_file = os.path.join(raw_dir, f"{qid}.json")
        if os.path.exists(trace_file):
            with open(trace_file, "r", encoding="utf-8") as tf:
                record = json.load(tf)
                # Current workflow traces use id; legacy traces use question_id.
                # Normalize only the scoring copy, preserving original receipts.
                if 'question_id' not in record and record.get('id'):
                    record['question_id'] = record['id']
                records.append(record)
                
    counts = {
        "Correct": 0,
        "Partial": 0,
        "Incorrect": 0,
        "Correct Abstention": 0,
        "False Abstention": 0
    }
    
    per_query_results = []
    latencies = []
    stage_latencies = {"retrieval": [], "reranking": [], "generation": [], "validation": []}
    
    for r in records:
        qid = r["question_id"]
        q_spec = gold_facts["queries"][qid]
        ans = r.get("generated_answer", r.get("answer", ""))
        verdict, reason = score_answer_per_fact(qid, ans, q_spec)
        counts[verdict] += 1
        
        per_query_results.append({
            "question_id": qid,
            "question": q_spec["question"],
            "answerable": q_spec["answerable"],
            "verdict": verdict,
            "reason": reason,
            "answer_snippet": (ans[:120] + "...") if len(ans) > 120 else ans
        })
        
        lat_data = r.get("latency", {})
        if isinstance(lat_data, dict):
            if "total" in lat_data:
                latencies.append(lat_data["total"])
            for s in stage_latencies:
                if s in lat_data:
                    stage_latencies[s].append(lat_data[s])
        elif isinstance(lat_data, (int, float)):
            latencies.append(float(lat_data))
                    
    total_q = len(records)
    answerable_q = sum(1 for q in gold_facts["queries"].values() if q["answerable"])
    unanswerable_q = total_q - answerable_q
    
    answered = sum(1 for r in per_query_results if r["answerable"] and r["verdict"] in ("Correct", "Partial", "Incorrect"))
    coverage = answered / answerable_q if answerable_q > 0 else 0.0
    precision = counts["Correct"] / answered if answered > 0 else 0.0
    
    retrieval_metrics = compute_retrieval_dual(records, gold_facts)
    
    return {
        "total_queries": total_q,
        "missing_queries": sorted(set(gold_facts["queries"]) - {r["question_id"] for r in records}),
        "complete": total_q == len(gold_facts["queries"]),
        "counts": counts,
        "coverage": coverage,
        "precision": precision,
        "retrieval": retrieval_metrics,
        "latency": {
            "mean": float(np.mean(latencies)) if latencies else 0.0,
            "median": float(np.median(latencies)) if latencies else 0.0,
            "p95": float(np.percentile(latencies, 95)) if latencies else 0.0,
            "per_stage_mean": {s: float(np.mean(vals)) if vals else 0.0 for s, vals in stage_latencies.items()}
        },
        "per_query": per_query_results
    }

if __name__ == "__main__":
    gold_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "gold_facts.json"))
    raw_v1 = os.path.abspath(os.path.join(os.path.dirname(__file__), "raw", "v1"))
    raw_v0 = os.path.abspath(os.path.join(os.path.dirname(__file__), "raw", "v0"))
    
    res_v1 = run_evaluation(raw_v1, gold_path)
    res_v0 = run_evaluation(raw_v0, gold_path)
    
    print("=== V1 PER-FACT METRICS ===")
    print(f"Counts: {res_v1['counts']}")
    print(f"Coverage: {res_v1['coverage']:.4f} | Precision: {res_v1['precision']:.4f}")
    print(f"Strict Retrieval: {res_v1['retrieval']['strict']}")
    print(f"Relaxed Retrieval: {res_v1['retrieval']['relaxed']}")
    print(f"Latency: Mean={res_v1['latency']['mean']:.2f}s, Median={res_v1['latency']['median']:.2f}s")
    
    print("\n=== V0 PER-FACT METRICS ===")
    print(f"Counts: {res_v0['counts']}")
    print(f"Coverage: {res_v0['coverage']:.4f} | Precision: {res_v0['precision']:.4f}")
    print(f"Strict Retrieval: {res_v0['retrieval']['strict']}")
    print(f"Relaxed Retrieval: {res_v0['retrieval']['relaxed']}")
    print(f"Latency: Mean={res_v0['latency']['mean']:.2f}s, Median={res_v0['latency']['median']:.2f}s")
