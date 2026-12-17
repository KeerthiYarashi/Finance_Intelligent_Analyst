"""Adversarial admission cases; no database or model calls."""
import copy
import json
import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from orchestration.company_memory import CompanyMemory
from orchestration.validator import EvidenceValidator
from orchestration.financial_facts import facts, quantities, same_quantity


class FinancialMemoryAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.source = {'chunk_id': 'chunk_1', 'document_id': 'acme_fy26_q3_report',
                       'workspace_id': 'ws', 'company_id': 'acme', 'page_start': 2,
                       'content': 'FY26 Q3 revenue was $10 billion. Net income was $2 billion.',
                       'evidence_ids': ['ev_1'], 'metadata': {}}
        self.db = MagicMock()
        self.db.get_chunks_by_evidence_ids.return_value = [copy.deepcopy(self.source)]
        self.db.get_connection.return_value.cursor.return_value.fetchone.return_value = {'memory_id': 'm1'}
        self.memory = CompanyMemory(self.db)
        self.result = {'answer': 'FY26 Q3 revenue was $10 billion. [SOURCE 1]',
                       'validation': {'status': 'PASS'}, 'sources': [copy.deepcopy(self.source)],
                       'abstained': False, 'analysis': {}}
        self.query = 'What was revenue in FY26 Q3?'

    def check(self):
        return self.memory.check_admission('ws', 'acme', self.query, self.result)

    def test_good_fact_admitted_with_structured_value_and_receipt(self):
        self.assertTrue(self.memory.admit('ws', 'acme', self.query, self.result))
        args = self.db.get_connection.return_value.cursor.return_value.execute.call_args.args[1]
        self.assertEqual(args[4:6], ('revenue', 'FY26Q3'))
        self.assertEqual(args[8], '$10 billion')
        self.assertEqual(args[10:13], (10_000_000_000.0, 'amount', 'USD'))
        self.assertEqual(json.loads(args[6]), ['ev_1'])
        self.assertEqual(len(json.loads(args[13])[0]), 64)
        self.assertEqual(json.loads(args[14])['admission_policy'], 'explicit_financial_facts_v1')

    def test_pass_is_required_even_when_caller_bypasses_workflow(self):
        for status in (None, 'FAIL', 'UNCERTAIN', 'NOT_APPLICABLE'):
            with self.subTest(status=status):
                self.result['validation'] = {'status': status}
                self.assertFalse(self.check()['accepted'])
        self.db.get_connection.assert_not_called()

    def test_flags_override_pass(self):
        for flag in ({'error': True}, {'abstained': True}, {'abstention': {'abstained': True}}):
            with self.subTest(flag=flag):
                result = {**self.result, **flag}
                self.assertFalse(self.memory.admit('ws', 'acme', self.query, result))
        self.db.get_connection.assert_not_called()

    def test_wrong_value_not_grounded_by_other_metric(self):
        self.result['answer'] = 'FY26 Q3 revenue was $2 billion.'
        self.assertEqual(self.check()['reason'], 'NO_CURRENT_MATCHING_FACT')

    def test_wrong_period_not_grounded_by_document_name(self):
        self.db.get_chunks_by_evidence_ids.return_value[0]['content'] = 'FY26 Q2 revenue was $10 billion.'
        self.result['sources'][0]['content'] = 'FY26 Q2 revenue was $10 billion.'
        self.assertFalse(self.check()['accepted'])

    def test_answer_period_must_match_question(self):
        self.result['answer'] = 'FY26 Q4 revenue was $10 billion.'
        self.assertFalse(self.check()['accepted'])

    def test_wrong_scale_rejected(self):
        self.result['answer'] = 'FY26 Q3 revenue was $10 million.'
        self.assertFalse(self.check()['accepted'])

    def test_equivalent_scale_conversion_accepted(self):
        self.result['answer'] = 'FY26 Q3 revenue was $10,000 million.'
        self.assertTrue(self.check()['accepted'])

    def test_currency_mismatch_rejected(self):
        self.result['answer'] = 'FY26 Q3 revenue was EUR 10 billion.'
        self.assertFalse(self.check()['accepted'])

    def test_stale_supplied_content_rejected(self):
        self.db.get_chunks_by_evidence_ids.return_value[0]['content'] = 'FY26 Q3 revenue was $11 billion.'
        self.assertFalse(self.check()['accepted'])

    def test_foreign_scope_rejected(self):
        for field in ('workspace_id', 'company_id'):
            with self.subTest(field=field):
                self.db.get_chunks_by_evidence_ids.return_value = [{**self.source, field: 'other'}]
                self.assertFalse(self.check()['accepted'])

    def test_missing_or_fabricated_evidence_rejected(self):
        self.result['sources'][0]['evidence_ids'] = ['ev_fake']
        self.assertFalse(self.check()['accepted'])
        self.result['sources'] = []
        self.assertFalse(self.check()['accepted'])

    def test_requested_file_scope_enforced(self):
        self.result['analysis'] = {'document_ids': ['other_document']}
        self.assertFalse(self.check()['accepted'])

    def test_additional_unverified_quantity_rejected(self):
        self.result['answer'] += ' Growth was 99%.'
        self.assertFalse(self.check()['accepted'])

    def test_ambiguous_comparisons_not_stored_as_single_fact(self):
        self.query = 'Compare revenue in FY26 Q3 and FY26 Q4'
        self.assertFalse(self.check()['accepted'])

    def test_generic_answer_text_not_promoted_to_fact(self):
        self.result['answer'] = '$10 billion'
        self.assertFalse(self.check()['accepted'])

    def test_derived_fact_not_admitted_as_reported_level(self):
        self.result['calculation'] = {'status': 'SUCCESS'}
        self.assertEqual(self.check()['reason'], 'DERIVED_FACT_NOT_SUPPORTED')

    def test_unresolved_table_columns_are_not_guessed(self):
        content = '| Metric | FY26 Q2 | FY26 Q3 |\n| Revenue | $8 billion | $10 billion |'
        self.result['sources'][0]['content'] = content
        self.db.get_chunks_by_evidence_ids.return_value[0]['content'] = content
        self.assertFalse(self.check()['accepted'])

    def test_closed_database_fails_without_write(self):
        self.db.get_chunks_by_evidence_ids.side_effect = RuntimeError('offline')
        with self.assertLogs('orchestration.company_memory', level='WARNING'):
            self.assertFalse(self.check()['accepted'])
        self.db.get_connection.assert_not_called()

    def test_conflict_does_not_overwrite(self):
        cursor = self.db.get_connection.return_value.cursor.return_value
        cursor.fetchone.return_value = None
        self.assertFalse(self.memory.admit('ws', 'acme', self.query, self.result))
        self.assertIn('DO NOTHING', cursor.execute.call_args.args[0])

    def test_quarter_parser_keeps_requested_quarter(self):
        for question in ('FY26 Q3', 'Q3 FY26', 'FY2026_Q3'):
            self.assertEqual(self.memory._extract_periods(question), ['FY26Q3'])

    def test_legacy_calendar_year_lookup_still_available(self):
        self.assertEqual(self.memory._extract_periods('Revenue in 2025'), ['2025'])

    def test_growth_not_stored_as_revenue_level(self):
        self.query = 'What was revenue growth in FY26 Q3?'
        self.assertEqual(self.check()['reason'], 'MEASUREMENT_BASIS_NOT_SUPPORTED')

    def test_malformed_source_ids_are_rejected(self):
        for value in ('null', '123', '{}', 'not-json'):
            with self.subTest(value=value):
                self.result['sources'][0]['evidence_ids'] = value
                self.assertFalse(self.check()['accepted'])

    def test_percent_and_percentage_points_differ(self):
        self.assertFalse(same_quantity(quantities('2%')[0], quantities('2 percentage points')[0]))
        self.assertTrue(same_quantity(quantities('200 bps')[0], quantities('2 percentage points')[0]))

    def test_accounting_negative_does_not_become_positive(self):
        self.assertFalse(same_quantity(quantities('($10 million)')[0], quantities('$10 million')[0]))

    def test_eps_can_be_verified(self):
        self.query = 'What was earnings per share in FY26 Q3?'
        content = 'FY26 Q3 earnings per share were $3.25.'
        self.result['answer'] = content
        self.result['sources'][0]['content'] = content
        self.db.get_chunks_by_evidence_ids.return_value[0]['content'] = content
        self.assertTrue(self.check()['accepted'])


class FinancialClaimValidationTests(unittest.TestCase):
    def validate(self, answer, content, question='What was revenue in FY26 Q3?'):
        src = {'content': content, 'document_id': 'acme_fy26_q3_report', 'evidence_ids': ['ev_1']}
        return EvidenceValidator().validate(question, answer, content, [src],
                                            analysis={'query_type': 'NUMERICAL'})

    def test_checks_later_percentages(self):
        result = self.validate('Revenue was $10 billion and growth was 99%.',
                               'FY26 Q3 revenue was $10 billion and growth was 5%.')
        self.assertEqual(result['status'], 'FAIL')

    def test_rejects_metric_swap_even_when_both_numbers_present(self):
        result = self.validate('FY26 Q3 revenue was $2 billion.',
                               'FY26 Q3 revenue was $10 billion. Net income was $2 billion.')
        self.assertEqual(result['fact_validation']['status'], 'FAIL')

    def test_rejects_unit_mismatch(self):
        self.assertEqual(self.validate('Revenue was $10 million.',
                                      'FY26 Q3 revenue was $10 billion.')['status'], 'FAIL')

    def test_normalized_equivalent_units_pass(self):
        self.assertEqual(self.validate('Revenue was $10,000 million.',
                                      'FY26 Q3 revenue was $10 billion.')['status'], 'PASS')

    def test_invalid_source_number_fails(self):
        self.assertEqual(self.validate('Revenue was $10 billion [SOURCE 5].',
                                      'FY26 Q3 revenue was $10 billion.')['status'], 'FAIL')

    def test_period_tokens_do_not_count_as_amounts(self):
        self.assertEqual(quantities('FY26 Q3 [SOURCE 1]'), [])

    def table_sources(self):
        return [
            {'document_id': 'acme_fy26_q3', 'content': 'FY26 Q3 operating income was $38.0 billion.', 'evidence_ids': ['e1']},
            {'document_id': 'acme_fy26_q3', 'evidence_ids': ['e2'], 'content':
             '| ($ in millions, except per share amounts) | Revenue | Operating Income | Diluted Earnings per Share |\n'
             '| --- | --- | --- | --- |\n'
             '| 2024 As Reported (GAAP) | $65,585 | $30,552 | $3.30 |\n'
             '| 2025 As Reported (GAAP) | $77,673 | $37,961 | $3.72 |'}]

    def test_shared_table_units_and_reported_rounding(self):
        sources = self.table_sources()
        result = EvidenceValidator().validate('What was operating income in FY26 Q3?',
            'FY26 Q3 operating income was $38.0 billion (or $37,961 million).',
            '\n'.join(s['content'] for s in sources), sources, analysis={'query_type': 'NUMERICAL'})
        self.assertEqual(result['status'], 'PASS', result)

    def test_wrong_metric_table_column_still_rejected(self):
        sources = self.table_sources()
        result = EvidenceValidator().validate('What was operating income in FY26 Q3?',
            'FY26 Q3 operating income was $77,673 million.',
            '\n'.join(s['content'] for s in sources), sources, analysis={'query_type': 'NUMERICAL'})
        self.assertEqual(result['status'], 'FAIL')

    def test_prior_year_value_cannot_match_current_rounded_narrative(self):
        sources = self.table_sources()
        result = EvidenceValidator().validate('What was operating income in FY26 Q3?',
            'FY26 Q3 operating income was $30,552 million.',
            '\n'.join(s['content'] for s in sources), sources, analysis={'query_type': 'NUMERICAL'})
        self.assertEqual(result['status'], 'FAIL')

    def test_inline_table_unit_annotation(self):
        value = quantities('**$37,961** (in millions)')[0]
        self.assertEqual(value['value'], '37961000000')

    def test_per_share_column_excluded_from_million_multiplier(self):
        from orchestration.financial_facts import table_quantities
        values = table_quantities(self.table_sources()[1])
        eps = [item['quantity'] for item in values if item['metric'] == 'earnings per share']
        self.assertEqual({q['value'] for q in eps}, {'3.30', '3.72'})
        self.assertEqual({q['unit'] for q in eps}, {'per_share'})


if __name__ == '__main__':
    unittest.main()
