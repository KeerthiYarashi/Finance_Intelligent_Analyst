"""Regression coverage for named-document summary routing and evidence scope."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.document_scope import requested_filenames, resolve_document_scope
from orchestration.evidence_selection import select_evidence
from orchestration.context_builder import ContextBuilder
from orchestration.validator import EvidenceValidator
from orchestration.abstention import AbstentionPolicy
from orchestration.query_orchestrator import QueryOrchestrator
from orchestration.llm_gateway import LLMGateway

QUESTION = 'Summarize the key metrics in FY26_Q1_Slides.pdf'
DOC = 'msft_fy26_q1_investor'


def chunk(number, page, text, doc=DOC, kind='text'):
    return {'chunk_id': f'c{number}', 'document_id': doc, 'page_start': page,
            'content': text, 'evidence_ids': [f'ev_{number}'], 'chunk_type': kind}


class DocumentSummaryTests(unittest.TestCase):
    def test_image_filename_routes_to_its_own_document(self):
        question = 'What disclosures are presented in Screenshot_14-4-2025_11821__v1762003571838.jpg?'
        name = 'screenshot_14-4-2025_11821__v1762003571838.jpg'
        self.assertEqual(requested_filenames(question), [name])
        for extension in ('jpg', 'jpeg', 'png', 'webp'):
            self.assertEqual(requested_filenames(f'Summarize "Company table.{extension.upper()}"'),
                             [f'company table.{extension}'])
        db = MagicMock()
        db.find_documents_by_filenames.return_value = [{'source_file': name, 'document_id': 'uploaded_image'}]
        scope = resolve_document_scope(db, 'w', 'c', question)
        self.assertEqual(scope['document_ids'], ['uploaded_image'])
        self.assertEqual(scope['missing'], [])
        analysis = QueryAnalyzer().analyze(question)
        self.assertEqual(analysis['query_type'], 'SUMMARY')
        self.assertFalse(analysis['requires_calculation'])
        analysis['document_ids'] = scope['document_ids']
        selected = select_evidence([
            chunk(1, None, '| Company | Market capitalization | Ownership |\n| Bajaj Finance | INR 5.19 trillion | Bajaj Group |',
                  doc='uploaded_image', kind='table'),
            chunk(2, 47, 'Microsoft revenue $77 billion.', doc='unrelated_filing'),
        ], question, analysis)
        self.assertEqual([c['chunk_id'] for c in selected], ['c1'])

    def test_image_without_financial_metrics_can_be_summarized(self):
        question = 'Summarize "ownership chart.png"'
        analysis = QueryAnalyzer().analyze(question)
        analysis['document_ids'] = ['image']
        selected = select_evidence([chunk(1, None, 'Company: Tata Capital. Parent group: Tata Group.',
                                          doc='image', kind='text')], question, analysis)
        self.assertEqual(len(selected), 1)

    def test_summary_period_and_no_calculator(self):
        for text in (QUESTION, 'Give a summary of FY26-Q1 results', 'Summarise Q1 FY26'):
            analysis = QueryAnalyzer().analyze(text)
            self.assertEqual(analysis['query_type'], 'SUMMARY')
            self.assertFalse(analysis['requires_calculation'])
            self.assertEqual(len(analysis['fiscal_periods']), 1)
            self.assertIn('Q1', analysis['fiscal_periods'][0])

    def test_regular_numerical_query_still_numerical(self):
        self.assertEqual(QueryAnalyzer().analyze('What was revenue in FY26 Q1?')['query_type'], 'NUMERICAL')

    def test_filename_resolution_missing_and_quoted(self):
        self.assertEqual(requested_filenames('Summarize "Financial Results FY26 Q1.pdf"'),
                         ['financial results fy26 q1.pdf'])
        db = MagicMock()
        db.find_documents_by_filenames.return_value = []
        scope = resolve_document_scope(db, 'w', 'c', QUESTION)
        self.assertEqual(scope['document_ids'], [])
        self.assertEqual(scope['missing'], ['fy26_q1_slides.pdf'])
        db.find_documents_by_filenames.assert_called_once_with('w', 'c', ['fy26_q1_slides.pdf'])

    def test_selection_rejects_other_document_and_empty_figures(self):
        analysis = QueryAnalyzer().analyze(QUESTION)
        analysis['document_ids'] = [DOC]
        pool = [chunk(1, 3, 'FY26 Q1 Revenue $77 billion. Net income $27 billion.'),
                chunk(2, 6, 'Microsoft Cloud revenue $49.1 billion.'),
                chunk(3, 3, 'Revenue $90 billion.', doc='msft_fy26_q4_investor'),
                chunk(4, 5, '', kind='figure'),
                chunk(5, None, 'Cloud revenue $38.9 billion.', kind='visual_evidence')]
        selected = select_evidence(pool, QUESTION, analysis)
        self.assertEqual({c['chunk_id'] for c in selected}, {'c1', 'c2'})

    def test_validator_accepts_normalized_period_and_rejects_source_leak(self):
        analysis = QueryAnalyzer().analyze(QUESTION)
        analysis['document_ids'] = [DOC]
        source = chunk(1, 3, 'FY26 Q1 revenue $77 billion.')
        validator = EvidenceValidator()
        result = validator.validate(QUESTION, 'FY26 Q1 revenue was $77 billion.',
                                    source['content'], [source], analysis=analysis)
        self.assertEqual(result['status'], 'PASS', result)
        source['document_id'] = 'msft_fy26_q4_investor'
        result = validator.validate(QUESTION, 'FY26 Q1 revenue was $77 billion.',
                                    source['content'], [source], analysis=analysis)
        self.assertEqual(result['status'], 'FAIL')

    def orchestrator(self):
        obj = QueryOrchestrator.__new__(QueryOrchestrator)
        obj.analyzer = QueryAnalyzer()
        obj.db = MagicMock()
        obj.db.find_documents_by_filenames.return_value = [{'document_id': DOC, 'source_file': 'FY26_Q1_Slides.pdf'}]
        obj.db.get_all_chunks.return_value = [chunk(1, 3, 'FY26 Q1 revenue $77 billion.'),
                                             chunk(2, 6, 'FY26 Q1 Microsoft Cloud revenue $49.1 billion.')]
        obj.conversation_memory = MagicMock()
        obj.conversation_memory.resolve.return_value = SimpleNamespace(resolved_query=QUESTION, status='STANDALONE')
        obj.conversation_memory.format_history_for_prompt.return_value = ''
        obj.semantic_cache = MagicMock()
        obj.semantic_cache.lookup.return_value = {'hit': False}
        obj.rewriter = SimpleNamespace(rewrite=lambda q: q)
        obj.retriever = MagicMock()
        obj.retriever.retrieve.return_value = {'results': [chunk(3, 4, 'FY26 Q4 revenue $90 billion.', doc='other')]}
        obj.company_memory = MagicMock()
        obj.company_memory.get_relevant_memory.return_value = {'hit': False}
        obj.graph_retriever = MagicMock()
        obj.graph_retriever.retrieve.return_value = []
        obj.use_cross_encoder = False
        obj.context_expander = SimpleNamespace(expand=lambda chunks, **kwargs: chunks)
        obj.context_builder = ContextBuilder()
        obj.llm_gateway = MagicMock()
        answer = 'FY26 Q1: Revenue $77 billion; Microsoft Cloud revenue $49.1 billion. [SOURCE 1, SOURCE 2]'
        obj.llm_gateway.generate_evidence_grounded_answer.return_value = answer
        obj.llm_gateway.stream_evidence_grounded_answer.return_value = iter([answer])
        obj.validator = EvidenceValidator()
        obj.abstention_policy = AbstentionPolicy()
        obj.self_corrector = MagicMock()
        obj.self_corrector.should_correct.return_value = False
        obj.targeted_retry = MagicMock()
        obj.targeted_retry.should_retry.return_value = False
        obj._update_memory = MagicMock()
        return obj

    def test_sync_and_stream_keep_scope_and_validate(self):
        for streaming in (False, True):
            obj = self.orchestrator()
            if streaming:
                events = list(obj.process_query_stream(QUESTION, 'w', 'c'))
                self.assertFalse(any(e['type'] == 'error' for e in events), events)
                result = events[-1]
                self.assertEqual(result['validation_status'], 'PASS', result)
            else:
                result = obj.process_query(QUESTION, 'w', 'c')
                self.assertEqual(result['validation']['status'], 'PASS', result)
            self.assertFalse(result['abstained'], result)
            self.assertEqual({s['document_id'] for s in result['sources']}, {DOC})
            obj.llm_gateway.extract_calculation_plan.assert_not_called()
            self.assertEqual(obj.retriever.retrieve.call_args.kwargs['document_ids'], [DOC])

    def test_missing_document_stops_before_model(self):
        for streaming in (False, True):
            obj = self.orchestrator()
            obj.db.find_documents_by_filenames.return_value = []
            result = list(obj.process_query_stream(QUESTION, 'w', 'c'))[-1] if streaming else obj.process_query(QUESTION, 'w', 'c')
            self.assertTrue(result['abstained'])
            self.assertIn('not indexed', result['answer'])
            obj.retriever.retrieve.assert_not_called()
            obj.llm_gateway.generate_evidence_grounded_answer.assert_not_called()
            obj.llm_gateway.stream_evidence_grounded_answer.assert_not_called()

    def test_summary_prompt_explicitly_selects_current_column(self):
        prompt = LLMGateway.__new__(LLMGateway)._build_grounded_prompt('evidence', QUESTION, query_type='SUMMARY')
        self.assertIn('DOCUMENT SUMMARY', prompt)
        self.assertIn("quarter's table column", prompt)

    def test_cag_mode_bypasses_both_retrievers_and_answer_cache(self):
        from orchestration.cag import CAGEngine
        from scratch.test_cag import Backend
        for streaming in (False, True):
            obj = self.orchestrator()
            obj.db.get_cag_evidence.return_value = [
                {'evidence_id': 'ev_1', 'document_id': DOC, 'element_type': 'text',
                 'content': 'FY26 Q1 revenue $77 billion.', 'page': 3, 'source_file': 'FY26_Q1_Slides.pdf'}]
            obj._cag_engine = CAGEngine(obj.db, Backend())
            if streaming:
                result = list(obj.process_query_stream(QUESTION, 'w', 'c', generation_mode='cag'))[-1]
                self.assertEqual(result['validation_status'], 'PASS', result)
            else:
                result = obj.process_query(QUESTION, 'w', 'c', generation_mode='cag')
                self.assertEqual(result['validation']['status'], 'PASS', result)
            self.assertFalse(result['abstained'], result)
            self.assertEqual(result['cag']['mode'], 'cag')
            obj.semantic_cache.lookup.assert_not_called()
            obj.retriever.retrieve.assert_not_called()
            obj.graph_retriever.retrieve.assert_not_called()

    def test_strict_cag_never_silently_runs_rag_and_auto_can_fallback(self):
        from orchestration.cag import CAGEngine
        from scratch.test_cag import Backend
        for mode in ('cag', 'auto'):
            obj = self.orchestrator()
            backend = Backend()
            backend.n_ctx = 10
            obj.db.get_cag_evidence.return_value = [
                {'evidence_id': 'ev_1', 'document_id': DOC, 'element_type': 'text',
                 'content': 'FY26 Q1 revenue $77 billion.', 'page': 3}]
            obj._cag_engine = CAGEngine(obj.db, backend)
            result = obj.process_query(QUESTION, 'w', 'c', generation_mode=mode)
            if mode == 'cag':
                self.assertTrue(result['abstained'])
                obj.retriever.retrieve.assert_not_called()
            else:
                self.assertFalse(result['abstained'], result)
                self.assertIn('cag_fallback', result['analysis'])
                obj.retriever.retrieve.assert_called_once()

    def test_cag_rejects_a_fabricated_source_number(self):
        from orchestration.cag import CAGEngine
        from scratch.test_cag import Backend
        obj = self.orchestrator()
        obj.db.get_cag_evidence.return_value = [
            {'evidence_id': 'ev_1', 'document_id': DOC, 'element_type': 'text',
             'content': 'FY26 Q1 revenue $77 billion.', 'page': 3}]
        backend = Backend()
        backend.generate = lambda *args: ('FY26 Q1 revenue was $77 billion. SOURCE 999', {})
        obj._cag_engine = CAGEngine(obj.db, backend)
        result = obj.process_query(QUESTION, 'w', 'c', generation_mode='cag')
        self.assertTrue(result['abstained'])
        self.assertEqual(result['validation']['status'], 'FAIL')


if __name__ == '__main__':
    unittest.main()
