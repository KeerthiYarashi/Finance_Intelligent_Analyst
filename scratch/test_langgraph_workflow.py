"""Run the real compiled graph with deterministic domain-service doubles."""
import copy
import json
import unittest
from unittest.mock import MagicMock

from scratch import test_document_summary as fixtures
from scratch.test_document_summary import QUESTION, DOC, chunk
from orchestration.context_builder import ContextBuilder
from v1.schemas.chat import ChatRequest
from v1.services.chat_service import ChatService
from orchestration.mmr import MMRSelector
from orchestration.calculator import PythonCalculator
from types import SimpleNamespace


class LangGraphWorkflowTests(unittest.TestCase):
    def test_builtin_memory_drives_q3_then_q4_through_real_workflow(self):
        from orchestration.langgraph_memory import LangGraphConversationMemory
        from orchestration.query_orchestrator import QueryOrchestrator
        obj = self.services()
        obj.conversation_memory = LangGraphConversationMemory()
        obj._update_memory = QueryOrchestrator._update_memory.__get__(obj)
        obj.retriever.retrieve.return_value = {'results': [
            chunk(30, 1, 'FY26 Q3 revenue was $82.9 billion.', doc='msft_fy26_q3_earnings')]}
        obj.llm_gateway.generate_evidence_grounded_answer.return_value = 'FY26 Q3 revenue was $82.9 billion. [SOURCE 1]'
        first = obj.process_query("What was Microsoft's revenue in FY26 Q3?", 'w', 'microsoft', conversation_id='thread')
        self.assertFalse(first.get('abstained'), first)
        obj.retriever.retrieve.return_value = {'results': [
            chunk(40, 1, 'FY26 Q4 revenue was $90 billion.', doc='msft_fy26_q4_earnings')]}
        obj.llm_gateway.generate_evidence_grounded_answer.return_value = 'FY26 Q4 revenue was $90 billion. [SOURCE 1]'
        second = obj.process_query('What about Q4?', 'w', 'microsoft', conversation_id='thread')
        self.assertFalse(second.get('abstained'), second)
        self.assertEqual(second['analysis']['query'], "What was Microsoft's revenue in FY26 Q4?")
        self.assertNotIn('82.9', second['answer'])
        self.assertIn('90', second['answer'])
        self.assertEqual(second['workflow']['short_term_memory']['engine'], 'langgraph_in_memory')
        messages = obj.conversation_memory.graph.get_state(
            obj.conversation_memory.thread_config('thread', 'w', 'microsoft')).values['messages']
        self.assertEqual(len(messages), 4)
        obj.db.get_connection.assert_not_called()

    def test_previous_dialogue_reaches_next_generation_in_both_modes(self):
        history = 'User: Explain the growth drivers.\nAssistant: First reason: cloud demand. Second reason: subscriptions.'
        for streaming in (False, True):
            obj = self.services()
            obj.conversation_memory.format_history_for_prompt.return_value = history
            self.run_mode(obj, streaming)
            generate = (obj.llm_gateway.stream_evidence_grounded_answer if streaming
                        else obj.llm_gateway.generate_evidence_grounded_answer)
            self.assertEqual(generate.call_args.kwargs['conversation_history'], history)
            self.assertEqual(generate.call_args.kwargs['question'], QUESTION)

    def test_other_company_is_rejected_before_retrieval_or_model_calls(self):
        obj=self.services()
        question="What was OtherCo's revenue in FY28 Q1?"
        obj.conversation_memory.resolve.return_value=SimpleNamespace(resolved_query=question)
        result=obj.process_query(question,'w','acme')
        self.assertTrue(result['abstained'])
        self.assertEqual(result['abstention']['reason'],'COMPANY_SCOPE_MISMATCH')
        obj.retriever.retrieve.assert_not_called()
        obj.llm_gateway.generate_evidence_grounded_answer.assert_not_called()

    def services(self):
        obj = fixtures.DocumentSummaryTests().orchestrator()
        obj._try_cag = MagicMock(return_value=None)
        return obj

    def run_mode(self, obj, streaming):
        if streaming:
            events = list(obj.process_query_stream(QUESTION, 'w', 'c'))
            self.assertFalse(any(e['type'] == 'error' for e in events), events)
            self.assertEqual(events[-1]['type'], 'done')
            return events[-1], events
        result = obj.process_query(QUESTION, 'w', 'c')
        self.assertFalse(result.get('error'), result)
        return result, []

    def test_sync_and_stream_use_same_graph_nodes(self):
        results = []
        for streaming in (False, True):
            obj = self.services()
            result, events = self.run_mode(obj, streaming)
            results.append(result)
            obj.graph_retriever.retrieve.assert_called_once()
            obj.company_memory.get_relevant_memory.assert_called_once()
            obj._update_memory.assert_called_once()
            self.assertEqual(result['workflow']['engine'], 'langgraph')
            nodes = obj._get_workflow().graph.get_graph().nodes
            self.assertIn('validate', nodes)
            self.assertIn('targeted_retry', nodes)
            if events:
                kinds = [e['type'] for e in events]
                self.assertLess(kinds.index('token'), kinds.index('done'))
        self.assertEqual(results[0]['workflow']['nodes'], results[1]['workflow']['nodes'])
        self.assertEqual(results[0]['sources'], results[1]['sources'])
        self.assertEqual(results[0]['answer'], results[1]['answer'])

    def test_graph_and_company_evidence_rehydrated_in_both_modes(self):
        for streaming in (False, True):
            obj = self.services()
            obj.graph_retriever.retrieve.return_value = [{'evidence_id': 'ev_graph'}]
            obj.company_memory.get_relevant_memory.return_value = {
                'hit': True, 'records': [{'source_evidence_ids': ['ev_memory']}]}
            obj.db.get_chunks_by_evidence_ids.side_effect = [
                [chunk(20, 4, 'FY26 Q1 cloud revenue $49.1 billion.')],
                [chunk(21, 5, 'FY26 Q1 revenue $77 billion.')]]
            result, _ = self.run_mode(obj, streaming)
            calls = obj.db.get_chunks_by_evidence_ids.call_args_list
            self.assertEqual(calls[0].args, ('w', 'c', ['ev_memory']))
            self.assertEqual(calls[1].args, ('w', 'c', ['ev_graph']))
            self.assertIn('knowledge_retrieve', result['workflow']['nodes'])
            diagnostics = result['workflow']['knowledge_diagnostics']
            self.assertEqual(diagnostics['graph']['evidence_ids'], ['ev_graph'])
            self.assertEqual(diagnostics['graph']['rehydrated_chunks'], 1)
            self.assertEqual(diagnostics['graph']['new_candidates'], 1)

    def test_cache_hit_bypasses_generation_and_does_not_mutate_saved_response(self):
        for streaming in (False, True):
            obj = self.services()
            saved = {'answer': 'Cached summary', 'sources': [chunk(1, 3, 'FY26 Q1 revenue $77 billion.')],
                     'validation': {'status': 'PASS'}, 'abstained': False, 'cache': {'hit': True}}
            before = copy.deepcopy(saved)
            obj.semantic_cache.lookup.return_value = {'hit': True, 'response': saved}
            result, events = self.run_mode(obj, streaming)
            self.assertEqual(result['workflow']['route'], 'answer_cache')
            self.assertEqual(saved, before)
            obj.retriever.retrieve.assert_not_called()
            obj.llm_gateway.generate_evidence_grounded_answer.assert_not_called()
            obj.llm_gateway.stream_evidence_grounded_answer.assert_not_called()
            obj._update_memory.assert_called_once()
            if events:
                self.assertTrue(next(e for e in events if e['type'] == 'metadata')['cached'])

    def test_validation_recovery_is_bounded_and_final_answer_authoritative(self):
        for streaming in (False, True):
            obj = self.services()
            obj.validator = MagicMock()
            obj.validator.validate.return_value = {'status': 'FAIL', 'issues': [
                {'level': 'evidence', 'severity': 'hard_fail', 'detail': 'Unsupported claim'}]}
            obj.self_corrector.should_correct.return_value = True
            obj.self_corrector.correct.return_value = {'corrected': True, 'corrected_answer': 'Revision one'}
            obj.targeted_retry.should_retry.return_value = True
            obj.targeted_retry.retry.return_value = {'retried': True, 'retry_answer': 'Revision two'}
            result, _ = self.run_mode(obj, streaming)
            self.assertTrue(result['abstained'])
            self.assertEqual(obj.validator.validate.call_count, 4)
            obj.self_corrector.correct.assert_called_once()
            obj.targeted_retry.retry.assert_called_once()
            self.assertEqual(result['workflow']['nodes'].count('validate'), 4)
            self.assertEqual(result['workflow']['nodes'].count('recover_evidence'), 1)
            obj.company_memory.admit.assert_not_called()
            self.assertTrue(obj.semantic_cache.maybe_store.call_args.kwargs['result']['abstained'])

    def test_successful_correction_skips_retry(self):
        for streaming in (False, True):
            obj = self.services()
            obj.validator = MagicMock()
            obj.validator.validate.side_effect = [
                {'status': 'FAIL', 'issues': [{'level': 'citation', 'detail': 'Bad source'}]},
                {'status': 'PASS', 'issues': []}]
            obj.self_corrector.should_correct.return_value = True
            obj.self_corrector.correct.return_value = {'corrected': True, 'corrected_answer': 'Correct answer [SOURCE 1]'}
            result, _ = self.run_mode(obj, streaming)
            self.assertEqual(result['answer'], 'Correct answer [SOURCE 1]')
            self.assertFalse(result['abstained'])
            obj.targeted_retry.retry.assert_not_called()

    def test_new_request_cannot_reuse_previous_state(self):
        obj = self.services()
        first, _ = self.run_mode(obj, False)
        obj.db.find_documents_by_filenames.return_value = []
        second, _ = self.run_mode(obj, False)
        self.assertEqual(second['workflow']['route'], 'missing_document')
        self.assertTrue(second['abstained'])
        self.assertEqual(second['sources'], [])
        self.assertNotEqual(first['workflow']['request_id'], second['workflow']['request_id'])
        self.assertNotEqual(first['conversation_id'], second['conversation_id'])
        self.assertNotIn('generate', second['workflow']['nodes'])

    def test_model_failure_never_admits_answer(self):
        for streaming in (False, True):
            obj = self.services()
            obj.llm_gateway.generate_evidence_grounded_answer.side_effect = RuntimeError('test provider failure')
            obj.llm_gateway.stream_evidence_grounded_answer.side_effect = RuntimeError('test provider failure')
            with self.assertLogs('orchestration.query_orchestrator', level='ERROR'):
                if streaming:
                    result = list(obj.process_query_stream(QUESTION, 'w', 'c'))[-1]
                    self.assertEqual(result['type'], 'error')
                else:
                    self.assertTrue(obj.process_query(QUESTION, 'w', 'c')['error'])
            obj._update_memory.assert_not_called()
            obj.semantic_cache.maybe_store.assert_not_called()
            obj.company_memory.admit.assert_not_called()

    def test_source_numbers_preserve_tables_with_common_headers(self):
        header = '| Quarter | Revenue | ' * 20
        chunks = [chunk(1, 3, header + '$77 billion'), chunk(2, 3, header + '$49 billion')]
        builder = ContextBuilder()
        self.assertEqual(len(builder.unique_chunks(chunks + [chunks[0]])), 2)
        context = builder.build_context(chunks)
        self.assertIn('SOURCE 2', context)
        self.assertIn('$49 billion', context)

    def test_graph_evidence_reaches_generation_with_mmr_without_unnecessary_calculator(self):
        question = 'What was revenue in FY26 Q1?'
        for streaming in (False, True):
            obj = self.services()
            obj.conversation_memory.resolve.return_value = SimpleNamespace(resolved_query=question)
            obj.retriever.retrieve.return_value = {'results': []}
            evidence = chunk(10, 3, 'FY26 Q1 revenue $77 billion.')
            obj.graph_retriever.retrieve.return_value = [{'evidence_id': 'ev_graph'}]
            obj.db.get_chunks_by_evidence_ids.return_value = [evidence]
            obj.db.get_embeddings_for_chunks.return_value = {'c10': [1.0, 0.0]}
            obj.mmr_selector = MMRSelector()
            obj.calculator = PythonCalculator()
            obj.llm_gateway.extract_calculation_plan.return_value = {'operation': 'none'}
            obj.llm_gateway.generate_evidence_grounded_answer.return_value = 'Revenue was $77 billion. [SOURCE 1]'
            obj.llm_gateway.stream_evidence_grounded_answer.return_value = iter(['Revenue was $77 billion. [SOURCE 1]'])
            kwargs = dict(query=question, workspace_id='w', company_id='c', mmr_enabled=True)
            result = list(obj.process_query_stream(**kwargs))[-1] if streaming else obj.process_query(**kwargs)
            self.assertFalse(result.get('error'), result)
            self.assertFalse(result['abstained'], result)
            self.assertEqual(result['sources'][0]['chunk_id'], 'c10')
            self.assertEqual(result['sources'][0]['retrieval_source'], 'graph')
            obj.llm_gateway.extract_calculation_plan.assert_not_called()
            obj.llm_gateway.stream_evidence_grounded_answer.assert_not_called()
            obj.llm_gateway.generate_evidence_grounded_answer.assert_not_called()
            self.assertIn('$77 billion', result['answer'])
            if not streaming:
                self.assertEqual(result['answer_origin'], 'verified_source_fact')
                self.assertEqual(result['validation']['status'], 'PASS')

    def test_optional_graph_failure_keeps_hybrid_evidence(self):
        obj = self.services()
        obj.graph_retriever.retrieve.side_effect = RuntimeError('Neo4j unavailable')
        with self.assertLogs('orchestration.workflow', level='WARNING'):
            result, _ = self.run_mode(obj, True)
        self.assertFalse(result['abstained'], result)

    def test_source_bound_calculation_reaches_sync_and_stream_generation(self):
        question='What was revenue growth from FY26 Q1 to FY26 Q2?'
        for streaming in (False, True):
            obj=self.services()
            obj.conversation_memory.resolve.return_value=SimpleNamespace(resolved_query=question)
            evidence=chunk(30,1,'| Metric | FY26 Q1 | FY26 Q2 |\n| --- | --- | --- |\n| Revenue | $8 billion | $10 billion |')
            obj.retriever.retrieve.return_value={'results':[evidence]}
            obj.db.get_all_chunks.return_value=[]
            obj.calculator=PythonCalculator()
            obj.llm_gateway.extract_calculation_plan.return_value={'operation':'percentage_change','inputs':{
                'old':{'metric':'revenue','period':'FY26Q1','value_str':'$9 billion','evidence_id':'ev_30'},
                'new':{'metric':'revenue','period':'FY26Q2','value_str':'$11 billion','evidence_id':'ev_30'}}}
            answer='Revenue growth from FY26 Q1 to FY26 Q2 was 25%. [SOURCE 1]'
            obj.llm_gateway.generate_evidence_grounded_answer.return_value=answer
            obj.llm_gateway.stream_evidence_grounded_answer.return_value=iter([answer])
            kwargs=dict(query=question,workspace_id='w',company_id='c')
            result=list(obj.process_query_stream(**kwargs))[-1] if streaming else obj.process_query(**kwargs)
            self.assertFalse(result.get('error'),result)
            self.assertEqual(result['calculation']['source_binding']['status'],'PASS',result)
            self.assertEqual(result['calculation']['result'],25)
            self.assertFalse(result['abstained'],result)

    def test_each_quarter_expands_to_four_retrieval_periods(self):
        obj=self.services()
        result=obj._get_workflow().analyze({'query':'Operating margin in each quarter of FY26?',
            'effective_query':'Operating margin in each quarter of FY26?',
            'workspace_id':'w','company_id':'c','streaming':False})
        self.assertEqual(result['analysis']['fiscal_periods'],['FY26Q1','FY26Q2','FY26Q3','FY26Q4'])
        self.assertTrue(result['analysis']['requires_multi_document'])

    def test_tokens_arrive_before_validation_finishes(self):
        obj = self.services()
        iterator = obj.process_query_stream(QUESTION, 'w', 'c')
        for event in iterator:
            if event['type'] == 'token':
                obj._update_memory.assert_not_called()
                break
        else:
            self.fail('No incremental token event')
        remaining = list(iterator)
        self.assertEqual(remaining[-1]['type'], 'done')
        obj._update_memory.assert_called_once()

    def test_api_retains_workflow_metadata(self):
        service = ChatService.__new__(ChatService)
        service.orchestrator = self.services()
        service.orchestrator.db.get_document.return_value = {'source_file': 'FY26_Q1_Slides.pdf'}
        service.orchestrator.mmr_selector = MagicMock()
        service.orchestrator.mmr_selector.select.side_effect = lambda **kw: kw['candidates'][:kw['k']]
        req = ChatRequest(workspace_id='w', company_id='c', message=QUESTION)
        result = service.process_chat(req)
        self.assertEqual(result.workflow['engine'], 'langgraph')
        frames = [json.loads(e.removeprefix('data: ')) for e in service.process_chat_stream(req)]
        self.assertEqual(frames[-1]['workflow']['engine'], 'langgraph')


if __name__ == '__main__':
    unittest.main()
