"""Behavior checks for production memory reuse and exact grounded calculation."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'finance-rag')]
from orchestration.company_memory import CompanyMemory
from orchestration.financial_facts import source_hash,FACT_POLICY_VERSION
from orchestration.calculator import PythonCalculator
from orchestration.validator import EvidenceValidator
from orchestration.abstention import AbstentionPolicy
from verification.financial_calculation import calculate_with_sources,computed_answer_matches


class MemoryReuseTests(unittest.TestCase):
    def setUp(self):
        self.source=dict(chunk_id='c',document_id='acme_fy26_q3',workspace_id='w',company_id='co',
                         evidence_ids=['ev_a'],content='FY26 Q3 revenue was $10 billion.')
        self.db=MagicMock();self.db.get_chunks_by_evidence_ids.return_value=[copy.deepcopy(self.source)]
        self.row=dict(memory_id='m',memory_type='PERIOD_VALUE',metric='revenue',period='FY26Q3',
            value='$10 billion',source_evidence_ids=['ev_a'],source_document_ids=['acme_fy26_q3'],
            source_hashes=[source_hash(self.source)],metadata={'admission_policy':FACT_POLICY_VERSION})
        self.db.get_connection.return_value.cursor.return_value.fetchall.return_value=[self.row]
        self.memory=CompanyMemory(self.db)

    def read(self):return self.memory.get_relevant_memory('w','co','Revenue FY26 Q3')

    def test_current_memory_is_available_with_receipt(self):
        result=self.read();self.assertTrue(result['hit'])
        self.assertTrue(result['records'][0]['reuse_verification']['accepted'])

    def test_financial_source_revision_blocks_stored_record(self):
        self.db.get_chunks_by_evidence_ids.return_value[0]['content']='FY26 Q3 revenue was $11 billion.'
        result=self.read();self.assertFalse(result['hit'])
        self.assertEqual(result['reuse_diagnostics']['rejected'][0]['reason'],'SOURCE_CHANGED_OR_REMOVED')

    def test_source_deletion_blocks_stored_record(self):
        self.db.get_chunks_by_evidence_ids.return_value=[]
        self.assertFalse(self.read()['hit'])

    def test_tampered_value_cannot_reuse_valid_source_hash(self):
        self.row['value']='$12 billion'
        self.assertFalse(self.read()['hit'])

    def test_foreign_company_is_not_reused(self):
        self.db.get_chunks_by_evidence_ids.return_value[0]['company_id']='foreign'
        self.assertFalse(self.read()['hit'])

    def test_legacy_record_fails_closed(self):
        self.row.pop('source_hashes')
        self.assertFalse(self.read()['hit'])

    def test_unavailable_evidence_falls_back_without_deletion(self):
        self.db.get_chunks_by_evidence_ids.side_effect=RuntimeError('offline')
        with self.assertLogs('orchestration.company_memory',level='WARNING'):
            self.assertFalse(self.read()['hit'])
        sql=self.db.get_connection.return_value.cursor.return_value.execute.call_args.args[0]
        self.assertNotIn('DELETE',sql)
        self.assertNotIn('UPDATE',sql)


class GroundedCalculationTests(unittest.TestCase):
    def setUp(self):
        self.source=dict(chunk_id='s',document_id='acme_fy26_q2',evidence_ids=['ev_a'],
            content='| Metric | FY26 Q1 | FY26 Q2 |\n| --- | --- | --- |\n| Revenue | $8 billion | $10 billion |')
        self.plan=dict(operation='percentage_change',inputs={
            'old':dict(value_str='$9 billion',evidence_id='ev_a',metric='revenue',period='FY26Q1'),
            'new':dict(value_str='$11 billion',evidence_id='ev_a',metric='revenue',period='FY26Q2')})
        self.question='What was the revenue growth from FY26 Q1 to FY26 Q2?'

    def calculate(self):return calculate_with_sources(PythonCalculator(),self.plan,[self.source],self.question)

    def test_repair_wrong_operands_and_compute_exact_change(self):
        result=self.calculate();self.assertEqual(result['status'],'SUCCESS')
        self.assertEqual(result['result'],25)
        self.assertEqual(result['source_binding']['operands'][0]['bound_value'],'$8 billion')

    def test_conflicting_values_fail_closed(self):
        self.source['content']+='\nFY26 Q2 revenue was $12 billion.'
        self.assertEqual(self.calculate()['status'],'INSUFFICIENT_INPUTS')

    def test_wrong_period_cannot_bind_even_with_right_number(self):
        self.plan['inputs']['new']['period']='FY26Q3'
        self.assertEqual(self.calculate()['status'],'INSUFFICIENT_INPUTS')

    def test_fabricated_evidence_cannot_bind(self):
        self.plan['inputs']['new']['evidence_id']='ev_fake'
        self.assertEqual(self.calculate()['status'],'INSUFFICIENT_INPUTS')

    def test_unknown_year_column_is_not_guessed(self):
        self.source['content']=self.source['content'].replace('FY26 Q1','2024').replace('FY26 Q2','2025')
        self.assertEqual(self.calculate()['status'],'INSUFFICIENT_INPUTS')

    def test_published_source_cells_run_through_shared_workflow(self):
        from orchestration.workflow import FinanceWorkflow
        from types import SimpleNamespace
        html=(ROOT/'eval_artifacts/raw/published_failure_verification/input/general_mills_2020_release.html').read_text(encoding='utf-8')
        source=dict(chunk_id='published',document_id='general_mills_fy20',evidence_ids=['ev_a'],
            content=html,metadata={'currency':'USD','period':'FY20','source_url':'https://investors.generalmills.com/'})
        plan=dict(operation='absolute_difference',inputs={
            'old':dict(value_str='$461 million',evidence_id='ev_a',metric='capital expenditures',period='FY20'),
            'new':dict(value_str='$3700 million',evidence_id='ev_a',metric='operating cash flow',period='FY20')})
        services=SimpleNamespace(llm_gateway=MagicMock(),calculator=PythonCalculator())
        services.llm_gateway.extract_calculation_plan.return_value=plan
        workflow=FinanceWorkflow(services)
        state={'analysis':{'query_type':'NUMERICAL'},'context':html,'sources':[source],
               'rewritten_query':'What was free cash flow in FY20?',
               'effective_query':'What was free cash flow in FY20?','streaming':False}
        result=workflow.calculate(state)['calculation']
        self.assertEqual(result['status'],'SUCCESS',result)
        self.assertEqual(result['exact_result'],'3215400000.0')
        self.assertEqual(result['source_binding']['status'],'PASS')

    def test_ratio_answer_requires_explicit_ratio_and_precision(self):
        calculation=dict(exact_result='1.25',unit='ratio')
        self.assertTrue(computed_answer_matches(calculation,'The ratio was 1.25.'))
        self.assertFalse(computed_answer_matches(calculation,'Revenue was $1.25 billion.'))
        self.assertFalse(computed_answer_matches(calculation,'The ratio was 1.28.'))

    def test_two_percent_tolerance_cannot_mask_bad_calculation(self):
        calc=dict(exact_result='3215400000',result=3215400000,unit='absolute',currency='USD')
        self.assertTrue(computed_answer_matches(calc,'Free cash flow was $3,215.4 million.'))
        self.assertTrue(computed_answer_matches(calc,'Free cash flow was $3,215 million.'))
        self.assertFalse(computed_answer_matches(calc,'Free cash flow was $3,239 million.'))
        calc['status']='SUCCESS';calc['operation']='absolute_difference'
        calc['normalized_inputs']={'old':460800000,'new':3676200000}
        calc['source_binding']={'status':'PASS'};calc['evidence_ids']=['ev_a']
        result=EvidenceValidator().validate('What was free cash flow?',
            'Free cash flow was $3,239 million.','Operating cash flow was $3,676.2 million.',
            [dict(content='Operating cash flow was $3,676.2 million.',evidence_ids=['ev_a'])],
            calculation_result=calc,analysis={'query_type':'NUMERICAL'})
        self.assertEqual(result['status'],'FAIL')

    def test_long_refusal_gets_abstention_flag(self):
        answer='Based on the provided context, there is **insufficient evidence** to determine the answer.\n\n'+('Detailed explanation. '*30)
        self.assertTrue(AbstentionPolicy().evaluate(2,{'status':'PASS'},original_answer=answer)['abstained'])

    def test_supported_answer_with_optional_missing_detail_is_not_bare_refusal(self):
        answer='Revenue was $10 billion.\n\nThe optional forecast was not provided.'
        self.assertFalse(AbstentionPolicy().evaluate(2,{'status':'PASS'},original_answer=answer)['abstained'])


if __name__=='__main__':unittest.main()
