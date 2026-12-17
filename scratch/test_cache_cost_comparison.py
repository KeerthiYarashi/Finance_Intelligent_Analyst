import copy
import json
from pathlib import Path
import tempfile
import unittest
from scratch.run_cache_cost_comparison import EvaluationCacheStore,ROOT
from scratch.experiment_workspace import cache_comparison
from orchestration.semantic_cache import SemanticCache


class Sources:
    def __init__(self):self.rows=[{'chunk_id':'c1','content':'Revenue: $10 billion','evidence_ids':['e1']}]
    def get_chunks_by_evidence_ids(self,*args,**kwargs):return copy.deepcopy(self.rows)

class Embedder:
    def embed_texts(self,queries):return [[1.,0.] for q in queries]


class CacheComparisonTests(unittest.TestCase):
    def test_real_cache_policy_hits_then_rejects_changed_source(self):
        store=EvaluationCacheStore(Sources());cache=SemanticCache(store,Embedder())
        question='Revenue in FY26 Q1?'
        self.assertFalse(cache.lookup('ws','co',question)['hit'])
        result={'answer':'Revenue in FY26 Q1 was $10 billion.','abstained':False,
            'validation':{'status':'PASS'},'sources':store.sources.rows}
        self.assertTrue(cache.maybe_store('ws','co',question,result))
        self.assertTrue(cache.lookup('ws','co',question)['hit'])
        self.assertFalse(cache.lookup('ws','other',question)['hit'])
        self.assertFalse(cache.lookup('ws','co','Revenue in FY26 Q2?')['hit'])
        store.changed_chunks={'c1'}
        self.assertFalse(cache.lookup('ws','co',question)['hit'])

    def test_partial_results_do_not_claim_reduction(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as temp:
            root=Path(temp);(root/'eval_artifacts').mkdir()
            (root/'eval_artifacts/cache_cost_current.json').write_text(json.dumps({'report':'report.json'}))
            rows=[{'id':'Q01','mode':m,'usage':{'api_attempts':n,'input_tokens':100*n,'output_tokens':10*n},
                   'cost_usd':.01*n,'latency_seconds':1,'cache_hit':not n} for m,n in [('cold',1),('repeat',0)]]
            (root/'report.json').write_text(json.dumps({'status':'running','records':rows}))
            self.assertIsNone(cache_comparison(root)['cost_reduction'])
            (root/'report.json').write_text(json.dumps({'status':'complete','records':rows}))
            self.assertEqual(cache_comparison(root)['cost_reduction'],1)
            self.assertEqual(cache_comparison(root)['groups'][1]['mean_input_tokens'],0)
            rows[1]['cost_usd']=None
            (root/'report.json').write_text(json.dumps({'status':'complete','records':rows}))
            self.assertIsNone(cache_comparison(root)['cost_reduction'])

if __name__=='__main__':unittest.main()
