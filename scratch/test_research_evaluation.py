import copy
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from evaluation.research.metrics import summarize, request_cost, retrieval_metrics, paired_accuracy_interval
from orchestration.usage_tracking import UsageLedger, usage_scope, tracked_invoke, tracked_stream, record_api_usage
from orchestration.query_analyzer import QueryAnalyzer
from evaluation.research.report import check_matched


class UsageTrackingTests(unittest.TestCase):
    def response(self, **usage):
        return SimpleNamespace(usage_metadata=usage)

    def test_unknown_tokens_never_become_zero(self):
        ledger = UsageLedger()
        with usage_scope(ledger, 'generate'):
            tracked_invoke(SimpleNamespace(invoke=lambda p: SimpleNamespace(content='answer')), 'prompt')
        self.assertIsNone(ledger.summary()['input_tokens'])
        self.assertFalse(ledger.summary()['token_usage_complete'])

    def test_generation_calculation_and_correction_accumulate(self):
        ledger = UsageLedger()
        for stage in ('calculate', 'generate', 'self_correct'):
            with usage_scope(ledger, stage):
                tracked_invoke(SimpleNamespace(invoke=lambda p: self.response(input_tokens=10, output_tokens=2)), 'p')
        self.assertEqual(ledger.summary()['input_tokens'], 30)
        self.assertEqual(ledger.summary()['output_tokens'], 6)
        self.assertEqual([c['stage'] for c in ledger.summary()['calls']], ['calculate', 'generate', 'self_correct'])

    def test_stream_receipt_recorded_once(self):
        ledger = UsageLedger()
        chunks = [SimpleNamespace(content='A'), self.response(input_tokens=10, output_tokens=1)]
        with usage_scope(ledger, 'generate'):
            self.assertEqual(len(list(tracked_stream(SimpleNamespace(stream=lambda p: iter(chunks)), 'p'))), 2)
        self.assertEqual(ledger.summary()['api_attempts'], 1)
        self.assertEqual(ledger.summary()['input_tokens'], 10)

    def test_failed_attempt_retained_and_cost_unknown(self):
        ledger = UsageLedger()
        model = MagicMock()
        model.invoke.side_effect = RuntimeError('test')
        with usage_scope(ledger, 'generate'), self.assertRaises(RuntimeError):
            tracked_invoke(model, 'p')
        self.assertEqual(ledger.summary()['api_attempts'], 1)
        self.assertIsNone(ledger.summary()['output_tokens'])

    def test_scopes_do_not_mix_requests(self):
        a, b = UsageLedger(), UsageLedger()
        model = SimpleNamespace(invoke=lambda p: self.response(input_tokens=1, output_tokens=1))
        with usage_scope(a, 'a'):
            tracked_invoke(model, 'p')
            with usage_scope(b, 'b'):
                tracked_invoke(model, 'p')
            tracked_invoke(model, 'p')
        self.assertEqual(a.summary()['api_attempts'], 2)
        self.assertEqual(b.summary()['api_attempts'], 1)

    def test_direct_api_usage_and_cache_receipt(self):
        ledger = UsageLedger()
        with usage_scope(ledger, 'cag'):
            record_api_usage({'prompt_tokens': 20, 'completion_tokens': 3,
                              'prompt_tokens_details': {'cached_tokens': 10}}, 'test', 'test', .1)
        self.assertEqual(ledger.summary()['input_tokens'], 20)
        self.assertEqual(ledger.summary()['calls'][0]['cached_input_tokens'], 10)


class ResearchMetricsTests(unittest.TestCase):
    def setUp(self):
        self.benchmark = {'review_status': 'human_verified', 'items': [
            {'id': 'q1', 'question': 'Compare revenue', 'reviewed_by': 'synthetic-test-author',
             'answerable': True, 'required_facts': [
                 {'id': 'f1', 'evidence_sets': [['e1']]},
                 {'id': 'f2', 'evidence_sets': [['e2', 'e3'], ['e4']]}]},
            {'id': 'q2', 'question': 'Missing fact', 'reviewed_by': 'synthetic-test-author',
             'answerable': False, 'required_facts': []}]}
        self.usage = {'calls': [{'provider': 'test', 'model': 'model', 'status': 'success',
                                'input_tokens': 100, 'output_tokens': 10, 'cached_input_tokens': 0}],
                      'input_tokens': 100, 'output_tokens': 10}
        self.traces = [{'id': 'q1', 'abstained': False, 'retrieved_candidates': [
            {'evidence_ids': ['e1']}, {'evidence_ids': ['e2']}],
            'usage': self.usage, 'latency_seconds': 1.0},
            {'id': 'q2', 'abstained': True, 'usage': self.usage, 'latency_seconds': 2.0}]
        self.judgments = {'q1': {'correct': True, 'supported': True, 'wrong_period': False,
                                 'wrong_unit': False, 'review_status': 'human_verified',
                                 'reviewed_by': 'synthetic-test-author'},
                          'q2': {'correct': True, 'supported': True, 'wrong_period': False,
                                 'wrong_unit': False, 'review_status': 'human_verified',
                                 'reviewed_by': 'synthetic-test-author'}}
        self.prices = {'models': {'test/model': {'input_per_million_usd': 1, 'output_per_million_usd': 2}}}

    def test_document_hit_is_not_complete_fact_coverage(self):
        metric = retrieval_metrics(self.benchmark['items'][0], self.traces[0], 2)
        self.assertEqual(metric['evidence_hit_at_k'], 1)
        self.assertEqual(metric['fact_recall_at_k'], .5)
        self.assertEqual(metric['complete_fact_coverage_at_k'], 0)

    def test_all_evidence_in_one_sufficient_set_required(self):
        self.traces[0]['retrieved_candidates'].append({'evidence_ids': ['e3']})
        metric = retrieval_metrics(self.benchmark['items'][0], self.traces[0], 3)
        self.assertEqual(metric['complete_fact_coverage_at_k'], 1)

    def test_alternative_evidence_allowed(self):
        self.traces[0]['retrieved_candidates'].append({'evidence_ids': ['e4']})
        self.assertEqual(retrieval_metrics(self.benchmark['items'][0], self.traces[0], 3)['fact_recall_at_k'], 1)

    def test_supported_accuracy_and_cost_per_correct(self):
        report = summarize(self.benchmark, self.traces, self.judgments, self.prices, publication=True)
        self.assertEqual(report['supported_answer_accuracy'], 1)
        self.assertAlmostEqual(report['cost_per_supported_correct_answer_usd'], .00024)
        self.assertEqual(report['mean_latency_seconds'], 1.5)

    def test_pending_review_cannot_become_correct(self):
        report = summarize(self.benchmark, self.traces, {}, self.prices)
        self.assertIsNone(report['supported_answer_accuracy'])
        self.assertIsNone(report['cost_per_supported_correct_answer_usd'])

    def test_missing_prices_unknown_not_free(self):
        self.assertIsNone(request_cost(self.traces[0], {}))

    def test_unreported_cache_count_does_not_receive_discount(self):
        self.usage['calls'][0]['cached_input_tokens'] = None
        self.prices['models']['test/model']['cached_input_per_million_usd'] = .5
        self.assertIsNone(request_cost(self.traces[0], self.prices))

    def test_missing_execution_record_is_error(self):
        with self.assertRaises(ValueError):
            summarize(self.benchmark, self.traces[:1], self.judgments)

    def test_missing_required_evidence_does_not_default_to_correct(self):
        self.benchmark['items'][0]['required_facts'] = []
        with self.assertRaises(ValueError):
            summarize(self.benchmark, self.traces, self.judgments)

    def test_provisional_gold_rejected_for_publication(self):
        self.benchmark['review_status'] = 'AI-PROPOSED, NOT HUMAN-VERIFIED'
        with self.assertRaises(ValueError):
            summarize(self.benchmark, self.traces, self.judgments, publication=True)

    def test_validator_pass_is_not_independent_judgment(self):
        self.traces[0]['validation'] = {'status': 'PASS'}
        with self.assertRaises(ValueError):
            summarize(self.benchmark, self.traces, {}, publication=True)

    def test_failed_request_not_mislabeled_false_abstention(self):
        self.traces[0]['error'] = True
        self.traces[0]['abstained'] = True
        report = summarize(self.benchmark, self.traces, self.judgments)
        self.assertEqual(report['execution_errors'], 1)
        self.assertEqual(report['false_abstention_rate'], 0)
        self.assertEqual(report['supported_answer_accuracy'], 0)

    def test_memory_missing_versus_no_invalid_events(self):
        report = summarize(self.benchmark, self.traces, self.judgments)
        self.assertIsNone(report['incorrect_admission_rate'])
        self.traces[0]['memory_events'] = [{'action': 'reuse', 'expected_valid': False, 'stale': True}]
        self.traces[1]['memory_events'] = []
        report = summarize(self.benchmark, self.traces, self.judgments)
        self.assertEqual(report['stale_reuse_rate'], 1)

    def test_one_conversation_cannot_produce_confident_interval(self):
        report = summarize(self.benchmark, self.traces, self.judgments)
        self.assertIsNone(paired_accuracy_interval(report, report)['ci95'])

    def test_unmatched_budget_cannot_be_compared(self):
        with self.assertRaises(ValueError):
            check_matched({'model': 'same'}, {'model': 'same'})

    def test_single_fact_lookup_skips_planning(self):
        self.assertTrue(QueryAnalyzer().analyze('What was revenue in FY26 Q1?')['direct_fact_lookup'])

    def test_arithmetic_queries_keep_planning(self):
        for query in ('What was the average revenue in FY26 Q1?',
                      'What was the revenue change in FY26 Q1?',
                      'Calculate the operating margin for FY26 Q1',
                      'What was revenue excluding services in FY26 Q1?'):
            with self.subTest(query=query):
                self.assertFalse(QueryAnalyzer().analyze(query)['direct_fact_lookup'])


if __name__ == '__main__':
    unittest.main()
