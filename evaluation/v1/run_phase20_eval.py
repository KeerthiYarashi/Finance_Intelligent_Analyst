"""
PHASE 20.1 — REAL NEO4J EVALUATION
Compares: System A (Hybrid RAG) vs System B (Hybrid RAG + Graph Retrieval)
Uses the same 20-question benchmark from questions_final20.json.
"""
import os
import sys
import json
import time
import copy

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.query_rewrite import QueryRewriter
from graph.neo4j_client import Neo4jClient
from graph.graph_retriever import GraphRetriever
from graph.graph_builder import GraphBuilder

WS = "workspace_default"
CO = "microsoft"

# ═══ HELPERS ═══

def is_chunk_relevant(chunk, expected_ids):
    if not expected_ids:
        return False
    ev = chunk.get("evidence_ids", [])
    if isinstance(ev, str):
        try: ev = json.loads(ev)
        except: ev = []
    return bool(set(ev) & set(expected_ids))

def calc_metrics(ranked_chunks, expected_ids):
    if not expected_ids:
        return {"recall_at_1": 0, "recall_at_5": 0, "recall_at_10": 0, "mrr": 0.0, "first_relevant_rank": None}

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
    return {"recall_at_1": r1, "recall_at_5": r5, "recall_at_10": r10, "mrr": mrr, "first_relevant_rank": first_rank}


def run():
    base_dir = os.path.dirname(__file__)
    output_dir = os.path.join(base_dir, "results", "phase20_graph_eval")
    os.makedirs(output_dir, exist_ok=True)

    with open(os.path.join(base_dir, "questions_final20.json"), "r") as f:
        questions = json.load(f)

    db = PostgresStorage()
    embedder = Embedder()
    retriever = HybridRetriever(db, embedder)
    reranker = CrossEncoderReranker()
    rewriter = QueryRewriter()

    # ═══ NEO4J SETUP ═══
    neo4j = Neo4jClient()
    graph_retriever = GraphRetriever(neo4j)

    neo4j_available = neo4j.is_available()
    print("=" * 70)
    print("PHASE 20.1 — REAL NEO4J EVALUATION")
    print("=" * 70)
    print(f"Neo4j Available: {neo4j_available}")

    if not neo4j_available:
        print("FATAL: Neo4j is not available. Cannot run graph evaluation.")
        print("Start Neo4j first, then re-run this script.")
        sys.exit(1)

    # ═══ BUILD GRAPH ═══
    print("\n--- Building graph from PostgreSQL ---")
    builder = GraphBuilder(db, neo4j)
    build_success = builder.build_graph()
    print(f"Graph build result: {build_success}")

    # Verify graph has data
    node_count = neo4j.execute_query("MATCH (n) RETURN count(n) AS count")
    rel_count = neo4j.execute_query("MATCH ()-[r]->() RETURN count(r) AS count")
    print(f"Graph nodes: {node_count[0]['count'] if node_count else 0}")
    print(f"Graph relationships: {rel_count[0]['count'] if rel_count else 0}")

    # ═══ GROUND TRUTH VERIFICATION ═══
    print("\n" + "=" * 70)
    print("GROUND TRUTH VERIFICATION")
    print("=" * 70)

    gt_verification = {}
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            for q in questions:
                qid = q["question_id"]
                if not q["answerable"]:
                    gt_verification[qid] = {"status": "VALID", "chunks": []}
                    continue

                valid = True
                mapped_chunks = set()
                for eid in q["expected_evidence_ids"]:
                    cur.execute("SELECT document_id FROM evidence WHERE evidence_id = %s;", (eid,))
                    row = cur.fetchone()
                    if not row:
                        valid = False
                        continue
                    cur.execute("SELECT chunk_id FROM retrieval_chunks WHERE workspace_id = %s AND company_id = %s AND evidence_ids @> %s::jsonb;",
                                (WS, CO, json.dumps([eid])))
                    chunks = [r['chunk_id'] for r in cur.fetchall()]
                    mapped_chunks.update(chunks)

                gt_verification[qid] = {"status": "VALID" if valid else "INVALID", "chunks": list(mapped_chunks)}
                print(f"  {qid}: {'VALID' if valid else 'INVALID'} ({len(mapped_chunks)} chunks)")

    # ═══ EVALUATION ═══
    print("\n" + "=" * 70)
    print("SYSTEM A vs SYSTEM B EVALUATION")
    print("=" * 70)

    results = []
    system_a_metrics = []
    system_b_metrics = []

    for q in questions:
        qid = q["question_id"]
        expected_ids = q["expected_evidence_ids"] if gt_verification[qid]["status"] == "VALID" else []
        rewritten = rewriter.rewrite(q["question"])

        print(f"\n--- {qid}: {q['question'][:60]}... ---")

        # ═══ SYSTEM A: Hybrid RAG only ═══
        t0 = time.time()
        hybrid_res = retriever.retrieve(query=rewritten, workspace_id=WS, company_id=CO,
                                         dense_top_k=20, bm25_top_k=20, rrf_top_k=20)
        rrf_candidates = [copy.deepcopy(c) for c in hybrid_res["results"]]
        reranked_a = reranker.rerank(query=rewritten, candidates=copy.deepcopy(rrf_candidates), top_k=10)
        latency_a = time.time() - t0

        metrics_a = calc_metrics(reranked_a, expected_ids)
        metrics_a["latency"] = latency_a

        # ═══ SYSTEM B: Hybrid RAG + Graph ═══
        t0 = time.time()
        hybrid_res_b = retriever.retrieve(query=rewritten, workspace_id=WS, company_id=CO,
                                           dense_top_k=20, bm25_top_k=20, rrf_top_k=20)
        combined_candidates = [copy.deepcopy(c) for c in hybrid_res_b["results"]]

        # Graph retrieval
        t_graph_start = time.time()
        graph_candidates = graph_retriever.retrieve(
            workspace_id=WS, company_id=CO, query=q["question"], analysis={}, top_k=20
        )
        t_graph = time.time() - t_graph_start

        # Rehydrate graph evidence from PostgreSQL
        graph_evidence_ids = list(set(gc["evidence_id"] for gc in graph_candidates))
        graph_chunks = []
        if graph_evidence_ids:
            graph_chunks = db.get_chunks_by_evidence_ids(WS, CO, graph_evidence_ids)

        # Merge (deduplicate)
        seen = {c["chunk_id"] for c in combined_candidates}
        graph_added = 0
        for gc in graph_chunks:
            if gc["chunk_id"] not in seen:
                gc["retrieval_source"] = "graph"
                combined_candidates.append(gc)
                seen.add(gc["chunk_id"])
                graph_added += 1

        reranked_b = reranker.rerank(query=rewritten, candidates=copy.deepcopy(combined_candidates), top_k=10)
        latency_b = time.time() - t0

        metrics_b = calc_metrics(reranked_b, expected_ids)
        metrics_b["latency"] = latency_b
        metrics_b["graph_latency"] = t_graph
        metrics_b["graph_candidates_raw"] = len(graph_candidates)
        metrics_b["graph_chunks_rehydrated"] = len(graph_chunks)
        metrics_b["graph_chunks_added"] = graph_added

        system_a_metrics.append(metrics_a)
        system_b_metrics.append(metrics_b)

        result = {
            "question_id": qid,
            "question_type": q["question_type"],
            "answerable": q["answerable"],
            "system_a": metrics_a,
            "system_b": metrics_b,
            "graph_provided_new_candidates": graph_added > 0,
            "recall_delta": {
                "recall_at_1": metrics_b["recall_at_1"] - metrics_a["recall_at_1"],
                "recall_at_5": metrics_b["recall_at_5"] - metrics_a["recall_at_5"],
                "recall_at_10": metrics_b["recall_at_10"] - metrics_a["recall_at_10"],
                "mrr": round(metrics_b["mrr"] - metrics_a["mrr"], 4)
            }
        }
        results.append(result)

        print(f"  A: R@1={metrics_a['recall_at_1']} R@5={metrics_a['recall_at_5']} R@10={metrics_a['recall_at_10']} MRR={metrics_a['mrr']:.3f} lat={latency_a:.3f}s")
        print(f"  B: R@1={metrics_b['recall_at_1']} R@5={metrics_b['recall_at_5']} R@10={metrics_b['recall_at_10']} MRR={metrics_b['mrr']:.3f} lat={latency_b:.3f}s graph_added={graph_added}")

    # ═══ AGGREGATE ═══
    print("\n" + "=" * 70)
    print("AGGREGATE RESULTS")
    print("=" * 70)

    answerable_only = [r for r in results if r["answerable"]]
    n = len(answerable_only)

    def avg(lst, key):
        vals = [r[key] for r in lst]
        return sum(vals) / len(vals) if vals else 0

    def avg_sys(results_list, system, key):
        vals = [r[system][key] for r in results_list]
        return sum(vals) / len(vals) if vals else 0

    print(f"\nAnswerable questions: {n}")
    print(f"\n{'Metric':<20} {'System A':>10} {'System B':>10} {'Delta':>10}")
    print("-" * 55)

    for metric in ["recall_at_1", "recall_at_5", "recall_at_10", "mrr"]:
        a_val = avg_sys(answerable_only, "system_a", metric)
        b_val = avg_sys(answerable_only, "system_b", metric)
        delta = b_val - a_val
        print(f"{metric:<20} {a_val:>10.3f} {b_val:>10.3f} {delta:>+10.3f}")

    a_lat = avg_sys(answerable_only, "system_a", "latency")
    b_lat = avg_sys(answerable_only, "system_b", "latency")
    print(f"{'latency (s)':<20} {a_lat:>10.3f} {b_lat:>10.3f} {b_lat - a_lat:>+10.3f}")

    graph_helped = sum(1 for r in answerable_only if r["graph_provided_new_candidates"])
    print(f"\nQuestions where graph added new candidates: {graph_helped}/{n}")

    # ═══ BY QUESTION TYPE ═══
    print("\n" + "=" * 70)
    print("RESULTS BY QUESTION TYPE")
    print("=" * 70)

    types = set(r["question_type"] for r in answerable_only)
    for qtype in sorted(types):
        subset = [r for r in answerable_only if r["question_type"] == qtype]
        print(f"\n  {qtype} (n={len(subset)}):")
        for metric in ["recall_at_1", "recall_at_5", "recall_at_10", "mrr"]:
            a_val = avg_sys(subset, "system_a", metric)
            b_val = avg_sys(subset, "system_b", metric)
            delta = b_val - a_val
            print(f"    {metric:<20} A={a_val:.3f}  B={b_val:.3f}  Diff={delta:+.3f}")

    # ═══ DECISION ═══
    print("\n" + "=" * 70)
    print("NEO4J DECISION")
    print("=" * 70)

    total_delta_mrr = avg_sys(answerable_only, "system_b", "mrr") - avg_sys(answerable_only, "system_a", "mrr")
    total_delta_r5 = avg_sys(answerable_only, "system_b", "recall_at_5") - avg_sys(answerable_only, "system_a", "recall_at_5")

    # Check multi-hop / comparison subset specifically
    multihop_types = {"comparison", "temporal"}
    multihop_subset = [r for r in answerable_only if r["question_type"] in multihop_types]
    if multihop_subset:
        mh_delta_mrr = avg_sys(multihop_subset, "system_b", "mrr") - avg_sys(multihop_subset, "system_a", "mrr")
    else:
        mh_delta_mrr = 0

    if total_delta_mrr > 0.05 and total_delta_r5 > 0.05:
        decision = "KEEP NEO4J"
        reason = f"Graph retrieval improved MRR by {total_delta_mrr:+.3f} and Recall@5 by {total_delta_r5:+.3f} across all answerable questions."
    elif mh_delta_mrr > 0.05:
        decision = "KEEP NEO4J AS SPECIALIZED BRANCH"
        reason = f"Graph retrieval improved MRR by {mh_delta_mrr:+.3f} for multi-hop/comparison questions specifically."
    else:
        decision = "DO NOT USE NEO4J IN FINAL CRITICAL PATH"
        reason = f"Graph retrieval did not measurably improve performance. Overall MRR delta: {total_delta_mrr:+.3f}, Recall@5 delta: {total_delta_r5:+.3f}."

    print(f"Decision: {decision}")
    print(f"Reason: {reason}")

    # ═══ SAVE ═══
    output = {
        "neo4j_available": True,
        "graph_nodes": node_count[0]["count"] if node_count else 0,
        "graph_relationships": rel_count[0]["count"] if rel_count else 0,
        "per_question": results,
        "aggregate": {
            "system_a": {
                "recall_at_1": avg_sys(answerable_only, "system_a", "recall_at_1"),
                "recall_at_5": avg_sys(answerable_only, "system_a", "recall_at_5"),
                "recall_at_10": avg_sys(answerable_only, "system_a", "recall_at_10"),
                "mrr": avg_sys(answerable_only, "system_a", "mrr"),
                "avg_latency": avg_sys(answerable_only, "system_a", "latency"),
            },
            "system_b": {
                "recall_at_1": avg_sys(answerable_only, "system_b", "recall_at_1"),
                "recall_at_5": avg_sys(answerable_only, "system_b", "recall_at_5"),
                "recall_at_10": avg_sys(answerable_only, "system_b", "recall_at_10"),
                "mrr": avg_sys(answerable_only, "system_b", "mrr"),
                "avg_latency": avg_sys(answerable_only, "system_b", "latency"),
                "avg_graph_latency": avg_sys(answerable_only, "system_b", "graph_latency"),
            },
            "delta": {
                "recall_at_1": avg_sys(answerable_only, "system_b", "recall_at_1") - avg_sys(answerable_only, "system_a", "recall_at_1"),
                "recall_at_5": total_delta_r5,
                "recall_at_10": avg_sys(answerable_only, "system_b", "recall_at_10") - avg_sys(answerable_only, "system_a", "recall_at_10"),
                "mrr": total_delta_mrr,
            },
        },
        "decision": decision,
        "reason": reason,
    }

    with open(os.path.join(output_dir, "phase20_graph_eval_results.json"), "w") as f:
        json.dump(output, f, indent=2)

    print(f"\nResults saved to {output_dir}/phase20_graph_eval_results.json")

    print("\n" + "=" * 70)
    print("PHASE 20.1 COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    run()
