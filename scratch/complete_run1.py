import os
import sys
import json
import time
import random
import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'eval_artifacts')))

from run_eval import (
    load_gold_dataset, GIT_COMMIT_HASH, WORKSPACE_ID, COMPANY_ID,
    FOUR_DOCS, REV_DOC_MAPPING
)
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

db = PostgresStorage()
embedder = Embedder()
retriever = HybridRetriever(db, embedder)
reranker = CrossEncoderReranker()
analyzer = QueryAnalyzer()
rewriter = QueryRewriter()
context_expander = ContextExpander(db)
context_builder = ContextBuilder()
calculator = PythonCalculator()
llm_gateway = LLMGateway()
validator = EvidenceValidator()
self_corrector = SelfCorrector(llm_gateway)
targeted_retry = TargetedRetry(llm_gateway)
abstention_policy = AbstentionPolicy()

gold_data = load_gold_dataset()
run_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'eval_artifacts', 'raw', 'v1', 'run_1'))
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'eval_artifacts', 'raw', 'v1'))
os.makedirs(run_dir, exist_ok=True)

# Complete Q17, Q18, Q19, Q20
remaining_qids = ["Q19", "Q20"]
for q_item in gold_data:
    qid = q_item["question_id"]
    if qid not in remaining_qids:
        continue
    question = q_item["question"]
    print(f"Evaluating {qid}: {question[:50]}...")
    
    trace = {
        "question_id": qid,
        "run_id": 1,
        "config": "v1_hybrid_grounded",
        "git_commit_hash": GIT_COMMIT_HASH,
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "query": question,
        "category": q_item["category"],
        "answerable": q_item["answerable"],
        "expected_answer": q_item["expected_answer"],
        "acceptable_keywords": q_item.get("acceptable_keywords", []),
        "relevant_sources": q_item.get("relevant_sources", []),
        "required_quarters": q_item.get("required_quarters", []),
    }
    
    t_total_start = time.time()
    analysis = analyzer.analyze(question)
    rewritten_query = rewriter.rewrite(question)
    trace["analysis"] = analysis
    trace["rewritten_query"] = rewritten_query
    
    t_ret_start = time.time()
    hybrid_res = retriever.retrieve(
        query=rewritten_query,
        workspace_id=WORKSPACE_ID,
        company_id=COMPANY_ID,
        dense_top_k=20,
        bm25_top_k=20,
        rrf_top_k=20,
        document_ids=FOUR_DOCS
    )
    candidate_chunks = hybrid_res["results"]
    t_retrieval = time.time() - t_ret_start
    
    trace["retrieved_candidates_count"] = len(candidate_chunks)
    trace["retrieved_candidates"] = [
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
    ]
    
    t_rerank_start = time.time()
    reranked_chunks = reranker.rerank(
        query=rewritten_query,
        candidates=candidate_chunks,
        top_k=4
    )
    t_reranking = time.time() - t_rerank_start
    
    trace["reranked_chunks"] = [
        {
            "rank": idx + 1,
            "chunk_id": c["chunk_id"],
            "document_id": c["document_id"],
            "source_file": REV_DOC_MAPPING.get(c["document_id"], c["document_id"]),
            "page": c.get("page_start", 0),
            "cross_encoder_score": c.get("cross_encoder_score"),
            "content_preview": c.get("content", "")[:120]
        }
        for idx, c in enumerate(reranked_chunks)
    ]
    
    t_exp_start = time.time()
    expanded_chunks = context_expander.expand(
        reranked_chunks,
        mode="parent",
        superchunk_window=1
    )
    context_str = context_builder.build_context(expanded_chunks)
    t_expansion = time.time() - t_exp_start
    trace["expanded_context"] = context_str
    
    sources = []
    seen_chunks = set()
    for c in expanded_chunks:
        cid = c["chunk_id"]
        if cid not in seen_chunks:
            doc_name = REV_DOC_MAPPING.get(c["document_id"], c["document_id"])
            if not doc_name.endswith(".pdf"):
                doc_name = doc_name + ".pdf"
            sources.append({
                "chunk_id": cid,
                "document_id": c["document_id"],
                "file": doc_name,
                "page": c.get("page_start", 0),
                "section": c.get("section", ""),
                "content": c.get("content", ""),
                "evidence_ids": c.get("evidence_ids", [])
            })
            seen_chunks.add(cid)
    trace["sources"] = sources
    
    t_gen_start = time.time()
    calc_result = None
    q_type = analysis.get("query_type", "FACTUAL")
    if q_type == "NUMERICAL" or analysis.get("requires_calculation"):
        calc_plan = llm_gateway.extract_calculation_plan(context_str, rewritten_query)
        trace["calculation_plan"] = calc_plan
        if calc_plan and calc_plan.get("operation") != "none":
            calc_result = calculator.calculate(calc_plan)
            trace["calculator_result"] = calc_result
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
    
    t_val_start = time.time()
    validation_result = validator.validate(
        question=question,
        answer=answer,
        context_str=context_str,
        sources=sources,
        calculation_result=calc_result,
        analysis=analysis
    )
    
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
    t_validation = time.time() - t_val_start
    
    abstention_res = abstention_policy.evaluate(
        retrieved_chunks_count=len(sources),
        final_validation=final_validation,
        calculation=calc_result,
        original_answer=final_answer
    )
    is_abstained = abstention_res.get("abstained", False)
    if is_abstained:
        final_answer = abstention_res.get("message", "I can't provide a reliable answer because the available evidence does not contain enough information to answer the question reliably.")
        
    trace["generated_answer"] = final_answer
    trace["citations"] = sources
    trace["validation"] = final_validation
    trace["retry_count"] = retry_count
    trace["abstention"] = abstention_res
    trace["is_abstained"] = is_abstained
    
    t_total = time.time() - t_total_start
    trace["latency"] = {
        "retrieval": t_retrieval,
        "reranking": t_reranking,
        "expansion": t_expansion,
        "generation": t_generation,
        "validation": t_validation,
        "total": t_total
    }
    
    with open(os.path.join(run_dir, f"{qid}.json"), "w", encoding="utf-8") as out:
        json.dump(trace, out, indent=2)
    with open(os.path.join(base_dir, f"{qid}.json"), "w", encoding="utf-8") as out:
        json.dump(trace, out, indent=2)
        
    print(f"    [OK] Answered {qid} in {t_total:.2f}s | Abstained: {is_abstained} | Valid: {final_validation.get('status')}")
    time.sleep(3.0)

print("Completed Q17-Q20 for Run 1.")
