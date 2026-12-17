import os
import sys
import unittest
from unittest.mock import MagicMock
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from orchestration.evidence_selection import ensure_comparison_coverage, select_evidence
from orchestration.mmr import MMRSelector
from orchestration.semantic_cache import is_refusal


class ComparisonCoverage(unittest.TestCase):
    def test_mmr_without_ce_uses_relevance_not_chunk_id(self):
        chunks = [{'chunk_id': 'zzz', 'evidence_selection_score': 4}, {'chunk_id': 'aaa', 'evidence_selection_score': 0.1}]
        self.assertEqual(MMRSelector().select(chunks, {}, 1, 0.6)[0]['chunk_id'], 'zzz')

    def test_mmr_handles_none_ce_and_rrf_scores(self):
        chunks = [{'chunk_id': 'aaa', 'cross_encoder_score': None, 'rrf_score': 0.01}, {'chunk_id': 'zzz', 'rrf_score': 0.1}]
        self.assertEqual(MMRSelector().select(chunks, {}, 1, 0.6)[0]['chunk_id'], 'zzz')

    def test_missing_primary_periods_can_be_recovered_after_mmr(self):
        db = MagicMock()
        db.get_all_chunks.return_value = [
            {'chunk_id': 'q3', 'document_id': 'msft_fy26_q3_earnings', 'content': 'Revenue was $82.9 billion. Microsoft Cloud revenue was $54.5 billion.'},
            {'chunk_id': 'q4', 'document_id': 'msft_fy26_q4_earnings', 'content': 'Revenue was $90 billion. Microsoft Cloud revenue was $59.3 billion.'},
            {'chunk_id': 'wrong', 'document_id': 'msft_fy26_q2_earnings', 'content': 'Revenue was $81 billion.'},
        ]
        result = ensure_comparison_coverage(db, 'w', 'm', [], 'Compare revenue and cloud growth',
                      {'requires_multi_document': True, 'fiscal_periods': ['FY26 Q3', 'Q4 FY26']})
        self.assertEqual({c['chunk_id'] for c in result}, {'q3', 'q4'})

    def test_no_period_request_does_not_scan_corpus(self):
        db = MagicMock()
        self.assertEqual(ensure_comparison_coverage(db, 'w', 'm', [], 'Revenue', {'fiscal_periods': []}), [])
        db.get_all_chunks.assert_not_called()

    def test_screenshot_refusal_is_not_a_successful_cache_answer(self):
        self.assertTrue(is_refusal('Based on the provided context, it is not possible to provide a direct comparison of total revenue.'))

    def test_comparison_prompt_prioritizes_requested_measures_within_budget(self):
        from orchestration.llm_gateway import LLMGateway
        prompt = LLMGateway.__new__(LLMGateway)._build_grounded_prompt('source', 'Compare revenue and cloud growth', query_type='COMPARISON')
        self.assertIn('under 180 words', prompt)
        self.assertIn('Azure and other cloud services', prompt)
        self.assertIn('Do not substitute RPO', prompt)


if __name__ == '__main__':
    unittest.main()
