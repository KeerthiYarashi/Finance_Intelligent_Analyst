"""Resumable RAGAS scoring of immutable saved answers, using the authorized API.

Isolated interpreter: .venv-ragas/Scripts/python.exe. Production code and
human reviews are never edited. All evaluator calls have separate receipts.
"""
import argparse
import asyncio
import datetime
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
from statistics import mean
import time

os.environ['RAGAS_DO_NOT_TRACK'] = 'true'
os.environ['LANGCHAIN_TRACING_V2'] = 'false'
os.environ['LANGSMITH_TRACING'] = 'false'
ROOT = Path(__file__).resolve().parents[1]
ARMS = ('v1_hybrid', 'v1_graph', 'hirec_adaptation')
METRICS = ('faithfulness', 'factual_correctness', 'context_precision', 'context_recall')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    temp = path.with_suffix('.partial')
    temp.write_text(json.dumps(data, indent=2, allow_nan=False), encoding='utf-8')
    temp.replace(path)


def aggregate(target, references, manifest):
    rows = [json.loads(p.read_text()) for p in sorted(target.glob('Q*.json'))]
    lookup = {(r['id'], r['system'], r['metric']): r for r in rows}
    summary = []
    for arm in ARMS:
        metrics = {}
        for metric in METRICS:
            eligible = [q for q in references if q['answerable'] or metric == 'faithfulness']
            selected = [lookup[q['id'], arm, metric] for q in eligible if (q['id'], arm, metric) in lookup]
            scores = [r['score'] for r in selected if r['status'] == 'scored']
            common = [q['id'] for q in eligible if all(
                lookup.get((q['id'], a, metric), {}).get('status') == 'scored' for a in ARMS)]
            metrics[metric] = dict(mean=mean(scores) if scores else None, scored=len(scores),
                expected=len(eligible), errors=sum(r['status'] == 'error' for r in selected),
                undefined=sum(r['status'] == 'undefined' for r in selected),
                matched_questions=len(common),
                matched_mean=mean(lookup[q, arm, metric]['score'] for q in common) if common else None)
        summary.append(dict(system=arm, metrics=metrics))
    calls = [c for r in rows for c in r.get('judge_calls', [])]
    usage_known = all(c.get('input_tokens') is not None and c.get('output_tokens') is not None for c in calls)
    result = dict(manifest=manifest, metric_records=len(rows), expected_metric_records=len(references)*len(ARMS)*len(METRICS),
        status='partial' if len(rows) < len(references)*len(ARMS)*len(METRICS) else 'complete_with_reported_errors_or_undefined_scores',
        systems=summary, judge_api_calls=len(calls),
        judge_input_tokens=sum(c['input_tokens'] for c in calls) if usage_known else None,
        judge_output_tokens=sum(c['output_tokens'] for c in calls) if usage_known else None,
        judge_cost_usd=None, judge_cost_status='not_priced_separate_from_generation_cost',
        updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    write_json(target/'summary.json', result)
    return result


def main():
    global ARMS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--limit-records', type=int, default=0)
    parser.add_argument('--metrics', nargs='+', choices=METRICS, default=list(METRICS))
    parser.add_argument('--systems',nargs='+',help='Explicit systems in a separate evaluation snapshot')
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--max-hours', type=float, default=12)
    args = parser.parse_args()
    if args.systems:
        if any(not a.replace('_','').isalnum() for a in args.systems):parser.error('Invalid system name')
        ARMS=tuple(args.systems)
    study = args.study.resolve()
    benchmark_bytes = (study/'benchmark_proposed.json').read_bytes()
    references = json.loads(benchmark_bytes)['items']
    inputs = []
    for q in references:
        for arm in ARMS:
            path = study/'live'/f'{q["id"]}_{arm}.json'
            if path.exists():
                t = json.loads(path.read_text())
                inputs.append(dict(id=q['id'], system=arm, user_input=q['question'],
                    response=t.get('answer', ''), reference=q['reference_answer'],
                    retrieved_contexts=[s.get('content','') for s in t.get('sources',[])],
                    trace_sha256=sha(path.read_bytes())))
    export = study/'ragas_dataset.json'
    write_json(export, dict(kind='ragas_input_snapshot', reference_review='user_attested_reference_values_partial_evidence_mapping',
        records=inputs, available=len(inputs), expected=len(references)*len(ARMS)))
    print('Prepared actual RAGAS inputs:', len(inputs), '/',len(references)*len(ARMS), flush=True)
    if not args.execute:
        return
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    from groq import Groq, RateLimitError
    from ragas.llms import BaseRagasLLM
    from ragas.run_config import RunConfig
    from ragas import SingleTurnSample
    from ragas.metrics import Faithfulness, FactualCorrectness, LLMContextRecall, LLMContextPrecisionWithReference
    from langchain_core.outputs import Generation, LLMResult

    model = os.getenv('RAGAS_JUDGE_MODEL', 'openai/gpt-oss-120b')
    client = Groq(api_key=os.environ['GROQ_API_KEY'], max_retries=0, timeout=60)
    # Do not silently switch judges if the selected one is unavailable.
    available = {m.id for m in client.models.list().data}
    if model not in available:
        raise ValueError('Selected judge is not available; configure RAGAS_JUDGE_MODEL explicitly')
    target = study/'ragas'
    target.mkdir(exist_ok=True)
    manifest = dict(ragas_version=importlib.metadata.version('ragas'), judge_provider='groq', judge_model=model,
        temperature=0, max_output_tokens=3072, benchmark_sha256=sha(benchmark_bytes),
        runner_sha256=sha(Path(__file__).read_bytes()), metrics=list(METRICS),
        reference_status='user_attested_values_Q13_wording_pending_alternative_mappings_partial',
        gold_source='original_frozen_proposal_no_silent_corrections',
        not_held_out=True, independent_human_review=False,
        same_judge_as_generator=model==os.getenv('LLM_MODEL'),
        exclude_unanswerable_from=['factual_correctness','context_precision','context_recall'],
        undefined_scores='null_not_zero', source_contexts='exact_saved_source_contents_no_additional_retrieval',
        evaluator_usage_separate_from_generation=True)
    mp = target/'manifest.json'
    if mp.exists() and json.loads(mp.read_text()) != manifest:
        raise ValueError('RAGAS manifest mismatch; preserve old results and create a new evaluation directory')
    if not mp.exists():
        mp.write_text(json.dumps(manifest,indent=2),encoding='utf-8')

    class Judge(BaseRagasLLM):
        def __init__(self):
            super().__init__(run_config=RunConfig(timeout=900, max_retries=1, max_wait=10))
            self.calls=[]
            self.last_call=0.0

        def is_finished(self, response):
            return all(g.generation_info.get('finish_reason')=='stop' for batch in response.generations for g in batch)

        def generate_text(self, prompt, n=1, temperature=0, stop=None, callbacks=None):
            generations=[]
            for _ in range(n):
                # Sequential judge calls use a separate model quota from the generator.
                wait=max(0,12-(time.monotonic()-self.last_call))
                if wait:
                    time.sleep(wait)
                started=time.monotonic()
                for attempt in range(3):
                    try:
                        extra={'reasoning_effort':'low'} if model.startswith('openai/gpt-oss-') else {}
                        result=client.chat.completions.create(model=model,temperature=0,max_completion_tokens=3072,
                            messages=[dict(role='user',content=prompt.to_string())],
                            response_format={'type':'json_object'},**extra)
                        break
                    except RateLimitError:
                        self.calls.append(dict(status='rate_limit',input_tokens=None,output_tokens=None))
                        if attempt==2:
                            raise
                        time.sleep(60)
                    except Exception as exc:
                        self.calls.append(dict(status='error',error_class=type(exc).__name__,
                            input_tokens=None,output_tokens=None))
                        raise
                self.last_call=time.monotonic()
                usage=result.usage
                self.calls.append(dict(status='success',input_tokens=usage.prompt_tokens if usage else None,
                    output_tokens=usage.completion_tokens if usage else None,
                    seconds=time.monotonic()-started,model=result.model,
                    prompt_sha256=sha(prompt.to_string().encode('utf-8')),
                    completion=result.choices[0].message.content,
                    finish_reason=result.choices[0].finish_reason))
                generations.append(Generation(text=result.choices[0].message.content or '',
                    generation_info={'finish_reason':result.choices[0].finish_reason}))
            return LLMResult(generations=[generations])

        async def agenerate_text(self, prompt, n=1, temperature=0, stop=None, callbacks=None):
            return await asyncio.to_thread(self.generate_text,prompt,n,temperature,stop,callbacks)

    judge=Judge()
    metrics={'faithfulness':Faithfulness(llm=judge),
             'factual_correctness':FactualCorrectness(llm=judge),
             'context_precision':LLMContextPrecisionWithReference(llm=judge),
             'context_recall':LLMContextRecall(llm=judge)}
    started=time.monotonic();processed=0
    while True:
        waiting=False
        for q in references:
            for arm in ARMS:
                raw=study/'live'/f'{q["id"]}_{arm}.json'
                if not raw.exists():
                    waiting=True
                    continue
                raw_bytes=raw.read_bytes();trace=json.loads(raw_bytes)
                sample=SingleTurnSample(user_input=q['question'],response=trace.get('answer',''),
                    retrieved_contexts=[s.get('content','') for s in trace.get('sources',[])],reference=q['reference_answer'])
                for name in args.metrics:
                    out=target/f'{q["id"]}_{arm}_{name}.json'
                    if out.exists():
                        prior=json.loads(out.read_text())
                        if prior['trace_sha256'] != sha(raw_bytes):
                            raise ValueError('Scored trace changed')
                        continue
                    row=dict(id=q['id'],system=arm,metric=name,trace_sha256=sha(raw_bytes),
                        score=None,status='pending',judge_calls=[],human_review=False)
                    before=len(judge.calls);tick=time.monotonic()
                    if not q['answerable'] and name in ('context_recall','context_precision','factual_correctness'):
                        row.update(status='not_applicable',reason='Unanswerable or clarification references do not define ordinary factual recall/correctness')
                    elif trace.get('error'):
                        row.update(status='execution_error',reason='Generator execution failed')
                    elif trace.get('full_context_unavailable') and name!='factual_correctness':
                        row.update(status='missing_context',reason='Full generation context was not saved; snippets are insufficient')
                    else:
                        print('RAGAS',q['id'],arm,name,flush=True)
                        try:
                            score=asyncio.run(metrics[name].single_turn_ascore(sample,timeout=900))
                            row.update(score=float(score) if math.isfinite(float(score)) else None,
                                status='scored' if math.isfinite(float(score)) else 'undefined')
                        except Exception as exc:
                            row.update(status='error',error_class=type(exc).__name__)
                    row.update(judge_calls=judge.calls[before:],wall_seconds=time.monotonic()-tick)
                    with out.open('x',encoding='utf-8') as stream:
                        json.dump(row,stream,indent=2,allow_nan=False)
                    result=aggregate(target,references,manifest)
                    print(json.dumps({k:row[k] for k in ('id','system','metric','score','status')}),flush=True)
                    processed+=1
                    if args.limit_records and processed>=args.limit_records:
                        return
        aggregate(target,references,manifest)
        if not args.watch or not waiting or time.monotonic()-started>args.max_hours*3600:
            return
        time.sleep(15)


if __name__=='__main__':
    main()
