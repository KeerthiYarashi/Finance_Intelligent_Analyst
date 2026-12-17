import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'finance-rag'))
from orchestration.financial_facts import quantities
from orchestration.financial_facts import same_quantity
from orchestration.evidence_selection import ensure_comparison_coverage


class FakeDB:
    def __init__(self,rows):self.rows=rows
    def get_all_chunks(self,*args,**kwargs):return self.rows


class ReliabilityTests(unittest.TestCase):
    def test_parenthesized_percentage_and_decline_agree(self):
        a=quantities('(7)%')[0];b=quantities('Revenue decreased 7%')[0]
        self.assertEqual(a['value'],'-7')
        self.assertEqual(a['unit'],'percent')
        self.assertEqual(a['value'],b['value'])
        self.assertEqual(quantities('Revenue increased 7%')[0]['value'],'7')

    def test_decline_from_two_rates_does_not_flip_both_signs(self):
        self.assertEqual([q['value'] for q in quantities('Growth declined from 7% to 5%')],['7','5'])

    def test_increase_cannot_match_negative_table_percentage(self):
        negative=quantities('(7)%')[0]
        self.assertFalse(same_quantity(negative,quantities('increased 7%')[0]))
        self.assertTrue(same_quantity(negative,quantities('a decrease of 7%')[0]))
        self.assertFalse(same_quantity(quantities('$3.25 per share')[0],quantities('$3.70 per share')[0]))

    def test_single_period_net_income_prose_is_protected(self):
        table={'chunk_id':'t','document_id':'co_fy27_q2_earnings','content':'| Net income | $100 |','page_start':1}
        prose={'chunk_id':'p','document_id':'co_fy27_q2_earnings','content':'Net income on a GAAP basis was $9.2 billion.','page_start':1}
        rows=ensure_comparison_coverage(FakeDB([table,prose]),'w','c',[table],
            'What was net income in FY27 Q2?',{'fiscal_periods':['FY27Q2']})
        self.assertEqual(rows[0]['chunk_id'],'p')
        self.assertIn(table,rows)

if __name__=='__main__':unittest.main()
