"""API CAG must report provider usage rather than invent cache hits."""
import copy
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from orchestration.cag_api import GroqCAGEngine
from orchestration.cag import CAGUnavailable, CAGCapacityError


class APICAGTests(unittest.TestCase):
    def setUp(self):
        self.records = [{'evidence_id': 'ev_a', 'document_id': 'd1', 'element_type': 'text',
                         'content': 'FY26 Q1 revenue $10 billion; FY26 Q2 revenue $12 billion.',
                         'source_file': 'report.pdf', 'page': 1, 'source_hash': 'hash1'}]
        self.db = MagicMock()
        self.db.get_cag_evidence.side_effect = lambda *args: copy.deepcopy(self.records)
        self.client = MagicMock()
        self.usage = {'prompt_tokens': 1800, 'prompt_tokens_details': {'cached_tokens': 0}}
        self.client.chat.completions.create.side_effect = lambda **kwargs: SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='FY26 Q1 revenue $10 billion. SOURCE 1'), finish_reason='stop')],
            usage=SimpleNamespace(model_dump=lambda: copy.deepcopy(self.usage)))
        self.engine = GroqCAGEngine(self.db, self.client, token_counter=lambda t: (len(t), 'test_counter'))

    def answer(self, q='What was revenue in FY26 Q1?', **kwargs):
        return self.engine.answer(q, kwargs.get('ws', 'w'), kwargs.get('co', 'c'), kwargs.get('analysis', {}), kwargs.get('history', ''))

    def test_new_questions_preserve_static_prefix_and_generate_again(self):
        first = self.answer()
        self.usage['prompt_tokens_details']['cached_tokens'] = 1536
        second = self.answer('What about FY26 Q2?')
        calls = self.client.chat.completions.create.call_args_list
        self.assertEqual(calls[0].kwargs['messages'][0], calls[1].kwargs['messages'][0])
        self.assertNotEqual(calls[0].kwargs['messages'][1], calls[1].kwargs['messages'][1])
        self.assertFalse(first['cag']['kv_cache_hit'])
        self.assertTrue(second['cag']['kv_cache_hit'])
        self.assertEqual(second['cag']['cached_tokens'], 1536)
        self.assertFalse(second['cag']['local_llm_used'])
        self.db.search_chunks.assert_not_called()
        self.db.search_semantic_cache.assert_not_called()

    def test_missing_or_zero_provider_counts_never_invent_hit(self):
        self.assertFalse(self.answer()['cag']['kv_cache_hit'])
        self.assertFalse(self.answer()['cag']['kv_cache_hit'])
        self.usage.pop('prompt_tokens_details')
        result = self.answer()
        self.assertIsNone(result['cag']['kv_cache_hit'])
        self.assertEqual(result['cag']['cache_verification'], 'unreported')

    def test_scope_and_evidence_updates_change_prefix(self):
        previous = self.answer()['cag']['corpus_hash']
        for kwargs in ({'ws': 'other'}, {'co': 'other'}, {'analysis': {'document_ids': ['d1']}}):
            self.assertNotEqual(previous, self.answer(**kwargs)['cag']['corpus_hash'])
        self.records[0]['content'] = 'FY26 Q1 revenue $11 billion.'
        self.assertNotEqual(previous, self.answer()['cag']['corpus_hash'])

    def test_complete_context_budget_rejects_without_api_call(self):
        self.engine.context_limit = 100
        self.engine.max_tokens = 10
        with self.assertRaises(CAGCapacityError):
            self.answer()
        self.client.chat.completions.create.assert_not_called()

    def test_unsupported_qwen_model_does_not_pretend_to_cache(self):
        self.engine.model = 'qwen/qwen3.8-27b'
        with self.assertRaises(CAGUnavailable):
            self.answer()
        self.client.chat.completions.create.assert_not_called()

    def test_history_is_not_shared_in_static_prefix(self):
        a = self.answer(history='Private previous question A')
        b = self.answer(history='Other conversation B')
        self.assertEqual(a['cag']['corpus_hash'], b['cag']['corpus_hash'])
        messages = self.client.chat.completions.create.call_args.kwargs['messages']
        self.assertNotIn('Private previous', messages[0]['content'])
        self.assertNotIn('Private previous', messages[1]['content'])

    def test_api_errors_are_not_hidden_as_success_or_cache_hits(self):
        self.client.chat.completions.create.side_effect = RuntimeError('sensitive raw exception')
        with self.assertRaises(CAGUnavailable) as error:
            self.answer()
        self.assertNotIn('sensitive raw exception', str(error.exception))

    def test_account_quota_error_reports_limits_without_org_or_request_details(self):
        error = RuntimeError('raw request details')
        error.status_code = 413
        error.body = {'error': {'message': 'Request too large in organization private-org on tokens per minute (TPM): Limit 8000, Requested 14000.'}}
        self.client.chat.completions.create.side_effect = error
        with self.assertRaises(CAGCapacityError) as captured:
            self.answer()
        self.assertIn('limit=8000, requested=14000', str(captured.exception))
        self.assertNotIn('private-org', str(captured.exception))


if __name__ == '__main__':
    unittest.main()
