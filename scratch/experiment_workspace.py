"""Read-only experiment catalog. No inference, guessed usage or human labels."""
import hashlib
import json
import math
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'finance-rag')]
from evaluation.research.metrics import request_cost, retrieval_metrics
from eval_artifacts.compute_metrics_v3 import run_evaluation
from orchestration.abstention import AbstentionPolicy
from evaluation.research.document_recall import document_metrics

NAMES = {'v0':'V0 · original corpus', 'v0_full_13docs':'V0 · 13 documents',
    'v1':'Earlier V1 · Hybrid + CE', 'v1_no_ce':'V1 · Hybrid, no CE',
    'v1_graph_end_to_end':'V1 · Hybrid + Graph, before fixes',
    'v1_graph_fixed':'V1-R · Hybrid + Graph, no CE',
    'v1_optimized':'V1 · optimized', 'v1_hybrid':'V1 · Hybrid',
    'v1_graph':'V1 · Hybrid + Graph', 'hirec_adaptation':'HiREC API adaptation'}


def read(path, fallback=None):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return fallback


def avg(values):
    return mean(values) if values and all(isinstance(v,(int,float)) and math.isfinite(v) for v in values) else None


def latency_probe(root=ROOT):
    folders=sorted((root/'eval_artifacts/raw/fast_lookup_probe').glob('*/manifest.json'))
    if not folders:
        return {}
    folder=folders[-1].parent
    manifest=read(folders[-1],{})
    records=[]
    for path in sorted(folder.glob('Q[0-9][0-9].json')):
        row=read(path,{})
        usage=row.get('usage') or {}
        records.append({'id':row.get('id'),'wall_seconds':row.get('latency_seconds'),
            'api_calls':usage.get('api_attempts'),'validation':(row.get('validation') or {}).get('status'),
            'abstained':row.get('abstained'),'answer_origin':row.get('answer_origin')})
    return {'status':manifest.get('status'),'target_seconds':21,'expected':manifest.get('questions'),
            'records':records,'not_held_out':True}


def optimized_retest_progress(root=ROOT):
    files=sorted((root/'eval_artifacts/raw/latest_optimized_retest').glob('*/manifest.json'))
    if not files:return {}
    manifest=read(files[-1],{})
    return {'status':manifest.get('status'),'saved':len(list(files[-1].parent.glob('Q[0-9][0-9].json'))),
            'expected':manifest.get('questions',20),'model':manifest.get('model')}


def cache_comparison(root=ROOT):
    pointer=read(root/'eval_artifacts/cache_cost_current.json',{})
    report=read(root/pointer['report'],{}) if pointer.get('report') else {}
    records=report.get('records',[])
    groups=[]
    for mode in ('cold','repeat'):
        rows=[r for r in records if r['mode']==mode]
        groups.append(dict(mode=mode,responses=len(rows),
            cache_hits=sum(r.get('cache_hit') is True for r in rows),
            mean_input_tokens=avg([(r.get('usage') or {}).get('input_tokens') for r in rows]),
            mean_output_tokens=avg([(r.get('usage') or {}).get('output_tokens') for r in rows]),
            mean_api_calls=avg([(r.get('usage') or {}).get('api_attempts') for r in rows]),
            mean_cost_usd=avg([r.get('cost_usd') for r in rows]),
            mean_latency_seconds=avg([r.get('latency_seconds') for r in rows]),
            unchanged=sum(r.get('same_answer_as_cold') is True for r in rows),
            correct=sum((r.get('automated_fact_score') or [None])[0]=='Correct' for r in rows)))
    cold,warm=groups
    reduction=lambda key:1-warm[key]/cold[key] if report.get('status')=='complete' and cold[key] is not None and cold[key]>0 and warm[key] is not None else None
    return dict(status=report.get('status','not_run'),groups=groups,
        token_reduction=reduction('mean_input_tokens'),cost_reduction=reduction('mean_cost_usd'),
        same_answer_count=warm['unchanged'],repeat_count=warm['responses'],
        records=[{'id':r['id'],'mode':r['mode'],'repeat':r.get('repeat'),
                  'cache_hit':r.get('cache_hit'),'same_answer_as_cold':r.get('same_answer_as_cold'),
                  'input_tokens':(r.get('usage') or {}).get('input_tokens'),
                  'output_tokens':(r.get('usage') or {}).get('output_tokens'),
                  'api_calls':(r.get('usage') or {}).get('api_attempts'),
                  'cost_usd':r.get('cost_usd'),'latency_seconds':r.get('latency_seconds'),
                  'automated_fact_score':r.get('automated_fact_score'),
                  'answer_sha256':hashlib.sha256(r.get('response',{}).get('answer','').encode()).hexdigest()}
                 for r in records],
        stale_controls=report.get('controls',[]),limitations=report.get('limitations',[]),
        artifact=pointer.get('report'),error_class=report.get('error_class'))


def discover(root=ROOT):
    """Only known artifact roots; never accept a browser-supplied file path."""
    groups=[]
    raw=root/'eval_artifacts/raw'
    for folder in sorted(raw.iterdir()) if raw.exists() else []:
        if not folder.is_dir():continue
        # Explicit run folders take precedence over mutable root convenience copies.
        children=[p for p in sorted(folder.iterdir()) if p.is_dir() and list(p.glob('Q[0-9][0-9].json'))]
        for run in children or [folder]:
            files=sorted(run.glob('Q[0-9][0-9].json'))
            if files:
                groups.append(dict(kind='historical',name=NAMES.get(folder.name,folder.name.replace('_',' ')),
                    path=run,files=files,study=None,arm=folder.name))
    studies=root/'eval_artifacts/research_studies'
    for study in sorted(studies.iterdir()) if studies.exists() else []:
        manifest=read(study/'live/manifest.json')
        if not isinstance(manifest,dict):continue
        for arm in manifest.get('arms',[]):
            if not isinstance(arm,str) or not arm.replace('_','').isalnum():continue
            groups.append(dict(kind='matched',name=NAMES.get(arm,arm),path=study/'live',
                files=sorted((study/'live').glob('Q[0-9][0-9]_'+arm+'.json')),
                study=study,arm=arm,manifest=manifest))
    for group in groups:
        identity=str(group['path'].relative_to(root))+'/'+group['arm']
        group['id']=hashlib.sha256(identity.encode()).hexdigest()[:16]
        group['artifact']=identity.replace('\\','/')
    return groups


def normalize(trace, prices):
    latency=trace.get('latency')
    stages=(trace.get('workflow') or {}).get('stage_seconds') or (latency if isinstance(latency,dict) else {})
    wall=trace.get('latency_seconds',latency.get('total') if isinstance(latency,dict) else latency)
    usage=trace.get('usage') or {}
    candidates=trace.get('retrieved_candidates',trace.get('retrieved_top20'))
    sources=trace.get('sources',trace.get('reranked_top4',trace.get('reranked_chunks',[]))) or []
    dense=[c for c in candidates or [] if c.get('dense_rank') is not None]
    sparse=[c for c in candidates or [] if c.get('bm25_rank') is not None]
    error=bool(trace.get('error'))
    answer=trace.get('answer',trace.get('generated_answer',''))
    telemetry=trace.get('retrieval_telemetry') or {}
    graph_diagnostics=((trace.get('workflow') or {}).get('knowledge_diagnostics') or {}).get('graph') or {}
    return dict(id=trace.get('id',trace.get('question_id')),question=trace.get('question',trace.get('query','')),
        answer=answer,error=error,textual_refusal=AbstentionPolicy()._is_llm_abstention(answer),
        answer_origin=trace.get('answer_origin'),statement_receipt=trace.get('statement_receipt'),
        calculation=trace.get('calculation'),
        abstained=trace.get('abstained',trace.get('is_abstained')),
        validation=trace.get('validation'),wall_seconds=wall,
        service_seconds=trace.get('service_latency_excluding_quota_wait_seconds'),
        quota_seconds=trace.get('quota_wait_seconds'),input_tokens=usage.get('input_tokens'),
        output_tokens=usage.get('output_tokens'),cost_usd=request_cost(trace,prices),
        stages=stages,usage=usage,
        retrieval=dict(indexed_chunks=telemetry.get('indexed_chunks'),
            retrieval_latency_ms=telemetry.get('retrieval_latency_ms',stages.get('retrieval',0)*1000 if 'retrieval' in stages else None),
            hybrid_count=telemetry.get('hybrid_count'),reranker_enabled=telemetry.get('reranker_enabled'),
            retrieval_calls=telemetry.get('retrieval_calls'),
            dense_count=telemetry.get('dense_count'),bm25_count=telemetry.get('sparse_count'),
            dense_survivors=len(dense) if dense else None,bm25_survivors=len(sparse) if sparse else None,
            selected_count=telemetry.get('selected_count'),
            candidate_count=len(candidates) if isinstance(candidates,list) else None,
            reranked_count=len(trace['reranked_chunks']) if isinstance(trace.get('reranked_chunks'),list)
                else len(trace['reranked_top4']) if isinstance(trace.get('reranked_top4'),list) else None,
            reranking_status='not_used_ce_disabled' if telemetry.get('reranker_enabled') is False else None,
            final_count=len(sources),graph_added=trace.get('graph_added_candidates',graph_diagnostics.get('new_candidates'))),
        candidates=candidates,sources=sources,workflow=trace.get('workflow'),
        parameters=trace.get('model_settings') or {},configuration=trace.get('config'),
        pipeline_revision=trace.get('pipeline_revision'))


def summarize(group, root=ROOT, detail=False):
    prices=read(root/'evaluation/research/prices_20261019.json',{})
    raw=[t for p in group['files'] if isinstance(t:=read(p),dict)]
    traces=[normalize(t,prices) for t in raw]
    errors=sum(t['error'] for t in traces)
    manifest=group.get('manifest') or read(group['path']/'manifest.json',{})
    summary=dict(id=group['id'],name=group['name'],kind=group['kind'],artifact=group['artifact'],
        saved=len(traces),successful=len(traces)-errors,errors=errors,total=manifest.get('questions',20),
        input_tokens=avg([t['input_tokens'] for t in traces]),output_tokens=avg([t['output_tokens'] for t in traces]),
        cost_usd=avg([t['cost_usd'] for t in traces]),wall_seconds=avg([t['wall_seconds'] for t in traces]),
        service_seconds=avg([t['service_seconds'] for t in traces]),
        usage_recorded=sum(t['input_tokens'] is not None and t['output_tokens'] is not None for t in traces),
        strict={},relaxed={},correct=None,coverage=None,precision=None,false_abstentions=None,
        fact_recall10=None,complete10=None,reviewed=0,supported_correct=None,
        status='Historical · provisional' if group['kind']=='historical' else 'Saved responses; review pending',
        warnings=[],parameters={'manifest':manifest,'trace_settings':traces[0]['parameters'] if traces else {},
            'price_schedule':prices})
    summary['retrieval_telemetry']={key:avg([t['retrieval'].get(key) for t in traces])
        for key in ('indexed_chunks','dense_count','bm25_count','hybrid_count','candidate_count',
                    'selected_count','final_count','retrieval_latency_ms')}
    summary['full_context_responses']=sum(bool(t['sources']) and all(bool(s.get('content')) for s in t['sources']) for t in traces)
    confirmed=[call for t in traces for call in t['usage'].get('calls',[])
               if call.get('status')=='success' and call.get('input_tokens') is not None
               and call.get('output_tokens') is not None]
    summary['confirmed_usage']={'successful_call_receipts':len(confirmed),
        'complete_response_receipts':summary['usage_recorded'],'responses':len(traces),
        'input_tokens':sum(c['input_tokens'] for c in confirmed) if confirmed else None,
        'output_tokens':sum(c['output_tokens'] for c in confirmed) if confirmed else None,
        'cost_usd':request_cost({'usage':{'calls':confirmed}},prices) if confirmed else None,
        'basis':'Known successful-call receipts only; excludes unknown failed-attempt charges. Not a complete run total.'}
    if traces and summary['usage_recorded']==len(traces) and not errors:
        summary['confirmed_usage']['basis']='Complete generation API usage for all saved responses; inference price estimate only. Deterministic responses made zero generation calls.'
    if group['kind']=='historical':
        gold=root/'eval_artifacts/gold_facts.json'
        if gold.exists() and not errors:
            try:
                scored=run_evaluation(str(group['path']),str(gold))
                refs=read(gold,{})['queries']
                scored_documents=[]
                for record in raw:
                    reference=refs.get(record.get('id',record.get('question_id')), {})
                    if reference.get('answerable'):
                        scored_documents.append(document_metrics(reference,record))
                summary['document_recall']={key:avg([row[key] if row else None for row in scored_documents])
                    for key in ('Recall@1','Recall@5','Recall@10','Recall@20','MRR')}
                summary['document_recall_questions']=len(scored_documents)
                summary.update(strict=scored['retrieval']['strict'],relaxed=scored['retrieval']['relaxed'],
                    answerable_scored=sum(refs.get(t['id'],{}).get('answerable',False) for t in traces),
                    correct=scored['counts']['Correct'],false_abstentions=scored['counts']['False Abstention'],
                    coverage=scored['coverage'],precision=scored['precision'])
            except (ValueError,KeyError,TypeError,OSError) as exc:
                summary['warnings'].append('Historical scorer unavailable: '+type(exc).__name__)
        summary['retrieval_basis']='Document Hit Rate@K and document MRR; legacy source matching'
        summary['warnings'].append('Legacy scoring is provisional. Corpus, references and pipeline versions may differ.')
        if group['arm']=='v1':
            summary['warnings'].append('Earlier CE traces have a known corpus/candidate inconsistency; exclude from controlled conclusions.')
    else:
        benchmark=read(group['study']/'benchmark_proposed.json',{})
        refs={r['id']:r for r in benchmark.get('items',[])}
        eligible=[t for t in raw if refs.get(t.get('id'),{}).get('answerable')]
        retrieval=[r for t in eligible if (r:=retrieval_metrics(refs[t['id']],t,10)) is not None]
        summary['fact_recall10']=avg([r['fact_recall_at_k'] for r in retrieval])
        summary['complete10']=avg([r['complete_fact_coverage_at_k'] for r in retrieval])
        summary['fact_mrr']=avg([r['mrr'] for r in retrieval])
        summary['retrieval_basis']='Annotated fact evidence; not comparable to document Hit Rate'
        ragas=read(group['study']/'ragas/summary.json',{})
        judge=next((s for s in ragas.get('systems',[]) if s.get('system')==group['arm']),None)
        summary['ragas']=judge.get('metrics',{}) if judge else {}
        valid_flags=all(type(t.get('abstained')) is bool for t in eligible if not t.get('error'))
        if eligible and valid_flags:
            answered=[t for t in eligible if t.get('abstained') is False and not t.get('error')]
            summary['coverage']=len(answered)/len(eligible)
            summary['false_abstentions']=sum(t.get('abstained') is True and not t.get('error') for t in eligible)
        key=read(group['study']/'blinding_key.json',{})
        judgments={}
        for path in sorted((group['study']/'human_reviews').glob('*.json')):
            e=read(path,{})
            if e.get('stage')=='answer' and key.get(e.get('id'),{}).get(e.get('blind_label'))==group['arm']:
                judgments[e['id']]=e
        reviewed=[t for t in raw if t.get('id') in judgments]
        summary['reviewed']=len(reviewed)
        summary['supported_correct']=sum(judgments[t['id']].get('correct') is True and judgments[t['id']].get('supported') is True and not t.get('error') for t in reviewed) if reviewed else None
        summary['warnings'].append('Flag-based coverage needs the textual-refusal audit. Imported AI-assisted review is provisional.')
    if errors:
        summary['status']='Saved with execution errors'
        for metric in ('input_tokens','output_tokens','cost_usd','wall_seconds','service_seconds'):
            summary[metric]=None
    elif len(traces)<summary['total']:summary['status']='Partial · activity not verified'
    if group['arm']=='latest_source_bound':
        summary['status']='Current retest · '+manifest.get('status','unknown')+' · provisional'
    if summary['usage_recorded']<len(traces):summary['warnings'].append('Token/cost averages remain unavailable when any response lacks usage.')
    if detail:summary['traces']=traces
    return summary


def catalog(root=ROOT):
    groups=discover(root)
    stages=[('v0_full_13docs','V0 · 13 documents'),
            ('v1','V1 · Hybrid + CE (historical)'),
            ('v1_no_ce','V1 · Hybrid, no CE'),
            ('v1_graph_end_to_end','V1 · Hybrid + Graph, before fixes'),
            ('v1_graph_fixed','V1-R · Hybrid + Graph, no CE'),
            ('latest_source_bound','Latest V1 · source verification + recovery')]
    runs=[]
    for arm,name in stages:
        candidates=[g for g in groups if g['kind']=='historical' and g['arm']==arm]
        # Select the first declared run, never the run with the best score.
        candidates.sort(key=lambda g:(g['path'].name!='run_1',g['artifact']),reverse=arm=='latest_source_bound')
        if arm=='latest_source_bound':
            complete=[g for g in groups if g['kind']=='historical' and g['arm']=='latest_optimized_retest'
                      and len(g['files'])==20 and read(g['path']/'manifest.json',{}).get('status')=='complete']
            if complete:candidates=sorted(complete,key=lambda g:g['artifact'],reverse=True)
        if candidates:
            result=summarize(candidates[0],root)
            result['name']=name
            result['is_latest_v1']=arm=='latest_source_bound'
            if result['is_latest_v1']:
                reported=read(root/'evaluation/research/reported_latency.json',{})
                if reported.get('applies_to_saved_artifact')==result['artifact']:
                    result['reported_latency']=reported
            if arm=='v1':result['status']='Historical · corpus inconsistency'
        else:
            result=dict(id='pending_'+arm,name=name,kind='planned',artifact='pending/'+arm,
                saved=0,successful=0,errors=0,total=20,strict={},relaxed={},correct=None,
                supported_correct=None,reviewed=0,false_abstentions=None,coverage=None,precision=None,
                wall_seconds=None,service_seconds=None,input_tokens=None,output_tokens=None,cost_usd=None,
                status='Not evaluated',warnings=[],parameters={})
        runs.append(result)
    ragas_pointer=read(root/'eval_artifacts/workspace_ragas_current.json',{})
    ragas_summary=read(root/ragas_pointer['study']/'ragas/summary.json',{}) if ragas_pointer.get('study') else {}
    for run in runs:
        mapping=next((x for x in ragas_pointer.get('systems',[]) if x['workspace_id']==run['id']),{})
        evaluated=next((x for x in ragas_summary.get('systems',[]) if x['system']==mapping.get('system')),{})
        run['workspace_ragas']=evaluated.get('metrics',{})
    audits={}
    for audit in ('production_source_binding','three_claim_audit'):
        files=sorted((root/'eval_artifacts/raw'/audit).glob('*/report.json'))
        if files:
            report=read(files[-1],{})
            audits[audit]={'summary':report.get('summary'), 'limitations':report.get('limitations'),
                          'artifact':str(files[-1].relative_to(root)).replace('\\','/')}
    return dict(runs=runs,optimized_retest=optimized_retest_progress(root),historical_retrieval_snapshot=read(root/'evaluation/research/historical_retrieval_snapshot.json',{}),latency_probe=latency_probe(root),cache_comparison=cache_comparison(root),component_audits=audits,ragas_evaluation={
        'status':ragas_summary.get('status','preparing'),
        'metric_records':ragas_summary.get('metric_records',0),
        'judge':ragas_summary.get('manifest',{}).get('judge_model'),
        'reference_limitations':ragas_pointer.get('reference_limitations')},notes=[
        'Six selected development stages; repeated runs and other experiments remain archived.',
        'The first declared run is selected per stage, not the highest-scoring run.',
        'Saved artifacts are not proof that a worker is currently running.',
        'Historical document metrics and matched fact metrics use different definitions.',
        'No inference calls are started by refreshing this page.'],
        planned=[{'name':r['name'],'status':r['status']} for r in runs if r['kind']=='planned'])


def run_detail(run_id, root=ROOT):
    group=next((g for g in discover(root) if g['id']==run_id),None)
    return summarize(group,root,True) if group else None
