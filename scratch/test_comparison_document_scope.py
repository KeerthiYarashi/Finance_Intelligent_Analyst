"""Regression tests for a named filing compared with an older stored quarter."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'finance-rag'))
from orchestration.document_scope import resolve_document_scope
from orchestration.fiscal_periods import extract_fiscal_periods
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.evidence_selection import select_evidence
from orchestration.evidence_selection import ensure_comparison_coverage
from orchestration.abstention import AbstentionPolicy
from orchestration.conversation_memory import ConversationMemory, ConversationTurn
from orchestration.llm_gateway import LLMGateway


class ComparisonDocumentScopeTests(unittest.TestCase):
    def test_statement_values_are_restored_after_mmr_keeps_only_growth(self):
        question = 'comapre FY26_Q4_PressRelease.pdf and fy25 Q4'
        analysis = QueryAnalyzer().analyze(question)
        analysis['document_ids'] = ['msft_fy25_q4_earnings', 'msft_fy26_q4_earnings']
        old = {'chunk_id': 'old_statement', 'document_id': 'msft_fy25_q4_earnings',
               'content': '| Three Months Ended June 30 2025 | Revenue 76441 | Operating income 34323 | Net income 27233 |', 'chunk_type': 'table'}
        new = {'chunk_id': 'new_statement', 'document_id': 'msft_fy26_q4_earnings',
               'content': '| Three Months Ended June 30 2026 | Revenue 90007 | Operating income 40603 | Net income 35766 |', 'chunk_type': 'table'}
        growth = {'chunk_id': 'new_growth', 'document_id': 'msft_fy26_q4_earnings',
                  'content': '| Revenue | Percentage change Y/Y 18% |', 'chunk_type': 'table'}
        other_tenant = {**new, 'chunk_id': 'unrelated', 'document_id': 'other_tenant'}
        db = MagicMock()
        db.get_all_chunks.return_value = [old, new, growth, other_tenant]
        selected = ensure_comparison_coverage(db, 'w', 'c', [old, growth], question, analysis)
        ids = {c['chunk_id'] for c in selected}
        self.assertIn('old_statement', ids)
        self.assertIn('new_statement', ids)
        self.assertNotIn('unrelated', ids)

    def test_long_comparison_refusal_is_not_a_validated_answer(self):
        answer = ('Based on the provided context, I cannot provide a comparison between FY26 Q4 and FY25 Q4.\n\n'
                  'Analysis of Evidence:\n' + 'FY25 Q4 figures are available. ' * 15 +
                  '\nInsufficient evidence to answer this question.')
        result = AbstentionPolicy().evaluate(4, {'status': 'PASS'}, original_answer=answer)
        self.assertTrue(result['abstained'])
        self.assertEqual(result['reason'], 'INSUFFICIENT_EVIDENCE')

    def test_exact_reported_question_includes_both_stored_filings(self):
        question = 'Summarize the contents of "FY26_Q4_PressRelease.pdf in compare to 25 q4'
        db = MagicMock()
        anchor = {'source_file': 'FY26_Q4_PressRelease.pdf', 'document_id': 'fy26_q4'}
        older = {'source_file': 'FY25_Q4_PressRelease.pdf', 'document_id': 'fy25_q4'}
        db.find_documents_by_filenames.return_value = [anchor]
        db.find_documents_by_periods.return_value = [older]
        scope = resolve_document_scope(db, 'w', 'microsoft', question)
        self.assertEqual(set(scope['document_ids']), {'fy26_q4', 'fy25_q4'})
        db.find_documents_by_periods.assert_called_once_with('w', 'microsoft', ['FY25Q4'])
        analysis = QueryAnalyzer().analyze(question)
        periods = set().union(*(extract_fiscal_periods(p) for p in analysis['fiscal_periods']))
        self.assertEqual(periods, {'FY25Q4', 'FY26Q4'})
        self.assertEqual(len(analysis['fiscal_periods']), 2)
        analysis['document_ids'] = scope['document_ids']
        candidates = [{'chunk_id': f'new_{i}', 'document_id': 'fy26_q4', 'content': 'Revenue 90. Net income 35. Operating income 40.', 'page_start': i} for i in range(12)]
        candidates.append({'chunk_id': 'old', 'document_id': 'fy25_q4', 'content': 'Revenue 76.', 'page_start': 1})
        selected = select_evidence(candidates, question, analysis, top_k=4)
        self.assertEqual({c['document_id'] for c in selected}, {'fy26_q4', 'fy25_q4'})

    def test_single_file_summary_does_not_expand_scope(self):
        db = MagicMock()
        db.find_documents_by_filenames.return_value = [{'source_file': 'FY26_Q4_PressRelease.pdf', 'document_id': 'new'}]
        scope = resolve_document_scope(db, 'w', 'c', 'Summarize FY26_Q4_PressRelease.pdf')
        self.assertEqual(scope['document_ids'], ['new'])
        db.find_documents_by_periods.assert_not_called()

    def test_reported_comapre_typo_still_expands_and_selects_both_filings(self):
        question = 'comapre of "FY26_Q4_PressRelease.pdf and fy25 Q4'
        db = MagicMock()
        db.find_documents_by_filenames.return_value = [{'source_file': 'FY26_Q4_PressRelease.pdf', 'document_id': 'new'}]
        db.find_documents_by_periods.return_value = [{'source_file': 'FY25_Q4_PressRelease.pdf', 'document_id': 'old'}]
        scope = resolve_document_scope(db, 'w', 'c', question)
        self.assertEqual(set(scope['document_ids']), {'new', 'old'})
        analysis = QueryAnalyzer().analyze(question)
        self.assertEqual(analysis['query_type'], 'COMPARISON')
        analysis['document_ids'] = scope['document_ids']
        selected = select_evidence([
            {'chunk_id': 'a', 'document_id': 'new', 'content': 'FY26 Q4 revenue $90 billion.'},
            {'chunk_id': 'b', 'document_id': 'old', 'content': 'FY25 Q4 revenue $76 billion.'},
        ], question, analysis)
        self.assertEqual({s['document_id'] for s in selected}, {'new', 'old'})

    def test_summary_then_compare_followup_keeps_original_quarter(self):
        memory = ConversationMemory()
        question = 'Summarize "FY26_Q4_PressRelease.pdf"'
        turn = ConversationTurn(conversation_id='chat', user_query=question, resolved_query=question,
                                resolution_metadata={'workspace_id': 'w', 'company_id': 'microsoft'})
        memory.get_state('chat', 'w', 'microsoft')
        memory.update('chat', turn, {'answer': 'Summary', 'sources': []})
        resolved = memory.resolve('chat', 'w', 'microsoft', 'compare to 25 q4')
        self.assertEqual(extract_fiscal_periods(resolved.resolved_query), {'FY25Q4', 'FY26Q4'})
        self.assertIn('Microsoft', resolved.resolved_query)

    def test_summary_budget_applies_to_sync_and_stream(self):
        gateway = object.__new__(LLMGateway)
        gateway.max_tokens = 400
        gateway.summary_max_tokens = 1600
        gateway.comparison_max_tokens = 1200
        gateway.provider = 'groq'
        gateway.model = 'test'
        gateway.llm = MagicMock()
        gateway._build_grounded_prompt = MagicMock(return_value='prompt')
        gateway.invoke_with_retry = MagicMock(return_value=SimpleNamespace(content='complete'))
        self.assertEqual(gateway.generate_evidence_grounded_answer('context', 'question', query_type='SUMMARY'), 'complete')
        gateway.invoke_with_retry.assert_called_once_with('prompt', max_tokens=1600)
        with patch('orchestration.llm_gateway.tracked_stream', return_value=iter([SimpleNamespace(content='complete')])):
            self.assertEqual(list(gateway.stream_evidence_grounded_answer('context', 'question', query_type='SUMMARY')), ['complete'])
        gateway.llm.bind.assert_called_once_with(max_tokens=1600)

    def test_workflow_returns_sources_from_both_quarters(self):
        from scratch.test_document_summary import DocumentSummaryTests, chunk
        for question, streaming in ((q, streaming) for q in (
                'Summarize FY26_Q4_PressRelease.pdf compared to 25 q4',
                'comapre of "FY26_Q4_PressRelease.pdf and fy25 Q4') for streaming in (False, True)):
            obj = DocumentSummaryTests().orchestrator()
            obj._try_cag = MagicMock(return_value=None)
            obj.conversation_memory.resolve.return_value = SimpleNamespace(resolved_query=question)
            obj.db.find_documents_by_filenames.return_value = [
                {'source_file': 'FY26_Q4_PressRelease.pdf', 'document_id': 'new'}]
            obj.db.find_documents_by_periods.return_value = [
                {'source_file': 'FY25_Q4_PressRelease.pdf', 'document_id': 'old'}]
            obj.db.get_all_chunks.return_value = [
                chunk(1, 1, 'FY26 Q4 revenue was $90 billion.', doc='new'),
                chunk(2, 1, 'FY25 Q4 revenue was $76 billion.', doc='old')]
            answer = 'FY26 Q4 revenue was $90 billion. FY25 Q4 revenue was $76 billion. [SOURCE 1, SOURCE 2]'
            obj.llm_gateway.generate_evidence_grounded_answer.return_value = answer
            obj.llm_gateway.stream_evidence_grounded_answer.return_value = iter([answer])
            result = (list(obj.process_query_stream(question, 'w', 'c'))[-1] if streaming
                      else obj.process_query(question, 'w', 'c'))
            self.assertEqual({s['document_id'] for s in result['sources']}, {'new', 'old'})
            self.assertEqual(result['answer'], answer)
            self.assertFalse(result.get('abstained'), result)

    def test_correction_and_retry_keep_comparison_output_budget(self):
        from orchestration.self_correction import SelfCorrector
        from orchestration.targeted_retry import TargetedRetry
        gateway = object.__new__(LLMGateway)
        gateway.max_tokens = 400
        gateway.summary_max_tokens = 1600
        gateway.comparison_max_tokens = 1200
        gateway.provider = 'groq'
        gateway.model = 'test'
        gateway.llm = MagicMock()
        gateway.llm.bind.return_value.invoke.return_value = SimpleNamespace(content='Complete corrected table.')
        validation = {'status': 'FAIL', 'issues': [{'level': 'citation', 'detail': 'Invalid citation.'}]}
        corrected = SelfCorrector(gateway).correct('comapre FY26 Q4 and FY25 Q4', 'draft', 'evidence', validation)
        self.assertTrue(corrected['corrected'])
        gateway.llm.bind.assert_called_with(max_tokens=1200)
        retried = TargetedRetry(gateway).retry('comapre FY26 Q4 and FY25 Q4', 'draft', 'evidence', validation)
        self.assertTrue(retried['retried'])
        gateway.llm.bind.assert_called_with(max_tokens=1200)


if __name__ == '__main__':
    unittest.main()
