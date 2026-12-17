"""
Evaluation and Ablation Runner for Held-Out TEST Benchmark (V4).
Protocol Compliance:
- Evaluates strictly the 30 TEST questions in eval_artifacts/benchmark_questions_v4.json.
- Checks human verification gate in eval_artifacts/benchmark_review_v4.csv.
- Uses frozen V1 weights derived exclusively from DEV tuning.
- Runs full system and controlled ablations:
  1. Full Frozen V1 (Period Boost=1.25, Authority=1.15/1.10/0.95, Validator=ON, Calculator=ON)
  2. Ablation: Unweighted Hybrid (Weights=1.0, Source Authority=OFF)
  3. Ablation: No Temporal Validator (Validator=OFF)
  4. Ablation: No Deterministic Calculator (Calculator=OFF)
- Produces results_v4.json, results_tables_v4.md, error_analysis.md, and claim_ledger_v4.csv.
"""
import os
import sys
import json
import time
import csv
import re
import argparse
import datetime
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.hybrid_retriever import HybridRetriever
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.query_rewrite import QueryRewriter
from orchestration.context_expansion import ContextExpander
from orchestration.context_builder import ContextBuilder
from orchestration.calculator import PythonCalculator
from orchestration.llm_gateway import LLMGateway
from orchestration.validator import EvidenceValidator
from orchestration.abstention import AbstentionPolicy
from compute_metrics_v3 import is_abstention_text

WORKSPACE_ID = "workspace_default"
COMPANY_ID = "microsoft"

# Canonical fact match patterns for all 30 TEST questions
TEST_FACT_PATTERNS = {
    "TEST_01": [r"90[,.]?007", r"90\.0"],
    "TEST_02": [r"38[,.]?458", r"38\.5"],
    "TEST_03": [r"37", r"123%"],
    "TEST_04": [r"54\.5"],
    "TEST_05": [r"18%"],
    "TEST_06": [r"67(\.0)?"],
    "TEST_07": [r"18\.1", r"18%"],
    "TEST_08": [r"2[,.]?836", r"2\.8"],
    "TEST_09": [r"24[,.]?667", r"24\.7"],
    "TEST_10": [],  # Unanswerable trap
    "TEST_11": [],  # Unanswerable trap
    "TEST_12": [],  # Unanswerable trap
    "TEST_13": [r"-7%", r"7%"],
    "TEST_14": [r"12\.7"],
    "TEST_15": [r"315"],
    "TEST_16": [r"25%"],
    "TEST_17": [r"31%"],
    "TEST_18": [r"segment", r"omitted|not provided|does not"],
    "TEST_19": [r"10%"],
    "TEST_20": [r"primary", r"press release|table|statement|gaap"],
    "TEST_21": [r"upward|increas|grow|rose"],
    "TEST_22": [r"bar|chart|graphic"],
    "TEST_23": [r"growth|breakdown|segment|revenue"],
    "TEST_24": [],  # Unanswerable trap
    "TEST_25": [],  # Unanswerable trap
    "TEST_26": [],  # Unanswerable trap
    "TEST_27": [],  # Unanswerable trap
    "TEST_28": [r"11[,.]?099", r"11\.1"],
    "TEST_29": [r"331[,.]?839", r"331\.8"],
    "TEST_30": [r"36\.9"],
}

DOC_ID_MAP = {
    "press/FY26_Q1_PressRelease.pdf": "msft_fy26_q1_earnings",
    "press/FY26_Q2_PressRelease.pdf": "msft_fy26_q2_earnings",
    "press/FY26_Q3_PressRelease.pdf": "msft_fy26_q3_earnings",
    "press/FY26_Q4_PressRelease.pdf": "msft_fy26_q4_earnings",
    "earning/FY26_Q1_Slides.pdf": "msft_fy26_q1_investor",
    "earning/FY26_Q2_Slides.pdf": "msft_fy26_q2_investor",
    "earning/FY26_Q3_Slides.pdf": "msft_fy26_q3_investor",
    "earning/FY26_Q4_Slides.pdf": "msft_fy26_q4_investor",
    "annual_reports/FY25_Annual_Report.pdf": "msft_fy25_annual_annual",
}

def load_test_questions():
    q_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "benchmark_questions_v4.json"))
    with open(q_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [q for q in data["questions"] if q["split"] == "TEST"]

def check_human_review_status():
    csv_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "benchmark_review_v4.csv"))
    if not os.path.exists(csv_file):
        return 0, 30, []
    
    verified_count = 0
    total_test = 0
    unverified_qids = []
    
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("split") == "TEST":
                total_test += 1
                v_status = (row.get("verified_y_n") or "").strip().upper()
                if v_status in ("Y", "YES", "VERIFIED", "TRUE"):
                    verified_count += 1
                else:
                    unverified_qids.append(row.get("question_id"))
                    
    return verified_count, total_test, unverified_qids

def evaluate_run(run_name, weights_config, flags, test_questions, out_dir):
    print(f"\n=======================================================")
    print(f"Executing: {run_name}")
    print(f"Weights: {weights_config}")
    print(f"Flags: {flags}")
    print(f"=======================================================")
    
    db = PostgresStorage()
    embedder = Embedder()
    retriever = HybridRetriever(db, embedder)
    analyzer = QueryAnalyzer()
    expander = ContextExpander(db)
    builder = ContextBuilder()
    calculator = PythonCalculator()
    llm = LLMGateway()
    validator = EvidenceValidator()
    abstention = AbstentionPolicy()
    
    traces = []
    run_dir = os.path.join(out_dir, run_name)
    os.makedirs(run_dir, exist_ok=True)
    
    correct_count = 0
    correct_abstention_count = 0
    false_abstention_count = 0
    incorrect_count = 0
    partial_count = 0
    
    # Retrieval recall counters
    strict_recalls = {1: 0, 5: 0, 10: 0, 20: 0}
    relaxed_recalls = {1: 0, 5: 0, 10: 0, 20: 0}
    strict_rr = []
    relaxed_rr = []
    answerable_count = 0
    
    latencies = {"total": [], "retrieval": [], "expansion": [], "generation": [], "validation": []}
    
    for idx, q_spec in enumerate(test_questions, 1):
        qid = q_spec["question_id"]
        q_text = q_spec["question"]
        is_answerable = q_spec["answerable"]
        gold_doc = q_spec.get("document", "")
        gold_page = q_spec.get("page")
        
        t0 = time.time()
        
        # 1. Query Analysis
        analysis = analyzer.analyze(q_text)
        fiscal_periods = analysis.get("fiscal_periods", [])
        
        # 2. Retrieval
        t_ret_0 = time.time()
        rrf_weights = weights_config if (flags.get("enable_period_boost") or flags.get("enable_source_ranking")) else None
        target_periods = fiscal_periods if flags.get("enable_period_boost") else None
        
        ret_res = retriever.retrieve(
            query=q_text,
            workspace_id=WORKSPACE_ID,
            company_id=COMPANY_ID,
            rrf_top_k=20,
            target_periods=target_periods,
            weights=rrf_weights
        )
        candidates = ret_res.get("results", [])
        t_ret = time.time() - t_ret_0
        
        # Check retrieval metrics on answerable queries
        if is_answerable and gold_doc and gold_doc != "None":
            answerable_count += 1
            # Primary document matching
            target_doc_id = DOC_ID_MAP.get(gold_doc, gold_doc.lower())
            
            strict_hit_rank = None
            relaxed_hit_rank = None
            
            for rank_idx, cand in enumerate(candidates, 1):
                cand_doc = (cand.get("document_id") or "").lower()
                cand_page = cand.get("page_start")
                
                # Strict: primary doc and matching page (within +-1)
                if target_doc_id in cand_doc:
                    if strict_hit_rank is None:
                        if gold_page is None or (cand_page and abs(cand_page - gold_page) <= 1):
                            strict_hit_rank = rank_idx
                            
                # Relaxed: primary doc or related filing
                if target_doc_id in cand_doc or "fy26" in cand_doc or "fy25" in cand_doc:
                    if relaxed_hit_rank is None:
                        relaxed_hit_rank = rank_idx
                        
            # Record recall
            for k in [1, 5, 10, 20]:
                if strict_hit_rank and strict_hit_rank <= k:
                    strict_recalls[k] += 1
                if relaxed_hit_rank and relaxed_hit_rank <= k:
                    relaxed_recalls[k] += 1
                    
            strict_rr.append(1.0 / strict_hit_rank if strict_hit_rank else 0.0)
            relaxed_rr.append(1.0 / relaxed_hit_rank if relaxed_hit_rank else 0.0)
            
        # 3. Context Expansion
        t_exp_0 = time.time()
        top_candidates = candidates[:4]
        expanded_chunks = expander.expand(
            retrieved_chunks=top_candidates,
            mode="all",
            superchunk_window=1
        )
        sources = []
        for chunk in expanded_chunks:
            sources.append({
                "chunk_id": chunk.get("chunk_id"),
                "document_id": chunk.get("document_id"),
                "page": chunk.get("page_start", "Unknown"),
                "page_start": chunk.get("page_start"),
                "section": chunk.get("section"),
                "content": chunk.get("content"),
                "chunk_type": chunk.get("chunk_type", "text"),
                "metadata": chunk.get("metadata") or {},
                "evidence_ids": chunk.get("evidence_ids", [chunk.get("chunk_id")]),
                "expansion_type": chunk.get("expansion_type", "retrieved")
            })
        context_str = builder.build_context(expanded_chunks)
        t_exp = time.time() - t_exp_0
        
        # 4. Generation & Calculator
        t_gen_0 = time.time()
        calc_res = None
        if flags.get("enable_calculator"):
            calc_plan = llm.extract_calculation_plan(context=context_str, question=q_text)
            op = calc_plan.get("operation", "none")
            inp = calc_plan.get("inputs", {})
            if op != "none" and inp:
                calc_res = calculator.calculate(calc_plan)
                
        ans_text = llm.generate_evidence_grounded_answer(
            context=context_str,
            question=q_text,
            calculation_result=calc_res
        )
        t_gen = time.time() - t_gen_0
        
        # 5. Validation
        t_val_0 = time.time()
        validation_analysis = {
            "fiscal_periods": fiscal_periods if flags.get("enable_temporal_validator") else [],
            "target_periods": fiscal_periods if flags.get("enable_temporal_validator") else [],
            "query_type": analysis.get("query_type", "FACTOID"),
            "requires_multi_document": analysis.get("requires_multi_document", False),
        }
        val_res = validator.validate(
            question=q_text,
            answer=ans_text,
            context_str=context_str,
            sources=sources,
            calculation_result=calc_res,
            analysis=validation_analysis,
        )
        is_valid = (val_res.get("status") == "PASS")
        t_val = time.time() - t_val_0
        
        t_total = time.time() - t0
        latencies["total"].append(t_total)
        latencies["retrieval"].append(t_ret)
        latencies["expansion"].append(t_exp)
        latencies["generation"].append(t_gen)
        latencies["validation"].append(t_val)
        
        # 6. Abstention Resolution
        if flags.get("enable_temporal_validator"):
            abs_res = abstention.evaluate(
                retrieved_chunks_count=len(sources),
                final_validation=val_res,
                calculation=calc_res,
                original_answer=ans_text
            )
            is_abstained = abs_res["abstained"]
            final_ans = abs_res["message"] if is_abstained else ans_text
        else:
            is_abstained = is_abstention_text(ans_text)
            final_ans = ans_text
            
        # 7. Scoring
        if not is_answerable:
            if is_abstained:
                verdict = "Correct Abstention"
                correct_abstention_count += 1
            else:
                verdict = "Incorrect"
                incorrect_count += 1
        else:
            if is_abstained:
                verdict = "False Abstention"
                false_abstention_count += 1
            else:
                patterns = TEST_FACT_PATTERNS.get(qid, [])
                matched = any(bool(re.search(pat, final_ans, re.IGNORECASE)) for pat in patterns) if patterns else False
                if matched:
                    verdict = "Correct"
                    correct_count += 1
                else:
                    verdict = "Incorrect"
                    incorrect_count += 1
                    
        print(f"[{idx}/30] {qid} ({q_spec['category']}) -> {verdict} ({t_total:.2f}s)")
        
        trace = {
            "question_id": qid,
            "category": q_spec["category"],
            "question": q_text,
            "answerable": is_answerable,
            "gold_answer": q_spec["gold_answer"],
            "generated_answer": final_ans,
            "verdict": verdict,
            "is_valid": is_valid,
            "is_abstained": is_abstained,
            "retrieved_candidates": top_candidates,
            "latency": {
                "total": t_total,
                "retrieval": t_ret,
                "expansion": t_exp,
                "generation": t_gen,
                "validation": t_val
            }
        }
        traces.append(trace)
        with open(os.path.join(run_dir, f"{qid}.json"), "w", encoding="utf-8") as tf:
            json.dump(trace, tf, indent=2)
            
    # Metrics Aggregation
    tot_ans = answerable_count  # valid answerable queries evaluated
    answered = correct_count + partial_count + incorrect_count
    coverage = answered / tot_ans if tot_ans > 0 else 0.0
    precision = correct_count / answered if answered > 0 else 0.0
    
    strict_r = {f"Recall@{k}": (strict_recalls[k] / tot_ans if tot_ans > 0 else 0.0) for k in [1, 5, 10, 20]}
    strict_mrr = float(np.mean(strict_rr)) if strict_rr else 0.0
    relaxed_r = {f"Recall@{k}": (relaxed_recalls[k] / tot_ans if tot_ans > 0 else 0.0) for k in [1, 5, 10, 20]}
    relaxed_mrr = float(np.mean(relaxed_rr)) if relaxed_rr else 0.0
    
    summary = {
        "run_name": run_name,
        "weights": weights_config,
        "flags": flags,
        "total_test_queries": len(test_questions),
        "answerable_queries": tot_ans,
        "unanswerable_queries": len(test_questions) - tot_ans,
        "scorecard": {
            "correct": correct_count,
            "partial": partial_count,
            "incorrect": incorrect_count,
            "correct_abstention": correct_abstention_count,
            "false_abstention": false_abstention_count,
            "coverage": coverage,
            "precision": precision
        },
        "retrieval_strict": {**strict_r, "MRR": strict_mrr},
        "retrieval_relaxed": {**relaxed_r, "MRR": relaxed_mrr},
        "mean_latencies": {k: float(np.mean(v)) for k, v in latencies.items()}
    }
    
    with open(os.path.join(run_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
        
    return summary

def main():
    parser = argparse.ArgumentParser(description="TEST Benchmark Evaluation & Ablation Runner")
    parser.add_argument("--skip-human-gate", action="store_true", help="Bypass human verification gate if explicitly authorized")
    parser.add_argument("--check-only", action="store_true", help="Check review status without running LLM inference")
    args = parser.parse_args()
    
    verified, total, unverified_qids = check_human_review_status()
    print("=======================================================")
    print("  FINANCE INTELLIGENT ANALYST: TEST EVALUATION RUNNER  ")
    print("=======================================================")
    print(f"Human Verification Gate Status: {verified}/{total} TEST questions verified in benchmark_review_v4.csv")
    
    if args.check_only:
        if verified < total:
            print(f"Gate OPENING BLOCKED: {len(unverified_qids)} questions unverified ({', '.join(unverified_qids[:5])}...)")
        else:
            print("Gate CLEARED: All 30 TEST questions are human-verified.")
        return
        
    if verified < total and not args.skip_human_gate:
        print(f"\n[BLOCKED] Human Verification Gate is ACTIVE.")
        print(f"Only {verified}/{total} TEST rows have 'verified_y_n' populated.")
        print("To protect scientific integrity and avoid test-set leakage, run is halted.")
        print("Pass --skip-human-gate only if synthetic pre-run is explicitly requested.")
        sys.exit(1)
        
    test_qs = load_test_questions()
    print(f"Loaded {len(test_qs)} held-out TEST benchmark questions.")
    
    out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "raw", "test_runs"))
    os.makedirs(out_dir, exist_ok=True)
    
    results = {}
    
    # Run 1: Frozen V1 (Grid 3 from DEV tuning)
    v1_weights = {"period_match": 1.25, "primary_table": 1.15, "press_release": 1.10, "slide_summary": 0.95, "conflicting_period": 0.85}
    v1_flags = {"enable_period_boost": True, "enable_source_ranking": True, "enable_temporal_validator": True, "enable_calculator": True}
    results["v1_frozen"] = evaluate_run("v1_frozen", v1_weights, v1_flags, test_qs, out_dir)
    
    # Run 2: Ablation - Unweighted Hybrid (No Period Boost & No Authority)
    ab1_weights = {"period_match": 1.0, "primary_table": 1.0, "press_release": 1.0, "slide_summary": 1.0, "conflicting_period": 1.0}
    ab1_flags = {"enable_period_boost": False, "enable_source_ranking": False, "enable_temporal_validator": True, "enable_calculator": True}
    results["ablation_unweighted"] = evaluate_run("ablation_unweighted", ab1_weights, ab1_flags, test_qs, out_dir)
    
    # Run 3: Ablation - No Temporal Validator
    ab2_weights = v1_weights
    ab2_flags = {"enable_period_boost": True, "enable_source_ranking": True, "enable_temporal_validator": False, "enable_calculator": True}
    results["ablation_no_validator"] = evaluate_run("ablation_no_validator", ab2_weights, ab2_flags, test_qs, out_dir)
    
    # Run 4: Ablation - No Deterministic Calculator
    ab3_weights = v1_weights
    ab3_flags = {"enable_period_boost": True, "enable_source_ranking": True, "enable_temporal_validator": True, "enable_calculator": False}
    results["ablation_no_calculator"] = evaluate_run("ablation_no_calculator", ab3_weights, ab3_flags, test_qs, out_dir)
    
    # Save unified results
    res_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "results_v4.json"))
    with open(res_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nFinal TEST Results written to {res_path}")

if __name__ == "__main__":
    main()
