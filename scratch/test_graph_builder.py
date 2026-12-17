import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from graph.graph_builder import GraphBuilder

class TestGraphBuilder(unittest.TestCase):
    def setUp(self):
        self.mock_db = MagicMock()
        self.mock_neo4j = MagicMock()
        self.builder = GraphBuilder(self.mock_db, self.mock_neo4j)

    def test_neo4j_unavailable(self):
        self.mock_neo4j.is_available.return_value = False
        res = self.builder.build_graph()
        self.assertFalse(res)
        self.mock_db.get_evidence_with_documents.assert_not_called()

    def test_neo4j_available(self):
        self.mock_neo4j.is_available.return_value = True
        self.mock_db.get_evidence_with_documents.return_value = []
        self.mock_db.get_all_company_memory.return_value = []
        
        res = self.builder.build_graph()
        self.assertTrue(res)
        self.mock_neo4j.execute_query.assert_called()

    def test_build_company_memory_json_parsing(self):
        # Memory records might have source_evidence_ids as a json string
        self.mock_neo4j.is_available.return_value = True
        self.mock_db.get_evidence_with_documents.return_value = []
        self.mock_db.get_all_company_memory.return_value = [{
            "workspace_id": "ws1",
            "company_id": "co1",
            "memory_id": "mem1",
            "metric": "revenue",
            "period": "FY24",
            "value": "200B",
            "source_evidence_ids": '["ev1"]'
        }]
        
        self.builder.build_graph()
        
        # Check that it converted the json string to list
        # It's the last call to execute_query
        call_args = self.mock_neo4j.execute_query.call_args_list[-1]
        batch = call_args[0][1]["batch"]
        self.assertEqual(batch[0]["source_evidence_ids"], ["ev1"])

if __name__ == '__main__':
    unittest.main()
