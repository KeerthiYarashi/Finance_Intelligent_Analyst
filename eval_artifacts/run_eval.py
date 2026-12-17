"""
Reproducible Evaluation Runner for Finance Intelligent Analyst.
Executes V0 baseline verification, V1 full pipeline evaluation across 3 repeated runs,
and retrieval ablation variants, saving raw execution traces to eval_artifacts/raw/.
"""
import os
import sys
import json
import time
import copy
import random
import datetime

# Configure stdout for utf-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Ensure project imports resolve
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "finance-rag")))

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
from orchestration.evidence_selection import select_evidence, ensure_comparison_coverage
from graph.neo4j_client import Neo4jClient
from graph.graph_retriever import GraphRetriever

GIT_COMMIT_HASH = "1891c9a7395451dc8c686f5b110f49be8fa81d6e"
WORKSPACE_ID = "workspace_default"
COMPANY_ID = "microsoft"

# Mapping between gold evaluation source filenames and PostgreSQL document records
DOC_MAPPING = {
    "PressReleaseFY26Q1.pdf": "msft_fy26_q1_earnings",
    "PressReleaseFY26Q2.pdf": "msft_fy26_q2_earnings",
    "PressReleaseFY26Q3.pdf": "msft_fy26_q3_earnings",
    "PressReleaseFY26Q4.pdf": "msft_fy26_q4_earnings",
}
REV_DOC_MAPPING = {v: k for k, v in DOC_MAPPING.items()}
FOUR_DOCS = list(DOC_MAPPING.values())


def load_gold_dataset():
    dataset_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results", "v0", "evaluation_dataset.json"))
    with open(dataset_path, "r", encoding="utf-8") as f:
        return json.load(f)


def export_v0_raw_records():
    """Exports raw V0 records from verified baseline jsonl to eval_artifacts/raw/v0/"""
    v0_raw_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "raw", "v0"))
    os.makedirs(v0_raw_dir, exist_ok=True)
    
    v0_jsonl = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results", "v0", "evaluation_results.jsonl"))
    if not os.path.exists(v0_jsonl):
        print(f"Warning: {v0_jsonl} not found")
        return
        
    with open(v0_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            qid = rec["question_id"]
            rec["git_commit_hash"] = GIT_COMMIT_HASH
            rec["config"] = "v0_baseline"
            out_file = os.path.join(v0_raw_dir, f"{qid}.json")
            with open(out_file, "w", encoding="utf-8") as out:
                json.dump(rec, out, indent=2)
    print(f"Exported V0 baseline raw records to {v0_raw_dir}")


def run_v1_evaluation(
    runs=3,
    use_cross_encoder=False,
    output_subdir=None,
    use_graph=False,
    start_question_id=None,
    resume=False,
    graph_namespace=None,
):
    """
    Executes V1 evaluation across all 20 queries for `runs` repeated executions.
    """
    if graph_namespace and not use_graph:
        raise ValueError('graph_namespace requires use_graph=True')
    sub_dir = output_subdir or (("v1_" + graph_namespace) if graph_namespace else "v1_graph_fixed" if use_graph else "v1_fixed_ce" if use_cross_encoder else "v1_fixed_no_ce")
    raw_base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "raw", sub_dir))
    os.makedirs(raw_base_dir, exist_ok=True)
    
    gold_data = load_gold_dataset()
    
    # Initialize components
    print(f"Initializing V1 pipeline components (use_cross_encoder={use_cross_encoder})...")
    db = PostgresStorage()
    embedder = Embedder()
    retriever = HybridRetriever(db, embedder)
    reranker = CrossEncoderReranker() if use_cross_encoder else None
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
    graph_retriever = None
    neo4j = None
    if use_graph:
        neo4j = Neo4jClient()
        if neo4j.is_available():
            graph_retriever = GraphRetriever(neo4j, graph_namespace=graph_namespace)
            print("Neo4j graph retrieval: enabled")
        else:
            if graph_namespace:
                raise RuntimeError('Experimental graph unavailable; refusing hybrid-only evaluation')
            print("Neo4j graph retrieval: unavailable; using hybrid fallback")
    
    for run_idx in range(1, runs + 1):
        print(f"\n=======================================================")
        print(f"STARTING V1 EVALUATION RUN {run_idx}/{runs} (CE={use_cross_encoder}, seed=42, temp=0.0)")
        print(f"=======================================================")
        random.seed(42 + run_idx)
        run_dir = os.path.join(raw_base_dir, f"run_{run_idx}")
        os.makedirs(run_dir, exist_ok=True)
        
        started = start_question_id is None
        for q_item in gold_data:
            qid = q_item["question_id"]
            if not started:
                if qid != start_question_id:
                    continue
                started = True
            question = q_item["question"]
            trace_path = os.path.join(run_dir, f"{qid}.json")
            if os.path.exists(trace_path):
                if resume:
                    with open(trace_path, encoding="utf-8") as previous:
                        saved = json.load(previous)
                    if saved.get("pipeline_revision") != "period_selection_v3_coverage" or saved.get("graph_enabled") != use_graph:
                        raise ValueError(f"Cannot resume incompatible trace {trace_path}; use a fresh output folder.")
                    if saved.get('graph_namespace') != graph_namespace:
                        raise ValueError('Cannot resume traces from a different graph namespace')
                    print(f"[{run_idx}/{runs}] Skipping completed {qid}")
                    continue
                raise FileExistsError(f"Trace already exists: {trace_path}. Use a fresh output folder or resume=True.")
            print(f"[{run_idx}/{runs}] Evaluating {qid}: {question[:50]}...")
            
            trace = {
                "question_id": qid,
                "run_id": run_idx,
                "config": "v1_hybrid_grounded" if use_cross_encoder else "v1_hybrid_no_ce",
                "git_commit_hash": GIT_COMMIT_HASH,
                "timestamp": datetime.datetime.utcnow().isoformat(),
                "query": question,
                "category": q_item["category"],
                "answerable": q_item["answerable"],
                "expected_answer": q_item["expected_answer"],
                "acceptable_keywords": q_item.get("acceptable_keywords", []),
                "relevant_sources": q_item.get("relevant_sources", []),
                "required_quarters": q_item.get("required_quarters", []),
                "pipeline_revision": "period_selection_v3_coverage",
                "graph_namespace": graph_namespace,
                "model_settings": {"provider": llm_gateway.provider, "model": llm_gateway.model,
                                   "temperature": llm_gateway.temperature, "max_tokens": llm_gateway.max_tokens},
            }
            
            t_total_start = time.time()
            
            # 1. Query Analysis & Rewrite
            analysis = analyzer.analyze(question)
            rewritten_query = rewriter.rewrite(question)
            trace["analysis"] = analysis
            trace["rewritten_query"] = rewritten_query
            
            # 2. Hybrid Retrieval
            t_ret_start = time.time()
            dense_top_k = 20
            bm25_top_k = 20
            rrf_top_k = 20
            hybrid_res = retriever.retrieve(
                query=rewritten_query,
                workspace_id=WORKSPACE_ID,
                company_id=COMPANY_ID,
                dense_top_k=dense_top_k,
                bm25_top_k=bm25_top_k,
                rrf_top_k=rrf_top_k,
                document_ids=None,
                target_periods=analysis.get("fiscal_periods") or None
            )
            candidate_chunks = hybrid_res["results"]
            graph_added = 0
            graph_seconds = 0.0
            graph_error = None
            if graph_retriever:
                t_graph_start = time.time()
                try:
                    graph_candidates = graph_retriever.retrieve(
                        workspace_id=WORKSPACE_ID,
                        company_id=COMPANY_ID,
                        query=question,
                        analysis=analysis,
                        top_k=20,
                    )
                    graph_evidence_ids = [
                        c.get("evidence_id")
                        for c in graph_candidates
                        if c.get("evidence_id")
                    ]
                    graph_chunks = db.get_chunks_by_evidence_ids(
                        WORKSPACE_ID,
                        COMPANY_ID,
                        list(dict.fromkeys(graph_evidence_ids)),
                    )
                    existing_chunk_ids = {
                        c.get("chunk_id") for c in candidate_chunks
                    }
                    new_graph_chunks = []
                    for chunk in graph_chunks:
                        chunk_id = chunk.get("chunk_id")
                        if chunk_id and chunk_id not in existing_chunk_ids:
                            chunk["retrieval_source"] = "graph"
                            new_graph_chunks.append(chunk)
                            existing_chunk_ids.add(chunk_id)
                    graph_added = len(new_graph_chunks)
                    # Preserve hybrid ordering while ensuring graph evidence can
                    # enter the final context window.
                    candidate_chunks = candidate_chunks + new_graph_chunks
                except Exception as exc:
                    if graph_namespace:
                        raise RuntimeError(f'Experimental graph query failed for {qid}; refusing silent fallback') from exc
                    graph_error = str(exc)
                    print(f"    Graph retrieval failed for {qid}: {exc}")
                finally:
                    graph_seconds = time.time() - t_graph_start
            t_retrieval = time.time() - t_ret_start
            
            trace["retrieved_candidates_count"] = len(candidate_chunks)
            trace["graph_enabled"] = use_graph
            trace["graph_added_candidates"] = graph_added
            trace["graph_latency"] = graph_seconds
            trace["graph_available"] = graph_retriever is not None
            trace["graph_error"] = graph_error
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
                    "retrieval_source": c.get("retrieval_source", "hybrid"),
                    "content_preview": c.get("content", "")[:120]
                }
                for idx, c in enumerate(candidate_chunks)
            ]
            
            # 3. Cross-Encoder Reranking / Selection
            t_rerank_start = time.time()
            final_top_k = 4
            if use_cross_encoder:
                reranked_chunks = reranker.rerank(
                    query=rewritten_query,
                    candidates=candidate_chunks,
                    top_k=final_top_k
                )
                t_reranking = time.time() - t_rerank_start
            else:
                reranked_chunks = select_evidence(candidate_chunks, question, analysis, final_top_k)
                t_reranking = 0.0
            
            t_coverage_start = time.time()
            reranked_chunks = ensure_comparison_coverage(db, WORKSPACE_ID, COMPANY_ID, reranked_chunks, question, analysis)
            trace['comparison_coverage_latency'] = time.time() - t_coverage_start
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
            
            # Check empty candidates
            if not reranked_chunks and analysis.get("query_type") != "CONVERSATIONAL":
                trace["abstention"] = {"abstained": True, "reason": "EMPTY_RETRIEVAL"}
                trace["generated_answer"] = "The information is not available in the uploaded documents."
                trace["citations"] = []
                trace["latency"] = {
                    "retrieval": t_retrieval,
                    "reranking": t_reranking,
                    "expansion": 0.0,
                    "generation": 0.0,
                    "validation": 0.0,
                    "total": time.time() - t_total_start
                }
                with open(os.path.join(run_dir, f"{qid}.json"), "w", encoding="utf-8") as out:
                    json.dump(trace, out, indent=2)
                continue
                
            # 4. Context Expansion
            t_exp_start = time.time()
            expanded_chunks = context_expander.expand(
                reranked_chunks,
                mode="parent",
                superchunk_window=1
            )
            context_str = context_builder.build_context(expanded_chunks)
            t_expansion = time.time() - t_exp_start
            trace["expanded_context"] = context_str
            
            # Prepare sources for citation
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
            
            # 5. Reasoning & Deterministic Calculator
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
            
            # 6. Validation
            t_val_start = time.time()
            validation_result = validator.validate(
                question=question,
                answer=answer,
                context_str=context_str,
                sources=sources,
                calculation_result=calc_result,
                analysis=analysis
            )
            
            # 7. Self-Correction / Retry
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
            
            # 8. Abstention Policy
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
            
            out_file = os.path.join(run_dir, f"{qid}.json")
            with open(out_file, "w", encoding="utf-8") as out:
                json.dump(trace, out, indent=2)
                
            # If run 1, also copy to base raw dir as standard reference
            if run_idx == 1:
                with open(os.path.join(raw_base_dir, f"{qid}.json"), "w", encoding="utf-8") as out:
                    json.dump(trace, out, indent=2)
                    
            print(f"    [OK] Answered in {t_total:.2f}s | Abstained: {is_abstained} | Valid: {final_validation.get('status')}")
            # Cooldown to respect Groq rate limits
            time.sleep(2.0)
            
    print(f"\nCompleted {runs} evaluation runs of V1 pipeline.")


def run_retrieval_ablations():
    """
    Evaluates retrieval ablations:
    1. dense_only (PGVector cosine similarity)
    2. hybrid_no_ce (Dense + BM25 + RRF without Cross-Encoder)
    3. hybrid_ce (Dense + BM25 + RRF + Cross-Encoder)
    """
    ablation_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "raw", "ablations"))
    os.makedirs(ablation_dir, exist_ok=True)
    
    gold_data = load_gold_dataset()
    db = PostgresStorage()
    embedder = Embedder()
    retriever = HybridRetriever(db, embedder)
    reranker = CrossEncoderReranker()
    rewriter = QueryRewriter()
    
    print("\n=======================================================")
    print("RUNNING RETRIEVAL ABLATION EXPERIMENTS")
    print("=======================================================")
    
    dense_traces = []
    hybrid_traces = []
    hybrid_ce_traces = []
    
    for q_item in gold_data:
        qid = q_item["question_id"]
        q = q_item["question"]
        rq = rewriter.rewrite(q)
        
        # Dense Only
        t0 = time.time()
        q_emb = embedder.embed_texts([rq])[0]
        dense_results = db.search_chunks(workspace_id=WORKSPACE_ID, company_id=COMPANY_ID, query_embedding=q_emb, limit=20, document_ids=None)
        t_dense = time.time() - t0
        dense_candidates = [
            {
                "rank": idx + 1,
                "chunk_id": c["chunk_id"],
                "document_id": c["document_id"],
                "source_file": REV_DOC_MAPPING.get(c["document_id"], c.get("source_file", c["document_id"])),
                "similarity": c.get("similarity")
            }
            for idx, c in enumerate(dense_results)
        ]
        dense_traces.append({"question_id": qid, "retrieved_candidates": dense_candidates, "latency": t_dense})
        
        # Hybrid (Dense + BM25 + RRF)
        t0 = time.time()
        hybrid_res = retriever.retrieve(query=rq, workspace_id=WORKSPACE_ID, company_id=COMPANY_ID, dense_top_k=20, bm25_top_k=20, rrf_top_k=20, document_ids=None)
        t_hybrid = time.time() - t0
        hybrid_candidates = [
            {
                "rank": idx + 1,
                "chunk_id": c["chunk_id"],
                "document_id": c["document_id"],
                "source_file": REV_DOC_MAPPING.get(c["document_id"], c.get("source_file", c["document_id"])),
                "rrf_score": c.get("rrf_score")
            }
            for idx, c in enumerate(hybrid_res["results"])
        ]
        hybrid_traces.append({"question_id": qid, "retrieved_candidates": hybrid_candidates, "latency": t_hybrid})
        
        # Hybrid + Cross-Encoder Reranker
        t0 = time.time()
        reranked = reranker.rerank(query=rq, candidates=hybrid_res["results"], top_k=20)
        t_ce = time.time() - t0
        ce_candidates = [
            {
                "rank": idx + 1,
                "chunk_id": c["chunk_id"],
                "document_id": c["document_id"],
                "source_file": REV_DOC_MAPPING.get(c["document_id"], c.get("source_file", c["document_id"])),
                "cross_encoder_score": c.get("cross_encoder_score")
            }
            for idx, c in enumerate(reranked)
        ]
        hybrid_ce_traces.append({"question_id": qid, "retrieved_candidates": ce_candidates, "latency": t_dense + t_ce})
        
    with open(os.path.join(ablation_dir, "dense_only.json"), "w", encoding="utf-8") as f:
        json.dump(dense_traces, f, indent=2)
    with open(os.path.join(ablation_dir, "hybrid_no_ce.json"), "w", encoding="utf-8") as f:
        json.dump(hybrid_traces, f, indent=2)
    with open(os.path.join(ablation_dir, "hybrid_ce.json"), "w", encoding="utf-8") as f:
        json.dump(hybrid_ce_traces, f, indent=2)
        
    print(f"Saved retrieval ablation traces to {ablation_dir}")


if __name__ == "__main__":
    print("Phase 4: Running Full Evaluation Suite")
    export_v0_raw_records()
    ab_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "raw", "ablations"))
    if not (os.path.exists(os.path.join(ab_dir, "dense_only.json")) and os.path.exists(os.path.join(ab_dir, "hybrid_ce.json"))):
        run_retrieval_ablations()
    else:
        print("Retrieval ablations already present; skipping recomputation.")
    run_v1_evaluation(runs=3, use_cross_encoder=False)
    print("\nAll evaluation runs complete. Proceed to compute_metrics.py")
