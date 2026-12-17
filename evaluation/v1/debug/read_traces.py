import json

# q003 Phase 9 ranking
d = json.load(open('evaluation/v1/results/raw_traces/q003_phase9.json'))
print("=== q003 Phase 9 ===")
print(f"first_relevant_rank: {d.get('first_relevant_rank')}")
print(f"mrr: {d.get('mrr')}")
for r in d.get('rrf_results', []):
    gt = set(r.get('evidence_ids',[])) & set(d.get('ground_truth_evidence_ids',[]))
    mark = " *** GT ***" if gt else ""
    print(f"  [{r['rank']}] {r['chunk_id']}  ev_count={len(r.get('evidence_ids',[]))}{mark}")

# q003 Phase 10 ranking  
d10 = json.load(open('evaluation/v1/results/raw_traces/q003_phase10.json'))
print("\n=== q003 Phase 10 ===")
print(f"first_relevant_rank: {d10.get('first_relevant_rank')}")
print(f"mrr: {d10.get('mrr')}")
print("\nRRF candidates:")
for r in d10.get('rrf_results', []):
    gt = set(r.get('evidence_ids',[])) & set(d10.get('ground_truth_evidence_ids',[]))
    mark = " *** GT ***" if gt else ""
    print(f"  [{r['rank']}] {r['chunk_id']}  rrf={r.get('rrf_score')}{mark}")
print("\nCross-Encoder reranked:")
for r in d10.get('cross_encoder_results', []):
    gt = set(r.get('evidence_ids',[])) & set(d10.get('ground_truth_evidence_ids',[]))
    mark = " *** GT ***" if gt else ""
    print(f"  [{r['rank']}] {r['chunk_id']}  ce={r.get('cross_encoder_score')}{mark}")

# q002 ground truth check
d2p9 = json.load(open('evaluation/v1/results/raw_traces/q002_phase9.json'))
print("\n=== q002 Phase 9 ground truth check ===")
print(f"ground_truth_in_candidate_pool: {d2p9.get('ground_truth_in_candidate_pool')}")
print(f"Expected: {d2p9.get('ground_truth_evidence_ids')}")

# Phase 8 q001 check
d8q1 = json.load(open('evaluation/v1/results/raw_traces/q001_phase8.json'))
print("\n=== q001 Phase 8 (dense only) ===")
print(f"retrieval_mode: {d8q1.get('retrieval_mode')}")
print(f"dense_used: {d8q1.get('dense_used')}")
print(f"bm25_used: {d8q1.get('bm25_used')}")
print(f"rrf_used: {d8q1.get('rrf_used')}")
print(f"R@1={d8q1.get('r1')} R@5={d8q1.get('r5')} R@10={d8q1.get('r10')} MRR={d8q1.get('mrr')}")
print(f"first_relevant_rank: {d8q1.get('first_relevant_rank')}")
