"""Actual 20-question, three-arm V1/HiREC API development comparison."""
import argparse
import copy
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'finance-rag')]
from evaluation.research.matched_runtime import FrozenStorage,GuardedGraphClient,DisabledGraph,BudgetedContextBuilder,QuotaPacer,PacedModel
from evaluation.research.hirec_api import HiRECAPIAdaptation,ModelCallBudget
from evaluation.research.metrics import request_cost
from scratch.run_research_pilot import NoAnswerCache,NoCompanyMemory
from scratch.prepare_matched_study import digest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',required=True,type=Path)
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--limit',type=int,default=20)
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if not 1<=args.limit<=20:parser.error('limit must be 1..20')
    study=args.study.resolve()
    frozen=json.loads((study/'frozen_corpus.json').read_text())
    benchmark=json.loads((study/'benchmark_proposed.json').read_text())
    original=json.loads((study/'study_manifest.json').read_text())
    if digest(frozen)!=original['corpus_sha256'] or digest(benchmark['items'])!=original['benchmark_sha256']:
        raise ValueError('Frozen study modified')
    config={'benchmark_sha256':original['benchmark_sha256'],'corpus_sha256':original['corpus_sha256'],
            'provider':'groq','model':os.getenv('LLM_MODEL','qwen/qwen3.8-27b'),'temperature':0.0,
            'context_budget':{'max_formatted_evidence_chars':10000,'final_sources':8},'call_budget':8,
            'max_completion_tokens':1024,'split':original['split'],'memory_regime':'cold_no_memory_no_answer_cache',
            'arms':['v1_hybrid','v1_graph','hirec_adaptation'],'questions':args.limit,
            'graph_sha256':original['graph_sha256'],'review_status':'pending_human_review',
            'not_held_out':True,'faithful_hirec_reproduction':False,
            'quota_policy':{'estimated_input_window':6000,'window_seconds':62,'wait_in_wall_latency':True},
            'code_hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                           for folder in ('finance-rag/orchestration','finance-rag/verification','finance-rag/graph','finance-rag/retrieval','finance-rag/embeddings','finance-rag/storage','evaluation/research')
                           for p in (ROOT/folder).glob('*.py')}}
    config['code_hashes'][str(Path(__file__).resolve().relative_to(ROOT))]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if not args.execute:
        print(json.dumps(config,indent=2));return
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    if os.getenv('LLM_PROVIDER','groq')!='groq':raise ValueError('API-only run required')
    config['model']=os.getenv('LLM_MODEL','qwen/qwen3.8-27b')
    target=study/'live';target.mkdir(exist_ok=True)
    manifest_path=target/'manifest.json'
    if manifest_path.exists():
        if not args.resume:raise ValueError('Use --resume; existing runs are never overwritten')
        if json.loads(manifest_path.read_text())!=config:raise ValueError('Resume code/settings mismatch')
    else:
        manifest_path.write_text(json.dumps(config,indent=2),encoding='utf-8')
    from orchestration.query_orchestrator import QueryOrchestrator
    from orchestration.conversation_memory import ConversationMemory
    from orchestration.llm_gateway import LLMGateway
    from graph.graph_retriever import GraphRetriever
    from retrieval.hybrid_retriever import HybridRetriever
    from orchestration.context_expansion import ContextExpander
    from langchain_groq import ChatGroq
    print('Initializing actual API study; production cache/memory writes disabled.',flush=True)
    os.environ['USE_CROSS_ENCODER']='false'
    services=QueryOrchestrator()
    services.db=FrozenStorage(services.db,frozen)
    services.retriever=HybridRetriever(services.db,services.embedder)
    services.context_expander=ContextExpander(services.db)
    services.semantic_cache,services.company_memory=NoAnswerCache(),NoCompanyMemory()
    services.conversation_memory=ConversationMemory()
    services.context_builder=BudgetedContextBuilder(10000,8)
    services.capture_retrieval_traces=True
    graph=GraphRetriever(GuardedGraphClient(services.neo4j,frozen['graph']))
    pacer=QuotaPacer()
    def configure(gateway):
        gateway.max_tokens=1024
        gateway.llm=ModelCallBudget(PacedModel(ChatGroq(model=config['model'],temperature=0,max_tokens=1024,max_retries=0,timeout=60),pacer),maximum=8)
        original_generate=gateway.generate_evidence_grounded_answer
        def generate(**kwargs):
            import re
            context=kwargs['context']
            if len(context)>10000:raise ValueError('Matched context cap exceeded')
            if set(re.findall(r'^Document: (.+)$',context,re.M))-{d['document_id'] for d in frozen['documents']}:
                raise ValueError('Unfrozen source reached generator')
            return original_generate(**kwargs)
        gateway.generate_evidence_grounded_answer=generate
    configure(services.llm_gateway)
    baseline_gateway=LLMGateway(provider='groq',model=config['model'],temperature=0)
    configure(baseline_gateway)
    baseline=HiRECAPIAdaptation(services.retriever,services.embedder,baseline_gateway,frozen['chunks'],
                              final_k=8,max_context_chars=10000)
    prices=json.loads((ROOT/'evaluation/research/prices_20261019.json').read_text())
    arms=config['arms'];rows=[]
    for index,item in enumerate(benchmark['items'][:args.limit]):
        order=arms[index%3:]+arms[:index%3]
        for arm in order:
            path=target/f'{item["id"]}_{arm}.json'
            if path.exists():
                rows.append(json.loads(path.read_text()));continue
            print('Running',item['id'],arm,flush=True)
            if arm=='v1_graph' and not services.neo4j.is_available():
                raise RuntimeError('Graph unavailable; resume after restoring service')
            services.graph_retriever=graph if arm=='v1_graph' else DisabledGraph()
            services.conversation_memory=ConversationMemory()
            gateway=baseline_gateway if arm=='hirec_adaptation' else services.llm_gateway
            gateway.llm.counter['used']=0
            wait_before=pacer.wait_seconds;started=time.perf_counter()
            if arm=='hirec_adaptation':
                result=baseline.answer(item['question'],'workspace_default','microsoft',
                                       query_type=services.analyzer.analyze(item['question'])['query_type'])
            else:
                result=services.process_query(item['question'],'workspace_default','microsoft',
                                              final_top_k=8,mmr_enabled=False,generation_mode='rag')
            elapsed=time.perf_counter()-started
            row={'id':item['id'],'question':item['question'],**result,'system':arm,
                 'latency_seconds':elapsed,'quota_wait_seconds':pacer.wait_seconds-wait_before,
                 'service_latency_excluding_quota_wait_seconds':elapsed-(pacer.wait_seconds-wait_before),
                 'model_call_budget_used':gateway.llm.counter['used'],'review_status':'pending_human_review'}
            row['standard_list_price_estimate_usd']=request_cost(row,prices)
            if arm=='v1_graph':
                diag=row.get('workflow',{}).get('knowledge_diagnostics',{}).get('graph',{})
                row['graph_execution_error']=diag.get('error_class')
            with path.open('x',encoding='utf-8') as stream:json.dump(row,stream,indent=2)
            rows.append(row)
            print(json.dumps({k:row.get(k) for k in ('id','system','abstained','error','latency_seconds','quota_wait_seconds','standard_list_price_estimate_usd')}),flush=True)
        for arm in arms:
            bundle={'manifest':config,'records':[r for r in rows if r['system']==arm]}
            # Progress bundles are replaceable summaries; individual raw records are immutable.
            tmp=target/f'{arm}_bundle.partial'
            tmp.write_text(json.dumps(bundle,indent=2),encoding='utf-8')
            tmp.replace(target/f'{arm}_bundle.json')
    print('Completed',len(rows),'actual requests. Human answer review pending.',flush=True)


if __name__=='__main__':main()
