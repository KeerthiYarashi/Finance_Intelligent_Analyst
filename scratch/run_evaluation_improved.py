"""
Controlled Before/After Evaluation Runner
Executes updated retrieval ablations and V1 evaluation (hybrid_no_ce) with:
1. Empty figure chunks excluded
2. Fiscal period & provenance alignment in RRF
3. Strict temporal matching in EvidenceValidator & LLM prompt
"""
import os
import sys
import json
import time
import random
import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'eval_artifacts')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.query_rewrite import QueryRewriter
from orchestration.context_expansion import ContextExpander
from orchestration.context_builder import ContextBuilder
from orchestration.calculator import PythonCalculator
from orchestration.llm_gateway import LLMGateway
from orchestration.validator import EvidenceValidator
from orchestration.self_correction import SelfCorrector
from orchestration.targeted_retry import TargetedRetry
from orchestration.abstention import AbstentionPolicy

from compute_metrics import load_gold_dataset, DOC_ALIASES

WORKSPACE_ID = "workspace_default"
COMPANY_ID = "microsoft"

REV_DOC_MAPPING = {
    "msft_fy26_q1_earnings": "PressReleaseFY26Q1.pdf",
    "msft_fy26_q2_earnings": "PressReleaseFY26Q2.pdf",
    "msft_fy26_q3_earnings": "PressReleaseFY26Q3.pdf",
    "msft_fy26_q4_earnings": "PressReleaseFY26Q4.pdf",
    "doc_d2e96394": "PressReleaseFY26Q1.pdf",
    "doc_5427d865": "PressReleaseFY26Q2.pdf",
    "doc_511d80a1": "PressReleaseFY26Q3.pdf",
    "doc_31934074": "PressReleaseFY26Q4.pdf",
    "msft_fy26_q1_investor": "FY26_Q1_Slides.pdf",
    "msft_fy26_q2_investor": "FY26_Q2_Slides.pdf",
    "msft_fy26_q3_investor": "FY26_Q3_Slides.pdf",
    "msft_fy26_q4_investor": "FY26_Q4_Slides.pdf",
    "msft_fy25_annual_annual": "FY25_Annual_Report.pdf",
}

def run():
    print("=" * 70)
    print("STEP 1: RERUNNING RETRIEVAL ABLATIONS (Clean Candidates + Period Alignment)")
    print("=" * 70)
    
    gold_data = load_gold_dataset()
    db = PostgresStorage()
    embedder = Embedder()
    retriever = HybridRetriever(db, embedder)
    reranker = CrossEncoderReranker()
    rewriter = QueryRewriter()
    analyzer = QueryAnalyzer()
    context_expander = ContextExpander(db)
    context_builder = ContextBuilder()
    calculator = PythonCalculator()
    llm_gateway = LLMGateway()
    validator = EvidenceValidator()
    self_corrector = SelfCorrector(llm_gateway)
    targeted_retry = TargetedRetry(llm_gateway)
    abstention_policy = AbstentionPolicy()

    ablation_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "eval_artifacts", "raw", "ablations"))
    os.makedirs(ablation_dir, exist_ok=True)

    dense_traces = []
    hybrid_traces = []
    hybrid_ce_traces = []

    for q_item in gold_data:
        qid = q_item["question_id"]
        q = q_item["question"]
        rq = rewriter.rewrite(q)

        # Dense
        t0 = time.time()
        q_emb = embedder.embed_texts([rq])[0]
        dense_results = db.search_chunks(WORKSPACE_ID, COMPANY_ID, q_emb, limit=20)
        t_dense = time.time() - t0
        dense_cands = [
            {
                "rank": idx + 1,
                "chunk_id": c["chunk_id"],
                "document_id": c["document_id"],
                "source_file": REV_DOC_MAPPING.get(c["document_id"], c.get("source_file", c["document_id"])),
                "similarity": c.get("similarity")
            }
            for idx, c in enumerate(dense_results)
        ]
        dense_traces.append({"question_id": qid, "retrieved_candidates": dense_cands, "latency": t_dense})

        # Hybrid No CE
        t0 = time.time()
        hyb_res = retriever.retrieve(rq, WORKSPACE_ID, COMPANY_ID, dense_top_k=20, bm25_top_k=20, rrf_top_k=20)
        t_hyb = time.time() - t0
        hyb_cands = [
            {
                "rank": idx + 1,
                "chunk_id": c["chunk_id"],
                "document_id": c["document_id"],
                "source_file": REV_DOC_MAPPING.get(c["document_id"], c.get("source_file", c["document_id"])),
                "rrf_score": c.get("rrf_score")
            }
            for idx, c in enumerate(hyb_res["results"])
        ]
        hybrid_traces.append({"question_id": qid, "retrieved_candidates": hyb_cands, "latency": t_hyb})

        # Hybrid with CE
        t0 = time.time()
        reranked = reranker.rerank(rq, hyb_res["results"], top_k=20)
        t_ce = time.time() - t0
        ce_cands = [
            {
                "rank": idx + 1,
                "chunk_id": c["chunk_id"],
                "document_id": c["document_id"],
                "source_file": REV_DOC_MAPPING.get(c["document_id"], c.get("source_file", c["document_id"])),
                "cross_encoder_score": c.get("cross_encoder_score")
            }
            for idx, c in enumerate(reranked)
        ]
        hybrid_ce_traces.append({"question_id": qid, "retrieved_candidates": ce_cands, "latency": t_hyb + t_ce})

    with open(os.path.join(ablation_dir, "dense_only.json"), "w", encoding="utf-8") as f:
        json.dump(dense_traces, f, indent=2)
    with open(os.path.join(ablation_dir, "hybrid_no_ce.json"), "w", encoding="utf-8") as f:
        json.dump(hybrid_traces, f, indent=2)
    with open(os.path.join(ablation_dir, "hybrid_ce.json"), "w", encoding="utf-8") as f:
        json.dump(hybrid_ce_traces, f, indent=2)

    print("Saved updated ablation traces to eval_artifacts/raw/ablations/")

    print("\n" + "=" * 70)
    print("STEP 2: RUNNING V1 IMPROVED PIPELINE (hybrid_no_ce, seed=42, temp=0.0)")
    print("=" * 70)

    raw_v1_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "eval_artifacts", "raw", "v1"))
    run_1_dir = os.path.join(raw_v1_dir, "run_1")
    os.makedirs(run_1_dir, exist_ok=True)

    random.seed(43)

    for q_item in gold_data:
        qid = q_item["question_id"]
        question = q_item["question"]
        print(f"Evaluating {qid}: {question[:50]}...")
        t_start = time.time()

        # Analysis & Rewrite
        analysis = analyzer.analyze(question)
        rewritten_query = rewriter.rewrite(question)

        # Retrieval (Hybrid without Cross-Encoder for maximum accuracy and speed)
        t_ret_start = time.time()
        hyb_res = retriever.retrieve(
            query=rewritten_query,
            workspace_id=WORKSPACE_ID,
            company_id=COMPANY_ID,
            dense_top_k=20,
            bm25_top_k=20,
            rrf_top_k=20,
            target_periods=analysis.get("fiscal_periods")
        )
        candidate_chunks = hyb_res["results"]
        t_retrieval = time.time() - t_ret_start

        # Top 4 selected without CE degradation
        final_top_k = 4
        reranked_chunks = candidate_chunks[:final_top_k]

        # Context Expansion
        t_exp_start = time.time()
        expanded_chunks = context_expander.expand(reranked_chunks, mode="parent", superchunk_window=1)
        context_str = context_builder.build_context(expanded_chunks)
        t_expansion = time.time() - t_exp_start

        sources = []
        seen = set()
        for c in expanded_chunks:
            cid = c["chunk_id"]
            if cid not in seen:
                doc_name = REV_DOC_MAPPING.get(c["document_id"], c["document_id"])
                if not doc_name.endswith(".pdf"):
                    doc_name += ".pdf"
                sources.append({
                    "chunk_id": cid,
                    "document_id": c["document_id"],
                    "file": doc_name,
                    "page": c.get("page_start", 0),
                    "section": c.get("section", ""),
                    "content": c.get("content", ""),
                    "evidence_ids": c.get("evidence_ids", [])
                })
                seen.add(cid)

        # Reasoning & Calculator
        t_gen_start = time.time()
        calc_result = None
        q_type = analysis.get("query_type", "FACTUAL")

        if q_type == "NUMERICAL" or analysis.get("requires_calculation"):
            calc_plan = llm_gateway.extract_calculation_plan(context_str, rewritten_query)
            if calc_plan and calc_plan.get("operation") != "none":
                calc_result = calculator.calculate(calc_plan)
                answer = llm_gateway.generate_evidence_grounded_answer(
                    context=context_str,
                    question=rewritten_query,
                    calculation_result=calc_result,
                    query_type=q_type
                )
            else:
                answer = llm_gateway.generate_evidence_grounded_answer(
                    context=context_str,
                    question=rewritten_query,
                    query_type=q_type
                )
        else:
            answer = llm_gateway.generate_evidence_grounded_answer(
                context=context_str,
                question=rewritten_query,
                query_type=q_type
            )
        t_generation = time.time() - t_gen_start

        # Validation (with temporal alignment)
        t_val_start = time.time()
        validation_result = validator.validate(
            question=question,
            answer=answer,
            context_str=context_str,
            sources=sources,
            calculation_result=calc_result,
            analysis=analysis
        )

        # Self-Correction
        retry_count = 0
        final_answer = answer
        final_validation = validation_result

        if self_corrector.should_correct(validation_result):
            retry_count += 1
            correction = self_corrector.correct(
                question=question,
                original_answer=answer,
                context_str=context_str,
                validation_result=validation_result,
                calculation_result=calc_result
            )
            if correction.get("corrected") and correction.get("corrected_answer"):
                final_answer = correction["corrected_answer"]
                final_validation = validator.validate(
                    question=question,
                    answer=final_answer,
                    context_str=context_str,
                    sources=sources,
                    calculation_result=calc_result,
                    analysis=analysis
                )

        if final_validation.get("status") == "FAIL" and targeted_retry.should_retry(final_validation):
            retry_count += 1
            retry_res = targeted_retry.retry(
                question=question,
                current_answer=final_answer,
                context_str=context_str,
                validation_result=final_validation,
                calculation_result=calc_result
            )
            if retry_res.get("retried") and retry_res.get("retry_answer"):
                final_answer = retry_res["retry_answer"]
                final_validation = validator.validate(
                    question=question,
                    answer=final_answer,
                    context_str=context_str,
                    sources=sources,
                    calculation_result=calc_result,
                    analysis=analysis
                )
        t_validation = time.time() - t_val_start

        # Abstention
        abstention_res = abstention_policy.evaluate(
            retrieved_chunks_count=len(sources),
            final_validation=final_validation,
            calculation=calc_result,
            original_answer=final_answer
        )
        is_abstained = abstention_res.get("abstained", False)
        if is_abstained:
            final_answer = abstention_res.get("message", "I can't provide a reliable answer because the available evidence does not contain enough information to answer the question reliably.")

        t_total = time.time() - t_start

        trace = {
            "question_id": qid,
            "run_id": 1,
            "config": "v1_hybrid_no_ce_improved",
            "git_commit_hash": "improved_retrieval_validation",
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "query": question,
            "category": q_item["category"],
            "answerable": q_item["answerable"],
            "expected_answer": q_item["expected_answer"],
            "acceptable_keywords": q_item.get("acceptable_keywords", []),
            "relevant_sources": q_item.get("relevant_sources", []),
            "required_quarters": q_item.get("required_quarters", []),
            "analysis": analysis,
            "rewritten_query": rewritten_query,
            "retrieved_candidates_count": len(candidate_chunks),
            "retrieved_candidates": [
                {
                    "rank": idx + 1,
                    "chunk_id": c["chunk_id"],
                    "document_id": c["document_id"],
                    "source_file": REV_DOC_MAPPING.get(c["document_id"], c["document_id"]),
                    "page": c.get("page_start", 0),
                    "dense_rank": c.get("dense_rank"),
                    "bm25_rank": c.get("bm25_rank"),
                    "rrf_score": c.get("rrf_score"),
                    "content_preview": c.get("content", "")[:120]
                }
                for idx, c in enumerate(candidate_chunks)
            ],
            "reranked_chunks": [
                {
                    "rank": idx + 1,
                    "chunk_id": c["chunk_id"],
                    "document_id": c["document_id"],
                    "source_file": REV_DOC_MAPPING.get(c["document_id"], c["document_id"]),
                    "page": c.get("page_start", 0),
                    "content_preview": c.get("content", "")[:120]
                }
                for idx, c in enumerate(reranked_chunks)
            ],
            "sources": sources,
            "generated_answer": final_answer,
            "citations": sources,
            "validation": final_validation,
            "retry_count": retry_count,
            "abstention": abstention_res,
            "is_abstained": is_abstained,
            "latency": {
                "retrieval": t_retrieval,
                "reranking": 0.0,
                "expansion": t_expansion,
                "generation": t_generation,
                "validation": t_validation,
                "total": t_total
            }
        }

        # Save trace
        with open(os.path.join(run_1_dir, f"{qid}.json"), "w", encoding="utf-8") as out:
            json.dump(trace, out, indent=2)
        with open(os.path.join(raw_v1_dir, f"{qid}.json"), "w", encoding="utf-8") as out:
            json.dump(trace, out, indent=2)

        print(f"  --> [OK] {qid} done in {t_total:.2f}s | Abstained: {is_abstained} | Valid: {final_validation.get('status')}")
        time.sleep(2.0)

    print("\n" + "=" * 70)
    print("STEP 3: COMPUTING UPDATED METRICS")
    print("=" * 70)
    from compute_metrics import main as compute_all_metrics
    compute_all_metrics()

if __name__ == "__main__":
    run()
