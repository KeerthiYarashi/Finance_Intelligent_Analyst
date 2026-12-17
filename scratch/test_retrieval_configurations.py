import os
import sys
import json
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.query_rewrite import QueryRewriter

DOC_ALIASES = {
    "PressReleaseFY26Q1.pdf": {"pressreleasefy26q1.pdf", "fy26_q1_pressrelease.pdf", "msft_fy26_q1_earnings"},
    "PressReleaseFY26Q2.pdf": {"pressreleasefy26q2.pdf", "fy26_q2_pressrelease.pdf", "msft_fy26_q2_earnings"},
    "PressReleaseFY26Q3.pdf": {"pressreleasefy26q3.pdf", "fy26_q3_pressrelease.pdf", "msft_fy26_q3_earnings"},
    "PressReleaseFY26Q4.pdf": {"pressreleasefy26q4.pdf", "fy26_q4_pressrelease.pdf", "msft_fy26_q4_earnings"},
}

def matches_gold_source(candidate_source: str, gold_sources: list) -> bool:
    if not candidate_source:
        return False
    cand_norm = candidate_source.lower().strip()
    for gs in gold_sources:
        aliases = DOC_ALIASES.get(gs, {gs.lower()})
        if any(alias in cand_norm for alias in aliases):
            return True
    return False

def calc_retrieval(candidates_per_query, gold_questions):
    recall_at = {1: [], 5: [], 10: [], 20: []}
    mrr_values = []
    
    for q in gold_questions:
        if not q.get("answerable") or not q.get("relevant_sources"):
            continue
        qid = q["question_id"]
        gold_sources = q["relevant_sources"]
        candidates = candidates_per_query.get(qid, [])
        
        gold_ranks = []
        for rank_idx, item in enumerate(candidates, 1):
            src = item.get("source") or item.get("source_file") or item.get("document_id") or ""
            if matches_gold_source(src, gold_sources):
                gold_ranks.append(rank_idx)
                
        for k in [1, 5, 10, 20]:
            hit = any(rk <= k for rk in gold_ranks)
            recall_at[k].append(1 if hit else 0)
            
        if gold_ranks:
            mrr_values.append(1.0 / min(gold_ranks))
        else:
            mrr_values.append(0.0)
            
    return {
        "Recall@1": float(np.mean(recall_at[1])),
        "Recall@5": float(np.mean(recall_at[5])),
        "Recall@10": float(np.mean(recall_at[10])),
        "Recall@20": float(np.mean(recall_at[20])),
        "MRR": float(np.mean(mrr_values))
    }

def main():
    gold_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'results', 'v0', 'evaluation_dataset.json'))
    with open(gold_path, 'r', encoding='utf-8') as f:
        gold_data = json.load(f)

    db = PostgresStorage()
    embedder = Embedder()
    retriever = HybridRetriever(db, embedder)
    reranker = CrossEncoderReranker()
    rewriter = QueryRewriter()

    ws = "workspace_default"
    co = "microsoft"

    # Test configs
    # 1. Hybrid with period alignment (no CE)
    results_no_ce = {}
    # 2. Hybrid with period alignment + CE
    results_with_ce = {}
    # 3. Dense only
    results_dense = {}

    for q in gold_data:
        qid = q["question_id"]
        query = q["question"]
        rewritten = rewriter.rewrite(query)

        # Dense only
        emb = embedder.embed_texts([rewritten])[0]
        dense_cands = db.search_chunks(ws, co, emb, limit=20)
        results_dense[qid] = dense_cands

        # Hybrid retrieve (with our clean chunks and period weighting)
        hyb_res = retriever.retrieve(rewritten, ws, co, dense_top_k=20, bm25_top_k=20, rrf_top_k=20)
        cands = hyb_res["results"]
        results_no_ce[qid] = cands

        # With Cross-Encoder
        ce_cands = reranker.rerank(rewritten, cands, top_k=20)
        results_with_ce[qid] = ce_cands

    m_dense = calc_retrieval(results_dense, gold_data)
    m_no_ce = calc_retrieval(results_no_ce, gold_data)
    m_with_ce = calc_retrieval(results_with_ce, gold_data)

    print("=== RETRIEVAL RESULTS ACROSS CONFIGURATIONS ===")
    print(f"{'Metric':<12} | {'Dense Only':<12} | {'Hybrid (No CE)':<14} | {'Hybrid (With CE)':<16}")
    print("-" * 65)
    for k in ["Recall@1", "Recall@5", "Recall@10", "Recall@20", "MRR"]:
        print(f"{k:<12} | {m_dense[k]:<12.4f} | {m_no_ce[k]:<14.4f} | {m_with_ce[k]:<16.4f}")

if __name__ == "__main__":
    main()
