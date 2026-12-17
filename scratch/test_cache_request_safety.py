import copy
import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from orchestration.semantic_cache import SemanticCache, CACHE_VERSION, request_signature
from orchestration.conversation_memory import ConversationMemory, ConversationState
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.validator import EvidenceValidator


class CacheRequestSafety(unittest.TestCase):
    def setUp(self):
        self.db, self.embedder = MagicMock(), MagicMock()
        self.embedder.embed_texts.return_value = [[0.1] * 384]
        self.cache = SemanticCache(self.db, self.embedder)
        self.query = 'Compare Microsoft revenue and cloud growth between FY26 Q3 and FY26 Q4'
        self.source = {'chunk_id': 'c1', 'document_id': 'd1', 'evidence_ids': ['e1'], 'content': 'Original evidence FY26 Q3 and FY26 Q4.'}
        self.record = {'query_text': self.query, 'answer': 'FY26 Q3 revenue was $80B; FY26 Q4 revenue was $90B.', 'similarity': 0.9999,
                       'sources': [self.source], 'validation': {'status': 'PASS'}, 'analysis': QueryAnalyzer().analyze(self.query)}
        self.db.search_semantic_cache.return_value = [self.record]
        self.db.get_chunks_by_evidence_ids.return_value = [self.source]

    def test_exact_repeat_hits(self):
        self.assertTrue(self.cache.lookup('w', 'm', self.query, self.record['analysis'])['hit'])

    def test_wrong_quarter_rejected_at_near_perfect_similarity(self):
        self.record['query_text'] = self.query.replace('Q3', 'Q1').replace('Q4', 'Q2')
        self.assertFalse(self.cache.lookup('w', 'm', self.query)['hit'])

    def test_same_question_but_cached_answer_wrong_quarters_rejected(self):
        self.record['answer'] = 'FY26 Q1 revenue was $49B and FY26 Q2 revenue was $51B.'
        self.assertFalse(self.cache.lookup('w', 'm', self.query)['hit'])

    def test_wrong_metric_rejected(self):
        self.record['query_text'] = self.query.replace('cloud growth', 'net income')
        self.assertFalse(self.cache.lookup('w', 'm', self.query)['hit'])

    def test_equivalent_period_notation_matches(self):
        equivalent = self.query.replace('FY26 Q3', 'Q3 FY2026').replace('FY26 Q4', 'Q4 FY26')
        self.assertEqual(request_signature(equivalent), request_signature(self.query))
        self.assertTrue(self.cache.lookup('w', 'm', equivalent)['hit'])

    def test_changed_or_deleted_evidence_misses(self):
        for sources in ([], [{**self.source, 'content': 'Changed evidence'}]):
            self.db.get_chunks_by_evidence_ids.return_value = sources
            self.assertFalse(self.cache.lookup('w', 'm', self.query)['hit'])

    def test_refusal_not_admitted_even_with_pass_flag(self):
        self.assertFalse(self.cache.maybe_store('w', 'm', self.query, {**self.record, 'answer': 'The context does not contain the requested information.'}))

    def test_cache_service_failure_is_a_miss(self):
        self.db.search_semantic_cache.side_effect = RuntimeError('offline')
        with self.assertLogs('orchestration.semantic_cache', level='WARNING'):
            self.assertFalse(self.cache.lookup('w', 'm', self.query)['hit'])

    def test_malformed_records_rejected(self):
        for change in ({'validation': None}, {'sources': 'bad json'}, {'sources': {'wrong': 'shape'}}):
            self.db.search_semantic_cache.return_value = [{**self.record, **change}]
            self.assertFalse(self.cache.lookup('w', 'm', self.query)['hit'])

    def test_comparison_history_does_not_override_explicit_question(self):
        state = ConversationState(active_company='Microsoft', active_metrics=['revenue'], active_periods=['FY26 Q1', 'FY26 Q2'], turn_number=2)
        result = ConversationMemory(None)._resolve_followup(self.query, state)
        self.assertEqual(result.resolved_query, self.query)
        self.assertEqual(set(ConversationMemory(None)._extract_periods(self.query)), {'FY26 Q3', 'FY26 Q4'})

    def test_validator_rejects_wrong_answer_even_with_right_source_periods(self):
        result = EvidenceValidator()._validate_fiscal_period_alignment(self.query, 'FY26 Q1 revenue was $49B and FY26 Q2 revenue was $51B.',
                    self.source['content'], [self.source], QueryAnalyzer().analyze(self.query))
        self.assertEqual(result['status'], 'FAIL')

    def test_new_version_excludes_pre_fix_cache(self):
        self.assertNotEqual(CACHE_VERSION, 'v1')

    def test_contextual_and_relative_questions_are_not_shared_across_chats(self):
        for query in ('Which reporting period does this figure refer to?', 'What is revenue in the latest quarter?'):
            self.assertFalse(self.cache.lookup('w', 'm', query)['hit'])
            self.assertFalse(self.cache.maybe_store('w', 'm', query, self.record))

    def test_failed_cached_validation_is_not_reused(self):
        self.record['validation'] = {'status': 'FAIL'}
        self.assertFalse(self.cache.lookup('w', 'm', self.query)['hit'])


if __name__ == '__main__':
    unittest.main()
