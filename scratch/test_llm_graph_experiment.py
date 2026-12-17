import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from graph.llm_experiment import validate_facts, batches, write_facts
from graph.graph_retriever import GraphRetriever


class LLMGraphExperimentTests(unittest.TestCase):
    def setUp(self):
        self.chunk = {'chunk_id': 'c1', 'document_id': 'd1', 'evidence_ids': ['e1'], 'content': 'FY26 Q4 revenue was $90 billion.'}
        self.fact = {'chunk_id': 'c1', 'metric': 'revenue', 'metric_name': 'total revenue', 'period': 'Q4 FY26', 'value': '$90 billion', 'unit': 'USD billions', 'quote': self.chunk['content']}

    def test_provenance_is_checked(self):
        self.assertEqual(len(validate_facts([self.fact], [self.chunk])[0]), 1)
        for change in ({'chunk_id': 'invented'}, {'quote': 'invented $90 billion'}, {'value': '$100 billion'}, {'metric': 'arbitrary'}, {'period': 'tomorrow'}):
            self.assertEqual(len(validate_facts([{**self.fact, **change}], [self.chunk])[0]), 0)

    def test_no_chunk_truncation(self):
        chunks = [{**self.chunk, 'chunk_id': str(i)} for i in range(7)]
        self.assertEqual(sum(len(b) for b in batches(chunks, 50)), 7)

    @patch('graph.llm_experiment.strict_query')
    def test_writes_only_experimental_labels(self, query):
        accepted, _ = validate_facts([self.fact], [self.chunk])
        write_facts(MagicMock(), 'experiment1', 'ws', 'co', accepted)
        cypher = query.call_args.args[1]
        for label in ('Company', 'FinancialFact', 'Evidence', 'Document'):
            self.assertNotIn(':' + label + ' ', cypher)
            self.assertIn(':LLM' + label, cypher)
        self.assertEqual(query.call_args.args[2]['ns'], 'experiment1')

    @patch('graph.llm_experiment.strict_query', return_value=[])
    def test_reads_only_requested_experiment(self, query):
        retriever = GraphRetriever(MagicMock(), graph_namespace='experiment1')
        retriever._retrieve_metric_only('ws', 'co', ['revenue'], 10)
        self.assertIn(':LLMCompany', query.call_args.args[1])
        self.assertIn('graph_namespace: $graph_namespace', query.call_args.args[1])
        self.assertEqual(query.call_args.args[2]['graph_namespace'], 'experiment1')

    def test_default_retrieval_stays_on_production_graph(self):
        client = MagicMock()
        client.execute_query.return_value = []
        GraphRetriever(client)._retrieve_metric_only('ws', 'co', ['revenue'], 10)
        self.assertIn(':Company', client.execute_query.call_args.args[0])
        self.assertNotIn(':LLMCompany', client.execute_query.call_args.args[0])


if __name__ == '__main__':
    unittest.main()
