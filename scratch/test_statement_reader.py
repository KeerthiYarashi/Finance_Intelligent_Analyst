import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'finance-rag'))
from verification.statement_reader import read_statement,verify_statement


class StatementReaderTests(unittest.TestCase):
    def fixture(self):
        table={'chunk_id':'t','document_id':'acme_fy28_q4_earnings','page_start':4,'evidence_ids':['ev_t'],
          'content':'| Metric | Three Months Ended June 30, | Three Months Ended June 30, | Twelve Months Ended June 30, | Twelve Months Ended June 30, |\n|---|---|---|---|---|\n| | 2028 | 2027 | 2028 | 2027 |\n| Product | $10 | $8 | $30 | $24 |\n| Total revenue | 200 | 160 | 750 | 600 |\n| Operating income | 60 | 40 | 210 | 180 |'}
        caption={'chunk_id':'u','document_id':table['document_id'],'page_start':3,'evidence_ids':['ev_u'],
                 'content':'# INCOME STATEMENTS\n(In millions, except per share amounts)'}
        return [table,caption]

    def test_annual_column_not_quarter_column(self):
        pool=self.fixture();a={'direct_fact_lookup':True,'fiscal_periods':['FY28']};q='What was full-year FY28 revenue?'
        r=read_statement(pool,q,a)
        self.assertIn('$750 million',r['answer'])
        self.assertEqual(verify_statement(r['answer'],r['receipt'],r['sources'],q,a)['status'],'PASS')

    def test_revenue_growth_binds_quarter_cells_and_formula(self):
        q = 'Calculate revenue growth from FY27 Q4 to FY28 Q4. Show source values and formula.'
        a = {'fiscal_periods': ['FY27Q4', 'FY28Q4'], 'target_metrics': ['revenue']}
        r = read_statement(self.fixture(), q, a)
        self.assertIn('25.00%', r['answer'])
        self.assertIn('(200 - 160) / 160', r['answer'])
        self.assertNotIn('$750', r['answer'])
        self.assertEqual(verify_statement(r['answer'], r['receipt'], r['sources'], q, a)['status'], 'PASS')
        self.assertEqual(verify_statement(r['answer'].replace('25.00%', '26.00%'), r['receipt'], r['sources'], q, a)['status'], 'FAIL')

    def test_growth_preserves_reverse_direction(self):
        r = read_statement(self.fixture(), 'Revenue growth from FY28Q4 to FY27Q4',
                           {'fiscal_periods': ['FY27Q4', 'FY28Q4']})
        self.assertIn('-20.00%', r['answer'])
        self.assertIn('(160 - 200) / 200', r['answer'])

    def test_growth_rejects_missing_or_zero_operand_and_special_basis(self):
        q = 'Revenue growth from FY27Q4 to FY28Q4'
        a = {'fiscal_periods': ['FY27Q4', 'FY28Q4']}
        pool = self.fixture()
        self.assertIsNone(read_statement(pool[:1], q, a))
        pool[0]['content'] = pool[0]['content'].replace('| 200 | 160 |', '| 200 | 0 |')
        self.assertIsNone(read_statement(pool, q, a))
        self.assertIsNone(read_statement(self.fixture(), 'Cloud ' + q, a))
        self.assertIsNone(read_statement(self.fixture(), 'Annualized ' + q, a))
        self.assertIsNone(read_statement(self.fixture(), q + ' and net income growth', a))

    def test_mixed_year_and_full_date_headers_preserve_quarter_columns(self):
        pool = self.fixture()
        pool[0]['content'] = pool[0]['content'].replace('2027', 'June 30, 2027')
        r = read_statement(pool, 'What was operating margin in FY28Q4?', {'fiscal_periods': ['FY28Q4']})
        self.assertIsNotNone(r)
        self.assertEqual(r['receipt']['rows'][0]['revenue']['value'], '200')
        self.assertEqual(verify_statement(r['answer'], r['receipt'], r['sources'],
                          'What was operating margin in FY28Q4?', {'fiscal_periods': ['FY28Q4']})['status'], 'PASS')

    def test_general_comparison_cites_native_filings_and_excludes_annual_columns(self):
        newer = self.fixture()
        newer[0]['content'] += '\n| Net income | 40 | 30 | 150 | 120 |'
        older = copy.deepcopy(newer)
        for source in older:
            source['document_id'] = 'acme_fy27_q4_earnings'
            source['chunk_id'] += '_old'
            source['evidence_ids'] = [ev + '_old' for ev in source['evidence_ids']]
        older[0]['content'] = older[0]['content'].replace('2027', '2026').replace('2028', '2027')
        older[0]['content'] = older[0]['content'].replace('| 200 | 160 |', '| 160 | 130 |')
        older[0]['content'] = older[0]['content'].replace('| 60 | 40 |', '| 40 | 35 |')
        older[0]['content'] = older[0]['content'].replace('| Net income | 40 | 30 |', '| Net income | 30 | 20 |')
        question = 'Compare the FY28 Q4 and FY27 Q4 filings'
        analysis = {'requires_multi_document': True, 'target_metrics': [], 'fiscal_periods': ['FY28 Q4', 'FY27 Q4']}
        result = read_statement(newer + older, question, analysis)
        self.assertIsNotNone(result)
        self.assertEqual({s['document_id'] for s in result['sources']}, {'acme_fy27_q4_earnings', 'acme_fy28_q4_earnings'})
        self.assertIn('$160 million | $200 million', result['answer'])
        self.assertNotIn('$750', result['answer'])
        self.assertNotIn('FY26Q4', result['answer'])
        self.assertEqual(verify_statement(result['answer'], result['receipt'], result['sources'], question, analysis)['status'], 'PASS')
        self.assertEqual(verify_statement(result['answer'].replace('$200', '$201'), result['receipt'], result['sources'], question, analysis)['status'], 'FAIL')

    def test_margin_uses_exact_current_quarter_operands(self):
        r=read_statement(self.fixture(),'What was operating margin in FY28Q4?',{'fiscal_periods':['FY28Q4']})
        self.assertIn('30.00%',r['answer'])
        self.assertEqual(r['receipt']['rows'][0]['revenue']['value'],'200')

    def test_missing_scale_and_wrong_document_fail_closed(self):
        pool=self.fixture();a={'fiscal_periods':['FY28Q4']};q='Operating margin FY28Q4'
        self.assertIsNone(read_statement(pool[:1],q,a))
        pool[1]['document_id']='other_fy28_q4'
        self.assertIsNone(read_statement(pool,q,a))

    def test_conflicting_table_is_not_cherry_picked(self):
        pool=self.fixture();other=copy.deepcopy(pool[0]);other['chunk_id']='other';other['content']=other['content'].replace('| 200 |','| 201 |')
        self.assertIsNone(read_statement(pool+[other],'Operating margin FY28Q4',{'fiscal_periods':['FY28Q4']}))

    def test_source_and_answer_tampering_are_rejected(self):
        q='Operating margin FY28Q4';a={'fiscal_periods':['FY28Q4']};r=read_statement(self.fixture(),q,a)
        self.assertEqual(verify_statement(r['answer'].replace('30.00','31.00'),r['receipt'],r['sources'],q,a)['status'],'FAIL')
        changed=copy.deepcopy(r['sources']);changed[0]['content']+='\nSource revision'
        self.assertEqual(verify_statement(r['answer'],r['receipt'],changed,q,a)['status'],'FAIL')

    def test_missing_one_requested_quarter_does_not_return_partial_success(self):
        self.assertIsNone(read_statement(self.fixture(),'Operating margin in each quarter',{'fiscal_periods':['FY28Q3','FY28Q4']}))

    def test_comparison_reads_gaap_net_income_for_each_period(self):
        pool=self.fixture();pool[0]['content']+='\n| Net income | 40 | 30 | 150 | 120 |'
        other=copy.deepcopy(pool)
        for s in other:
            s['document_id']='acme_fy28_q3_earnings';s['chunk_id']+='q3';s['evidence_ids']=[s['evidence_ids'][0]+'q3']
        other[0]['content']=other[0]['content'].replace('| Net income | 40 |','| Net income | 35 |')
        result=read_statement(pool+other,'Compare net income across FY28Q3 and FY28Q4. Which was highest?',{'fiscal_periods':['FY28Q3','FY28Q4']})
        self.assertIn('Highest reported GAAP net income: FY28Q4',result['answer'])
        self.assertIn('$35 million',result['answer'])

    def test_latest_net_income_uses_explicit_quarter_column(self):
        pool=self.fixture();pool[0]['content']+='\n| Net income | 40 | 30 | 150 | 120 |'
        r=read_statement(pool,'What was net income in the most recent quarter?',{'direct_fact_lookup':True,'fiscal_periods':['FY28Q4']})
        self.assertIn('$40 million',r['answer'])
        self.assertNotIn('$150 million',r['answer'])
        self.assertIsNone(read_statement(pool,'What was total revenue in Europe in FY28Q4?',{'direct_fact_lookup':True,'fiscal_periods':['FY28Q4']}))

    def test_multi_metric_comparison_falls_back_to_llm_pipeline(self):
        pool=self.fixture();pool[0]['content']+='\n| Net income | 40 | 30 | 150 | 120 |'
        other=copy.deepcopy(pool)
        for s in other:
            s['document_id']='acme_fy28_q3_earnings';s['chunk_id']+='q3';s['evidence_ids']=[s['evidence_ids'][0]+'q3']
        q='Compare total revenue, operating income, and net income between FY28Q3 and FY28Q4, and calculate the quarter-over-quarter percentage change for each.'
        self.assertIsNone(read_statement(pool+other,q,{'fiscal_periods':['FY28Q3','FY28Q4']}))

if __name__=='__main__':unittest.main()
