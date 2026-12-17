import sys
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'finance-rag'))
from verification.operand_binding import bind_free_cash_flow,verify_proposal


class OperandBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html=(ROOT/'eval_artifacts/raw/published_failure_verification/input/general_mills_2020_release.html').read_bytes().decode('utf-8')
        cls.receipt=bind_free_cash_flow(cls.html,'2020','public-issuer-source','USD')

    def test_published_rounded_operands_are_rejected(self):
        self.assertFalse(verify_proposal(self.receipt,{'cash_from_operations':'3700','capex_magnitude':'461'},'3239')['accepted'])

    def test_exact_operands_and_negative_capex_sign(self):
        self.assertEqual(self.receipt['result'],'3215.4')
        self.assertEqual(self.receipt['cells']['capex_signed_cash_flow']['value'],'-460.8')
        self.assertTrue(verify_proposal(self.receipt,self.receipt['exact_operands'],'3215.4')['accepted'])

    def test_other_year_uses_other_column(self):
        self.assertEqual(bind_free_cash_flow(self.html,'2019','source','USD')['result'],'2269.4')

    def test_unsupported_period_fails_closed(self):
        with self.assertRaises(ValueError):bind_free_cash_flow(self.html,'2021','source','USD')

    def test_duplicate_supporting_table_fails_closed(self):
        with self.assertRaises(ValueError):bind_free_cash_flow(self.html+self.html,'2020','source','USD')

    def test_proposed_unit_and_currency_do_not_pass(self):
        for field in ({'unit':'billion'},{'currency':'EUR'}):
            self.assertFalse(verify_proposal(self.receipt,self.receipt['exact_operands'],'3215.4',**field)['accepted'])

    def test_arithmetic_does_not_copy_reported_answer(self):
        changed=self.html.replace('3,215.4','9,999.9')
        receipt=bind_free_cash_flow(changed,'2020','source','USD')
        self.assertEqual(receipt['result'],'3215.4')
        self.assertEqual(receipt['status'],'SOURCE_CONFLICT')
        self.assertFalse(verify_proposal(receipt,receipt['exact_operands'],'3215.4')['accepted'])

    def test_missing_proposed_operand_fails_closed(self):
        self.assertFalse(verify_proposal(self.receipt,{},'3215.4')['accepted'])


if __name__=='__main__':unittest.main()
