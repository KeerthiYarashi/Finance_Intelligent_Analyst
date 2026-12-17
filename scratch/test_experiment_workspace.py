"""Measurement integrity and file allowlisting for the experiment workspace."""
import json
from pathlib import Path
import tempfile
import unittest
from scratch.experiment_workspace import ROOT, avg, discover, normalize, run_detail, summarize


class WorkspaceTests(unittest.TestCase):
    def test_graph_count_comes_from_saved_workflow_diagnostics(self):
        t=normalize({'retrieval_telemetry':{'reranker_enabled':False},'workflow':{
            'knowledge_diagnostics':{'graph':{'new_candidates':1}}}}, {})
        self.assertEqual(t['retrieval']['graph_added'],1)
        self.assertEqual(t['retrieval']['reranking_status'],'not_used_ce_disabled')
    def test_measured_counts_preserve_zero_and_millisecond_units(self):
        t=normalize({'retrieval_telemetry':{'indexed_chunks':321,'dense_count':20,
            'sparse_count':0,'hybrid_count':12,'retrieval_latency_ms':544.64,
            'reranker_enabled':False}}, {})
        self.assertEqual(t['retrieval']['bm25_count'],0)
        self.assertEqual(t['retrieval']['indexed_chunks'],321)
        self.assertEqual(t['retrieval']['retrieval_latency_ms'],544.64)
        self.assertFalse(t['retrieval']['reranker_enabled'])

    def test_historical_retrieval_seconds_convert_to_milliseconds(self):
        t=normalize({'latency':{'retrieval':.25,'total':2}}, {})
        self.assertEqual(t['retrieval']['retrieval_latency_ms'],250)

    def test_missing_usage_is_not_invented_from_answer_length(self):
        t=normalize({'question_id':'Q01','generated_answer':'An answer.','latency':{'total':2.5}}, {})
        self.assertIsNone(t['input_tokens'])
        self.assertIsNone(t['cost_usd'])
        self.assertEqual(t['wall_seconds'],2.5)

    def test_sparse_means_remain_unknown(self):
        self.assertIsNone(avg([1,None]))
        self.assertIsNone(avg([]))
        self.assertEqual(avg([1,3]),2)

    def test_actual_provider_receipts_determine_cost(self):
        prices={'models':{'p/m':{'input_per_million_usd':1,'output_per_million_usd':2}}}
        trace={'usage':{'input_tokens':100,'output_tokens':10,'calls':[
            dict(provider='p',model='m',status='success',input_tokens=100,output_tokens=10)]}}
        self.assertAlmostEqual(normalize(trace,prices)['cost_usd'],.00012)
        trace['usage']['calls'][0]['status']='failed'
        self.assertIsNone(normalize(trace,prices)['cost_usd'])

    def test_absent_dense_ranks_are_unknown_not_zero_candidates(self):
        t=normalize({'retrieved_candidates':[{'chunk_id':'a'}]}, {})
        self.assertEqual(t['retrieval']['candidate_count'],1)
        self.assertIsNone(t['retrieval']['dense_count'])

    def test_refusal_flag_mismatch_is_visible_without_altering_saved_flag(self):
        t=normalize({'answer':'There is insufficient evidence to determine revenue.','abstained':False},{})
        self.assertTrue(t['textual_refusal'])
        self.assertFalse(t['abstained'])

    def test_detail_cannot_read_arbitrary_paths(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as temp:
            self.assertIsNone(run_detail('../../.env',Path(temp)))

    def test_run_folders_take_precedence_over_root_copies(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as temp:
            root=Path(temp);folder=root/'eval_artifacts/raw/v1_no_ce'
            (folder/'run_1').mkdir(parents=True)
            for p in [folder/'Q01.json',folder/'run_1/Q01.json']:
                p.write_text(json.dumps({'question_id':'Q01','generated_answer':'x'}))
            runs=discover(root)
            self.assertEqual(len(runs),1)
            self.assertEqual(runs[0]['path'].name,'run_1')
            self.assertNotIn('\\',runs[0]['artifact'])

    def test_incomplete_json_write_does_not_break_catalog(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as temp:
            root=Path(temp);folder=root/'eval_artifacts/raw/new_run';folder.mkdir(parents=True)
            (folder/'Q01.json').write_text('{"answer":')
            run=summarize(discover(root)[0],root)
            self.assertEqual(run['saved'],0)
            self.assertIsNone(run['cost_usd'])
            self.assertIn('Partial',run['status'])

    def test_saved_error_is_not_successful_response(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as temp:
            root=Path(temp);folder=root/'eval_artifacts/raw/new_run';folder.mkdir(parents=True)
            (folder/'Q01.json').write_text(json.dumps({'question_id':'Q01','error':'quota'}))
            run=summarize(discover(root)[0],root)
            self.assertEqual(run['saved'],1)
            self.assertEqual(run['successful'],0)
            self.assertEqual(run['errors'],1)

    def test_failed_usage_keeps_unknown_total_and_confirmed_receipts(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as temp:
            root=Path(temp);folder=root/'eval_artifacts/raw/new_run';folder.mkdir(parents=True)
            (folder/'Q01.json').write_text(json.dumps({'id':'Q01','usage':{
                'input_tokens':None,'output_tokens':None,'calls':[
                    {'status':'error','input_tokens':None,'output_tokens':None},
                    {'status':'success','input_tokens':100,'output_tokens':20}]}}))
            run=summarize(discover(root)[0],root)
            self.assertIsNone(run['input_tokens'])
            self.assertEqual(run['confirmed_usage']['input_tokens'],100)
            self.assertEqual(run['confirmed_usage']['output_tokens'],20)
            self.assertEqual(run['confirmed_usage']['complete_response_receipts'],0)


if __name__=='__main__':unittest.main()
