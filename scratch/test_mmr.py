import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.mmr import MMRSelector
import math

def run_tests():
    selector = MMRSelector()
    
    # 1. Empty candidates
    assert selector.select([], {}, 5, 0.5) == []
    print("PASS: empty candidates")
    
    # 2. One candidate
    cands = [{"chunk_id": "c1", "cross_encoder_score": 2.0}]
    embs = {"c1": [0.1, 0.2, 0.3]}
    res = selector.select(cands, embs, 5, 0.5)
    assert len(res) == 1
    assert res[0]["chunk_id"] == "c1"
    assert res[0]["mmr_rank"] == 1
    print("PASS: one candidate")
    
    # 3. k larger than candidates
    cands = [
        {"chunk_id": "c1", "cross_encoder_score": 1.0},
        {"chunk_id": "c2", "cross_encoder_score": 2.0}
    ]
    embs = {"c1": [1, 0], "c2": [0, 1]}
    res = selector.select(cands, embs, 10, 0.5)
    assert len(res) == 2
    assert res[0]["chunk_id"] == "c2" # Highest score picked first
    assert res[1]["chunk_id"] == "c1"
    print("PASS: k >= candidate count")
    
    # 4. lambda = 1 (relevance only)
    cands = [
        {"chunk_id": "c1", "cross_encoder_score": 3.0},
        {"chunk_id": "c2", "cross_encoder_score": 1.0},
        {"chunk_id": "c3", "cross_encoder_score": 2.0}
    ]
    # Embeddings exactly identical, but redundancy should be ignored
    embs = {"c1": [1, 0], "c2": [1, 0], "c3": [1, 0]}
    res = selector.select(cands, embs, 3, 1.0)
    order = [c["chunk_id"] for c in res]
    assert order == ["c1", "c3", "c2"]
    print("PASS: lambda=1")
    
    # 5. lambda = 0 (diversity only)
    # Note: the first candidate is STILL chosen purely by relevance because redundancy for the first is 0.
    res = selector.select(cands, embs, 3, 0.0)
    # First is c1. Next, redundancy is identical (1.0). So it falls back to MMR score which is 0 for all remaining.
    # Tie breaking uses initial relevance/rank! Initial relevance was c3 > c2.
    order = [c["chunk_id"] for c in res]
    assert order == ["c1", "c3", "c2"]
    
    # Let's make embeddings different to test lambda=0 properly
    embs = {"c1": [1, 0], "c3": [1, 0], "c2": [0, 1]}
    # c1 is picked first (highest CE).
    # Then c3 has redundancy=1.0 with c1. c2 has redundancy=0.0 with c1.
    # Since lambda=0, mmr = -redundancy. c3 mmr = -1.0, c2 mmr = 0.0. c2 is picked!
    res = selector.select(cands, embs, 3, 0.0)
    order = [c["chunk_id"] for c in res]
    assert order == ["c1", "c2", "c3"]
    print("PASS: lambda=0")
    
    # 6. lambda = 0.5
    embs = {"c1": [1, 0, 0], "c2": [0.9, 0.1, 0], "c3": [0, 1, 0]}
    # c1 (CE=3.0) chosen first.
    # c2 (CE=1.0) -> sigmoid(1.0)=0.73. redundancy with c1 is high (0.99).
    # c3 (CE=2.0) -> sigmoid(2.0)=0.88. redundancy with c1 is low (0.0).
    res = selector.select(cands, embs, 3, 0.5)
    order = [c["chunk_id"] for c in res]
    assert order == ["c1", "c3", "c2"]
    print("PASS: lambda=0.5")
    
    # 7. deterministic selection
    cands_dup = [
        {"chunk_id": "c_A", "cross_encoder_score": 1.0},
        {"chunk_id": "c_B", "cross_encoder_score": 1.0}
    ]
    embs_dup = {"c_A": [1, 0], "c_B": [1, 0]}
    res1 = selector.select(cands_dup, embs_dup, 2, 0.5)
    res2 = selector.select(cands_dup, embs_dup, 2, 0.5)
    assert [c["chunk_id"] for c in res1] == [c["chunk_id"] for c in res2]
    print("PASS: deterministic selection")
    
    # 8. Duplicate candidates (if present in input)
    # MMR treats them as standard items but redundancy will penalize the second heavily.
    cands_dup2 = [
        {"chunk_id": "c_A", "cross_encoder_score": 2.0},
        {"chunk_id": "c_A", "cross_encoder_score": 2.0}
    ]
    res3 = selector.select(cands_dup2, embs_dup, 2, 0.5)
    assert len(res3) == 2
    # The redundancy for the second c_A will be 1.0.
    print("PASS: duplicate candidates")
    
    # 9. Missing embedding
    cands_miss = [
        {"chunk_id": "c1", "cross_encoder_score": 2.0},
        {"chunk_id": "c2", "cross_encoder_score": 1.0}
    ]
    embs_miss = {"c1": [1, 0]} # c2 missing
    res4 = selector.select(cands_miss, embs_miss, 2, 0.5)
    assert len(res4) == 2
    # Missing embedding implies redundancy=0.0
    print("PASS: missing embedding")
    
    # 10. Invalid lambda
    try:
        selector.select([], {}, 5, 1.5)
        assert False, "Should raise ValueError"
    except ValueError:
        pass
    print("PASS: invalid lambda")
    
    # 11. Provenance & Score preservation
    cands_prov = [{
        "chunk_id": "prov1", 
        "cross_encoder_score": 0.5,
        "document_id": "doc1",
        "evidence_ids": ["e1"],
        "reranked_rank": 3,
        "rank": 3
    }]
    res5 = selector.select(cands_prov, {"prov1": [1]}, 1, 0.5)[0]
    assert res5["document_id"] == "doc1"
    assert res5["evidence_ids"] == ["e1"]
    assert res5["cross_encoder_score"] == 0.5
    assert res5["cross_encoder_rank"] == 3
    assert res5["selection_method"] == "mmr"
    assert "mmr_score" in res5
    assert "mmr_rank" in res5
    assert "embedding" not in res5
    print("PASS: provenance preservation")
    
    print("\nALL MMR TESTS PASSED!")

if __name__ == "__main__":
    run_tests()
