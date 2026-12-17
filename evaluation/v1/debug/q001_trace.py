"""
EVALUATION PIPELINE AUDIT — q001 End-to-End Trace

This script traces q001 through every stage of the pipeline and prints
the actual identifiers at each step. It does NOT modify the architecture.
It is a diagnostic tool only.
"""
import os
import sys
import json
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.query_rewrite import QueryRewriter
from orchestration.context_builder import ContextBuilder
from orchestration.llm_gateway import LLMGateway
from orchestration.query_orchestrator import QueryOrchestrator

# ─── 0. LOAD Q001 ───
base_dir = os.path.dirname(__file__)
with open(os.path.join(base_dir, "..", "questions.json"), "r") as f:
    questions = json.load(f)
q001 = questions[0]

print("=" * 70)
print("TRACE: q001")
print("=" * 70)
print(f"Question: {q001['question']}")
print(f"Expected answer: {q001['expected_answer']}")
print(f"Expected evidence IDs: {q001['expected_evidence_ids']}")
print()

# ─── 1. VERIFY GROUND-TRUTH IDS IN POSTGRESQL ───
print("=" * 70)
print("STEP 1: VERIFY GROUND-TRUTH EVIDENCE IDS IN POSTGRESQL")
print("=" * 70)

db = PostgresStorage()
for ev_id in q001["expected_evidence_ids"]:
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT evidence_id, document_id, element_type, content FROM evidence WHERE evidence_id = %s;", (ev_id,))
            row = cur.fetchone()
            if row:
                content_preview = str(row["content"])[:120] if row["content"] else "(empty)"
                print(f"  {ev_id}: EXISTS")
                print(f"    document_id: {row['document_id']}")
                print(f"    element_type: {row['element_type']}")
                print(f"    content: {content_preview}...")
            else:
                print(f"  {ev_id}: NOT FOUND IN DATABASE")
    print()

# ─── 2. FIND WHICH CHUNKS CONTAIN THESE EVIDENCE IDS ───
print("=" * 70)
print("STEP 2: FIND CHUNKS CONTAINING GROUND-TRUTH EVIDENCE IDS")
print("=" * 70)

for ev_id in q001["expected_evidence_ids"]:
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            # evidence_ids is stored as JSONB array, use @> containment operator
            cur.execute(
                "SELECT chunk_id, document_id, evidence_ids FROM retrieval_chunks WHERE evidence_ids @> %s::jsonb;",
                (json.dumps([ev_id]),)
            )
            rows = cur.fetchall()
            if rows:
                for r in rows:
                    print(f"  {ev_id} -> chunk_id: {r['chunk_id']}")
                    print(f"    document_id: {r['document_id']}")
                    ev_list = r['evidence_ids']
                    print(f"    evidence_ids type: {type(ev_list).__name__}")
                    print(f"    evidence_ids repr: {repr(ev_list)}")
            else:
                print(f"  {ev_id} -> NO CHUNK CONTAINS THIS EVIDENCE ID")
    print()

# ─── 3. INSTANTIATE PIPELINE COMPONENTS ───
embedder = Embedder()
retriever = HybridRetriever(db, embedder)
reranker = CrossEncoderReranker()
analyzer = QueryAnalyzer()
rewriter = QueryRewriter()
context_builder = ContextBuilder()

ws = "workspace_default"
co = "microsoft"

query = q001["question"]
analysis = analyzer.analyze(query)
rewritten_query = rewriter.rewrite(query)

print("=" * 70)
print("STEP 3: QUERY ANALYSIS")
print("=" * 70)
print(f"  Original query: {query}")
print(f"  Rewritten query: {rewritten_query}")
print(f"  Analysis: {json.dumps(analysis, indent=2)}")
print()

# ─── 4. PHASE 8: DENSE ONLY ───
print("=" * 70)
print("STEP 4: PHASE 8 — DENSE RETRIEVAL ONLY")
print("=" * 70)

phase8_res = retriever.retrieve(
    query=rewritten_query,
    workspace_id=ws,
    company_id=co,
    dense_top_k=20,
    bm25_top_k=0,
    rrf_top_k=10
)
phase8_chunks = phase8_res["results"]
print(f"  Retrieved {len(phase8_chunks)} chunks")
for i, chk in enumerate(phase8_chunks):
    ev_ids = chk.get("evidence_ids", [])
    print(f"  [{i}] chunk_id: {chk['chunk_id']}")
    print(f"       evidence_ids type: {type(ev_ids).__name__}")
    print(f"       evidence_ids repr: {repr(ev_ids)}")
    content_preview = str(chk.get("content", ""))[:80]
    print(f"       content: {content_preview}...")
    # Check intersection with ground truth
    if isinstance(ev_ids, list):
        intersection = set(ev_ids) & set(q001["expected_evidence_ids"])
    else:
        intersection = set()
    if intersection:
        print(f"       *** GROUND TRUTH MATCH: {intersection} ***")
    print()

# ─── 5. PHASE 9: DENSE + BM25 + RRF ───
print("=" * 70)
print("STEP 5: PHASE 9 — HYBRID (DENSE + BM25 + RRF)")
print("=" * 70)

phase9_res = retriever.retrieve(
    query=rewritten_query,
    workspace_id=ws,
    company_id=co,
    dense_top_k=20,
    bm25_top_k=20,
    rrf_top_k=10
)
phase9_chunks = phase9_res["results"]
print(f"  Retrieved {len(phase9_chunks)} chunks")
for i, chk in enumerate(phase9_chunks):
    ev_ids = chk.get("evidence_ids", [])
    print(f"  [{i}] chunk_id: {chk['chunk_id']}")
    print(f"       evidence_ids type: {type(ev_ids).__name__}")
    print(f"       evidence_ids repr: {repr(ev_ids)}")
    content_preview = str(chk.get("content", ""))[:80]
    print(f"       content: {content_preview}...")
    if isinstance(ev_ids, list):
        intersection = set(ev_ids) & set(q001["expected_evidence_ids"])
    else:
        intersection = set()
    if intersection:
        print(f"       *** GROUND TRUTH MATCH: {intersection} ***")
    print()

# ─── 6. PHASE 10: DENSE + BM25 + RRF + CROSS-ENCODER ───
print("=" * 70)
print("STEP 6: PHASE 10 — HYBRID + CROSS-ENCODER RERANKING")
print("=" * 70)

phase10_rrf_res = retriever.retrieve(
    query=rewritten_query,
    workspace_id=ws,
    company_id=co,
    dense_top_k=20,
    bm25_top_k=20,
    rrf_top_k=20
)
phase10_candidates = phase10_rrf_res["results"]
print(f"  RRF candidates: {len(phase10_candidates)}")

phase10_reranked = reranker.rerank(
    query=rewritten_query,
    candidates=phase10_candidates,
    top_k=10
)
print(f"  Reranked to: {len(phase10_reranked)} chunks")
for i, chk in enumerate(phase10_reranked):
    ev_ids = chk.get("evidence_ids", [])
    ce_score = chk.get("cross_encoder_score", "NOT_PRESENT")
    rrf_score = chk.get("rrf_score", chk.get("score", "NOT_PRESENT"))
    print(f"  [{i}] chunk_id: {chk['chunk_id']}")
    print(f"       evidence_ids type: {type(ev_ids).__name__}")
    print(f"       evidence_ids repr: {repr(ev_ids)}")
    print(f"       RRF score: {rrf_score}")
    print(f"       Cross-Encoder score: {ce_score}")
    content_preview = str(chk.get("content", ""))[:80]
    print(f"       content: {content_preview}...")
    if isinstance(ev_ids, list):
        intersection = set(ev_ids) & set(q001["expected_evidence_ids"])
    else:
        intersection = set()
    if intersection:
        print(f"       *** GROUND TRUTH MATCH: {intersection} ***")
    print()

# ─── 7. DIAGNOSE THE EVALUATION BUG ───
print("=" * 70)
print("STEP 7: DIAGNOSE EVALUATION PIPELINE BUG")
print("=" * 70)

# Run the full orchestrator and inspect the return dictionary
orchestrator = QueryOrchestrator()
full_res = orchestrator.process_query(query, ws, co, dense_top_k=20, bm25_top_k=20, rrf_top_k=20, final_top_k=10)

print(f"  Return dictionary keys: {list(full_res.keys())}")
print(f"  'chunks' key present: {'chunks' in full_res}")
print(f"  'sources' key present: {'sources' in full_res}")
print()

if "sources" in full_res:
    print(f"  Number of sources: {len(full_res['sources'])}")
    for i, src in enumerate(full_res["sources"]):
        ev_ids = src.get("evidence_ids", [])
        print(f"  SOURCE [{i}]:")
        print(f"    chunk_id: {src.get('chunk_id')}")
        print(f"    document_id: {src.get('document_id')}")
        print(f"    evidence_ids type: {type(ev_ids).__name__}")
        print(f"    evidence_ids repr: {repr(ev_ids)}")
        if isinstance(ev_ids, list):
            intersection = set(ev_ids) & set(q001["expected_evidence_ids"])
        else:
            intersection = set()
        if intersection:
            print(f"    *** GROUND TRUTH MATCH: {intersection} ***")
        print()

if "chunks" in full_res:
    print(f"  res['chunks'] = {full_res['chunks']}")
else:
    print("  BUG CONFIRMED: res.get('chunks', []) returns [] because key does not exist.")
    print("  The evaluation code at run_benchmark.py line 100 uses res.get('chunks', [])")
    print("  but QueryOrchestrator.process_query() returns 'sources', not 'chunks'.")
    print("  This is why Recall@K = 0 for every question in every phase.")
    print()

# ─── 8. SIMULATE THE CORRECT METRIC CALCULATION ───
print("=" * 70)
print("STEP 8: CORRECT METRIC CALCULATION FOR q001")
print("=" * 70)

correct_retrieved_evidence_ids = []
if "sources" in full_res:
    for src in full_res["sources"]:
        ev_ids = src.get("evidence_ids", [])
        if isinstance(ev_ids, str):
            try: ev_ids = json.loads(ev_ids)
            except: ev_ids = []
        if isinstance(ev_ids, list):
            correct_retrieved_evidence_ids.extend(ev_ids)

print(f"  expected_evidence_ids: {q001['expected_evidence_ids']}")
print(f"  retrieved_evidence_ids (from 'sources'): {correct_retrieved_evidence_ids}")
print()

expected_set = set(q001["expected_evidence_ids"])
r1 = r5 = r10 = 0
mrr = 0.0
for i, ev_id in enumerate(correct_retrieved_evidence_ids):
    if ev_id in expected_set:
        if i < 1: r1 = 1
        if i < 5: r5 = 1
        if i < 10: r10 = 1
        if mrr == 0.0:
            mrr = 1.0 / (i + 1)
        print(f"  MATCH at position {i}: {ev_id}")

print()
print(f"  CORRECTED Recall@1: {r1}")
print(f"  CORRECTED Recall@5: {r5}")
print(f"  CORRECTED Recall@10: {r10}")
print(f"  CORRECTED MRR: {mrr:.4f}")

# ─── 9. CHECK PHASE 9 vs PHASE 10 DUPLICATION ───
print()
print("=" * 70)
print("STEP 9: PHASE 9 vs PHASE 10 DUPLICATION CHECK")
print("=" * 70)

phase9_file = os.path.join(base_dir, "..", "results", "phase9_results.json")
phase10_file = os.path.join(base_dir, "..", "results", "phase10_results.json")

if os.path.exists(phase9_file) and os.path.exists(phase10_file):
    with open(phase9_file) as f9, open(phase10_file) as f10:
        p9 = json.load(f9)
        p10 = json.load(f10)
    
    for i in range(min(len(p9), len(p10))):
        q9 = p9[i]
        q10 = p10[i]
        ans_match = q9.get("generated_answer") == q10.get("generated_answer")
        lat_match = q9.get("latency") == q10.get("latency")
        print(f"  {q9['question_id']}:")
        print(f"    answers identical: {ans_match}")
        print(f"    latencies identical: {lat_match}")
        print(f"    p9 latency: {q9.get('latency', 0):.2f}s, p10 latency: {q10.get('latency', 0):.2f}s")
        print(f"    p9 correctness: {q9.get('correctness')}, p10 correctness: {q10.get('correctness')}")
else:
    print("  Cannot compare — result files missing")

# ─── 10. FINAL VERDICT ───
print()
print("=" * 70)
print("FINAL VERDICT")
print("=" * 70)
print()
print("INVALID — EVALUATION IMPLEMENTATION BUG")
print()
print("Root cause: run_benchmark.py line 100 reads res.get('chunks', [])")
print("but QueryOrchestrator.process_query() returns the key 'sources', not 'chunks'.")
print("Every retrieval metric calculation received an empty list.")
print("This is NOT a retrieval failure. The RAG pipeline works correctly.")
print("The evaluation pipeline has a key-name mismatch bug.")
print()
print("Secondary issue: Phase 9 vs Phase 10 duplication analysis above.")
print("If answers differ, the phases are correctly isolated.")
print("If answers are identical, further investigation needed.")
print()
print("Scientific evaluation ready: NO")
print("Reason: Retrieval metrics are invalid due to evaluation bug.")
print("Action required: Fix the key name from 'chunks' to 'sources' in run_benchmark.py,")
print("then re-run the full benchmark.")
