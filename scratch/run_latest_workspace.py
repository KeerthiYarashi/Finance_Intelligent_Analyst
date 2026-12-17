"""Instrumented current-pipeline retest; preserves historical runs unchanged."""
import datetime
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'finance-rag')]


class ObservedRetriever:
    def __init__(self, retriever):
        self.retriever = retriever
        self.calls = []

    def retrieve(self, *args, **kwargs):
        result = self.retriever.retrieve(*args, **kwargs)
        self.calls.append({'counts': result['counts'], 'latency': result['latency']})
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume',type=Path)
    parser.add_argument('--reliability-retest',action='store_true',
                        help='Save separately from the published workspace comparison')
    parser.add_argument('--fast-lookup-probe',action='store_true')
    parser.add_argument('--optimized-retest',action='store_true',
                        help='Run all questions with the source-bound fast lookup changes')
    parser.add_argument('--statement-tool-probe',action='store_true')
    parser.add_argument('--question-ids',nargs='+')
    parser.add_argument('--quota-tokens-per-minute',type=int,default=6000)
    args=parser.parse_args()
    if args.question_ids and not (args.fast_lookup_probe or args.statement_tool_probe):
        parser.error('Partial question lists require an explicit probe mode')
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env',override=True)
    os.environ['USE_CROSS_ENCODER'] = 'false'
    from orchestration.query_orchestrator import QueryOrchestrator
    from orchestration.conversation_memory import ConversationMemory
    from retrieval.hybrid_retriever import HybridRetriever
    from orchestration.context_expansion import ContextExpander
    from graph.graph_retriever import GraphRetriever
    from evaluation.research.matched_runtime import FrozenStorage, GuardedGraphClient, BudgetedContextBuilder, QuotaPacer, PacedModel
    from evaluation.research.hirec_api import ModelCallBudget
    from evaluation.research.metrics import request_cost
    from scratch.run_research_pilot import NoAnswerCache, NoCompanyMemory
    from langchain_groq import ChatGroq
    study = ROOT/'eval_artifacts/research_studies/20261018T225157518299Z'
    frozen = json.loads((study/'frozen_corpus.json').read_text())
    benchmark = json.loads((study/'benchmark_proposed.json').read_text())
    arm = ('statement_tool_probe' if args.statement_tool_probe else
           'latest_optimized_retest' if args.optimized_retest else
           'fast_lookup_probe' if args.fast_lookup_probe else
           'latest_reliability_retest' if args.reliability_retest else 'latest_source_bound')
    base=(ROOT/'eval_artifacts/raw'/arm).resolve()
    target=args.resume.resolve() if args.resume else base/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    if target.parent!=base: raise ValueError('Resume must name a run directory in the selected arm')
    target.mkdir(parents=True,exist_ok=bool(args.resume))
    model = os.getenv('LLM_MODEL','qwen/qwen3.8-27b')
    manifest = {'model':model, 'provider':'groq', 'temperature':0, 'max_tokens':1024,
        'use_cross_encoder':False, 'memory_regime':'cold_no_memory_no_answer_cache',
        'indexed_chunks':len(frozen['chunks']), 'documents':len(frozen['documents']),
        'corpus_sha256':hashlib.sha256((study/'frozen_corpus.json').read_bytes()).hexdigest(),
        'benchmark_sha256':hashlib.sha256((study/'benchmark_proposed.json').read_bytes()).hexdigest(),
        'code_hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for folder in ('orchestration','retrieval','verification','graph')
            for p in (ROOT/'finance-rag'/folder).glob('*.py')},
        'status':'initializing', 'questions':len(args.question_ids) if args.question_ids else 20,
        'question_ids':args.question_ids, 'not_held_out':True}
    manifest['quota_pacing']={'input_tokens_per_window':args.quota_tokens_per_minute,'window_seconds':62,
                             'reservation':'conservative character estimate; observed receipts used after each call'}
    manifest['statement_tool']='Explicit duration columns and unit captions; up to four statements read as tool evidence separately from the LLM context budget. Exact cells and hashes retained.'
    if args.resume:
        previous=json.loads((target/'manifest.json').read_text())
        for key in ('model','corpus_sha256','benchmark_sha256'):
            if previous[key]!=manifest[key]: raise ValueError('Resume mismatch: '+key)
        history=target/'attempt_history'
        history.mkdir(exist_ok=True)
        stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        (history/(stamp+'_manifest.json')).write_text(json.dumps(previous,indent=2),encoding='utf-8')
        manifest['resume_previous_code_hashes']=previous['code_hashes']
        manifest['resume_code_changed']=previous['code_hashes']!=manifest['code_hashes']
        manifest['resumed_at']=stamp
        manifest['limitations']=['Resumed after connection failure; per-attempt code receipts retained.']
    def status(value):
        manifest['status']=value
        (target/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    status('initializing')
    print('Run directory:',target,flush=True)
    try:
        s=QueryOrchestrator()
        s.db=FrozenStorage(s.db,frozen)
        s.retriever=ObservedRetriever(HybridRetriever(s.db,s.embedder))
        s.context_expander=ContextExpander(s.db)
        s.semantic_cache,s.company_memory=NoAnswerCache(),NoCompanyMemory()
        s.context_builder=BudgetedContextBuilder(10000,8)
        s.capture_retrieval_traces=True
        if not s.neo4j.is_available(): raise RuntimeError('Graph service unavailable')
        s.graph_retriever=GraphRetriever(GuardedGraphClient(s.neo4j,frozen['graph']))
        pacer=QuotaPacer(limit=args.quota_tokens_per_minute)
        s.llm_gateway.llm=ModelCallBudget(PacedModel(ChatGroq(model=model,temperature=0,max_tokens=1024,max_retries=0,timeout=60),pacer),maximum=8)
        prices=json.loads((ROOT/'evaluation/research/prices_20261019.json').read_text())
        status('running')
        for item in benchmark['items']:
            if args.question_ids and item['id'] not in args.question_ids:
                continue
            path=target/(item['id']+'.json')
            if path.exists():
                prior=json.loads(path.read_text())
                if not prior.get('error'):
                    print('Preserved',item['id'],flush=True)
                    continue
                (history/(stamp+'_'+item['id']+'.json')).write_text(json.dumps(prior,indent=2),encoding='utf-8')
            print('Running',item['id'],flush=True)
            s.conversation_memory=ConversationMemory()
            s.retriever.calls=[]
            s.llm_gateway.llm.counter['used']=0
            before=pacer.wait_seconds
            start=time.perf_counter()
            result=s.process_query(item['question'],'workspace_default','microsoft',final_top_k=8,mmr_enabled=False,generation_mode='rag')
            elapsed=time.perf_counter()-start
            calls=s.retriever.calls
            first=calls[0] if calls else {'counts':{},'latency':{}}
            row={'id':item['id'],'question':item['question'],**result,'model_settings':manifest,
                'latency_seconds':elapsed,'quota_wait_seconds':pacer.wait_seconds-before,
                'service_latency_excluding_quota_wait_seconds':elapsed-(pacer.wait_seconds-before),
                'retrieval_telemetry':{'indexed_chunks':len(frozen['chunks']),
                    'dense_count':first['counts'].get('dense_candidates'),
                    'sparse_count':first['counts'].get('bm25_candidates'),
                    'hybrid_count':first['counts'].get('fused_total'),
                    'selected_count':len(result.get('context_candidates',[])),
                    'retrieval_latency_ms':sum(c['latency']['total'] for c in calls)*1000,
                    'retrieval_calls':calls,'reranker_enabled':False},
                'review_status':'pending_human_review'}
            row['standard_list_price_estimate_usd']=request_cost(row,prices)
            temporary=path.with_suffix('.partial')
            temporary.write_text(json.dumps(row,indent=2),encoding='utf-8')
            temporary.replace(path)
            print(json.dumps({'id':item['id'],'error':bool(row.get('error')),'tokens':(row.get('usage') or {}).get('input_tokens'),'cost':row['standard_list_price_estimate_usd']}),flush=True)
            if any(c.get('status') != 'success' for c in (row.get('usage') or {}).get('calls',[])):
                manifest.setdefault('usage_incomplete_questions',[]).append(item['id'])
                # A recovered request remains a valid answer measurement, but
                # failed-attempt token charges stay unknown in the usage ledger.
                if (row.get('usage') or {}).get('calls',[])[-1].get('status') != 'success':
                    status('blocked_incomplete_api_receipt'); return
            if row.get('error'):
                status('blocked_after_error'); return
        manifest['usage_incomplete_questions']=[p.stem for p in target.glob('Q[0-9][0-9].json')
            if not (json.loads(p.read_text(encoding='utf-8')).get('usage') or {}).get('token_usage_complete')]
        status('complete')
    except Exception as exc:
        status('blocked_'+type(exc).__name__)
        print('Execution blocked:',type(exc).__name__,flush=True)
        raise


if __name__=='__main__':main()
