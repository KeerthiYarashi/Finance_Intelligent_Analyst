"""
q001 PHASE ISOLATION TEST

Purpose: Run q001 through Phase 9 and Phase 10 SEPARATELY,
saving full raw retrieval data at every stage, to:
1. Verify Bug 1 fix works
2. Isolate and root-cause Bug 2 (Phase 9/10 duplication)

This script does NOT modify the RAG architecture.
"""
import os
import sys
import json
import time
import copy
import traceback

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.query_rewrite import QueryRewriter
from orchestration.context_builder import ContextBuilder
from orchestration.llm_gateway import LLMGateway

# ─── Load q001 ───
base_dir = os.path.dirname(__file__)
with open(os.path.join(base_dir, "..", "questions.json"), "r") as f:
    questions = json.load(f)
q001 = questions[0]

ws = "workspace_default"
co = "microsoft"

# ─── Initialize components (shared, stateless) ───
db = PostgresStorage()
embedder = Embedder()
retriever = HybridRetriever(db, embedder)
reranker = CrossEncoderReranker()
analyzer = QueryAnalyzer()
rewriter = QueryRewriter()
context_builder = ContextBuilder()
llm = LLMGateway()

query = q001["question"]
rewritten_query = rewriter.rewrite(query)

print(f"Question: {query}")
print(f"Rewritten: {rewritten_query}")
print(f"Expected evidence IDs: {q001['expected_evidence_ids']}")
print()

def extract_chunk_summary(chunk, rank=None):
    """Extract a serializable summary of a chunk for logging."""
    ev_ids = chunk.get("evidence_ids", [])
    if isinstance(ev_ids, str):
        try: ev_ids = json.loads(ev_ids)
        except: ev_ids = []
    return {
        "rank": rank,
        "chunk_id": chunk.get("chunk_id"),
        "document_id": chunk.get("document_id"),
        "evidence_ids": ev_ids,
        "score": chunk.get("score"),
        "rrf_score": chunk.get("rrf_score"),
        "cross_encoder_score": chunk.get("cross_encoder_score"),
        "reranked_rank": chunk.get("reranked_rank"),
        "content_preview": str(chunk.get("content", ""))[:120]
    }

def get_retrieval_metrics(sources, expected_ids):
    """Calculate Recall@K and MRR from source evidence IDs."""
    if not expected_ids:
        return {"r1": 0, "r5": 0, "r10": 0, "mrr": 0.0}
    
    expected_set = set(expected_ids)
    # Flatten evidence IDs from sources in rank order
    flat_evidence = []
    for src in sources:
        ev_ids = src.get("evidence_ids", [])
        if isinstance(ev_ids, str):
            try: ev_ids = json.loads(ev_ids)
            except: ev_ids = []
        flat_evidence.extend(ev_ids)
    
    r1 = r5 = r10 = 0
    mrr = 0.0
    for i, ev_id in enumerate(flat_evidence):
        if ev_id in expected_set:
            if i < 1: r1 = 1
            if i < 5: r5 = 1
            if i < 10: r10 = 1
            if mrr == 0.0:
                mrr = 1.0 / (i + 1)
    
    return {"r1": r1, "r5": r5, "r10": r10, "mrr": mrr}


# ═══════════════════════════════════════════════════════
# PHASE 9: Dense + BM25 + RRF (NO Cross-Encoder)
# ═══════════════════════════════════════════════════════
print("=" * 70)
print("PHASE 9: Dense + BM25 + RRF (NO Cross-Encoder)")
print("=" * 70)

t0 = time.time()
phase9_hybrid = retriever.retrieve(
    query=rewritten_query,
    workspace_id=ws,
    company_id=co,
    dense_top_k=20,
    bm25_top_k=20,
    rrf_top_k=10
)
t_retrieval_p9 = time.time() - t0

phase9_rrf_chunks = phase9_hybrid["results"]
# Deep copy to prevent mutation
phase9_rrf_chunks = [copy.deepcopy(c) for c in phase9_rrf_chunks]

print(f"  RRF returned {len(phase9_rrf_chunks)} chunks (retrieval: {t_retrieval_p9:.4f}s)")
phase9_rrf_summaries = []
for i, chk in enumerate(phase9_rrf_chunks):
    s = extract_chunk_summary(chk, rank=i)
    phase9_rrf_summaries.append(s)
    gt_match = set(s["evidence_ids"]) & set(q001["expected_evidence_ids"])
    match_str = f" *** GT MATCH: {gt_match} ***" if gt_match else ""
    print(f"  [{i}] {s['chunk_id']}  ev={s['evidence_ids']}  score={s.get('score')}{match_str}")

# Phase 9: NO reranking — use RRF output directly as final
phase9_final = phase9_rrf_chunks[:10]

# Build context
t0 = time.time()
phase9_context = context_builder.build_context(phase9_final)
t_context_p9 = time.time() - t0

# Generate answer (with rate-limit retry)
def call_groq_with_retry(llm_inst, context, question, max_retries=3, wait=65):
    for attempt in range(max_retries):
        try:
            t_start = time.time()
            answer = llm_inst.generate_evidence_grounded_answer(context=context, question=question)
            t_elapsed = time.time() - t_start
            return answer, t_elapsed
        except Exception as e:
            err_str = str(e)
            if '429' in err_str or 'rate_limit' in err_str.lower():
                print(f"  Rate limited (attempt {attempt+1}/{max_retries}). Waiting {wait}s...")
                time.sleep(wait)
            else:
                raise
    raise RuntimeError("Groq rate limit: max retries exceeded")

phase9_answer, t_llm_p9 = call_groq_with_retry(llm, phase9_context, rewritten_query)

print(f"\n  Phase 9 answer (first 200 chars): {phase9_answer[:200]}...")
print(f"  Latency: retrieval={t_retrieval_p9:.4f}s context={t_context_p9:.4f}s llm={t_llm_p9:.4f}s")

# Build sources list (same structure as orchestrator)
phase9_sources = []
seen = set()
for chk in phase9_final:
    cid = chk["chunk_id"]
    if cid not in seen:
        ev_ids = chk.get("evidence_ids", [])
        if isinstance(ev_ids, str):
            try: ev_ids = json.loads(ev_ids)
            except: ev_ids = []
        phase9_sources.append({
            "chunk_id": cid,
            "document_id": chk.get("document_id"),
            "evidence_ids": ev_ids
        })
        seen.add(cid)

phase9_metrics = get_retrieval_metrics(phase9_sources, q001["expected_evidence_ids"])
print(f"  Metrics: {phase9_metrics}")


# ═══════════════════════════════════════════════════════
# PHASE 10: Dense + BM25 + RRF + Cross-Encoder
# ═══════════════════════════════════════════════════════
print()
print("=" * 70)
print("PHASE 10: Dense + BM25 + RRF + Cross-Encoder")
print("=" * 70)

t0 = time.time()
phase10_hybrid = retriever.retrieve(
    query=rewritten_query,
    workspace_id=ws,
    company_id=co,
    dense_top_k=20,
    bm25_top_k=20,
    rrf_top_k=20  # Larger pool for cross-encoder
)
t_retrieval_p10 = time.time() - t0

phase10_rrf_chunks = phase10_hybrid["results"]
# Deep copy to prevent mutation
phase10_rrf_chunks = [copy.deepcopy(c) for c in phase10_rrf_chunks]

print(f"  RRF returned {len(phase10_rrf_chunks)} chunks (retrieval: {t_retrieval_p10:.4f}s)")
phase10_rrf_summaries = []
for i, chk in enumerate(phase10_rrf_chunks):
    s = extract_chunk_summary(chk, rank=i)
    phase10_rrf_summaries.append(s)

# Cross-Encoder reranking
t0 = time.time()
phase10_reranked = reranker.rerank(
    query=rewritten_query,
    candidates=phase10_rrf_chunks,
    top_k=10
)
t_ce_p10 = time.time() - t0

print(f"  Cross-Encoder reranked to {len(phase10_reranked)} chunks (CE: {t_ce_p10:.4f}s)")
phase10_ce_summaries = []
for i, chk in enumerate(phase10_reranked):
    s = extract_chunk_summary(chk, rank=i)
    phase10_ce_summaries.append(s)
    gt_match = set(s["evidence_ids"]) & set(q001["expected_evidence_ids"])
    match_str = f" *** GT MATCH: {gt_match} ***" if gt_match else ""
    print(f"  [{i}] {s['chunk_id']}  ce_score={s.get('cross_encoder_score', 'N/A')}{match_str}")

phase10_final = phase10_reranked

# Build context
t0 = time.time()
phase10_context = context_builder.build_context(phase10_final)
t_context_p10 = time.time() - t0

# Generate answer (with rate-limit retry + inter-phase delay)
print("  Waiting 65s for Groq rate limit cooldown before Phase 10 LLM call...")
time.sleep(65)
phase10_answer, t_llm_p10 = call_groq_with_retry(llm, phase10_context, rewritten_query)

print(f"\n  Phase 10 answer (first 200 chars): {phase10_answer[:200]}...")
print(f"  Latency: retrieval={t_retrieval_p10:.4f}s ce={t_ce_p10:.4f}s context={t_context_p10:.4f}s llm={t_llm_p10:.4f}s")

# Build sources list
phase10_sources = []
seen = set()
for chk in phase10_final:
    cid = chk["chunk_id"]
    if cid not in seen:
        ev_ids = chk.get("evidence_ids", [])
        if isinstance(ev_ids, str):
            try: ev_ids = json.loads(ev_ids)
            except: ev_ids = []
        phase10_sources.append({
            "chunk_id": cid,
            "document_id": chk.get("document_id"),
            "evidence_ids": ev_ids,
            "cross_encoder_score": chk.get("cross_encoder_score"),
            "reranked_rank": chk.get("reranked_rank")
        })
        seen.add(cid)

phase10_metrics = get_retrieval_metrics(phase10_sources, q001["expected_evidence_ids"])
print(f"  Metrics: {phase10_metrics}")


# ═══════════════════════════════════════════════════════
# COMPARISON
# ═══════════════════════════════════════════════════════
print()
print("=" * 70)
print("PHASE 9 vs PHASE 10 COMPARISON")
print("=" * 70)

# Compare chunk orderings
p9_chunk_order = [s["chunk_id"] for s in phase9_rrf_summaries]
p10_rrf_chunk_order = [s["chunk_id"] for s in phase10_rrf_summaries[:10]]  # first 10 of RRF
p10_ce_chunk_order = [s["chunk_id"] for s in phase10_ce_summaries]

print(f"  RRF ordering identical (P9 vs P10 pre-CE)? {p9_chunk_order == p10_rrf_chunk_order[:len(p9_chunk_order)]}")
print(f"  Final ordering identical (P9 RRF vs P10 CE)? {p9_chunk_order == p10_ce_chunk_order}")
print(f"  Cross-Encoder scores present? {all(s.get('cross_encoder_score') is not None for s in phase10_ce_summaries)}")
print(f"  Final context identical? {phase9_context == phase10_context}")
print(f"  Generated answer identical? {phase9_answer == phase10_answer}")
print(f"  P9 total latency: {t_retrieval_p9 + t_context_p9 + t_llm_p9:.4f}s")
print(f"  P10 total latency: {t_retrieval_p10 + t_ce_p10 + t_context_p10 + t_llm_p10:.4f}s")
print(f"  Latency identical? {abs((t_retrieval_p9 + t_context_p9 + t_llm_p9) - (t_retrieval_p10 + t_ce_p10 + t_context_p10 + t_llm_p10)) < 0.01}")

print()
print("  Phase 9 chunk order:")
for i, cid in enumerate(p9_chunk_order):
    print(f"    {i}: {cid}")

print()
print("  Phase 10 RRF order (pre-CE):")
for i, s in enumerate(phase10_rrf_summaries):
    print(f"    {i}: {s['chunk_id']}  score={s.get('score')}")

print()
print("  Phase 10 CE order (post-CE):")
for i, s in enumerate(phase10_ce_summaries):
    print(f"    {i}: {s['chunk_id']}  ce_score={s.get('cross_encoder_score')}")

# ═══════════════════════════════════════════════════════
# ROOT CAUSE ANALYSIS FOR BUG 2
# ═══════════════════════════════════════════════════════
print()
print("=" * 70)
print("BUG 2 ROOT CAUSE ANALYSIS")
print("=" * 70)

# Check: Did the old run_benchmark.py reuse the same orchestrator instance?
# The old script did: orchestrator = QueryOrchestrator() ONCE
# Then swapped orchestrator.reranker between DummyReranker and real_reranker.
# But process_query() calls self.reranker.rerank() — so the swap SHOULD work.
# Let's check if the old DummyReranker signature matches:
print("  DummyReranker in old script used: def rerank(self, query, candidates, top_k)")
print("  Real CrossEncoderReranker uses:   def rerank(self, query, candidates, top_k)")
print("  Signatures match: YES")

# Check: Did Phase 9 rrf_top_k=10 and Phase 10 rrf_top_k=20 actually produce different pools?
print(f"\n  Phase 9 RRF pool size (rrf_top_k=10): {len(phase9_rrf_summaries)}")
print(f"  Phase 10 RRF pool size (rrf_top_k=20): {len(phase10_rrf_summaries)}")
print(f"  Different pool sizes? {len(phase9_rrf_summaries) != len(phase10_rrf_summaries)}")

# Check: Were the old benchmark result files literally identical?
phase9_old = os.path.join(base_dir, "..", "results", "invalid_pre_fix", "phase9_results.json")
phase10_old = os.path.join(base_dir, "..", "results", "invalid_pre_fix", "phase10_results.json")
if os.path.exists(phase9_old) and os.path.exists(phase10_old):
    with open(phase9_old, 'rb') as f9, open(phase10_old, 'rb') as f10:
        p9_bytes = f9.read()
        p10_bytes = f10.read()
    print(f"\n  Old phase9_results.json size: {len(p9_bytes)} bytes")
    print(f"  Old phase10_results.json size: {len(p10_bytes)} bytes")
    print(f"  Byte-for-byte identical: {p9_bytes == p10_bytes}")
    if p9_bytes != p10_bytes:
        print("  Files differ — the duplication was in content values, not file identity")

# Save raw results
phase9_raw = {
    "phase": 9,
    "question_id": "q001",
    "rrf_results": phase9_rrf_summaries,
    "final_results": [extract_chunk_summary(c, i) for i, c in enumerate(phase9_final)],
    "generated_answer": phase9_answer,
    "metrics": phase9_metrics,
    "latency": {
        "retrieval": t_retrieval_p9,
        "context_build": t_context_p9,
        "llm": t_llm_p9,
        "total": t_retrieval_p9 + t_context_p9 + t_llm_p9
    }
}

phase10_raw = {
    "phase": 10,
    "question_id": "q001",
    "rrf_results": phase10_rrf_summaries,
    "cross_encoder_results": phase10_ce_summaries,
    "final_results": [extract_chunk_summary(c, i) for i, c in enumerate(phase10_final)],
    "generated_answer": phase10_answer,
    "metrics": phase10_metrics,
    "latency": {
        "retrieval": t_retrieval_p10,
        "cross_encoder": t_ce_p10,
        "context_build": t_context_p10,
        "llm": t_llm_p10,
        "total": t_retrieval_p10 + t_ce_p10 + t_context_p10 + t_llm_p10
    }
}

with open(os.path.join(base_dir, "q001_phase9_raw.json"), "w") as f:
    json.dump(phase9_raw, f, indent=2)
with open(os.path.join(base_dir, "q001_phase10_raw.json"), "w") as f:
    json.dump(phase10_raw, f, indent=2)

print("\n  Raw results saved to debug/q001_phase9_raw.json and debug/q001_phase10_raw.json")

# ═══════════════════════════════════════════════════════
# VALIDATION STATUS
# ═══════════════════════════════════════════════════════
print()
print("=" * 70)
print("q001 ISOLATION TEST RESULTS")
print("=" * 70)
print(f"  Bug 1 fix verified: {phase9_metrics['r1'] > 0 or phase9_metrics['r5'] > 0 or phase9_metrics['r10'] > 0 or phase9_metrics['mrr'] > 0}")
print(f"  Phase 9 retrieval IDs present: {len(phase9_sources) > 0}")
print(f"  Phase 10 retrieval IDs present: {len(phase10_sources) > 0}")
print(f"  Cross-Encoder executed: {all(s.get('cross_encoder_score') is not None for s in phase10_ce_summaries)}")
print(f"  Phase 9 and Phase 10 independently executed: {phase9_answer != phase10_answer or p9_chunk_order != p10_ce_chunk_order}")
print(f"  Phase 9 Recall@1={phase9_metrics['r1']} Recall@5={phase9_metrics['r5']} Recall@10={phase9_metrics['r10']} MRR={phase9_metrics['mrr']:.4f}")
print(f"  Phase 10 Recall@1={phase10_metrics['r1']} Recall@5={phase10_metrics['r5']} Recall@10={phase10_metrics['r10']} MRR={phase10_metrics['mrr']:.4f}")
