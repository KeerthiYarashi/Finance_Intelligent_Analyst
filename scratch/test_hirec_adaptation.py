import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from evaluation.research.hirec_api import HiRECAPIAdaptation, ModelCallBudget, BudgetExceeded, pack
from orchestration.usage_tracking import tracked_invoke


def chunk(number=1, doc='doc1'):
    return {'chunk_id': f'c{number}', 'document_id': doc, 'page_start': 1,
            'content': f'FY26 Q1 revenue was ${number} billion.', 'evidence_ids': [f'e{number}']}


class HiRECAdaptationTests(unittest.TestCase):
    def make(self, decisions=None, iterations=3):
        retriever, embedder, gateway = MagicMock(), MagicMock(), MagicMock()
        embedder.embed_texts.side_effect = lambda texts: [[1., 0.] for _ in texts]
        retriever.retrieve.return_value = {'results': [chunk()]}
        decisions = decisions or [{'selected_source_numbers': [1], 'is_answerable': True, 'complementary_query': ''}]
        responses = []
        for decision in decisions:
            responses.extend([SimpleNamespace(content='revenue FY26 Q1'), SimpleNamespace(content=json.dumps(decision))])
        gateway.invoke_with_retry.side_effect = responses
        gateway.generate_evidence_grounded_answer.return_value = 'Revenue was $1 billion. [SOURCE 1]'
        return HiRECAPIAdaptation(retriever, embedder, gateway, [chunk()], iterations=iterations), gateway

    def test_answerable_uses_curation_then_shared_generator(self):
        baseline, gateway = self.make()
        result = baseline.answer('Revenue?', 'w', 'c')
        self.assertFalse(result.get('error'), result)
        self.assertFalse(result['faithful_paper_reproduction'])
        self.assertEqual(len(result['rounds']), 1)
        gateway.generate_evidence_grounded_answer.assert_called_once()

    def test_missing_information_triggers_real_retrieval(self):
        baseline, gateway = self.make([
            {'selected_source_numbers': [1], 'is_answerable': False, 'complementary_query': 'Missing Q2'},
            {'selected_source_numbers': [1], 'is_answerable': True, 'complementary_query': ''}])
        result = baseline.answer('Compare', 'w', 'c')
        self.assertFalse(result.get('error'), result)
        self.assertEqual(baseline.retriever.retrieve.call_count, 2)
        self.assertEqual(len(result['rounds']), 2)

    def test_malformed_curation_is_execution_error_not_abstention(self):
        baseline, gateway = self.make([{'selected_source_numbers': [99], 'is_answerable': True}])
        result = baseline.answer('Revenue?', 'w', 'c')
        self.assertTrue(result['error'])
        self.assertFalse(result['abstained'])
        gateway.generate_evidence_grounded_answer.assert_not_called()

    def test_no_documents_prevents_passage_retrieval(self):
        baseline, gateway = self.make()
        result = baseline.answer('Revenue?', 'w', 'c', document_ids=['other'])
        self.assertTrue(result['abstained'])
        baseline.retriever.retrieve.assert_not_called()
        gateway.generate_evidence_grounded_answer.assert_not_called()

    def test_outside_corpus_evidence_is_excluded(self):
        baseline, gateway = self.make()
        baseline.retriever.retrieve.return_value = {'results': [chunk(2, 'foreign')]}
        result = baseline.answer('Revenue?', 'w', 'c')
        self.assertTrue(result['abstained'])
        self.assertEqual(result['sources'], [])

    def test_retrieval_document_filter_is_explicit(self):
        baseline, gateway = self.make()
        baseline.answer('Revenue?', 'w', 'c', document_ids=['doc1'])
        self.assertEqual(baseline.retriever.retrieve.call_args.kwargs['document_ids'], ['doc1'])

    def test_final_iteration_retrieval_is_included(self):
        baseline, gateway = self.make([{'selected_source_numbers': [1], 'is_answerable': False,
                                       'complementary_query': 'Missing Q2'}], iterations=1)
        gateway.invoke_with_retry.side_effect = [SimpleNamespace(content='query'),
            SimpleNamespace(content=json.dumps({'selected_source_numbers': [1], 'is_answerable': False,
                                                'complementary_query': 'Missing Q2'})), SimpleNamespace(content='Q2')]
        result = baseline.answer('Compare', 'w', 'c')
        self.assertFalse(result.get('error'), result)
        self.assertEqual(baseline.retriever.retrieve.call_count, 2)
        gateway.generate_evidence_grounded_answer.assert_called_once()

    def test_budget_is_shared_across_bound_models(self):
        model = MagicMock()
        proxy = ModelCallBudget(model, maximum=1)
        proxy.bind(max_tokens=20).invoke('p')
        with self.assertRaises(BudgetExceeded):
            proxy.invoke('p')

    def test_context_budget_does_not_split_financial_chunks(self):
        self.assertEqual(pack([chunk()], 10, 4), [])
        self.assertEqual(len(pack([chunk(), chunk()], 1000, 4)), 1)

    def test_changed_source_content_fails_frozen_corpus_check(self):
        baseline, gateway = self.make()
        baseline.retriever.retrieve.return_value = {'results': [{**chunk(), 'content': 'Changed source'}]}
        result = baseline.answer('Revenue?', 'w', 'c')
        self.assertTrue(result['error'])
        gateway.generate_evidence_grounded_answer.assert_not_called()

    def test_zero_indexed_cover_page_is_indexed_first(self):
        retriever, embedder, gateway = MagicMock(), MagicMock(), MagicMock()
        embedder.embed_texts.return_value = [[1., 0.]]
        baseline = HiRECAPIAdaptation(retriever, embedder, gateway,
            iter([{**chunk(1), 'page_start': 1, 'content': 'Later page'},
                  {**chunk(2), 'page_start': 0, 'content': 'Actual cover page'}]))
        self.assertIn('Actual cover page', baseline.document_texts['doc1'])
        self.assertNotIn('Later page', baseline.document_texts['doc1'])

    def test_incomplete_document_embeddings_rejected(self):
        embedder = MagicMock()
        embedder.embed_texts.return_value = []
        with self.assertRaises(ValueError):
            HiRECAPIAdaptation(MagicMock(), embedder, MagicMock(), [chunk()])


if __name__ == '__main__':
    unittest.main()
