import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'finance-rag'))
from orchestration.direct_fact_answer import direct_fact_answer


class DirectFactTests(unittest.TestCase):
    question = 'What was net income in FY27 Q2?'
    analysis = {'direct_fact_lookup': True, 'fiscal_periods': ['FY27Q2']}

    def source(self, text, doc='co_fy27_q2_earnings'):
        return {'document_id': doc, 'content': text}

    def test_single_reported_value_has_source_citation(self):
        self.assertEqual(direct_fact_answer(self.question, self.analysis,
            [self.source('Net income on a GAAP basis was $9.2 billion.')]),
            'FY27Q2 net income: $9.2 billion [SOURCE 1].')

    def test_conflicting_values_fall_back(self):
        self.assertIsNone(direct_fact_answer(self.question, self.analysis,
            [self.source('Net income was $9.2 billion.'), self.source('Net income was $8.1 billion.')]))

    def test_wrong_period_falls_back(self):
        self.assertIsNone(direct_fact_answer(self.question, self.analysis,
            [self.source('Net income was $9.2 billion.', 'co_fy27_q1_earnings')]))

    def test_annual_prose_in_quarter_document_is_not_quarterly(self):
        self.assertIsNone(direct_fact_answer(self.question, self.analysis,
            [self.source('Full-year net income was $9.2 billion.')]))

    def test_basis_specific_request_falls_back(self):
        self.assertIsNone(direct_fact_answer('What was non-GAAP net income in FY27Q2?', self.analysis,
            [self.source('Net income was $9.2 billion.')]))
        self.assertIsNone(direct_fact_answer(self.question, self.analysis,
            [self.source('Net income on a non-GAAP basis was $9.2 billion.')]))

    def test_table_and_arithmetic_are_not_guessed(self):
        self.assertIsNone(direct_fact_answer(self.question, self.analysis,
            [self.source('| Net income | $9.2 billion | $8.1 billion |')]))
        self.assertIsNone(direct_fact_answer(self.question, {},
            [self.source('Net income was $9.2 billion.')]))

    def test_explicit_other_company_cannot_use_active_company_fact(self):
        sources=[self.source('Net income was $9.2 billion.')]
        self.assertIsNone(direct_fact_answer("What was OtherCo's net income in FY27Q2?",self.analysis,sources,'acme'))
        self.assertIsNotNone(direct_fact_answer("What was Acme's net income in FY27Q2?",self.analysis,sources,'acme'))

    def test_latest_period_fact_intent_does_not_require_digits(self):
        from orchestration.query_analyzer import QueryAnalyzer
        self.assertTrue(QueryAnalyzer().analyze('What was net income in the most recent quarter?')['direct_fact_lookup'])


if __name__ == '__main__': unittest.main()
