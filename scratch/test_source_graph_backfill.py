import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'finance-rag'))
from graph.source_fact_backfill import extract_source_fact, attach_period_context, backfill


class SourceGraphTests(unittest.TestCase):
    def source(self, content, **kwargs):
        return dict(workspace_id='w',company_id='c',document_id='co_fy26_q1_earnings',
                    evidence_id='e1',content=content,element_type='text',context_period='FY26Q1',
                    period_source_evidence_id='heading1',period_source_quote='Earnings release FY26 Q1',**kwargs)

    def test_direct_quarterly_prose_has_normalized_value_and_exact_receipt(self):
        source=self.source('Revenue was $77.7 billion and increased 18%.')
        rows,reason=extract_source_fact(source)
        self.assertIsNone(reason)
        self.assertEqual(len(rows),1)
        row=rows[0]
        self.assertEqual(row['metric'],'revenue')
        self.assertEqual(row['period'],'FY26Q1')
        self.assertEqual(row['value'],'77700000000.0')
        self.assertEqual(row['quote'],source['content'])
        self.assertEqual(row['evidence_id'],'e1')
        self.assertEqual(row['currency'],'USD')

    def test_operating_income_and_eps(self):
        for text,unit in [('Operating income was $38.0 billion.','amount'),
                          ('Diluted earnings per share was $4.13.','per_share')]:
            rows,_=extract_source_fact(self.source(text))
            self.assertEqual(rows[0]['unit'],unit)

    def test_rejects_ambiguous_or_unsupported_claims(self):
        examples=[
            'Revenue grew 18% to $77.7 billion.',
            'Revenue was $77.7 billion in FY26 Q2.',
            'Revenue was $77.7 billion versus FY25 Q1.',
            'Revenue was $77.7 billion for the full year.',
            'Revenue was $77.7 billion on a non-GAAP basis.',
            'Revenue was $77.7 billion on a non-G\u00c1AP basis.',
            'Revenue was $77.7 billion; adjusted revenue was $80 billion.',
            'We expect revenue of $77.7 billion.',
            'Revenue was $77.7 billion and revenue was $80 billion.',
            'Intelligent Cloud revenue was $34.7 billion.',
            'Revenue in Intelligent Cloud was $34.7 billion.',
            'Revenue was 77.7 billion.',
            '| Revenue | $77.7 billion |',
            'Revenue was $77.7 billion in the previous quarter.',
        ]
        for text in examples:
            with self.subTest(text=text):
                rows,reason=extract_source_fact(self.source(text))
                self.assertEqual(rows,[])
                self.assertIsNotNone(reason)

    def test_annual_document_without_explicit_quarter_is_not_guessed(self):
        source=self.source('Revenue was $77.7 billion.')
        source['document_id']='co_fy26_annual'
        self.assertEqual(extract_source_fact(source)[0],[])

    def test_full_year_heading_overrides_same_page_quarter_identity(self):
        def row(eid,text,kind,top):
            return dict(evidence_id=eid,document_id='co_fy26_q4',content=text,
                        element_type=kind,page=1,source_bbox={'t':top,'b':top-10})
        records=[row('q','Earnings Release FY26 Q4','heading',900),
                 row('qfact','Revenue was $90 billion.','text',800),
                 row('a','Fiscal Year 2026 Results','heading',700),
                 row('afact','Revenue was $331.8 billion.','text',600)]
        result={r['evidence_id']:r for r in attach_period_context(records)}
        self.assertEqual(result['qfact']['context_period'],'FY26Q4')
        self.assertEqual(result['afact']['context_period'],'annual')
        self.assertEqual(result['afact']['period_source_evidence_id'],'a')

    def test_missing_layout_cannot_inherit_document_quarter(self):
        source=self.source('Revenue was $77.7 billion.')
        result=attach_period_context([source])[0]
        self.assertEqual(extract_source_fact(result)[0],[])

    def test_source_identity_controls_idempotence(self):
        source=self.source('Revenue was $77.7 billion.')
        row=extract_source_fact(source)[0][0]
        self.assertEqual(row['id'],extract_source_fact(source)[0][0]['id'])
        source['evidence_id']='e2'
        self.assertNotEqual(row['id'],extract_source_fact(source)[0][0]['id'])

    def test_wrong_source_link_aborts_transaction(self):
        session=MagicMock()
        transaction=MagicMock()
        transaction.run.return_value.single.return_value={'matched_facts':0}
        session.execute_write.side_effect=lambda operation:operation(transaction)
        with self.assertRaises(RuntimeError):
            backfill(session,[{'id':'f1'}])

    def test_duplicates_rejected_before_write(self):
        session=MagicMock()
        with self.assertRaises(ValueError):
            backfill(session,[{'id':'f1'},{'id':'f1'}])
        session.execute_write.assert_not_called()


if __name__=='__main__':
    unittest.main()
