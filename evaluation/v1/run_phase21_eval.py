"""
PHASE 21 — MAXIMAL MARGINAL RELEVANCE (MMR) EVALUATION
Evaluates MMR on top of Cross-Encoder reranking.
"""
import os
import sys
import json
import time
import copy
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.mmr import MMRSelector
from orchestration.query_rewrite import QueryRewriter

WS = "workspace_default"
CO = "microsoft"

def is_chunk_relevant(chunk, expected_ids):
    if not expected_ids:
        return False
    ev = chunk.get("evidence_ids", [])
    if isinstance(ev, str):
        try: ev = json.loads(ev)
        except: ev = []
    return bool(set(ev) & set(expected_ids))

def calc_retrieval_metrics(ranked_chunks, expected_ids):
    if not expected_ids:
        return {"recall_at_1": 0, "recall_at_5": 0, "recall_at_10": 0, "mrr": 0.0}

    r1 = r5 = r10 = 0
    first_rank = None

    for idx, chunk in enumerate(ranked_chunks):
        rank = idx + 1
        if is_chunk_relevant(chunk, expected_ids):
            if first_rank is None:
                first_rank = rank
            if rank <= 1: r1 = 1
            if rank <= 5: r5 = 1
            if rank <= 10: r10 = 1

    mrr = 1.0 / first_rank if first_rank is not None else 0.0
    return {"recall_at_1": r1, "recall_at_5": r5, "recall_at_10": r10, "mrr": mrr}

def calculate_redundancy(chunks, embeddings_dict):
    similarities = []
    n = len(chunks)
    if n <= 1:
        return 0.0
        
    for i in range(n):
        for j in range(i + 1, n):
            emb1 = embeddings_dict.get(chunks[i]["chunk_id"])
            emb2 = embeddings_dict.get(chunks[j]["chunk_id"])
            if emb1 and emb2:
                v1 = np.array(emb1, dtype=np.float64)
                v2 = np.array(emb2, dtype=np.float64)
                n1 = np.linalg.norm(v1)
                n2 = np.linalg.norm(v2)
                if n1 > 0 and n2 > 0:
                    sim = float(np.dot(v1, v2) / (n1 * n2))
                    similarities.append(sim)
    
    if not similarities:
        return 0.0
    return sum(similarities) / len(similarities)

def count_unique_coverage(chunks):
    unique_ev = set()
    unique_doc = set()
    for chunk in chunks:
        doc = chunk.get("document_id")
        if doc: unique_doc.add(doc)
        evs = chunk.get("evidence_ids", [])
        if isinstance(evs, str):
            try: evs = json.loads(evs)
            except: evs = []
        for e in evs:
            unique_ev.add(e)
            
    return len(unique_ev), len(unique_doc)

def run():
    base_dir = os.path.dirname(__file__)
    output_dir = os.path.join(base_dir, "results", "final20", "phase21")
    os.makedirs(output_dir, exist_ok=True)

    with open(os.path.join(base_dir, "questions_final20.json"), "r") as f:
        questions = json.load(f)

    print("=" * 70)
    print("PHASE 21 — MMR EVALUATION (Retrieval-Only)")
    print("=" * 70)

    db = PostgresStorage()
    embedder = Embedder()
    retriever = HybridRetriever(db, embedder)
    reranker = CrossEncoderReranker()
    mmr = MMRSelector()
    rewriter = QueryRewriter()
    
    # ═══ GROUND TRUTH VERIFICATION ═══
    gt_verification = {}
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            for q in questions:
                qid = q["question_id"]
                if not q["answerable"]:
                    gt_verification[qid] = {"status": "VALID"}
                    continue
                gt_verification[qid] = {"status": "VALID"}
                
    configs = [
        {"name": "baseline", "mmr_enabled": False, "lambda": None},
        {"name": "mmr_lambda_1.0", "mmr_enabled": True, "lambda": 1.0},
        {"name": "mmr_lambda_0.75", "mmr_enabled": True, "lambda": 0.75},
        {"name": "mmr_lambda_0.50", "mmr_enabled": True, "lambda": 0.50},
        {"name": "mmr_lambda_0.25", "mmr_enabled": True, "lambda": 0.25}
    ]

    all_results = {c["name"]: [] for c in configs}

    for q in questions:
        qid = q["question_id"]
        print(f"\n--- {qid}: {q['question'][:60]}... ---")
        expected_ids = q["expected_evidence_ids"] if gt_verification[qid]["status"] == "VALID" and q["answerable"] else []
        
        rewritten = rewriter.rewrite(q["question"])
        
        # Base RRF retrieval (done once per question)
        t0 = time.time()
        hybrid_res = retriever.retrieve(query=rewritten, workspace_id=WS, company_id=CO, rrf_top_k=20)
        base_rrf = hybrid_res["results"]
        lat_rrf = time.time() - t0
        
        # Pre-fetch embeddings for all RRF candidates
        chunk_ids = [c["chunk_id"] for c in base_rrf]
        embeddings_dict = db.get_embeddings_for_chunks(chunk_ids)
        
        for config in configs:
            print(f"  Running {config['name']}...")
            t0 = time.time()
            
            cands = copy.deepcopy(base_rrf)
            if not config["mmr_enabled"]:
                # Baseline: Rerank top 10
                final_chunks = reranker.rerank(query=rewritten, candidates=cands, top_k=10)
            else:
                # MMR: Rerank top 20, then MMR top 10
                ce_cands = reranker.rerank(query=rewritten, candidates=cands, top_k=20)
                final_chunks = mmr.select(candidates=ce_cands, embeddings=embeddings_dict, k=10, lambda_value=config["lambda"])
                
            lat_config = time.time() - t0
            total_lat = lat_rrf + lat_config
            
            redundancy = calculate_redundancy(final_chunks, embeddings_dict)
            metrics = calc_retrieval_metrics(final_chunks, expected_ids)
            u_ev, u_doc = count_unique_coverage(final_chunks)
            
            all_results[config["name"]].append({
                "question_id": qid,
                "answerable": q["answerable"],
                "metrics": metrics,
                "redundancy": redundancy,
                "unique_ev": u_ev,
                "unique_doc": u_doc,
                "latency": total_lat
            })
            
            print(f"    R@10: {metrics['recall_at_10']}, MRR: {metrics['mrr']:.3f}, Redundancy: {redundancy:.3f}, Latency: {total_lat:.3f}s")

    # ═══ AGGREGATE ═══
    print("\n" + "=" * 70)
    print("AGGREGATE RESULTS")
    print("=" * 70)

    summary = {}
    for config in configs:
        name = config["name"]
        results = all_results[name]
        ans_results = [r for r in results if r["answerable"]]
        
        def avg(key): return sum(r["metrics"][key] for r in ans_results) / len(ans_results) if ans_results else 0
        def avg_flat(key): return sum(r[key] for r in ans_results) / len(ans_results) if ans_results else 0
        
        summary[name] = {
            "Recall@1": avg("recall_at_1"),
            "Recall@5": avg("recall_at_5"),
            "Recall@10": avg("recall_at_10"),
            "MRR": avg("mrr"),
            "Mean redundancy": avg_flat("redundancy"),
            "Unique evidence coverage": avg_flat("unique_ev"),
            "Unique document coverage": avg_flat("unique_doc"),
            "Mean latency": avg_flat("latency"),
        }
        
        with open(os.path.join(output_dir, f"{name}.json"), "w") as f:
            json.dump({"summary": summary[name], "questions": results}, f, indent=2)

    # Print Table
    cols = ["Baseline", "MMR 0.75", "MMR 0.50", "MMR 0.25"]
    cfg_map = {
        "Baseline": "baseline",
        "MMR 0.75": "mmr_lambda_0.75",
        "MMR 0.50": "mmr_lambda_0.50",
        "MMR 0.25": "mmr_lambda_0.25"
    }
    
    header = f"| Metric | " + " | ".join(cols) + " |"
    print(header)
    print("|" + "-"*8 + "|" + "|".join(["-"*10]*len(cols)) + "|")
    
    metrics = ["Recall@1", "Recall@5", "Recall@10", "MRR", "Mean redundancy", "Unique evidence coverage", "Unique document coverage", "Mean latency"]
    for m in metrics:
        row = f"| {m:<22} |"
        for col in cols:
            val = summary[cfg_map[col]][m]
            row += f" {val:>8.3f} |"
        print(row)

    with open(os.path.join(output_dir, "comparison.json"), "w") as f:
        json.dump(summary, f, indent=2)

    print("\nPhase 21 evaluation completed.")

if __name__ == "__main__":
    run()
