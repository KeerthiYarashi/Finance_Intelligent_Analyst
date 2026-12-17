import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/'finance-rag')]
from evaluation.research.matched_runtime import FrozenStorage,BudgetedContextBuilder,QuotaPacer,GuardedGraphClient
from orchestration.context_builder import ContextBuilder


class MatchedStudyTests(unittest.TestCase):
    def chunk(self,i=1):
        return dict(chunk_id=str(i),document_id='d',content='Revenue was $10 billion.',evidence_ids=[str(i)])
    def frozen(self):return dict(chunks=[self.chunk()],documents=[])
    def test_frozen_source_mutation_is_rejected(self):
        storage=FrozenStorage(MagicMock(),self.frozen())
        changed=self.chunk();changed['content']='Revenue was $99 billion.'
        with self.assertRaises(RuntimeError):storage.check([changed])
    def test_new_source_not_silently_admitted(self):
        with self.assertRaises(RuntimeError):FrozenStorage(MagicMock(),self.frozen()).check([self.chunk(2)])
    def test_tenant_guard_rejects_other_company(self):
        with self.assertRaises(ValueError):FrozenStorage(MagicMock(),self.frozen()).get_all_chunks('workspace_default','other')
    def test_frozen_corpus_returns_copies(self):
        storage=FrozenStorage(MagicMock(),self.frozen())
        chunks=storage.get_all_chunks('workspace_default','microsoft');chunks[0]['content']='changed'
        self.assertNotEqual(storage.get_all_chunks('workspace_default','microsoft')[0]['content'],'changed')
    def test_budget_limits_whole_sources_and_consistent_context(self):
        chunks=[self.chunk(i) for i in range(4)]
        size=len(ContextBuilder().build_context(chunks[:1]))
        builder=BudgetedContextBuilder(size,8)
        selected=builder.unique_chunks(chunks)
        self.assertEqual(selected,chunks[:1])
        self.assertLessEqual(len(builder.build_context(selected)),size)
    def test_quota_wait_is_measured_without_real_sleep(self):
        clock=[0.]
        def sleep(seconds):clock[0]+=seconds
        pacer=QuotaPacer(limit=100,window=10,clock=lambda:clock[0],sleep=sleep)
        model=SimpleNamespace(invoke=lambda prompt:SimpleNamespace(usage_metadata={'input_tokens':100,'output_tokens':1}))
        pacer.invoke(model,'a');pacer.invoke(model,'b')
        self.assertAlmostEqual(pacer.wait_seconds,10.)
    def test_missing_usage_uses_reservation_only_not_fake_billing(self):
        pacer=QuotaPacer(limit=100)
        response=SimpleNamespace(content='answer')
        self.assertIs(pacer.invoke(SimpleNamespace(invoke=lambda p:response),'p'),response)
        self.assertEqual(pacer.events[0][1],100)
    def test_graph_guard_rejects_new_unfrozen_fact(self):
        client=MagicMock()
        client.driver.session.return_value.__enter__.return_value.run.return_value.data.return_value=[dict(metric='revenue',period='FY26Q1',evidence_id='new',document_id='d')]
        graph=GuardedGraphClient(client,[])
        with self.assertRaises(RuntimeError):graph.execute_query('q',{'ws':'workspace_default','co':'microsoft'})


if __name__=='__main__':unittest.main()
