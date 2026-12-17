import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from graph.graph_retriever import GraphRetriever

class TestGraphRetriever(unittest.TestCase):
    def setUp(self):
        self.mock_neo4j = MagicMock()
        self.retriever = GraphRetriever(self.mock_neo4j)
        self.mock_neo4j.is_available.return_value = True

    def test_neo4j_unavailable(self):
        self.mock_neo4j.is_available.return_value = False
        res = self.retriever.retrieve("ws", "co", "query", {}, 10)
        self.assertEqual(res, [])
        self.mock_neo4j.execute_query.assert_not_called()

    def test_metric_only_query(self):
        self.mock_neo4j.execute_query.return_value = [{"evidence_id": "ev1", "metric": "revenue"}]
        res = self.retriever.retrieve("ws", "co", "What was the revenue?", {}, 10)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["evidence_id"], "ev1")
        # Ensure correct cypher template was used
        self.assertIn("f.metric IN $metrics", self.mock_neo4j.execute_query.call_args[0][0])
        self.assertIn("revenue", self.mock_neo4j.execute_query.call_args[0][1]["metrics"])

    def test_period_only_query(self):
        self.mock_neo4j.execute_query.return_value = [{"evidence_id": "ev2", "period": "FY25"}]
        res = self.retriever.retrieve("ws", "co", "What happened in FY25?", {}, 10)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["evidence_id"], "ev2")
        self.assertIn("f.period IN $periods", self.mock_neo4j.execute_query.call_args[0][0])
        self.assertIn("FY25", self.mock_neo4j.execute_query.call_args[0][1]["periods"])

    def test_metric_and_period_query(self):
        self.mock_neo4j.execute_query.return_value = [{"evidence_id": "ev3", "metric": "profit", "period": "FY26"}]
        res = self.retriever.retrieve("ws", "co", "What was profit in FY26?", {}, 10)
        self.assertEqual(len(res), 1)
        self.assertIn("f.metric IN $metrics AND f.period IN $periods", self.mock_neo4j.execute_query.call_args[0][0])

    def test_multi_period_query(self):
        self.mock_neo4j.execute_query.return_value = []
        # The range expander adds FY25 to [FY24, FY26]
        self.retriever.retrieve("ws", "co", "Compare revenue from FY24 to FY26", {}, 10)
        periods = self.mock_neo4j.execute_query.call_args[0][1]["periods"]
        self.assertListEqual(sorted(periods), sorted(["FY24", "FY25", "FY26"]))

    def test_unsupported_query(self):
        res = self.retriever.retrieve("ws", "co", "Who is the CEO?", {}, 10)
        self.assertEqual(res, [])
        self.mock_neo4j.execute_query.assert_not_called()

    def test_canonical_quarter_matches_preserved_legacy_graph_periods(self):
        self.mock_neo4j.execute_query.return_value = []
        self.retriever.retrieve('ws', 'co', 'What was revenue in FY26 Q1?', {}, 10)
        periods = self.mock_neo4j.execute_query.call_args[0][1]['periods']
        for equivalent in ('FY26Q1', 'Q1 FY26', 'FY26_Q1', 'fy26_q1', 'FY2026 Q1'):
            self.assertIn(equivalent, periods)
        self.assertNotIn('FY26', periods)
        self.assertNotIn('Q2 FY26', periods)

if __name__ == '__main__':
    unittest.main()
