"""Live cold/repeat experiment using production cache policy and isolated storage."""
import copy
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'finance-rag')]


class EvaluationCacheStore:
    """In-process vector cache; source verification still reads frozen live DB."""
    def __init__(self,sources):
        self.sources=sources;self.entries=[];self.changed_chunks=set()

    def insert_cache_entry(self,entry):
        self.entries.append(copy.deepcopy(entry));return True

    def search_semantic_cache(self,workspace_id,company_id,query_embedding,cache_version,limit=5):
        norm=lambda v:math.sqrt(sum(x*x for x in v))
        result=[]
        for entry in self.entries:
            if (entry['workspace_id'],entry['company_id'],entry['cache_version'])!=(workspace_id,company_id,cache_version):continue
            if entry.get('expires_at') and entry['expires_at']<datetime.datetime.utcnow():continue
            vector=entry['query_embedding']
            similarity=sum(x*y for x,y in zip(vector,query_embedding))/(norm(vector)*norm(query_embedding))
            result.append({**copy.deepcopy(entry),'similarity':similarity})
        return sorted(result,key=lambda x:-x['similarity'])[:limit]

    def get_chunks_by_evidence_ids(self,*args,**kwargs):
        rows=copy.deepcopy(self.sources.get_chunks_by_evidence_ids(*args,**kwargs))
        for row in rows:
            if row['chunk_id'] in self.changed_chunks:row['content']+='\nConstructed source-revision control.'
        return rows


def main():
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    os.environ['USE_CROSS_ENCODER']='false'
    from orchestration.query_orchestrator import QueryOrchestrator
    from orchestration.semantic_cache import SemanticCache
    from orchestration.conversation_memory import ConversationMemory
    from retrieval.hybrid_retriever import HybridRetriever
    from orchestration.context_expansion import ContextExpander
    from graph.graph_retriever import GraphRetriever
    from langchain_groq import ChatGroq
    from evaluation.research.matched_runtime import FrozenStorage,GuardedGraphClient,BudgetedContextBuilder,QuotaPacer,PacedModel
    from evaluation.research.hirec_api import ModelCallBudget
    from evaluation.research.metrics import request_cost
    from scratch.run_research_pilot import NoCompanyMemory
    from eval_artifacts.compute_metrics_v3 import score_answer_per_fact
    study=ROOT/'eval_artifacts/research_studies/20261018T225157518299Z'
    frozen=json.loads((study/'frozen_corpus.json').read_text())
    benchmark=json.loads((study/'benchmark_proposed.json').read_text())
    gold=json.loads((ROOT/'eval_artifacts/gold_facts.json').read_text())
    out=ROOT/'eval_artifacts/cache_cost_comparison'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out.mkdir(parents=True)
    report={'kind':'live_answer_cache_comparison','status':'initializing','records':[],
        'model':os.getenv('LLM_MODEL','qwen/qwen3.8-27b'),'cache_backend':'isolated_in_process_vector_store',
        'cache_policy':'production SemanticCache with live source verification',
        'questions':['Q01','Q03','Q07'],'warm_repeats_per_question':2,'controls':[],
        'corpus_sha256':hashlib.sha256((study/'frozen_corpus.json').read_bytes()).hexdigest(),
        'limitations':['Three development questions, repeated exactly; not representative production traffic.',
            'Cache storage is isolated in-process, not PostgreSQL; latency is not a production database-cache benchmark.',
            'Cost is standard-price LLM API inference only, excluding embeddings, storage, hosting and evaluator calls.',
            'Source-change controls are constructed. Correctness uses the provisional automated fact scorer.',
            'This measures validated answer reuse, not provider prompt-cache discounts.']}
    def save():
        tmp=out/'report.partial';tmp.write_text(json.dumps(report,indent=2),encoding='utf-8');tmp.replace(out/'report.json')
    save()
    (ROOT/'eval_artifacts/cache_cost_current.json').write_text(json.dumps({'report':str((out/'report.json').relative_to(ROOT))}),encoding='utf-8')
    print('Output:',out,flush=True)
    try:
        s=QueryOrchestrator();s.db=FrozenStorage(s.db,frozen)
        s.retriever=HybridRetriever(s.db,s.embedder);s.context_expander=ContextExpander(s.db)
        s.company_memory=NoCompanyMemory();s.context_builder=BudgetedContextBuilder(10000,8)
        if not s.neo4j.is_available():raise RuntimeError('Graph unavailable')
        s.graph_retriever=GraphRetriever(GuardedGraphClient(s.neo4j,frozen['graph']))
        store=EvaluationCacheStore(s.db);s.semantic_cache=SemanticCache(store,s.embedder)
        pacer=QuotaPacer()
        s.llm_gateway.llm=ModelCallBudget(PacedModel(ChatGroq(model=report['model'],temperature=0,max_tokens=1024,max_retries=0,timeout=60),pacer),maximum=8)
        prices=json.loads((ROOT/'evaluation/research/prices_20261019.json').read_text())
        report['status']='running';save()
        for qid in report['questions']:
            question=next(q['question'] for q in benchmark['items'] if q['id']==qid)
            store.entries.clear()
            cold=None
            for repeat in range(3):
                s.conversation_memory=ConversationMemory();s.llm_gateway.llm.counter['used']=0
                start=time.perf_counter();wait=pacer.wait_seconds
                response=s.process_query(question,'workspace_default','microsoft',final_top_k=8,generation_mode='rag')
                elapsed=time.perf_counter()-start
                row={'id':qid,'mode':'cold' if repeat==0 else 'repeat','repeat':repeat,
                    'latency_seconds':elapsed,'quota_wait_seconds':pacer.wait_seconds-wait,
                    'usage':response.get('usage'),'cost_usd':request_cost(response,prices),
                    'cache_hit':bool(response.get('cache',{}).get('hit')),'response':response,
                    'automated_fact_score':score_answer_per_fact(qid,response.get('answer',''),gold['queries'][qid])}
                if repeat==0:cold=response
                row['same_answer_as_cold']=response.get('answer')==cold.get('answer')
                row['same_evidence_as_cold']=response.get('sources')==cold.get('sources')
                report['records'].append(row);save()
                print(json.dumps({k:row[k] for k in ('id','mode','repeat','cache_hit','cost_usd','same_answer_as_cold','automated_fact_score')}),flush=True)
                if response.get('error'):raise RuntimeError('Generator execution failed')
            if cold.get('sources'):
                store.changed_chunks={cold['sources'][0]['chunk_id']}
                rejected=not s.semantic_cache.lookup('workspace_default','microsoft',question).get('hit')
                store.changed_chunks.clear()
                report['controls'].append({'id':qid,'control':'source_revision','stale_cache_rejected':rejected})
                save()
        report['status']='complete';save()
    except Exception as exc:
        report['status']='blocked';report['error_class']=type(exc).__name__;save();raise


if __name__=='__main__':main()
