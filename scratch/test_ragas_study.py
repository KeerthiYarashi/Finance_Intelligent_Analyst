"""Aggregation must retain missing/undefined scores instead of inventing zeroes."""
import json
from pathlib import Path
import tempfile
import unittest
from scratch.run_ragas_study import aggregate, ARMS, ROOT


class RagasStudyTests(unittest.TestCase):
    def test_missing_and_undefined_scores_do_not_become_successes(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as folder:
            root=Path(folder)
            rows=[dict(id='Q01',system=ARMS[0],metric='faithfulness',score=0.8,status='scored'),
                  dict(id='Q02',system=ARMS[0],metric='faithfulness',score=None,status='undefined')]
            for i,row in enumerate(rows):
                (root/f'Q{i}.json').write_text(json.dumps(row))
            result=aggregate(root,[dict(id='Q01',answerable=True),dict(id='Q02',answerable=True)],{})
            metric=result['systems'][0]['metrics']['faithfulness']
            self.assertEqual(metric['scored'],1)
            self.assertEqual(metric['undefined'],1)
            self.assertEqual(metric['mean'],0.8)
            self.assertIsNone(metric['matched_mean'])
            self.assertIsNone(result['systems'][1]['metrics']['faithfulness']['mean'])

    def test_matched_mean_uses_same_questions_across_all_arms(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as folder:
            root=Path(folder)
            for i,arm in enumerate(ARMS):
                row=dict(id='Q01',system=arm,metric='context_recall',score=i/2,status='scored')
                (root/f'Q{i}.json').write_text(json.dumps(row))
            result=aggregate(root,[dict(id='Q01',answerable=True),dict(id='Q02',answerable=False)],{})
            for system in result['systems']:
                metric=system['metrics']['context_recall']
                self.assertEqual(metric['expected'],1)
                self.assertEqual(metric['matched_questions'],1)


if __name__=='__main__':
    unittest.main()
