import sys, json
sys.path.insert(0, '.')
from eval_artifacts.compute_metrics import matches_gold_source, load_gold_dataset

gold_list = load_gold_dataset()
gold_map = {q["question_id"]: q for q in gold_list}

v0_map = {}
for q in gold_list:
    qid = q["question_id"]
    try:
        with open(f"eval_artifacts/raw/v0/{qid}.json", "r", encoding="utf-8") as f:
            v0_map[qid] = json.load(f).get("retrieved_top20", [])
    except Exception as e:
        v0_map[qid] = []

with open("eval_artifacts/raw/ablations/dense_only.json", "r", encoding="utf-8") as f:
    dense_map = {item["question_id"]: item.get("retrieved_candidates", []) for item in json.load(f)}

with open("eval_artifacts/raw/ablations/hybrid_no_ce.json", "r", encoding="utf-8") as f:
    hybrid_map = {item["question_id"]: item.get("retrieved_candidates", []) for item in json.load(f)}

with open("eval_artifacts/raw/ablations/hybrid_ce.json", "r", encoding="utf-8") as f:
    hybrid_ce_map = {item["question_id"]: item.get("retrieved_candidates", []) for item in json.load(f)}

print("=" * 100)
print("AUDIT ITEM 3: PER-QUERY TOP-20 SOURCE FILES AND MATCHER VERIFICATION")
print("=" * 100)

mismatches_found = []

for q_item in gold_list:
    qid = q_item["question_id"]
    if not q_item["answerable"]:
        continue
    gold_src = q_item.get("relevant_sources", [])
    
    print(f"\nQUERY {qid}: {q_item['question']}")
    print(f"  Gold Sources: {gold_src}")
    
    # 1. V0 Top 20
    v0_cands = v0_map.get(qid, [])
    v0_sources = [c.get("source") for c in v0_cands]
    v0_hits = [s for s in v0_sources if matches_gold_source(s, gold_src)]
    print(f"  V0 Top-20 Unique Sources ({len(v0_cands)} cands, {len(v0_hits)} hits):")
    print(f"    Raw sources: {list(dict.fromkeys(v0_sources))}")
    print(f"    Hits found : {list(dict.fromkeys(v0_hits))}")
    
    # 2. V1 Dense Only Top 20
    dense_cands = dense_map.get(qid, [])
    dense_sources = [c.get("source_file") or c.get("document_id") for c in dense_cands]
    dense_doc_ids = [c.get("document_id") for c in dense_cands]
    dense_hits = [s for s in dense_sources if matches_gold_source(s, gold_src)]
    print(f"  V1 Dense-Only Top-20 Unique Sources ({len(dense_cands)} cands, {len(dense_hits)} hits):")
    print(f"    Raw source_file: {list(dict.fromkeys(dense_sources))}")
    print(f"    Raw document_id: {list(dict.fromkeys(dense_doc_ids))}")
    print(f"    Hits found     : {list(dict.fromkeys(dense_hits))}")
    
    # 3. V1 Hybrid (No CE) Top 20
    hybrid_cands = hybrid_map.get(qid, [])
    hybrid_sources = [c.get("source_file") or c.get("document_id") for c in hybrid_cands]
    hybrid_hits = [s for s in hybrid_sources if matches_gold_source(s, gold_src)]
    print(f"  V1 Hybrid (No CE) Top-20 Unique Sources ({len(hybrid_cands)} cands, {len(hybrid_hits)} hits):")
    print(f"    Raw sources: {list(dict.fromkeys(hybrid_sources))}")
    print(f"    Hits found : {list(dict.fromkeys(hybrid_hits))}")
    
    # Check for unmapped document_ids that could be relevant
    # Check if any document_id corresponds to FY26 Q1-Q4 earnings that didn't map
    for c in dense_cands + hybrid_cands:
        raw_doc = c.get("document_id", "")
        raw_src = c.get("source_file", "")
        # check if it contains fy26 and earnings
        if "fy26" in raw_doc.lower() and "earnings" in raw_doc.lower():
            # Does matches_gold_source match it?
            matched = matches_gold_source(raw_src, gold_src) or matches_gold_source(raw_doc, gold_src)
            # Check if this document_id is relevant to gold_src
            # E.g. msft_fy26_q4_earnings vs PressReleaseFY26Q4.pdf
            for gs in gold_src:
                m_q = "q" + gs.split("FY26Q")[1].split(".")[0].lower() if "FY26Q" in gs else None
                if m_q and m_q in raw_doc.lower():
                    if not matches_gold_source(raw_src, [gs]) and not matches_gold_source(raw_doc, [gs]):
                        mismatches_found.append({
                            "qid": qid, "gold": gs, "doc_id": raw_doc, "source_file": raw_src
                        })

print("\n" + "=" * 100)
print(f"POTENTIAL MATCHER MISMATCHES DETECTED: {len(mismatches_found)}")
for m in mismatches_found:
    print(f"  {m}")
print("=" * 100)
