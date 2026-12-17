import unittest
from evaluation.research.document_recall import document_metrics

class DocumentRecallTests(unittest.TestCase):
    def test_one_of_four_is_quarter_recall(self):
        ref={'gold_evidence':{'strict_primary_files':[f'PressReleaseFY26Q{q}.pdf' for q in range(1,5)]}}
        trace={'retrieved_candidates':[{'document_id':'msft_fy26_q1_earnings'}]*10}
        self.assertEqual(document_metrics(ref,trace)['Recall@10'],.25)
        self.assertEqual(document_metrics(ref,trace)['MRR'],1)

    def test_slide_does_not_count_as_primary_press_release(self):
        ref={'gold_evidence':{'strict_primary_files':['PressReleaseFY26Q4.pdf']}}
        trace={'retrieved_candidates':[{'document_id':'msft_fy26_q4_investor'}]}
        self.assertEqual(document_metrics(ref,trace)['Recall@10'],0)

    def test_all_four_canonical_aliases_are_covered(self):
        ref={'gold_evidence':{'strict_primary_files':[f'PressReleaseFY26Q{q}.pdf' for q in range(1,5)]}}
        trace={'retrieved_candidates':[{'source_file':f'FY26_Q{q}_PressRelease.pdf'} for q in range(1,5)]}
        self.assertEqual(document_metrics(ref,trace)['Recall@5'],1)
        self.assertIsNone(document_metrics(ref,{}))

if __name__=='__main__':unittest.main()
