"""Two identical generation calls; cache receipt probe, not a full RAG benchmark."""
import datetime
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'finance-rag')]

def main():
    from dotenv import load_dotenv
    from groq import Groq
    from orchestration.context_builder import ContextBuilder
    from orchestration.llm_gateway import LLMGateway
    from orchestration.usage_tracking import normalize_usage
    from types import SimpleNamespace
    from eval_artifacts.compute_metrics_v3 import score_answer_per_fact
    load_dotenv(ROOT/'.env')
    source=ROOT/'eval_artifacts/raw/latest_source_bound/20261019T175515Z/Q01.json'
    trace=json.loads(source.read_text())
    context=ContextBuilder().build_context(trace['sources'])
    # Build the same grounded factual prompt without creating/changing a gateway.
    prompt=LLMGateway._build_grounded_prompt(None,context,trace['question'])
    target=ROOT/'eval_artifacts/prompt_cache_tests'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    target.mkdir(parents=True)
    report={'kind':'identical_prompt_cache_probe','model':'openai/gpt-oss-20b',
        'question_id':'Q01','source_trace':str(source.relative_to(ROOT)),
        'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
        'input_usd_per_million':.075,'cached_input_usd_per_million':.0375,
        'output_usd_per_million':.30,
        'pricing_basis':'Groq standard rate and documented 50% cache discount; estimate, not invoice',
        'pricing_sources':['https://console.groq.com/docs/model/openai/gpt-oss-20b','https://console.groq.com/docs/prompt-caching'],
        'limitations':['One question, repeated twice; not a quality benchmark.',
            'First request is not guaranteed cold: provider cache cannot be flushed.',
            'No retrieval, validation, recovery or memory costs included.',
            'Automated fact score is provisional, not a human citation review.'], 'calls':[]}
    (target/'prompt.txt').write_text(prompt,encoding='utf-8')
    gold=json.loads((ROOT/'eval_artifacts/gold_facts.json').read_text())
    print('Report directory:',target,flush=True)
    client=Groq(max_retries=0,timeout=60)
    for attempt in range(2):
        started=time.perf_counter()
        try:
            response=client.chat.completions.create(model=report['model'],
                messages=[{'role':'user','content':prompt}],temperature=0,max_completion_tokens=1024)
        except Exception as exc:
            report['error']={'type':type(exc).__name__,'status_code':getattr(exc,'status_code',None)}
            break
        usage=response.usage.model_dump()
        parsed=normalize_usage(SimpleNamespace(response_metadata={'usage':usage}))
        inp,out,cached=parsed['input_tokens'],parsed['output_tokens'],parsed['cached_input_tokens']
        standard=(inp*.075+out*.30)/1_000_000
        discounted=((inp-cached)*.075+cached*.0375+out*.30)/1_000_000 if cached is not None else None
        answer=response.choices[0].message.content or ''
        specs=gold.get('queries',gold.get('items',gold)) if isinstance(gold,dict) else gold
        spec=next((x for x in specs if isinstance(x,dict) and x.get('id',x.get('question_id'))=='Q01'),None) if isinstance(specs,list) else specs.get('Q01')
        score=score_answer_per_fact('Q01',answer,spec) if spec else None
        row={'attempt':attempt+1,'latency_seconds':time.perf_counter()-started,
             'usage':usage,**parsed,'answer':answer,'finish_reason':response.choices[0].finish_reason,
             'standard_cost_usd':standard,'cache_adjusted_cost_usd':discounted,
             'cache_savings_usd':standard-discounted if discounted is not None else None,
             'provisional_fact_score':score}
        report['calls'].append(row)
        (target/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in row.items() if k not in ('answer','usage')}),flush=True)
    (target/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

if __name__=='__main__':main()
