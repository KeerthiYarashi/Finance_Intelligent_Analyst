"""All-20 local retrieval audit. No LLM is instantiated or called."""
import argparse
import json
from pathlib import Path
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'finance-rag')]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,required=True)
    args=parser.parse_args();study=args.study
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    from storage.postgres import PostgresStorage
    from embeddings.embedder import Embedder
    from retrieval.hybrid_retriever import HybridRetriever
    from graph.neo4j_client import Neo4jClient
    from graph.graph_retriever import GraphRetriever
    from evaluation.research.matched_runtime import FrozenStorage,GuardedGraphClient,BudgetedContextBuilder
    from evaluation.research.metrics import retrieval_metrics,fact_covered,evidence_ids
    from orchestration.query_analyzer import QueryAnalyzer
    from orchestration.evidence_selection import select_evidence,ensure_comparison_coverage
    frozen=json.loads((study/'frozen_corpus.json').read_text())
    benchmark=json.loads((study/'benchmark_proposed.json').read_text())
    db=FrozenStorage(PostgresStorage(),frozen);client=Neo4jClient()
    graph=GraphRetriever(GuardedGraphClient(client,frozen['graph']))
    hybrid=HybridRetriever(db,Embedder());builder=BudgetedContextBuilder(10000,8)
    rows=[]
    for item in benchmark['items']:
        print('Local retrieval',item['id'],flush=True)
        analysis=QueryAnalyzer().analyze(item['question'])
        retrieved=hybrid.retrieve(query=item['question'],workspace_id='workspace_default',company_id='microsoft',
                     dense_top_k=15,bm25_top_k=15,rrf_top_k=15,target_periods=analysis.get('fiscal_periods') or None)['results']
        facts=graph.retrieve('workspace_default','microsoft',item['question'],analysis,20)
        ids=sorted({f['evidence_id'] for f in facts})
        added=db.get_chunks_by_evidence_ids('workspace_default','microsoft',ids) if ids else []
        arms={}
        for arm,pool in (('v1_hybrid',retrieved),('v1_graph',retrieved+added)):
            unique={}
            for c in pool:unique.setdefault(c['chunk_id'],c)
            candidates=list(unique.values())
            selected=select_evidence(candidates,item['question'],analysis,8)
            selected=ensure_comparison_coverage(db,'workspace_default','microsoft',selected,item['question'],analysis)
            sources=builder.unique_chunks(selected)
            covered=evidence_ids(sources)
            arms[arm]={'retrieved_candidates':candidates,'sources':sources,
                       'retrieval_metrics_proposed_references':retrieval_metrics(item,{'retrieved_candidates':candidates},10),
                       'final_context_fact_coverage':sum(fact_covered(f,covered) for f in item['required_facts'])/len(item['required_facts']) if item['required_facts'] else None}
        rows.append({'id':item['id'],'arms':arms,'graph_evidence_ids':ids,
                     'new_graph_chunks':len({c['chunk_id'] for c in added}-{c['chunk_id'] for c in retrieved}),
                     'selected_context_changed':{c['chunk_id'] for c in arms['v1_hybrid']['sources']}!={c['chunk_id'] for c in arms['v1_graph']['sources']}})
    report={'kind':'retrieval_only_no_llm_calls','not_publication':True,'reference_review_status':'pending_human_review',
            'questions':len(rows),'cases_with_additional_graph_chunks':sum(r['new_graph_chunks']>0 for r in rows),
            'cases_with_changed_selected_context':sum(r['selected_context_changed'] for r in rows),'rows':rows}
    with (study/'retrieval_only_audit.json').open('x',encoding='utf-8') as stream:json.dump(report,stream,indent=2)
    client.close()
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2),flush=True)


if __name__=='__main__':main()
