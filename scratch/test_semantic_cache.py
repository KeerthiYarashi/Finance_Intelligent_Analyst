import os
import sys
import unittest
from unittest.mock import MagicMock
import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.semantic_cache import SemanticCache, CACHE_VERSION

class TestSemanticCache(unittest.TestCase):
    def setUp(self):
        self.mock_db = MagicMock()
        self.mock_embedder = MagicMock()
        self.mock_embedder.embed_texts.return_value = [[0.1] * 384]
        
        self.cache = SemanticCache(self.mock_db, self.mock_embedder, ttl_seconds=3600)
        
        self.valid_result = {
            "answer": "Microsoft revenue is $211B.",
            "abstained": False,
            "sources": [{"chunk_id": "c1", "evidence_ids": ["ev1"], "content": "Revenue is $211B."}],
            "validation": {"status": "PASS"},
            "analysis": {"query_type": "FACTUAL"}
        }
        self.cache_record = {**self.valid_result, 'query_text': 'q'}
        self.mock_db.get_chunks_by_evidence_ids.return_value = self.valid_result['sources']

    # 1. cache miss (empty db result)
    def test_01_cache_miss(self):
        self.mock_db.search_semantic_cache.return_value = []
        res = self.cache.lookup("ws1", "comp1", "q")
        self.assertFalse(res["hit"])

    # 2. exact semantic hit
    def test_02_exact_semantic_hit(self):
        self.mock_db.search_semantic_cache.return_value = [{**self.cache_record, "similarity": 1.0, "answer": "A"}]
        res = self.cache.lookup("ws1", "comp1", "q")
        self.assertTrue(res["hit"])
        self.assertEqual(res["response"]["answer"], "A")

    # 3. high-similarity hit
    def test_03_high_similarity_hit(self):
        self.mock_db.search_semantic_cache.return_value = [{**self.cache_record, "similarity": 0.95, "answer": "A"}]
        res = self.cache.lookup("ws1", "comp1", "q")
        self.assertTrue(res["hit"])

    # 4. below-threshold miss
    def test_04_below_threshold_miss(self):
        self.mock_db.search_semantic_cache.return_value = [{"similarity": 0.90, "answer": "A"}]
        res = self.cache.lookup("ws1", "comp1", "q")
        self.assertFalse(res["hit"])

    # 5. workspace isolation (db handles this, but we can verify it's passed down)
    def test_05_workspace_isolation(self):
        self.cache.lookup("ws_a", "comp1", "q")
        self.mock_db.search_semantic_cache.assert_called_with(
            workspace_id="ws_a", company_id="comp1", query_embedding=[0.1]*384, cache_version=CACHE_VERSION, limit=5
        )

    # 6. company isolation
    def test_06_company_isolation(self):
        self.cache.lookup("ws1", "comp_apple", "q")
        self.mock_db.search_semantic_cache.assert_called_with(
            workspace_id="ws1", company_id="comp_apple", query_embedding=[0.1]*384, cache_version=CACHE_VERSION, limit=5
        )

    # 7. expired entry miss (DB handles this, test that we pass parameters correctly)
    def test_07_expired_entry_handled_by_db(self):
        self.cache.maybe_store("ws", "comp", "q", self.valid_result)
        # Check that expires_at is set
        args = self.mock_db.insert_cache_entry.call_args[0][0]
        self.assertIsNotNone(args["expires_at"])

    # 8. cache version mismatch
    def test_08_cache_version_mismatch(self):
        cache_v2 = SemanticCache(self.mock_db, self.mock_embedder, cache_version="v2")
        cache_v2.lookup("ws", "comp", "q")
        self.mock_db.search_semantic_cache.assert_called_with(
            workspace_id="ws", company_id="comp", query_embedding=[0.1]*384, cache_version="v2", limit=5
        )

    # 9. PASS result admitted
    def test_09_pass_admitted(self):
        self.assertTrue(self.cache.maybe_store("w", "c", "q", self.valid_result))
        self.mock_db.insert_cache_entry.assert_called_once()

    # 10. FAIL result not admitted
    def test_10_fail_not_admitted(self):
        invalid_res = dict(self.valid_result)
        invalid_res["validation"] = {"status": "FAIL"}
        self.assertFalse(self.cache.maybe_store("w", "c", "q", invalid_res))
        self.mock_db.insert_cache_entry.assert_not_called()

    # 11. UNCERTAIN result not admitted
    def test_11_uncertain_not_admitted(self):
        invalid_res = dict(self.valid_result)
        invalid_res["validation"] = {"status": "UNCERTAIN"}
        self.assertFalse(self.cache.maybe_store("w", "c", "q", invalid_res))
        self.mock_db.insert_cache_entry.assert_not_called()

    # 12. abstained result not admitted
    def test_12_abstained_not_admitted(self):
        invalid_res = dict(self.valid_result)
        invalid_res["abstained"] = True
        self.assertFalse(self.cache.maybe_store("w", "c", "q", invalid_res))
        self.mock_db.insert_cache_entry.assert_not_called()

    # 13. insufficient evidence not admitted
    def test_13_insufficient_evidence_not_admitted(self):
        invalid_res = dict(self.valid_result)
        invalid_res["sources"] = []
        self.assertFalse(self.cache.maybe_store("w", "c", "q", invalid_res))
        self.mock_db.insert_cache_entry.assert_not_called()

    # 14. numerical uncertainty not admitted
    def test_14_numerical_uncertainty_not_admitted(self):
        invalid_res = dict(self.valid_result)
        invalid_res["abstained"] = True
        invalid_res["abstention"] = {"reason": "NUMERICAL_UNCERTAINTY"}
        self.assertFalse(self.cache.maybe_store("w", "c", "q", invalid_res))
        self.mock_db.insert_cache_entry.assert_not_called()

    # 15. successful targeted retry -> cache admission
    def test_15_targeted_retry_admitted(self):
        retry_res = dict(self.valid_result)
        retry_res["targeted_retry"] = {"retried": True}
        # Final validation is PASS
        self.assertTrue(self.cache.maybe_store("w", "c", "q", retry_res))
        self.mock_db.insert_cache_entry.assert_called_once()

    # 16. provenance preserved
    def test_16_provenance_preserved(self):
        sources = [{"chunk_id": "c2", "evidence_ids": ["ev2"], "content": "Revenue is $211B."}]
        self.mock_db.get_chunks_by_evidence_ids.return_value = sources
        self.mock_db.search_semantic_cache.return_value = [{**self.cache_record, "similarity": 0.95, "answer": "A", "sources": sources}]
        res = self.cache.lookup("ws1", "comp1", "q")
        self.assertEqual(res["response"]["sources"][0]["evidence_ids"], ["ev2"])

    # 17. validation metadata preserved
    def test_17_validation_preserved(self):
        self.mock_db.search_semantic_cache.return_value = [{**self.cache_record, "similarity": 0.95, "validation": {"status": "PASS"}}]
        res = self.cache.lookup("ws1", "comp1", "q")
        self.assertEqual(res["response"]["validation"]["status"], "PASS")

    # 18. numerical query mismatch prevention
    def test_18_numerical_mismatch_prevention(self):
        # Even with high similarity, numerical queries need very high similarity
        self.mock_db.search_semantic_cache.return_value = [{"similarity": 0.95}] # threshold is 0.94
        analysis = {"query_type": "NUMERICAL"}
        res = self.cache.lookup("ws1", "comp1", "q", analysis)
        self.assertFalse(res["hit"]) # 0.95 < 0.97 so it misses

    # 19. empty answer not admitted
    def test_19_empty_answer_not_admitted(self):
        invalid_res = dict(self.valid_result)
        invalid_res["answer"] = ""
        self.assertFalse(self.cache.maybe_store("w", "c", "q", invalid_res))
        self.mock_db.insert_cache_entry.assert_not_called()

    # 20. TTL bounds logic
    def test_20_ttl_bounds(self):
        cache_no_ttl = SemanticCache(self.mock_db, self.mock_embedder, ttl_seconds=0)
        cache_no_ttl.maybe_store("w", "c", "q", self.valid_result)
        args = self.mock_db.insert_cache_entry.call_args[0][0]
        self.assertIsNone(args["expires_at"])


if __name__ == '__main__':
    unittest.main()
