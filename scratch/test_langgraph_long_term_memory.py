"""Native LangGraph Store integration, isolation and source freshness tests."""
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'finance-rag'))
from langgraph.store.memory import InMemoryStore
from orchestration.long_term_store import FinancialLongTermStore
from orchestration.financial_facts import FACT_POLICY_VERSION
from orchestration.company_memory import CompanyMemory
from orchestration.workflow import FinanceWorkflow


class LongTermMemoryTests(unittest.TestCase):
    def setUp(self):
        self.native = InMemoryStore()
        self.memory = FinancialLongTermStore(store=self.native)
        self.db = MagicMock()
        self.document = dict(document_id='d', workspace_id='w', company_id='c',
            source_file='FY26_Q4_PressRelease.pdf', source_type='pdf', source_hash='hash')
        self.db.get_document.return_value = self.document
        self.db.get_connection.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value.fetchall.return_value = [self.document]

    def lookup(self, query='Revenue in FY26 Q4', workspace='w', company='c'):
        return self.memory.find_documents(self.db, workspace, company, query)

    def fact(self):
        return dict(memory_id='f1', metric='revenue', period='FY26Q4', value='$90 billion',
            source_evidence_ids=['e'], source_document_ids=['d'], source_hashes=['hash'],
            metadata={'admission_policy': FACT_POLICY_VERSION})

    def test_catalog_sync_and_lookup(self):
        self.assertEqual([r['document_id'] for r in self.lookup()], ['d'])
        self.assertIsNotNone(self.native.get(self.memory.namespace('w', 'c', 'documents'), 'd'))

    def test_filename_and_image_reference(self):
        self.document.update(source_file='table.png', source_type='png')
        self.assertEqual(len(self.lookup('Explain table.png')), 1)

    def test_namespace_isolation(self):
        self.memory.remember_document(self.document)
        self.memory._catalog_synced[('other', 'c')] = __import__('time').monotonic()
        self.assertEqual(self.lookup(workspace='other'), [])
        self.assertNotEqual(self.memory.namespace('w.a', 'c', 'facts'), self.memory.namespace('w', 'a.c', 'facts'))

    def test_changed_or_deleted_source_not_reused(self):
        self.memory.remember_document(self.document)
        self.memory._catalog_synced[('w', 'c')] = __import__('time').monotonic()
        self.db.get_document.return_value = {**self.document, 'source_hash': 'changed'}
        self.assertEqual(self.lookup(), [])
        self.db.get_document.return_value = None
        self.assertEqual(self.lookup(), [])

    def test_comparison_keeps_both_periods_with_named_anchor(self):
        old = {**self.document, 'document_id': 'old', 'source_file': 'FY25_Q4_PressRelease.pdf'}
        self.memory.remember_document(old)
        self.db.get_document.side_effect = lambda key: old if key == 'old' else self.document
        self.assertEqual(len(self.lookup('Compare FY26_Q4_PressRelease.pdf versus FY25 Q4')), 2)

    def test_unverified_facts_rejected(self):
        fact = self.fact()
        fact['metadata'] = {}
        with self.assertRaises(ValueError):
            self.memory.remember_fact('w', 'c', fact)

    def test_fact_filters_and_scope(self):
        self.memory.remember_fact('w', 'c', self.fact())
        self.assertEqual(len(self.memory.find_facts('w', 'c', ['revenue'], ['Q4 FY26'])), 1)
        self.assertEqual(self.memory.find_facts('other', 'c', ['revenue'], []), [])
        self.assertEqual(self.memory.find_facts('w', 'c', ['profit'], []), [])
        self.assertEqual(self.memory.find_facts('w', 'c', ['revenue'], ['FY25Q4']), [])

    def test_company_memory_revalidates_store_fact(self):
        self.memory.remember_fact('w', 'c', self.fact())
        self.db.get_connection.return_value.cursor.return_value.fetchall.return_value = []
        company = CompanyMemory(self.db, long_term_memory=self.memory)
        company.check_reuse = MagicMock(return_value={'accepted': False, 'reason': 'SOURCE_CHANGED'})
        result = company.get_relevant_memory('w', 'c', 'Revenue in FY26 Q4')
        self.assertFalse(result['hit'])
        company.check_reuse.assert_called_once()

    def test_admission_writes_native_store_and_reuses_after_source_check(self):
        from scratch.test_financial_memory_admission import FinancialMemoryAdmissionTests
        fixture = FinancialMemoryAdmissionTests()
        fixture.setUp()
        company = CompanyMemory(fixture.db, long_term_memory=self.memory)
        self.assertTrue(company.admit('ws', 'acme', fixture.query, fixture.result))
        stored = self.memory.find_facts('ws', 'acme', ['revenue'], ['FY26Q3'])
        self.assertEqual(len(stored), 1)
        self.assertTrue(company.check_reuse('ws', 'acme', stored[0])['accepted'])
        fixture.db.get_chunks_by_evidence_ids.return_value[0]['content'] = 'FY26 Q3 revenue was $11 billion.'
        self.assertFalse(company.check_reuse('ws', 'acme', stored[0])['accepted'])

    def test_rejected_admission_never_writes_native_store(self):
        from scratch.test_financial_memory_admission import FinancialMemoryAdmissionTests
        fixture = FinancialMemoryAdmissionTests()
        fixture.setUp()
        fixture.result['answer'] = 'FY26 Q3 revenue was $99 billion.'
        company = CompanyMemory(fixture.db, long_term_memory=self.memory)
        self.assertFalse(company.admit('ws', 'acme', fixture.query, fixture.result))
        self.assertEqual(self.memory.find_facts('ws', 'acme', [], []), [])

    def test_graph_receives_native_store_and_uses_document_evidence(self):
        services = MagicMock()
        services.long_term_memory = self.memory
        services.db = self.db
        services.company_memory.get_relevant_memory.return_value = {'hit': False}
        services.graph_retriever.retrieve.return_value = []
        self.db.get_all_chunks.return_value = [dict(chunk_id='ch', document_id='d',
            content='FY26 Q4 revenue was $90 billion', evidence_ids=['e'], metadata={})]
        workflow = FinanceWorkflow(services)
        self.assertIs(workflow.graph.store, self.native)
        result = workflow.knowledge_retrieve(dict(analysis={}, candidates=[], workspace_id='w',
            company_id='c', effective_query='Revenue in FY26 Q4', streaming=False))
        self.assertEqual(result['candidates'][0]['retrieval_source'], 'document_memory')
        self.assertEqual(result['knowledge_diagnostics']['document_memory']['document_ids'], ['d'])


if __name__ == '__main__':
    unittest.main()
