"""Read-only live study summary; missing answer judgments remain unknown."""
import json
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.research.metrics import retrieval_metrics, request_cost


def dashboard(study):
    benchmark = json.loads((study / 'benchmark_proposed.json').read_text())
    refs = {i['id']: i for i in benchmark['items']}
    prices = json.loads((ROOT / 'evaluation/research/prices_20261019.json').read_text())
    submissions = []
    for p in sorted((study / 'review_submissions').glob('*.json')):
        record = json.loads(p.read_text())
        if record.get('kind') == 'consolidated_user_attested_reference_review':
            submissions.append({k: record.get(k) for k in (
                'reference_questions_reviewed', 'submitted_accept_decisions',
                'submitted_needs_correction', 'fully_audited_all_alternative_mappings')})
    events = [json.loads(p.read_text()) for p in sorted((study / 'human_reviews').glob('*.json'))]
    key = json.loads((study / 'blinding_key.json').read_text())
    judgments = {(e['id'], key[e['id']][e['blind_label']]): e
                 for e in events if e.get('stage') == 'answer'}
    arms = []
    for arm, name in [('v1_hybrid', 'V1 · Hybrid'), ('v1_graph', 'V1 · Hybrid + Graph'),
                      ('hirec_adaptation', 'HiREC API adaptation')]:
        traces = [json.loads(p.read_text()) for p in sorted((study / 'live').glob(f'Q*_{arm}.json'))]
        eligible = [t for t in traces if refs[t['id']]['answerable']]
        retrieval = [retrieval_metrics(refs[t['id']], t, 10) for t in eligible]
        retrieval = [r for r in retrieval if r is not None]
        costs = [request_cost(t, prices) for t in traces]
        def average(values):
            return mean(values) if values and all(v is not None for v in values) else None
        reviewed = [(t, judgments[(t['id'], arm)]) for t in traces if (t['id'], arm) in judgments]
        arms.append(dict(arm=arm, name=name, completed=len(traces), total=len(refs),
            errors=sum(bool(t.get('error')) for t in traces),
            answerable_completed=len(eligible),
            coverage=average([int(t.get('abstained') is False and not t.get('error')) for t in eligible]),
            false_abstentions=sum(t.get('abstained') is True and not t.get('error') for t in eligible),
            retrieval_scored=len(retrieval),
            recall10=average([r['fact_recall_at_k'] for r in retrieval]),
            mrr=average([r['mrr'] for r in retrieval]),
            complete10=average([r['complete_fact_coverage_at_k'] for r in retrieval]),
            mean_input_tokens=average([(t.get('usage') or {}).get('input_tokens') for t in traces]),
            mean_output_tokens=average([(t.get('usage') or {}).get('output_tokens') for t in traces]),
            mean_cost_usd=average(costs),
            mean_latency=average([t.get('latency_seconds') for t in traces]),
            mean_service_latency=average([t.get('service_latency_excluding_quota_wait_seconds') for t in traces]),
            reviewed=len(reviewed),
            supported_correct=sum(bool(j['correct'] and j['supported'] and not t.get('error')) for t,j in reviewed) if reviewed else None))
    return dict(arms=arms, completed=sum(a['completed'] for a in arms), required=len(refs)*3,
                reference_submission=submissions[-1] if submissions else None,
                report=(ROOT / 'docs/reference_verification_report_Q01_Q20.md').read_text(encoding='utf-8'),
                reviewed_answers=len(judgments), not_held_out=True)
