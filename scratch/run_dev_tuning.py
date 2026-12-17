"""
DEV Tuning Runner for Finance Intelligent Analyst.
Evaluates ONLY the 10 DEV benchmark questions from eval_artifacts/benchmark_questions_v4.json.
Compares different weighting grids on DEV to choose and freeze configuration BEFORE touching TEST.
Switchable flags:
- enable_period_boost (bool)
- enable_source_ranking (bool)
- enable_temporal_validator (bool)
- enable_calculator (bool)
Zero evaluation or data leakage to the 30 TEST questions.
"""
import os
import sys
import json
import time
import datetime
import re
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'eval_artifacts')))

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
from manifest_builder import build_manifest

WORKSPACE_ID = "workspace_default"
COMPANY_ID = "microsoft"

REV_DOC_MAPPING = {
    "msft_fy26_q1_earnings": "press/FY26_Q1_PressRelease.pdf",
    "msft_fy26_q2_earnings": "press/FY26_Q2_PressRelease.pdf",
    "msft_fy26_q3_earnings": "press/FY26_Q3_PressRelease.pdf",
    "msft_fy26_q4_earnings": "press/FY26_Q4_PressRelease.pdf",
    "msft_fy26_q1_investor": "earning/FY26_Q1_Slides.pdf",
    "msft_fy26_q2_investor": "earning/FY26_Q2_Slides.pdf",
    "msft_fy26_q3_investor": "earning/FY26_Q3_Slides.pdf",
    "msft_fy26_q4_investor": "earning/FY26_Q4_Slides.pdf",
    "msft_fy25_annual_annual": "annual_reports/FY25_Annual_Report.pdf",
}

DEV_FACT_PATTERNS = {
    "DEV_01": [r"65[,.]?585", r"65\.6"],
    "DEV_02": [r"5\.16"],
    "DEV_03": [r"46\.6", r"46\.58", r"46\.5%?"],
    "DEV_04": [r"13[,.]?566", r"13\.57", r"13\.6"],
    "DEV_05": [],  # Unanswerable trap
    "DEV_06": [r"7[,.]?489", r"7\.49"],
    "DEV_07": [r"26%", r"25%"],
    "DEV_08": [r"49\.1", r"38\.9"],
    "DEV_09": [],  # Unanswerable trap
    "DEV_10": [r"24[,.]?422", r"24\.4"],
}

def load_dev_questions():
    q_file = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'eval_artifacts', 'benchmark_questions_v4.json'))
    with open(q_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    dev_qs = [q for q in data['questions'] if q['split'] == 'DEV']
    return dev_qs

def run_dev_grid(grid_name, weights_config, flags, dev_questions, out_dir):
    print(f"\n---> Running DEV Grid: {grid_name}")
    print(f"Weights: {weights_config}")
    print(f"Flags: {flags}")
    
    db = PostgresStorage()
    embedder = Embedder()
    retriever = HybridRetriever(db, embedder)
    rewriter = QueryRewriter()
    analyzer = QueryAnalyzer()
    expander = ContextExpander(db)
    builder = ContextBuilder()
    calculator = PythonCalculator()
    llm = LLMGateway()
    validator = EvidenceValidator()
    abstention = AbstentionPolicy()
    
    traces = []
    correct_count = 0
    false_abstention_count = 0
    correct_abstention_count = 0
    incorrect_count = 0
    latencies = []
    
    grid_out = os.path.join(out_dir, grid_name)
    os.makedirs(grid_out, exist_ok=True)
    
    for q_spec in dev_questions:
        qid = q_spec["question_id"]
        q_text = q_spec["question"]
        ans_expected = q_spec["gold_answer"]
        is_answerable = q_spec["answerable"]
        
        t0 = time.time()
        
        # 1. Analyze
        analysis = analyzer.analyze(q_text)
        fiscal_periods = analysis.get("fiscal_periods", [])
        
        # 2. Retrieve
        if flags.get("enable_period_boost") or flags.get("enable_source_ranking"):
            rrf_weights = weights_config
        else:
            rrf_weights = None
            
        ret_res = retriever.retrieve(
            query=q_text,
            workspace_id=WORKSPACE_ID,
            company_id=COMPANY_ID,
            rrf_top_k=20,
            target_periods=fiscal_periods if flags.get("enable_period_boost") else None,
            weights=rrf_weights
        )
        candidates = ret_res.get("results", [])
        
        t_ret = time.time() - t0
        
        # 3. Context
        top_candidates = candidates[:4]
        evidence_ids = []
        for c in top_candidates:
            cid = c.get("chunk_id", "")
            if cid:
                evidence_ids.append(cid)
                
        t_exp_0 = time.time()
        expanded_chunks = expander.expand(
            retrieved_chunks=top_candidates,
            mode="all",
            superchunk_window=1
        )
        t_exp = time.time() - t_exp_0
        
        # Prepare sources for validator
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
        
        # 4. Generate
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
        
        # 5. Validate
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
        latencies.append(t_total)
        
        # Check abstention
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
            lower_ans = ans_text.lower()
            is_abstained = any(p in lower_ans for p in ["not available", "insufficient evidence", "cannot provide", "not provided"])
            final_ans = ans_text
            
        # Score against DEV gold answer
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
                patterns = DEV_FACT_PATTERNS.get(qid, [])
                matched = any(bool(re.search(pat, final_ans, re.IGNORECASE)) for pat in patterns) if patterns else False
                if matched:
                    verdict = "Correct"
                    correct_count += 1
                else:
                    verdict = "Incorrect"
                    incorrect_count += 1
                    
        print(f"  [{qid}] Verdict: {verdict} | Time: {t_total:.2f}s | Output: {final_ans[:75]}...")
        
        trace = {
            "question_id": qid,
            "question": q_text,
            "answerable": is_answerable,
            "gold_answer": ans_expected,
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
        
        with open(os.path.join(grid_out, f"{qid}.json"), "w", encoding="utf-8") as tf:
            json.dump(trace, tf, indent=2)
            
    summary = {
        "grid_name": grid_name,
        "weights": weights_config,
        "flags": flags,
        "total_dev_queries": len(dev_questions),
        "correct": correct_count,
        "correct_abstention": correct_abstention_count,
        "false_abstention": false_abstention_count,
        "incorrect": incorrect_count,
        "mean_latency": float(np.mean(latencies))
    }
    print(f"Summary for {grid_name}: Correct={correct_count}, CorrectAbst={correct_abstention_count}, FalseAbst={false_abstention_count}, Incorrect={incorrect_count}, MeanTime={summary['mean_latency']:.2f}s")
    return summary

def main():
    dev_qs = load_dev_questions()
    print(f"Loaded {len(dev_qs)} DEV benchmark questions for tuning.")
    
    out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "eval_artifacts", "raw", "dev_tuning"))
    os.makedirs(out_dir, exist_ok=True)
    
    results = []
    
    # Grid 1: Baseline unweighted hybrid
    g1_weights = {"period_match": 1.0, "primary_table": 1.0, "press_release": 1.0, "slide_summary": 1.0, "conflicting_period": 1.0}
    g1_flags = {"enable_period_boost": False, "enable_source_ranking": False, "enable_temporal_validator": False, "enable_calculator": True}
    res1 = run_dev_grid("grid_1_unweighted", g1_weights, g1_flags, dev_qs, out_dir)
    results.append(res1)
    
    # Grid 2: Period boost only
    g2_weights = {"period_match": 1.25, "primary_table": 1.0, "press_release": 1.0, "slide_summary": 1.0, "conflicting_period": 0.85}
    g2_flags = {"enable_period_boost": True, "enable_source_ranking": False, "enable_temporal_validator": True, "enable_calculator": True}
    res2 = run_dev_grid("grid_2_period_only", g2_weights, g2_flags, dev_qs, out_dir)
    results.append(res2)
    
    # Grid 3: Period boost + Source authority (Standard V1)
    g3_weights = {"period_match": 1.25, "primary_table": 1.15, "press_release": 1.10, "slide_summary": 0.95, "conflicting_period": 0.85}
    g3_flags = {"enable_period_boost": True, "enable_source_ranking": True, "enable_temporal_validator": True, "enable_calculator": True}
    res3 = run_dev_grid("grid_3_standard_v1", g3_weights, g3_flags, dev_qs, out_dir)
    results.append(res3)
    
    # Grid 4: Stronger Source authority
    g4_weights = {"period_match": 1.35, "primary_table": 1.25, "press_release": 1.15, "slide_summary": 0.90, "conflicting_period": 0.80}
    g4_flags = {"enable_period_boost": True, "enable_source_ranking": True, "enable_temporal_validator": True, "enable_calculator": True}
    res4 = run_dev_grid("grid_4_strong_authority", g4_weights, g4_flags, dev_qs, out_dir)
    results.append(res4)
    
    # Save comparison report
    report_file = os.path.join(out_dir, "dev_tuning_summary.json")
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nDEV Tuning Summary written to {report_file}")

if __name__ == "__main__":
    main()
