"""CAG contract tests: full corpus, actual KV lifecycle, isolation, no ranking."""
import copy
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from orchestration.cag import CAGEngine, CAGCapacityError, build_corpus


class Backend:
    identity = 'local-qwen-test:ctx=20000'
    n_ctx = 20000
    max_tokens = 50

    def __init__(self):
        self.captures = 0
        self.restores = 0
        self.questions = []
        self.fail = False

    def tokenize(self, text, add_bos=True):
        return list(text.encode())

    def capture(self, tokens):
        self.captures += 1
        return tuple(tokens)

    def restore(self, snapshot):
        self.restores += 1
        self.state = snapshot

    def generate(self, prefix_tokens, suffix_tokens):
        assert tuple(prefix_tokens) == self.state
        self.questions.append(bytes(suffix_tokens).decode())
        if self.fail:
            raise RuntimeError('generation failed')
        return 'FY26 Q1 revenue was $77 billion. [SOURCE 1]', {'completion_tokens': 12}


class CAGTests(unittest.TestCase):
    def setUp(self):
        self.records = [{'evidence_id': 'ev_a', 'document_id': 'd1', 'element_type': 'table',
                         'content': 'FY26 Q1 revenue $77 billion.', 'page': 3, 'source_file': 'Q1.pdf',
                         'source_hash': 'hash-v1'}]
        self.db = MagicMock()
        self.db.get_cag_evidence.side_effect = lambda *args: copy.deepcopy(self.records)
        self.backend = Backend()
        self.engine = CAGEngine(self.db, self.backend)

    def answer(self, question='What was revenue?', ws='ws', co='co', analysis=None, history=''):
        return self.engine.answer(question, ws, co, analysis or {}, history)

    def test_new_questions_reuse_knowledge_not_saved_answer(self):
        first = self.answer('First question?')
        second = self.answer('Different question?')
        self.assertFalse(first['cag']['kv_cache_hit'])
        self.assertTrue(second['cag']['kv_cache_hit'])
        self.assertEqual(self.backend.captures, 1)
        self.assertEqual(self.backend.restores, 4)
        self.assertEqual(len(self.backend.questions), 2)
        self.assertNotIn('First question', self.backend.questions[1])
        self.db.search_semantic_cache.assert_not_called()
        self.db.search_chunks.assert_not_called()
        self.assertFalse(second['cag']['retrieval_used'])

    def test_content_deletion_or_hash_changes_invalidate(self):
        self.answer()
        self.records[0]['source_hash'] = 'hash-v2'
        self.assertFalse(self.answer()['cag']['kv_cache_hit'])
        self.records[0]['content'] = 'FY26 Q1 revenue $78 billion.'
        self.assertFalse(self.answer()['cag']['kv_cache_hit'])
        self.assertEqual(self.backend.captures, 3)
        self.records.clear()
        from orchestration.cag import CAGUnavailable
        with self.assertRaises(CAGUnavailable):
            self.answer()

    def test_workspace_company_and_document_scopes_are_isolated(self):
        self.answer()
        for args in ({'ws': 'another'}, {'co': 'another'}, {'analysis': {'document_ids': ['d1']}}):
            self.assertFalse(self.answer(**args)['cag']['kv_cache_hit'])
        self.db.get_cag_evidence.assert_called_with('ws', 'co', ['d1'])

    def test_oversized_scope_and_question_are_not_truncated(self):
        self.backend.n_ctx = 100
        with self.assertRaises(CAGCapacityError):
            self.answer()
        self.assertEqual(self.backend.captures, 0)
        self.backend.n_ctx = 20000
        self.answer()
        with self.assertRaises(CAGCapacityError):
            self.answer('x' * 20000)
        self.assertEqual(self.backend.captures, 1)

    def test_generation_failure_restores_knowledge_state(self):
        self.backend.fail = True
        with self.assertRaises(RuntimeError):
            self.answer()
        self.assertEqual(self.backend.restores, 2)
        self.backend.fail = False
        self.assertTrue(self.answer()['cag']['kv_cache_hit'])

    def test_entire_corpus_preserved_no_first_150_character_dedup(self):
        common = 'Identical table header ' * 20
        self.records[0]['content'] = common + 'Revenue $77 billion'
        self.records.append({**self.records[0], 'evidence_id': 'ev_b', 'content': common + 'Revenue $88 billion'})
        result = self.answer()
        self.assertIn('$77', result['context'])
        self.assertIn('$88', result['context'])
        self.assertEqual(len(result['sources']), 2)

    def test_history_never_enters_shared_knowledge_prefix(self):
        self.answer(history='Previous user A question')
        self.assertTrue(self.answer(history='User B question')['cag']['kv_cache_hit'])
        prefix = bytes(self.engine.snapshot).decode()
        self.assertNotIn('Previous user A', prefix)
        self.assertNotIn('Previous user A', self.backend.questions[-1])

    def test_sources_include_document_page_and_evidence(self):
        result = self.answer()
        self.assertEqual(result['sources'][0]['page'], 3)
        self.assertEqual(result['sources'][0]['evidence_ids'], ['ev_a'])
        self.assertEqual(result['sources'][0]['metadata']['source_filename'], 'Q1.pdf')


if __name__ == '__main__':
    unittest.main()
