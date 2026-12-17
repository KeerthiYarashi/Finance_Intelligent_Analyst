"""Export real human reviews and score complete matched arms; never invent labels."""
import argparse
import datetime
import json
from pathlib import Path
import sys
from statistics import mean

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'finance-rag')]
from evaluation.research.metrics import summarize,paired_accuracy_interval,fact_covered,evidence_ids
from evaluation.research.report import check_matched
from scratch.prepare_matched_study import digest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',required=True,type=Path)
    parser.add_argument('--publication',action='store_true')
    args=parser.parse_args();study=args.study
    original=json.loads((study/'study_manifest.json').read_text())
    benchmark=json.loads((study/'benchmark_proposed.json').read_text())
    if digest(benchmark['items'])!=original['benchmark_sha256']:raise ValueError('Source proposal changed')
    key=json.loads((study/'blinding_key.json').read_text())
    events=[json.loads(p.read_text()) for p in sorted((study/'human_reviews').glob('*.json'))]
    refs={e['id']:e for e in events if e['stage']=='reference'}
    answers={(e['id'],key[e['id']][e['blind_label']]):e for e in events if e['stage']=='answer'}
    accepted={qid for qid,e in refs.items() if e.get('decision')=='accept' and e.get('source_checked') is True and e.get('reviewed_by')}
    progress={'accepted_reference_reviews':len(accepted),'required_reference_reviews':20,
              'answer_reviews':len(answers),'required_answer_reviews':60,
              'reviewer_roles':sorted({e.get('reviewer_role','human_project_reviewer') for e in events}),
              'external_expert_review_claimed':False,'all_references_accepted':len(accepted)==20}
    if args.publication and (len(accepted)!=20 or len(answers)!=60):
        raise ValueError('Human review incomplete: '+json.dumps(progress))
    if len(accepted)==20:
        benchmark['review_status']='human_verified'
        for item in benchmark['items']:
            item.update(reviewed_by=refs[item['id']]['reviewed_by'],review_status='human_verified')
    out=study/'reports'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True,exist_ok=False)
    (out/'review_progress.json').write_text(json.dumps(progress,indent=2),encoding='utf-8')
    (out/'reviewed_benchmark.json').write_text(json.dumps(benchmark,indent=2),encoding='utf-8')
    prices=json.loads((ROOT/'evaluation/research/prices_20261019.json').read_text())
    reports={};bundles={}
    for arm in ('v1_hybrid','v1_graph','hirec_adaptation'):
        bundle_path=study/'live'/f'{arm}_bundle.json'
        if not bundle_path.exists():continue
        bundle=json.loads(bundle_path.read_text())
        if len(bundle['records'])!=20:continue
        bundles[arm]=bundle
        judgments={qid:{k:e[k] for k in ('correct','supported','wrong_period','wrong_unit','review_status','reviewed_by')}
                   for (qid,system),e in answers.items() if system==arm}
        report=summarize(benchmark,bundle['records'],judgments,prices,k=10,publication=args.publication)
        report['manifest']=bundle['manifest']
        report['manifest']['human_review_provenance_sha256']=digest(events)
        report['not_held_out']=True
        report['review_progress']=progress
        report['external_expert_review_claimed']=False
        report['answerable_answer_coverage']=sum(r['answered'] for r in report['rows'] if r['answerable'])/report['answerable_questions']
        report['false_abstentions']=sum(r['false_abstention'] for r in report['rows'])
        known=[r['supported_correct'] for r in report['rows'] if r['answerable']]
        report['supported_correct_answers']=sum(v is True for v in known) if all(v is not None for v in known) else None
        report['graph_execution_errors']=sum(bool(r.get('graph_execution_error')) for r in bundle['records'])
        if args.publication and report['graph_execution_errors']:
            raise ValueError('Graph arm degraded during execution; cannot certify a full-graph run')
        report['mean_quota_wait_seconds']=mean(r.get('quota_wait_seconds',0) for r in bundle['records'])
        report['mean_service_latency_excluding_quota_wait_seconds']=mean(r['service_latency_excluding_quota_wait_seconds'] for r in bundle['records'])
        covered=[]
        for item in benchmark['items']:
            if item['answerable'] and item['required_facts']:
                trace=next(r for r in bundle['records'] if r['id']==item['id'])
                ids=evidence_ids(trace.get('sources',[]))
                covered.append(sum(fact_covered(f,ids) for f in item['required_facts'])/len(item['required_facts']))
        report['mean_final_context_fact_coverage']=mean(covered) if covered else None
        reports[arm]=report
        (out/f'{arm}_judgments.json').write_text(json.dumps(judgments,indent=2),encoding='utf-8')
    comparisons=[]
    if args.publication and len(reports)!=3:
        raise ValueError('All three complete execution bundles are required')
    if len(reports)==3:
        for arm in ('v1_hybrid','hirec_adaptation'):
            check_matched(reports[arm]['manifest'],reports['v1_graph']['manifest'])
            try:interval=paired_accuracy_interval(reports[arm],reports['v1_graph'])
            except ValueError:interval={'status':'human_answer_review_pending'}
            comparisons.append({'baseline':arm,'revised':'v1_graph','paired_supported_accuracy':interval})
        cases=[]
        for item in benchmark['items']:
            a=next(r for r in bundles['v1_hybrid']['records'] if r['id']==item['id'])
            b=next(r for r in bundles['v1_graph']['records'] if r['id']==item['id'])
            ja,jb=answers.get((item['id'],'v1_hybrid')),answers.get((item['id'],'v1_graph'))
            reviewed_gain=(bool(jb['correct'] and jb['supported']) and not bool(ja['correct'] and ja['supported'])) if ja and jb else None
            cases.append({'id':item['id'],'answer_text_changed':a.get('answer')!=b.get('answer'),
                          'abstention_changed':a.get('abstained')!=b.get('abstained'),
                          'human_reviewed_supported_answer_gain':reviewed_gain,
                          'graph_diagnostics':b.get('workflow',{}).get('knowledge_diagnostics')})
        (out/'graph_change_cases.json').write_text(json.dumps(cases,indent=2),encoding='utf-8')
    for arm,report in reports.items():
        (out/f'{arm}_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (out/'paired_comparisons.json').write_text(json.dumps(comparisons,indent=2),encoding='utf-8')
    print(json.dumps({'output':str(out),'complete_arms':list(reports),'review_progress':progress},indent=2))


if __name__=='__main__':main()
