import os
import sys
import json
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.query_rewrite import QueryRewriter

DOC_MAPPING = {
    "PressReleaseFY26Q1.pdf": "msft_fy26_q1_earnings",
    "PressReleaseFY26Q2.pdf": "msft_fy26_q2_earnings",
    "PressReleaseFY26Q3.pdf": "msft_fy26_q3_earnings",
    "PressReleaseFY26Q4.pdf": "msft_fy26_q4_earnings",
}
REV_DOC_MAPPING = {v: k for k, v in DOC_MAPPING.items()}
FOUR_DOCS = list(DOC_MAPPING.values())

dataset_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results", "v0", "evaluation_dataset.json"))
with open(dataset_path, "r", encoding="utf-8") as f:
    gold_data = json.load(f)

db = PostgresStorage()
embedder = Embedder()
retriever = HybridRetriever(db, embedder)
reranker = CrossEncoderReranker()
rewriter = QueryRewriter()

# Evaluate across all 17 answerable queries
print(f"Testing 4-document retrieval on {len(FOUR_DOCS)} documents: {FOUR_DOCS}")

results = []
for q in gold_data:
    if not q["answerable"]:
        continue
    qid = q["question_id"]
    query = q["question"]
    gold_sources = q.get("relevant_sources", [])
    gold_doc_ids = [DOC_MAPPING.get(s, s) for s in gold_sources]
    
    rewritten = rewriter.rewrite(query)
    
    # 1. Hybrid retrieve with 4 docs filter
    hybrid_res = retriever.retrieve(
        query=rewritten,
        workspace_id="workspace_default",
        company_id="microsoft",
        dense_top_k=20,
        bm25_top_k=20,
        rrf_top_k=20,
        document_ids=FOUR_DOCS
    )
    candidates = hybrid_res["results"]
    
    # 2. Cross-encoder rerank
    reranked = reranker.rerank(
        query=rewritten,
        candidates=candidates,
        top_k=4
    )
    
    # Check ranks for strict matching
    # First in candidates (Hybrid pool)
    hybrid_hit_ranks = []
    for rank, c in enumerate(candidates, 1):
        if c["document_id"] in gold_doc_ids:
            hybrid_hit_ranks.append(rank)
            
    # First in reranked
    ce_hit_ranks = []
    for rank, c in enumerate(reranked, 1):
        if c["document_id"] in gold_doc_ids:
            ce_hit_ranks.append(rank)
            
    results.append({
        "qid": qid,
        "query": query,
        "gold_sources": gold_sources,
        "gold_doc_ids": gold_doc_ids,
        "hybrid_first_rank": hybrid_hit_ranks[0] if hybrid_hit_ranks else None,
        "ce_first_rank": ce_hit_ranks[0] if ce_hit_ranks else None,
        "candidates_count": len(candidates),
        "reranked_count": len(reranked),
    })

print("\n--- RESULTS PER QUERY (STRICT MATCHING ON 4-DOC CORPUS) ---")
r1_hybrid, r5_hybrid, r10_hybrid, r20_hybrid, mrr_hybrid = 0, 0, 0, 0, 0.0
r1_ce, r5_ce, mrr_ce = 0, 0, 0.0

for r in results:
    h_rank = r["hybrid_first_rank"]
    c_rank = r["ce_first_rank"]
    
    if h_rank:
        if h_rank <= 1: r1_hybrid += 1
        if h_rank <= 5: r5_hybrid += 1
        if h_rank <= 10: r10_hybrid += 1
        if h_rank <= 20: r20_hybrid += 1
        mrr_hybrid += 1.0 / h_rank
        
    if c_rank:
        if c_rank <= 1: r1_ce += 1
        if c_rank <= 5: r5_ce += 1
        mrr_ce += 1.0 / c_rank
        
    print(f"{r['qid']}: Hybrid 1st={h_rank}, CE 1st={c_rank} | Gold={r['gold_sources']}")

n = len(results)
print("\n--- SUMMARY METRICS (n=17) ---")
print(f"HYBRID (without CE, top-20):")
print(f"  Recall@1 : {r1_hybrid}/{n} ({r1_hybrid/n:.4f})")
print(f"  Recall@5 : {r5_hybrid}/{n} ({r5_hybrid/n:.4f})")
print(f"  Recall@10: {r10_hybrid}/{n} ({r10_hybrid/n:.4f})")
print(f"  Recall@20: {r20_hybrid}/{n} ({r20_hybrid/n:.4f})")
print(f"  MRR      : {mrr_hybrid/n:.4f}")

print(f"\nHYBRID + CROSS-ENCODER (top-4 reranked):")
print(f"  Recall@1 : {r1_ce}/{n} ({r1_ce/n:.4f})")
print(f"  Recall@5 : {r5_ce}/{n} ({r5_ce/n:.4f})")
print(f"  MRR      : {mrr_ce/n:.4f}")
